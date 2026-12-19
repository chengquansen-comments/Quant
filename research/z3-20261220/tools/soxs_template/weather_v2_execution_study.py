"""Compare v2 risk limits and timing using frozen ETF and Binance evidence."""
import argparse
from collections import Counter
import datetime as dt
import math
from pathlib import Path
import statistics

from tools.data_center.storage import UTC, atomic_write
from . import weather_independent_v2_study as frozen, weather_v2_execution as model
from . import weather_v2_execution_inputs as venue
from .candidate_perp_study import schedule
from .current_independent_monitor import load_active
from .outer_research_study import save, sha

CASES = {
    'v2': ('v2 原版', 'open', None, 'etf'),
    'cap_block': ('3 倍，仅限制新增', 'open', 'block', 'etf'),
    'cap_trim': ('3 倍，主动回补超额', 'open', 'trim', 'etf'),
    'open_native': ('次开盘，币安优先', 'open', None, 'open'),
    'close_etf': ('收盘价代理对照', 'close', None, 'etf'),
    'close_native': ('收线后 1 分钟换仓', 'close', None, 'close1'),
    'close_native5': ('收线后 5 分钟换仓', 'close', None, 'close5'),
    'close_trim': ('收线后 1 分钟换仓 + 3 倍主动回补', 'close', 'trim', 'close1'),
}
WINDOWS = dict(full=('2017-01-03','2026-11-05'), native=('2026-07-16','2026-11-05'),
               d2019=('2019-04-24','2019-05-31'), d2021=('2021-02-16','2021-05-12'),
               d2022=('2022-11-15','2022-12-28'), recent=('2026-06-23','2026-11-05'),
               historical_check=('2024-01-01','2026-11-05'))


def prepare_quotes(bundle, points):
    three, recent = frozen.three, frozen.mix.recent
    _, original = three.load_inputs(three.ETF)
    smh, _ = recent.load_snapshot(three.SMH, 'SMH')
    tail, _ = recent.snapshot()
    raw = {s:{recent.raw_day(row):row for row in (smh['raw']['SOXX'] if s=='SMH' else original['raw'][s])}
           for s in ('SOXS','SPY','SMH')}
    for s in raw:
        raw[s].update({recent.raw_day(r):r for r in tail['raw']['bars'][s] if recent.raw_day(r)>recent.CUT})
    soi, *_ = frozen.mix.long.long_inputs(bundle['days'], bundle['prices'], bundle['dividends'])
    execution_market = {**bundle['market'], 'SOXL': soi['SOXL'], 'SOXS': {r['date']:r for r in bundle['bars']}}
    venue_days = schedule('2026-07-07',bundle['end'])
    sets = {key:{s:{} for s in venue.LISTED} for key in ('open','close1','close5')}
    scale_counts = {s:Counter() for s in raw}
    for asset, candles in points.items():
        for day, (opening,closing) in venue_days.items():
            if day < venue.LISTED[asset][2]:
                continue
            scale = 1.
            if asset in raw:
                bar = raw[asset][day]
                mark = execution_market[asset][day]
                scale = mark['open']/bar['o']
                if not math.isclose(scale, mark['close']/bar['c'], rel_tol=1e-4):
                    raise ValueError(f'EXECUTION_SPLIT_SCALE:{asset}:{day}')
                scale_counts[asset][round(scale,6)] += 1
            for label, stamp in (('open',opening),('close1',closing+60_000),('close5',closing+300_000)):
                if stamp in candles:
                    price, volume, count = candles[stamp]
                    sets[label][asset][day] = (price*scale, stamp, volume, count)
    return sets, execution_market, {s:dict(c) for s,c in scale_counts.items()}


def replay(bundle, scenario, clock, mode, quotes, execution_market=None):
    neutral, slip, cash_yield = frozen.base.SCENARIOS[scenario]
    dividends = bundle['dividends']['SOXS'] if neutral else {}
    carry = bundle['carry'] if cash_yield else dict.fromkeys(bundle['sample'],0.)
    fees = [frozen.base.SHORT_FEE+slip]*3+[frozen.base.SPOT_FEE+slip]*3
    parts, actions, statuses, fills = [], {}, {}, {}
    for gauge in frozen.three.SYMBOLS:
        account, status = model.short_replay(bundle,gauge,dividends,slip,quotes.get('SOXS',{}),clock)
        seed = next(r['nav'] for r in reversed(account['ledger']) if r['date']<bundle['start'])
        parts.append({r['date']:{k:v/seed for k,v in r.items() if k!='date'}
                      for r in account['ledger'] if r['date']>=bundle['start']})
        statuses[gauge] = status
        fills['short_'+gauge] = [r for r in account['fills'] if r['date']>=bundle['start']]
    long_bundle = {**bundle,'execution_market':execution_market} if execution_market else bundle
    for gauge in frozen.three.SYMBOLS:
        rows, trades = model.long_replay(gauge,long_bundle,carry,fees[3],quotes,clock)
        parts.append(rows)
        fills['long_'+gauge] = trades
    for d in bundle['sample']:
        signal_day = d if clock=='close' else bundle['previous'][d]
        actions[d] = [statuses[s][signal_day] for s in frozen.three.SYMBOLS]
    blocked = {d:[not r['new_allowed'] for r in rows] for d,rows in actions.items()}
    deploy = {d:[r['deploy'] for r in rows] for d,rows in actions.items()}
    book = model.portfolio(bundle['sample'],parts,blocked,deploy,fees,clock,mode)
    for sleeve, trades in fills.items():
        for trade in trades:
            assert trade['signal_date']<=trade['date'] if clock=='close' else trade['signal_date']<trade['date']
            if clock=='close' and trade['source']!='etf_open':
                assert trade['signal_date']==trade['date']
            if trade['source']=='binance':
                asset = trade.get('asset','SOXS')
                trade['quote_time_ms'] = quotes[asset][trade['date']][1]
                trade['minute_quote_volume'] = quotes[asset][trade['date']][2]
    return dict(book, fills=fills)


def verify_base(candidate, expected):
    max_error = 0.
    for a,b in zip(candidate,expected,strict=True):
        assert a['date']==b['date']
        for x,y in zip([a[k] for k in ('nav','intraday_lower_bound','reserve')]+a['sleeve_nav'],
                       [b[k] for k in ('nav','intraday_lower_bound','reserve')]+b['sleeve_nav'],strict=True):
            assert math.isclose(x,y,rel_tol=1e-11,abs_tol=1e-12),(a['date'],x,y)
            max_error = max(max_error, abs(x-y))
    return max_error


def score(book):
    ledger = book['ledger']
    metrics = {key:frozen.mix.measure(ledger,*dates) for key,dates in WINDOWS.items()}
    annual = {str(y):frozen.mix.measure(ledger,f'{y}-01-01',f'{y}-12-31') for y in range(2017,2027)}
    fills = Counter((r.get('asset','SOXS'),r['source']) for trades in book['fills'].values() for r in trades)
    peak, adverse = 1., 0.
    for row in ledger:
        adverse = max(adverse, 1-row['intraday_lower_bound']/peak)
        peak = max(peak, row['nav'])
    return dict(metrics=metrics, annual=annual, fills={f'{a}:{source}':n for (a,source),n in fills.items()},
                cap_checks=len(book['caps']), cap_fills=sum(r['covered']>1e-12 for r in book['caps']),
                cap_after=max((r['after'] for r in book['caps']),default=None),
                adverse_vs_prior_close_peak=adverse,
                peak_cash_weight=max(r['reserve']/r['nav'] for r in ledger),
                transfer_days=len(book['transfers']))


def matched_short_prices(book, quotes):
    # Each row fixes an original v2 order. A positive advantage favors the earlier fill.
    openings = quotes['open']['SOXS']
    results = {}
    for lag in ('close1','close5'):
        closes = quotes[lag]['SOXS']
        pairs = []
        for sleeve, trades in book['fills'].items():
            if not sleeve.startswith('short_'):
                continue
            for trade in trades:
                day, execution = trade['signal_date'], trade['date']
                if day not in closes or execution not in openings:
                    continue
                early, later = closes[day][0], openings[execution][0]
                assert closes[day][1]<openings[execution][1]
                direction = 1 if trade['quantity']>0 else -1
                pairs.append(dict(sleeve=sleeve, day=day, later_day=execution, direction=direction,
                                  early=early, later=later, advantage_bp=direction*(early/later-1)*1e4))
        results[lag] = pairs
    return results


def run(input_folder):
    record, _, pointer = load_active(frozen.ACTIVE)
    source = frozen.three.read(Path(record['ledger']))['ledger']
    bundle = frozen.load_bundle()
    points, input_manifest = venue.load(input_folder)
    quote_sets, execution_market, scales = prepare_quotes(bundle,points)
    folder = frozen.three.ROOT/'research'/('weather_v2_execution_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    print('OUTPUT '+str(folder),flush=True)
    manifest = dict(version=record['id'], baseline_record=str(pointer), baseline_sha256=sha(pointer),
                    native_manifest=str(input_folder/'manifest.json'), native_sha256=sha(input_folder/'manifest.json'),
                    cutoff=bundle['end'], limit=model.CAP, windows=WINDOWS, units_per_raw_share=scales,
                    quotes={k:{s:len(rows) for s,rows in p.items()} for k,p in quote_sets.items()},
                    missing_archives=[v for v in input_manifest['sources'] if 'error' in v],
                    code={str(p):sha(p) for p in (Path(__file__),Path(model.__file__),Path(venue.__file__))})
    save(folder,'protocol.json',manifest)
    results, checks = {}, {}
    for scenario in ('main','stress'):
        results[scenario] = {}
        reference = source if scenario=='main' else frozen.fixed_replay(bundle,frozen.scenario_inputs(bundle,scenario))['ledger']
        for key,(_,clock,mode,price) in CASES.items():
            book = replay(bundle,scenario,clock,mode,quote_sets.get(price,{}),execution_market if price!='etf' or clock=='close' else None)
            stat = score(book)
            if key=='v2':
                stat['reference_max_abs_error'] = verify_base(book['ledger'],reference)
                if scenario=='main':
                    save(folder,'matched_short_prices.json',matched_short_prices(book,quote_sets))
            if scenario=='main' and key in ('cap_trim','close_native','close_trim'):
                boundary = '2026-09-30'
                prefix = {**bundle, 'sample':[d for d in bundle['sample'] if d<=boundary],
                          'bars':[r for r in bundle['bars'] if r['date']<=boundary]}
                short_book = replay(prefix,scenario,clock,mode,quote_sets.get(price,{}),
                                    execution_market if price!='etf' or clock=='close' else None)
                checks[key] = verify_base(short_book['ledger'],[r for r in book['ledger'] if r['date']<=boundary])
            results[scenario][key] = stat
            save(folder,f'accounts/{scenario}_{key}.json',book)
            print(scenario,key,stat['metrics']['full'],flush=True)
    save(folder,'results.json',results)
    save(folder,'prefix_checks.json',checks)
    render(folder,manifest,results)
    return folder


def render(folder, manifest, results):
    lines = ['# 独立时机 v2 的组合敞口与收线换仓测试', '',
             '同窗 2017-01-03 至 2026-11-05。用已经完成的美股日线产生信号。次开盘对照保持原长腿跨标的先卖后隔一日再买。收线组在同一成交检查点先卖后买，并将组合资本检查移至该时点。',
             '币安成交采用对应分钟有实际成交的首笔价格代理。收盘确认延迟假设为 1 分钟，另测 5 分钟。收线组缺该币安分钟或标的映射时使用股票收盘价，次开盘组使用股票开盘价。SOXS、SOXL、SMH、SPY 映射 SOXSUSDT、SOXLBUSDT、SMHBUSDT、SPYBUSDT。',
             '日估值沿用冻结 v2 数据。两组都以 5.7% 固定资金费估算并保留原手续费、滑点、分配与现金利率口径。币安价格只替换可核验的执行价格，未模拟真实保证金、逐笔资金费、盘口或信号实际到达延迟。',
             '组合敞口为三倍 SOXS 空头名义加三倍 SOXL 持仓、一倍半导体持仓之和，除以组合净值。主动档按实际计划敞口比例回补 SOXS 超出 3 倍的部分，计额外回补费用，释放净权益计入对应份额独立储备现金，在原策略后续获准补空时重新部署。只限制新增档最多抵消原计划增加的 SOXS 名义，摩擦保守按原动作及回补分别计。执行检查点之前和之后的价格波动均可令敞口超标。',
             '币安覆盖窗口为 2026-07-16 至 11-05。各组承接自己的前期账本，窗口收益保留收盘价代理和前期仓位路径的影响。固定订单价格对照单列。',
             '', '|成本|方案|年化|最大回撤|Calmar|近期回撤|币安覆盖窗口收益|币安覆盖窗口回撤|限制成交日|',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for scenario,cases in results.items():
        for key,x in cases.items():
            m,n = x['metrics']['full'],x['metrics']['native']
            lines.append(f"|{scenario}|{CASES[key][0]}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|"
                         f"{x['metrics']['recent']['drawdown']:.2%}|{n['return_in_window']:.2%}|{n['drawdown']:.2%}|{x['cap_fills']}|")
    lines += ['', '## 主情景逐年收益', '', '|年|原版|主动削减|次开盘币安优先|收线换仓|两项叠加|', '|---|---:|---:|---:|---:|---:|']
    keys = ('v2','cap_trim','open_native','close_native','close_trim')
    for year in range(2017,2027):
        y = str(year)
        lines.append('|'+('2026 截至 11-05' if year==2026 else y)+'|'+'|'.join(f"{results['main'][k]['annual'][y]['return_in_window']:.2%}" for k in keys)+'|')
    lines += ['', '## 主情景原回撤阶段', '', '|回撤窗口|原版|主动削减|收线换仓|两项叠加|', '|---|---:|---:|---:|---:|']
    for window in ('d2019','d2021','d2022','recent'):
        lines.append('|'+ ' 至 '.join(WINDOWS[window])+'|'+'|'.join(f"{results['main'][k]['metrics'][window]['drawdown']:.2%}" for k in ('v2','cap_trim','close_native','close_trim'))+'|')
    lines += ['', '## 价格证据与订单覆盖', '',
              '下列笔数按六份策略的方向订单计数。未合并份额的成交或计入单独的资本转移与上限回补。', '']
    for key in ('open_native','close_native','close_native5','close_trim'):
        counts = results['main'][key]['fills']
        lines.append(f"- {CASES[key][0]}。"+'，'.join(f'{k} {v}' for k,v in sorted(counts.items()))+'。')
    lines.append(f"- 分钟档案缺失 {len(manifest['missing_archives'])} 件。原 v2 主情景逐日账本核对最大绝对差 {results['main']['v2']['reference_max_abs_error']:.3g}。")
    lines += ['', '## 固定 SOXS 订单的币安成交价比较', '',
              '只使用两侧均有币安分钟成交的原 v2 订单，冻结方向与数量。优势按有利价格变化计算，正值表示收线后成交更有利。本节只比较成交价格。']
    for lag,pairs in frozen.three.read(folder/'matched_short_prices.json').items():
        for direction,label in ((-1,'回补'),(1,'补空')):
            edges = [p['advantage_bp'] for p in pairs if p['direction']==direction]
            if edges:
                lines.append(f"- {lag} {label}。{len(edges)} 笔中 {sum(x>0 for x in edges)} 笔更有利，中位优势 {statistics.median(edges):.2f} bp。")
    lines += ['', '## 资金与复核', '']
    for key in ('v2','cap_block','cap_trim','close_native','close_trim'):
        row = results['main'][key]
        lines.append(f"- {CASES[key][0]}。储备现金最高占 {row['peak_cash_weight']:.2%}，以各份日内不利价合计相对前收盘高点的最大压力读数为 {row['adverse_vs_prior_close_peak']:.2%}。")
    lines.append('- 三条改动路径截断至 2026-09-30 重放，前缀账本均与全窗重合。')
    atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input_folder',type=Path)
    run(parser.parse_args().input_folder)
