"""Compare V7 opening reprices with the selected three-session morning quote."""

from pathlib import Path

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_short_vol_offset as short, z2_v7_deep_open_reprice as deep
from .backtest_catalog import catalog_lock, read_json

long, j, x, e = short.long, short.j, short.x, short.e
ID, VERSION = 'z2-v7-short-vol-open-reprice', '0.1.0'
RUN = long.RUN.parent / f'{ID}_20261211'
CONTROL = 'z2-short-vol-3d-range-amp@0.1.0'
CASES = {CONTROL: None, f'{ID}-half@{VERSION}': .005, f'{ID}-zero@{VERSION}': 0.}


def run():
    saved = read_json(long.INPUTS / 'market_manifest_native.json')
    tape_path = long.INPUTS / 'minute_tape.npz'
    assert x.Z1.digest(tape_path) == saved['minute_tape_sha256']
    frozen = read_json(short.RUN / 'protocol.json')
    previous = read_json(short.RUN / 'results.json')
    archived = read_json(short.RUN / 'ledger.json')
    official = read_json(e.RUN / 'ledger.json')
    ext = read_json(e.RUN / 'v7_extension.json')['books']
    tail = read_json(j.DATA / 'v7_order_inputs.json')['scenario']
    feature, scale = short.CASES[CONTROL]
    assert frozen['variants'][CONTROL] == dict(estimator=feature, scale=scale)
    hashes = {x.Z1.REPO / p: h for p, h in frozen['data_visibility']['sources'].items()}
    hashes[short.RUN / 'protocol.json'] = previous['protocol_sha256']
    hashes.update({short.RUN / p: h for p, h in previous['artifacts_sha256'].items()})
    for path in (Path(__file__), Path(deep.__file__), short.RUN / 'results.json'):
        hashes[path] = x.Z1.digest(path)
    x.Z1.verify_hashes(hashes)
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=CONTROL, formal_reference=x.BASE,
        variants={n: dict(morning_policy=CONTROL, v7_open_offset=offset) for n, offset in CASES.items()},
        windows=frozen['windows'], capital=frozen['capital'], costs=frozen['costs'], parameters=frozen['parameters'],
        execution='所有方案均按已登记三日振幅放大版于北京时间08:00首挂。加密保持原路径。'
            'V7只在下一纽约常规开盘处理未成交余额，保留原价或将目标偏离改为原收盘标记锚价的0.5%或0%，'
            '按同一被动报价约束和步长裁剪。剩余期限相同。组合外层按各路径重新调拨。',
        scoring='先核对正式版和三日振幅放大版账本及逐笔模拟成交。按同一窗口比较开盘改单次数、完成率、锚价成本、组合收益与回撤。'
            '报告三个连续子窗和剔除最大贡献周的相对净值变化。',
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
        windows = short.session_windows(days, clocks)
        vols = short.completed_volatility(minutes, windows, read_json(short.RUN / 'warmup.json'))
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
            baseline = x.evaluate(raw, {'semi': pair['semi']}, dates, cash, week, cost, anchor)
            assert all(x.b.matches(baseline[k], official[cost][x.BASE][k]) for k in ('crypto', 'portfolio'))
            ct, cr, cf, cm, eq, fee = j.crypto_records(ctx[cost], parent, long.feed.START, long.feed.END)
            st, sr, sf, sm, oc, sbook, assets, positions = long.v7_records(old, tail[cost], clocks, saved)
            ct, ct_origin = long.morning_targets(ct, cr, long.feed.END, True)
            st, st_origin = long.morning_targets(st, sr, clocks[e.LAST][1], False)
            rate, capacity = (.002, .01) if cost == 'main' else (.004, .005)
            cshift, cflow = j.simulate(long.feed.START, long.feed.END, tuple(ctx[cost][5]), minutes, ct, cr, cf, (), cm,
                offset=short.quote_function('crypto', feature, scale, ct_origin, vols), fee=fee, participation=capacity, weekend=False)
            control = archived[cost][CONTROL]
            assert cflow == control['crypto']
            crypto = j.raw_crypto(raw, cshift, eq, cm, long.feed.START)
            book = ext[cost] | {'recent_market': positions}
            quote = short.quote_function('V7', feature, scale, st_origin, vols)
            opens = {opening for opening, _ in oc.values()}
            ledger[cost] = {'shared_crypto': cflow}
            periods = (('full', dates[-1], e.LAST), ('overlap', long.FIRST, e.LAST), *long.PERIODS)
            for name, offset in CASES.items():
                simulator = j.simulate if offset is None else deep.with_open_offset(offset)
                shift, flow = simulator(clocks[long.FIRST][1], clocks[e.LAST][1], assets, minutes, st, sr, sf,
                    () if offset is None else opens, sm, offset=quote, fee=rate, participation=capacity, weekend=False)
                semi = j.corrected_semi(book, clocks, shift, sm, oc, sbook, vcash, cost)
                portfolio = x.evaluate(crypto, {'semi': semi}, dates, cash, week, cost, anchor)['portfolio']
                if offset is None:
                    assert flow == control['v7'] and x.b.matches(portfolio, control['portfolio'])
                assert all(a['time'] in opens if a['kind'] == '常规开盘改单' else a['time'] % j.DAY == 0
                           for a in flow['adjustments'])
                metrics = {k: x.scoring.metric(portfolio, control['portfolio'], 252., start, end) for k, start, end in periods}
                attribution = short.weekly_attribution([r for r in portfolio if r['date'] >= long.FIRST],
                    [r for r in control['portfolio'] if r['date'] >= long.FIRST])
                results[name][cost] = dict(portfolio=metrics, v7=deep.activity(flow, oc), crypto=j.compact(cflow), concentration=attribution)
                ledger[cost][name] = dict(v7=flow, portfolio=portfolio)
                print(cost, name, '组合账本完成', flush=True)
        render(results)
        jm8_v11.write_frozen(RUN / 'ledger.json', ledger)
        jm8_v11.write_frozen(RUN / 'results.json', dict(strategy_id=ID, strategy_version=VERSION, baseline=CONTROL,
            results=results, protocol_sha256=x.Z1.digest(RUN / 'protocol.json'),
            artifacts_sha256={p: x.Z1.digest(RUN / p) for p in ('report.md', 'ledger.json')}))


def render(results):
    lines = [f'# Z2 三日振幅首挂的 V7 开盘改单对照 `{ID}@{VERSION}`', '',
        '原生窗口为美国交易日 2026-07-29 至 2026-12-10，共 95 个纽约共同收盘。'
        '三组共用三日振幅 ×1.5 的 08:00 首挂和同一条加密成交路径。'
        'V7 开盘只对余量应用改价，0% 指原收盘锚价，报价仍受模拟被动价约束。', '',
        '| 方案 | 成本 | V7 改单笔数 | V7 数量完成率 | 已成交锚价费用基点 | 组合累计收益 | 组合最大回撤 | 相对不改单终值 | 去最佳周相对终值 |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for name, by_cost in results.items():
        for cost, row in by_cost.items():
            m, v = row['portfolio']['overlap'], row['v7']
            lines.append(f"| {name} | {cost} | {v['repriced']} | {v['completion']:.2%} | {v['anchor_cost_bps']:+.2f} | "
                f"{m['total']:+.3%} | {m['drawdown']:.3%} | {m['relative']:+.3%} | {row['concentration']['ex_strongest_relative']:+.3%} |")
    lines += ['', '锚价费用以已成交名义为分母，组合收益含未成交库存差、费用及资金费。'
        '成交采用分钟严格越价和成交量代理，真实市场排队及前瞻效果待验证。', '']
    atomic_write(RUN / 'report.md', '\n'.join(lines).encode())


if __name__ == '__main__':
    run()
