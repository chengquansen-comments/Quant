"""Replay Z2 08:00 limits using only post-close realized volatility."""

from math import fsum, log, sqrt
from pathlib import Path

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_short_vol_offset as short
from .backtest_catalog import catalog_lock, read_json

long, j, x, e = short.long, short.j, short.x, short.e
ID, VERSION = 'z2-post-close-vol-offset', '0.1.0'
RUN = long.RUN.parent / f'{ID}_20261211'
CONTROL = short.CONTROL
CASES = {CONTROL: ('fixed', 1.)} | {
    f'z2-post-close-vol-{method}-{label}@{VERSION}': (method, scale)
    for method in ('raw', 'scaled')
    for label, scale in (('base', 1.), ('amp', 1.5))
}
REFERENCES = ('z2-short-vol-1d-hourly-amp@0.1.0', 'z2-short-vol-3d-range-amp@0.1.0')
SESSION_HOURS = {'crypto': 24., 'V7': 6.5}


def post_close_vol(tape, start, end):
    left, off = divmod(start - tape.start, j.MINUTE)
    right, rem = divmod(end - tape.start, j.MINUTE)
    hour = j.HOUR // j.MINUTE
    assert not (off or rem) and 0 <= left < right <= len(tape.data) and (right - left) % hour == 0
    closes = tape.data[left + hour - 1:right:hour, 3]
    prices = (tape.data[left, 0], *closes)
    return sqrt(fsum(log(b / a) ** 2 for a, b in zip(prices[:-1], prices[1:], strict=True))), len(closes)


def quote_inputs(minutes, targets, origins):
    return {(t, symbol): post_close_vol(minutes[symbol], origins[t], t)
            for t, orders in targets.items() for symbol, _, _, _ in orders}


def quote_function(kind, method, scale, features):
    if method == 'fixed':
        return lambda _t, _s: short.FIXED[kind]
    multiplier, lower, upper = j.VOL[kind]

    def offset(t, symbol):
        volatility, hours = features[t, symbol]
        if method == 'scaled':
            volatility *= sqrt(SESSION_HOURS[kind] / hours)
        return min(max(multiplier * scale * volatility, lower), upper)

    return offset


def execution_summary(flow, kind, features):
    hours = {}
    for event in flow['adjustments']:
        _, n = features[event['time'], event['asset']]
        hours[n] = hours.get(n, 0) + 1
    return short.execution_summary(flow, kind) | {'observation_hours_by_order': hours}


def run():
    manifest = long.INPUTS / 'market_manifest_native.json'
    tape_path = long.INPUTS / 'minute_tape.npz'
    saved = read_json(manifest)
    assert x.Z1.digest(tape_path) == saved['minute_tape_sha256']
    frozen = read_json(short.RUN / 'protocol.json')
    previous = read_json(short.RUN / 'results.json')
    old_history = read_json(short.RUN / 'ledger.json')
    official = read_json(e.RUN / 'ledger.json')
    ext = read_json(e.RUN / 'v7_extension.json')['books']
    tail = read_json(j.DATA / 'v7_order_inputs.json')['scenario']
    hashes = {x.Z1.REPO / p: h for p, h in frozen['data_visibility']['sources'].items()}
    hashes[short.RUN / 'protocol.json'] = previous['protocol_sha256']
    hashes.update({short.RUN / p: h for p, h in previous['artifacts_sha256'].items()})
    for path in (Path(__file__), short.RUN / 'results.json'):
        hashes[path] = x.Z1.digest(path)
    x.Z1.verify_hashes(hashes)
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=CONTROL, formal_reference=x.BASE,
        variants={name: dict(estimator=method, scale=scale) for name, (method, scale) in CASES.items()},
        archived_comparators=REFERENCES, windows=frozen['windows'], capital=frozen['capital'], costs=frozen['costs'],
        parameters=dict(fixed=short.FIXED, volatility=j.VOL, capacity=frozen['parameters']['capacity'],
            raw='sqrt(sum(log(hourly_end/hourly_start)^2))', scaled='raw*sqrt(reference_session_hours/observed_hours)',
            reference_session_hours=SESSION_HOURS),
        execution='原日线决定交易方向、仓位和委托时点。加密从UTC 20:00、V7从对应纽约实际常规收盘观察到下一北京时间08:00。'
            '以收盘时刻所在第一根盘后分钟开盘价起算，最后一根纳入的分钟在08:00前结束。小时线只用于偏离幅度。'
            '沿用原收盘锚价、被动价边界与分钟成交规则，08:00首挂保留原价至原期限。组合根据新的子仓账本重算外层调拨。',
        scoring='固定偏离逐笔和逐日对账。并列报告原始盘后波动和按小时数换算的敏感性对照，比较双成本、分窗、成交和贡献集中度。',
        data_visibility=dict(evidence_class='已见历史，分钟成交代理',
            sources={p.relative_to(x.Z1.REPO).as_posix(): h for p, h in hashes.items()}))
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        with np.load(tape_path) as market:
            minutes = {s: long.Minutes(market[s], long.feed.START, float(saved['filters'][s]['PRICE_FILTER']['tickSize']))
                       for s in market.files}
        ctx, plans, prices, _ = e.targets_and_prices(read_json(e.RUN / 'hype_extension.json'))
        snapshot = read_json(x.b.RUN / 'ledger.json')
        anchors = read_json(x.b.D.RESEARCH.P.RUN / 'anchor_marks.json')['anchors']
        old_v7 = read_json(x.b.D.CLOCK.AUDIT / 'v7_input_export.json')
        days = x.r.days_between(x.r.FIRST, e.LAST)
        clocks = x.PH.F.schedule(min(snapshot['clocks']), e.LAST)
        dates = days, clocks, snapshot['portfolio_start']
        basket, checks, levels = e.setup_week(prices, days)
        results = {n: {} for n in CASES}
        ledger = {}
        for cost, old in old_v7.items():
            parent = plans[cost][x.PARENT]
            raw = e.replay(ctx[cost], parent, x.BASE)
            anchor = anchors[cost] | {'crypto_hour': raw['hourly']}
            pair = e.rebind(x.r.fixed_pair, LAST=e.LAST)(cost, anchor, sorted(clocks), clocks, ext[cost], prices, anchor['v7_existing'])
            cash = {o['timestamp']: o['target'] for o in pair['crypto_orders']}
            vcash = {o['timestamp']: o['target'] for o in pair['v7_orders']}
            week = x.b.official.weekly_schedule(days, basket, checks, levels, pair['daily'])
            base = x.evaluate(raw, {'semi': pair['semi']}, dates, cash, week, cost, anchor)
            assert all(x.b.matches(base[k], official[cost][x.BASE][k]) for k in ('crypto', 'portfolio'))
            ct, cr, cf, cm, eq, fee = j.crypto_records(ctx[cost], parent, long.feed.START, long.feed.END)
            st, sr, sf, sm, oc, sbook, assets, positions = long.v7_records(old, tail[cost], clocks, saved)
            ct, ct_origin = long.morning_targets(ct, cr, long.feed.END, True)
            st, st_origin = long.morning_targets(st, sr, clocks[e.LAST][1], False)
            cv, vv = quote_inputs(minutes, ct, ct_origin), quote_inputs(minutes, st, st_origin)
            assert {n for _, n in cv.values()} == {4} and {n for _, n in vv.values()} <= {3, 4, 6}
            rate, capacity = (.002, .01) if cost == 'main' else (.004, .005)
            book = ext[cost] | {'recent_market': positions}
            ledger[cost] = {}
            expected = old_history[cost][CONTROL]
            control = expected['portfolio']
            scoped = (('full', dates[-1], e.LAST), ('overlap', long.FIRST, e.LAST), *long.PERIODS)
            for name, (method, scale) in CASES.items():
                cshift, cflow = j.simulate(long.feed.START, long.feed.END, tuple(ctx[cost][5]), minutes, ct, cr, cf, (), cm,
                    offset=quote_function('crypto', method, scale, cv), fee=fee, participation=capacity, weekend=False)
                shift, flow = j.simulate(clocks[long.FIRST][1], clocks[e.LAST][1], assets, minutes, st, sr, sf, (), sm,
                    offset=quote_function('V7', method, scale, vv), fee=rate, participation=capacity, weekend=False)
                crypto = j.raw_crypto(raw, cshift, eq, cm, long.feed.START)
                semi = j.corrected_semi(book, clocks, shift, sm, oc, sbook, vcash, cost)
                combo = x.evaluate(crypto, {'semi': semi}, dates, cash, week, cost, anchor)['portfolio']
                if name == CONTROL:
                    assert cflow == expected['crypto'] and flow == expected['v7'] and x.b.matches(combo, control)
                metrics = {k: x.scoring.metric(combo, control, 252., d, end) for k, d, end in scoped}
                observed = [r for r in combo if r['date'] >= long.FIRST]
                comparison = [r for r in control if r['date'] >= long.FIRST]
                results[name][cost] = dict(portfolio=metrics, v7=execution_summary(flow, 'V7', vv),
                    crypto=execution_summary(cflow, 'crypto', cv), concentration=short.weekly_attribution(observed, comparison))
                ledger[cost][name] = dict(v7=flow, crypto=cflow, portfolio=combo)
                print(cost, name, '组合账本完成', flush=True)
        archived = {name: previous['results'][name] for name in REFERENCES}
        render(results | archived)
        jm8_v11.write_frozen(RUN / 'ledger.json', ledger)
        jm8_v11.write_frozen(RUN / 'results.json', dict(strategy_id=ID, strategy_version=VERSION, baseline=CONTROL,
            results=results, archived_comparators=archived, protocol_sha256=x.Z1.digest(RUN / 'protocol.json'),
            artifacts_sha256={p: x.Z1.digest(RUN / p) for p in ('report.md', 'ledger.json')}))


def render(results):
    lines = [f'# Z2 08:00 盘后波动率挂单 `{ID}@{VERSION}`', '',
        '原生执行窗为美国交易日 2026-07-29 至 2026-12-10，共 95 个纽约共同收盘。固定偏离对照为加密 0.25%、V7 0.50%。'
        '原始档直接用盘后观察段的小时已实现波动。换算档乘以参考时段小时数除以实际小时数的平方根，用于比较报价尺度。'
        '两条收盘前的历史对照引用同窗已冻结结果。', '',
        '| 方案 | 成本 | 加密数量完成率 | V7 数量完成率 | 加密／V7 平均要求偏离 | 组合累计收益 | 组合最大回撤 | 相对固定终值 | 去最佳周相对终值 |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for name, by in results.items():
        for cost, row in by.items():
            m, c, v = row['portfolio']['overlap'], row['crypto'], row['v7']
            lines.append(f"| {name} | {cost} | {c['completion']:.2%} | {v['completion']:.2%} | "
                f"{c['mean_offset']:.3%}／{v['mean_offset']:.3%} | {m['total']:+.3%} | {m['drawdown']:.3%} | "
                f"{m['relative']:+.3%} | {row['concentration']['ex_strongest_relative']:+.3%} |")
    lines += ['', '盘后观察从各自日线授权收盘开始。08:00 开始的分钟不进入波动估计，首挂时使用原模拟器的当刻被动价代理。'
        '小时线仅定报价偏离，挂单和余量按原冻结时钟处理。分钟成交代理采用整根越价和成交量比例，真实排队与前瞻表现待验证。', '']
    atomic_write(RUN / 'report.md', '\n'.join(lines).encode())


if __name__ == '__main__':
    run()
