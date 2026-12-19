"""Replay short-window volatility quotes at the frozen Z2 08:00 schedule."""

from collections import defaultdict, deque
from datetime import date
from math import expm1, fsum, log, sqrt
from pathlib import Path

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_joint_order_long as long
from .backtest_catalog import catalog_lock, read_json

j, x, e = long.j, long.x, long.e
ID, VERSION = 'z2-short-vol-offset', '0.1.0'
RUN = long.RUN.parent / f'{ID}_20261211'
CONTROL = long.label('fixed-0')
FIXED = {'crypto': .0025, 'V7': .005}
CASES = {CONTROL: ('fixed', 1.)} | {
    f'z2-short-vol-{feature}-{label}@{VERSION}': (feature, scale)
    for feature in ('3d-range', '1d-range', '1d-hourly')
    for label, scale in (('base', 1.), ('amp', 1.5))
}


def variance_inputs(opens, highs, lows, closes):
    """One regular-session stub, when present, contributes its own return."""
    hourly = [log(closes[i - 1] / (closes[i - 61] if i > 60 else opens[0])) ** 2
              for i in range(60, len(closes) + 1, 60)]
    last_full = len(closes) // 60 * 60
    if last_full < len(closes):
        hourly.append(log(closes[-1] / (closes[last_full - 1] if last_full else opens[0])) ** 2)
    return dict(range_variance=log(max(highs) / min(lows)) ** 2 / (4 * log(2)),
                hourly_variance=fsum(hourly))


def session_windows(days, clocks):
    crypto = {x.r.closes(d): x.r.closes(d) - j.DAY for d in days if d >= '2026-07-27'}
    semi = {end: start for d, (start, end) in clocks.items() if d >= '2026-07-27'}
    return {'crypto': crypto, 'V7': semi}


def warmup_features(windows, saved):
    """Read only the pre-tape bars for the opening three completed sessions."""
    receipt = {row['url'].rsplit('/', 1)[-1]: row for row in saved['archives']
               if '/klines/' in row['url']}
    warmup = {'input_archive': {}, 'symbols': {}}
    for symbol in long.feed.SYMBOLS:
        kind = 'V7' if symbol in long.feed.SEMI else 'crypto'
        periods = {end: start for end, start in windows[kind].items() if start < long.feed.START}
        if not periods:
            continue
        key = f'{symbol}-1m-2026-07.zip'
        folder = long.INPUTS / 'public_archive'
        archive = folder / f'klines-{key}'
        if not archive.is_file():
            folder.mkdir(exist_ok=True)
            long.feed.acquire((symbol, 'klines', 7))
        assert x.Z1.digest(archive) == receipt[key]['sha256']
        warmup['input_archive'][symbol] = receipt[key]
        start, end = min(periods.values()), max(periods)
        assert end <= long.feed.START
        market = {}
        for row in long.feed.rows(archive):
            t = int(row[0])
            if start <= t < end:
                assert int(row[6]) + 1 == t + j.MINUTE and t not in market
                market[t] = tuple(map(float, row[1:5]))
        warmup['symbols'][symbol] = {
            str(end): variance_inputs(*zip(*(market[t] for t in range(start, end, j.MINUTE)), strict=True))
            for end, start in periods.items()
        }
    return warmup


def completed_volatility(minutes, windows, warmup):
    out = {}
    for symbol, tape in minutes.items():
        kind = 'V7' if symbol in long.feed.SEMI else 'crypto'
        recent = deque(maxlen=3)
        for end, start in windows[kind].items():
            if start < tape.start:
                values = warmup['symbols'][symbol][str(end)]
            else:
                left, off = divmod(start - tape.start, j.MINUTE)
                right, rem = divmod(end - tape.start, j.MINUTE)
                assert not (off or rem) and 0 <= left < right <= len(tape.data)
                values = variance_inputs(*tape.data[left:right, :4].T)
            daily = values['range_variance']
            recent.append(daily)
            out[end, symbol] = {'1d-range': sqrt(daily), '1d-hourly': sqrt(values['hourly_variance'])}
            if len(recent) == 3:
                out[end, symbol]['3d-range'] = sqrt(fsum(recent) / 3)
    return out


def quote_function(kind, feature, scale, origin, vols):
    if feature == 'fixed':
        return lambda _t, _s: FIXED[kind]
    multiplier, lower, upper = j.VOL[kind]

    def offset(stamp, symbol):
        cutoff = origin[stamp]
        assert cutoff < stamp and stamp % j.DAY == 0
        raw = multiplier * scale * vols[cutoff, symbol][feature]
        return min(max(raw, lower), upper)

    return offset


def execution_summary(flow, kind):
    _, lower, upper = j.VOL[kind]
    depths = [o['requested_offset'] for o in flow['adjustments'] if o['kind'] == '新挂单']
    assert len(depths) == len(flow['adjustments']) and all(o['time'] % j.DAY == 0 for o in flow['adjustments'])
    return j.compact(flow) | dict(orders=len(depths), lower_bound=depths.count(lower), upper_bound=depths.count(upper))


def weekly_attribution(portfolio, control):
    weekly = defaultdict(float)
    for a, b, x0, y0 in zip(portfolio[1:], control[1:], portfolio[:-1], control[:-1], strict=True):
        assert a['date'] == b['date'] and x0['date'] == y0['date']
        week = date.fromisoformat(a['date']).isocalendar()
        weekly[f'{week.year}-W{week.week:02d}'] += log(a['equity'] / x0['equity']) - log(b['equity'] / y0['equity'])
    best = max(weekly, key=weekly.get)
    return dict(positive_weeks=sum(value > 1e-12 for value in weekly.values()), weeks=len(weekly),
                strongest_week=best, strongest_week_relative=expm1(weekly[best]),
                ex_strongest_relative=expm1(fsum(v for k, v in weekly.items() if k != best)))


def run():
    manifest = long.INPUTS / 'market_manifest_native.json'
    tape_path = long.INPUTS / 'minute_tape.npz'
    saved = read_json(manifest)
    assert x.Z1.digest(tape_path) == saved['minute_tape_sha256']
    frozen = read_json(long.RUN / 'protocol.json')
    official = read_json(e.RUN / 'ledger.json')
    archived = read_json(long.RUN / 'ledger.json')
    snapshot = read_json(x.b.RUN / 'ledger.json')
    ext = read_json(e.RUN / 'v7_extension.json')['books']
    tail = read_json(j.DATA / 'v7_order_inputs.json')['scenario']
    days = x.r.days_between(x.r.FIRST, e.LAST)
    clocks = x.PH.F.schedule(min(snapshot['clocks']), e.LAST)
    dates = days, clocks, snapshot['portfolio_start']
    windows = session_windows(days, clocks)
    hashes = x.b.D.ROUTE.source_files((long.RUN, j.RUN, e.RUN, x.b.RUN, x.b.D.RESEARCH.P.RUN, x.b.D.CLOCK.AUDIT))
    for p in (Path(__file__), Path(long.__file__), Path(j.__file__), manifest, tape_path, j.DATA / 'v7_order_inputs.json'):
        hashes[p] = x.Z1.digest(p)
    hashes.update({x.Z1.REPO / p: h for p, h in frozen['data_visibility']['sources'].items()})
    x.Z1.verify_hashes(hashes)
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        warm_path = RUN / 'warmup.json'
        warmup = read_json(warm_path) if warm_path.exists() else warmup_features(windows, saved)
        jm8_v11.write_frozen(warm_path, warmup)
        hashes[warm_path] = x.Z1.digest(warm_path)
        protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=CONTROL, formal_reference=x.BASE,
            variants={name: dict(estimator=method, scale=scale) for name, (method, scale) in CASES.items()},
            windows=frozen['windows'], capital=frozen['capital'], costs=frozen['costs'],
            parameters=dict(fixed=FIXED, volatility=j.VOL, capacity=frozen['parameters']['minimum_cross_capacity'],
                short_range='sqrt(mean(log(high/low)^2/(4*log(2))))',
                hourly='sqrt(sum(hourly log return^2)); first uses session open, final half-hour stub for V7'),
            execution='原日线决定买卖与目标。北京时间08:00首挂，原价保留至原冻结期限，无开盘改单和额外周末续挂。'
                '波动率取原日线授权当时已完成的交易时段。加密以UTC 20:00切日，V7取纽约常规开收到收盘的标的合约成交行情。'
                '报价相对原锚价，继续执行被动价限制、价格步长与保守分钟成交代理。按新子仓账本重算外层调拨。',
            scoring='正式版逐日对账，固定偏离逐日净值及模拟成交对账。比较双成本组合表现、两子仓成交及三个连续子窗。'
                '剔除贡献最大的周仅用于检查相对收益集中度。',
            data_visibility=dict(evidence_class='已见历史，分钟成交代理',
                sources={p.relative_to(x.Z1.REPO).as_posix(): h for p, h in hashes.items()}))
        jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        with np.load(tape_path) as market:
            minutes = {s: long.Minutes(market[s], long.feed.START, float(saved['filters'][s]['PRICE_FILTER']['tickSize']))
                       for s in market.files}
        vols = completed_volatility(minutes, windows, warmup)
        ctx, plans, prices, _ = e.targets_and_prices(read_json(e.RUN / 'hype_extension.json'))
        anchors = read_json(x.b.D.RESEARCH.P.RUN / 'anchor_marks.json')['anchors']
        old_v7 = read_json(x.b.D.CLOCK.AUDIT / 'v7_input_export.json')
        basket, checks, levels = e.setup_week(prices, days)
        results = {n: {} for n in CASES}
        ledger = {}
        for c, old in old_v7.items():
            parent = plans[c][x.PARENT]
            raw = e.replay(ctx[c], parent, x.BASE)
            anchor = anchors[c] | {'crypto_hour': raw['hourly']}
            pair = e.rebind(x.r.fixed_pair, LAST=e.LAST)(c, anchor, sorted(clocks), clocks, ext[c], prices, anchor['v7_existing'])
            cash = {o['timestamp']: o['target'] for o in pair['crypto_orders']}
            vcash = {o['timestamp']: o['target'] for o in pair['v7_orders']}
            week = x.b.official.weekly_schedule(days, basket, checks, levels, pair['daily'])
            base = x.evaluate(raw, {'semi': pair['semi']}, dates, cash, week, c, anchor)
            assert all(x.b.matches(base[k], official[c][x.BASE][k]) for k in ('crypto', 'portfolio'))
            ct, cr, cf, cm, eq, fee = j.crypto_records(ctx[c], parent, long.feed.START, long.feed.END)
            st, sr, sf, sm, oc, sbook, assets, positions = long.v7_records(old, tail[c], clocks, saved)
            ct, ct_origin = long.morning_targets(ct, cr, long.feed.END, True)
            st, st_origin = long.morning_targets(st, sr, clocks[e.LAST][1], False)
            rate = .002 if c == 'main' else .004
            capacity = .01 if c == 'main' else .005
            book = ext[c] | {'recent_market': positions}
            ledger[c] = {}
            control = archived[c][CONTROL]
            scoped = (('full', dates[-1], e.LAST), ('overlap', long.FIRST, e.LAST), *long.PERIODS)
            for name, (feature, scale) in CASES.items():
                cshift, cflow = j.simulate(long.feed.START, long.feed.END, tuple(ctx[c][5]), minutes, ct, cr, cf, (), cm,
                    offset=quote_function('crypto', feature, scale, ct_origin, vols), fee=fee, participation=capacity, weekend=False)
                shift, flow = j.simulate(clocks[long.FIRST][1], clocks[e.LAST][1], assets, minutes, st, sr, sf, (), sm,
                    offset=quote_function('V7', feature, scale, st_origin, vols), fee=rate, participation=capacity, weekend=False)
                crypto = j.raw_crypto(raw, cshift, eq, cm, long.feed.START)
                semi = j.corrected_semi(book, clocks, shift, sm, oc, sbook, vcash, c)
                combo = x.evaluate(crypto, {'semi': semi}, dates, cash, week, c, anchor)['portfolio']
                if name == CONTROL:
                    assert cflow == archived[c]['crypto_flows']['fixed-0']
                    assert flow == archived[c]['semiconductor_flows']['fixed-0']
                    assert x.b.matches(combo, control)
                metrics = {k: x.scoring.metric(combo, control, 252., d, end) for k, d, end in scoped}
                observed = [r for r in combo if r['date'] >= long.FIRST]
                comparison = [r for r in control if r['date'] >= long.FIRST]
                results[name][c] = dict(portfolio=metrics, v7=execution_summary(flow, 'V7'),
                    crypto=execution_summary(cflow, 'crypto'), concentration=weekly_attribution(observed, comparison))
                ledger[c][name] = dict(v7=flow, crypto=cflow, portfolio=combo)
                print(c, name, '组合账本完成', flush=True)
        render(results)
        jm8_v11.write_frozen(RUN / 'ledger.json', ledger)
        jm8_v11.write_frozen(RUN / 'results.json', dict(strategy_id=ID, strategy_version=VERSION, baseline=CONTROL,
            results=results, protocol_sha256=x.Z1.digest(RUN / 'protocol.json'),
            artifacts_sha256={p: x.Z1.digest(RUN / p) for p in ('report.md', 'ledger.json', 'warmup.json')}))


def render(results):
    lines = [f'# Z2 08:00 短周期波动率挂单 `{ID}@{VERSION}`', '',
        '原生执行窗口为美国交易日 2026-07-29 至 2026-12-10，共 95 个纽约共同收盘。固定偏离为加密 0.25% 和 V7 0.50%。'
        '可变偏离分别用三日振幅、单日振幅和单日小时已实现波动，各测原系数和放大 1.5 倍。', '',
        '| 方案 | 成本 | 加密数量完成率 | V7 数量完成率 | 加密／V7 平均要求偏离 | 组合累计收益 | 组合最大回撤 | 相对固定终值 | 去最佳周相对变化 |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for name, by in results.items():
        for cost, row in by.items():
            m, c, v = row['portfolio']['overlap'], row['crypto'], row['v7']
            lines.append(f"| {name} | {cost} | {c['completion']:.2%} | {v['completion']:.2%} | "
                f"{c['mean_offset']:.3%}／{v['mean_offset']:.3%} | {m['total']:+.3%} | {m['drawdown']:.3%} | "
                f"{m['relative']:+.3%} | {row['concentration']['ex_strongest_relative']:+.3%} |")
    lines += ['', '以授权日的已完成时段计算波动。加密用 UTC 20:00 截止的 24 小时，V7 用纽约常规交易时段。'
        '小时版将区间依次聚合成小时，V7 常规日最后半小时单独计算；报价参数只在固定北京时间 08:00 使用。'
        '已成交名义和委托完成率以原锚价计量，重复授权余量计入新请求。分钟成交代理基于整根越价和可用成交量。'
        '去最佳周数值是配对日收益差归因，这些历史结果仍待前瞻验证。', '']
    atomic_write(RUN / 'report.md', '\n'.join(lines).encode())


if __name__ == '__main__':
    run()
