"""Study multi-scale price zones and break outcomes on completed Z2 daily closes."""

from collections import Counter, deque
from datetime import date
from hashlib import sha256
from itertools import product
from math import exp, log
from pathlib import Path
from statistics import median, stdev

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_v13 as official
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-crypto-price-levels', '0.1.0'
review = official.replay
Z1, prior, context = review.Z1, review.prior, review.w.context
RUN = review.RUN.parent / f'{ID}_20261206'
FRAMES = {'日': 20, '周': 13, '月': 6}
BUFFERS = (.25, .50, 1.)
CASES = {f'z2-price-zone-{i:02d}@{VERSION}': (frame, buffer)
         for i, (frame, buffer) in enumerate(product(FRAMES,BUFFERS), 1)}
SIGMA_DAYS, FALSE_DAYS, SPACING = 20, 3, 12
START, END, SEAM = review.OLD_FIRST, review.LAST, review.w.CLOCK.SEAM
SOURCES = {
    'Brock、Lakonishok 与 LeBaron，1992': 'https://doi.org/10.1111/j.1540-6261.1992.tb04681.x',
    'Chung 与 Bellotti，2021': 'https://arxiv.org/abs/2101.07410',
    'Osler，2003': 'https://www.newyorkfed.org/research/staff_reports/sr125',
    'Hudson 与 Urquhart，2021': 'https://link.springer.com/article/10.1007/s10479-019-03357-1',
}


def zones(days, values):
    history = {frame: deque(maxlen=span) for frame,span in FRAMES.items()}
    returns = [after - before for before,after in zip(values,values[1:])]
    out = {frame: {} for frame in FRAMES}
    for i, (d, value) in enumerate(zip(days,values,strict=True)):
        on = date.fromisoformat(d)
        sigma = max(stdev(returns[i-SIGMA_DAYS-1:i-1]), 1e-6) if i > SIGMA_DAYS else None
        for frame, h in history.items():
            if sigma is not None and len(h) == h.maxlen:
                out[frame][i] = (min(h), max(h), sigma)
            if frame == '日' or context.completes(on,frame):
                h.append(value)
    return out


def outside(value, zone, side, buffer):
    level, sigma = zone[1 if side == 1 else 0], zone[2]
    return side * (value - level) > buffer * sigma


def classify(days, values, other, bands, other_bands, buffer, side):
    events = []
    available = 1
    for i, zone in bands.items():
        if i < available or days[i] < START or i + SPACING > len(days):
            continue
        if not outside(values[i],zone,side,buffer) or outside(values[i-1],zone,side,buffer):
            continue
        available = i + SPACING
        mark = zone[1 if side == 1 else 0]
        confirmation = outside(values[i+1],zone,side,buffer)
        accelerate = side == -1 and confirmation and values[i] - values[i+1] >= zone[2]
        reentry = next((j for j in range(i+1,i+FALSE_DAYS+1) if side*(values[j]-mark) <= 0.), None)
        agreement = i in other_bands and outside(other[i],other_bands[i],side,buffer)
        edge = values[i+1]
        events.append(dict(signal=days[i], evaluation_start=days[i+1], level=exp(mark),
                           outer_edge=exp(mark+side*buffer*zone[2]), sigma=zone[2], distance_sigma=side*(values[i]-mark)/zone[2],
                           confirmation=days[i+1] if confirmation else None, accelerated=accelerate,
                           reentry=days[reentry] if reentry is not None else None, confirmed_by_other_market=agreement,
                           ret5=exp(values[i+6]-edge)-1., ret10=exp(values[i+11]-edge)-1.,
                           min5=exp(min(values[i+1:i+7])-edge)-1., max5=exp(max(values[i+1:i+7])-edge)-1.))
    return events


def statistics(events):
    return dict(count=len(events), years=dict(sorted(Counter(e['signal'][:4] for e in events).items())),
                no_hype=sum(e['signal']<=SEAM for e in events), with_hype=sum(e['signal']>SEAM for e in events),
                median5=median(e['ret5'] for e in events) if events else None,
                median10=median(e['ret10'] for e in events) if events else None,
                median_min5=median(e['min5'] for e in events) if events else None,
                median_max5=median(e['max5'] for e in events) if events else None)


def summarize(events):
    return dict(all=statistics(events), failed=statistics([e for e in events if e['reentry']]),
                confirmed=statistics([e for e in events if e['confirmation']]),
                sustained=statistics([e for e in events if e['confirmation'] and not e['reentry']]),
                accelerated=statistics([e for e in events if e['accelerated']]),
                cross_market=statistics([e for e in events if e['confirmed_by_other_market']]))


def render(results):
    lines = [f'# Z2 多级别支撑阻力研究 `{ID}@{VERSION}`', '',
             '正式仓位版本为 Z2 v1.3.0。这里统计市场行为，信号以 UTC 20:00 完成日线确认。', '',
             '支撑／阻力中心取此前 20 根日、13 根周、6 根月收盘的最低／最高值。中心两侧按滞后日波动扩成价格带。'
             '首根收盘越过外沿为破位，下一根仍在外沿以外为连续确认。越线后 3 根内收回中心线，记为假跌破或假突破。'
             '第二根收盘仍在支撑带下方且当日再跌至少一倍事件冻结日波动，记为加速跌破。'
             '确认和三日内收回可能发生在同一次事件，持续确认单列。','',
             '| 版本 | 市场 | 级别 | 带宽 | 方向 | 首次越界 | 三日收回 | 持续确认 | 加速跌破 | 跨市场同向 | 五日涨跌中位 |',
             '|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|']
    for candidate,(frame,width) in CASES.items():
        for market, directions in results[candidate].items():
            for side,s in directions.items():
                counts = ' | '.join(str(s[k]['count']) for k in ('all','failed','sustained','accelerated','cross_market'))
                value = s['all']['median5']
                p = f'{value:+.2%}' if value is not None else '—'
                lines.append(f'| {candidate} | {market} | {frame} | {width:.2f} | {side} | {counts} | {p} |')
    lines += ['', '相对首次越线之后的下一根日收盘计算五日、十日走势。连续确认和回归标签在各自收盘后才可知道。'
              '不同级别会记录到同一次行情。各组记录年份、无 HYPE／含 HYPE 段样本数和起点日期，见结构化结果。'
              '本轮为已见事件研究，尚未施加加减仓路径。', '', '## 研究来源', '']
    lines.extend(f'- [{name}]({url})' for name,url in SOURCES.items())
    atomic_write(RUN/'report.md', ('\n'.join(lines)+'\n').encode())


def run():
    sources = review.D.ROUTE.source_files((prior.RUN,prior.PH.crash.RUN,review.RUN))
    active = read_json(official.z2.SERIES_ACTIVE)
    if active['version'] != official.VERSION:
        raise ValueError('价格带研究要求正式周收盘版本登记完成')
    sources[official.REGISTRATION] = active['sha256']
    sources[Path(__file__)] = Z1.digest(Path(__file__))
    market_days, assets, basket, _ = prior.markets(sources)
    btc, basket = context.market_history(market_days,assets,basket)
    days = [d for d in btc if d<=END]
    prices = {'BTC': [btc[d] for d in days], '山寨篮子': [basket[d] for d in days]}
    inputs = dict(days=days, prices=prices)
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline='z2@1.3.0', variants=CASES,
                    windows=dict(input=(days[0],END),scored=(START,END),hype_transition=SEAM),
                    capital='仅市场事件统计', costs='仅市场事件统计',
                    parameters=dict(frames=FRAMES,sigma_days=SIGMA_DAYS,buffers=BUFFERS,false_days=FALSE_DAYS,
                                    same_stream_spacing=SPACING,accelerate_sigma=1.,confirmation_day=1),
                    execution='每根 UTC20 完成日线观察，次日 UTC20 为统一的收益测量起点。',
                    scoring='按级别、带宽、方向统计越界及假穿，核对五日和十日收益、尾部、时间覆盖和相邻档。',
                    data_visibility=dict(evidence_class='已见历史', daily_inputs_hash=sha256(canonical(inputs)).hexdigest(),
                                         sources={p.relative_to(Z1.REPO).as_posix():h for p,h in sources.items()}),
                    literature=SOURCES)
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json', protocol)
        log_prices = {market: [log(x) for x in series] for market,series in prices.items()}
        levels = {market: zones(days,values) for market,values in log_prices.items()}
        # The last simulated close cannot influence any earlier zone.
        for market, series in log_prices.items():
            prefix = zones(days[:-20],series[:-20])
            assert all(prefix[f]=={i:q for i,q in levels[market][f].items() if i<len(days)-20} for f in FRAMES)
        events, results = {}, {}
        for candidate, (frame,buffer) in CASES.items():
            events[candidate] = {}
            for market,other in (('BTC','山寨篮子'),('山寨篮子','BTC')):
                events[candidate][market] = {
                    name: classify(days,log_prices[market],log_prices[other],levels[market][frame],levels[other][frame],buffer,side)
                    for name,side in (('跌破',-1),('突破',1))}
            results[candidate] = {market: {side:summarize(rows) for side,rows in dirs.items()}
                                  for market,dirs in events[candidate].items()}
        render(results)
        jm8_v11.write_frozen(RUN/'daily_inputs.json',inputs)
        jm8_v11.write_frozen(RUN/'events.json',events)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,groups=results,
            protocol_sha256=Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','daily_inputs.json','events.json')}))
    print(RUN/'report.md',flush=True)


if __name__ == '__main__':
    run()
