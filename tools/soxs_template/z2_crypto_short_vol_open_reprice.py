"""Compare crypto residual repricing at the fixed New York opening checkpoint."""

from math import fsum
from pathlib import Path

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_v7_short_vol_open_reprice as prior
from .backtest_catalog import catalog_lock, read_json

short, deep = prior.short, prior.deep
long, j, x, e = prior.long, prior.j, prior.x, prior.e
ID, VERSION = 'z2-crypto-short-vol-open-reprice', '0.1.0'
RUN = long.RUN.parent / f'{ID}_20261211'
CONTROL = prior.CONTROL
CASES = {CONTROL: None, f'{ID}-half@{VERSION}': .005, f'{ID}-quarter@{VERSION}': .0025,
         f'{ID}-zero@{VERSION}': 0.}


def execution_metrics(flow, switches):
    amounts = j.compact(flow)
    adjustments = [a for a in flow['adjustments'] if a['kind'] == '常规开盘改单']
    assert all(a['time'] in switches for a in adjustments)
    assert all(a['time'] % j.DAY == 0 for a in flow['adjustments'] if a['kind'] == '新挂单')
    costs = fsum(fill['quantity'] * (fill['price'] - fill['anchor']) + fill['fee'] for fill in flow['fills'])
    return amounts | dict(repriced=len(adjustments), repriced_sessions=len({a['time'] for a in adjustments}),
                          anchor_cost_bps=10000. * costs / amounts['filled'])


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
    for path in (Path(__file__), Path(prior.__file__), Path(deep.__file__), short.RUN / 'results.json'):
        hashes[path] = x.Z1.digest(path)
    x.Z1.verify_hashes(hashes)
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=CONTROL, formal_reference=x.BASE,
        variants={n: dict(morning_policy=CONTROL, crypto_offset_at_ny_open=offset) for n, offset in CASES.items()},
        windows=frozen['windows'], capital=frozen['capital'], costs=frozen['costs'], parameters=frozen['parameters'],
        execution='两仓均按已登记三日振幅放大版于北京时间08:00首挂。V7保持原限价。'
            '只在纽约常规交易日的美股开盘对加密未成交委托按原收盘锚价调整偏离，候选为0.5%、0.25%、0%。'
            '0.25%来自已冻结的加密固定偏离。美股休市日保留原价。报价继续受模拟被动价和步长约束，'
            '只修改当笔现有余量的价格，日期、授权目标和次日北京时间08:00到期钟相同。',
        scoring='复核正式版和三日振幅基准。按双成本比较加密成交完成率、成交价、到期余量、子仓和组合的收益回撤。'
            '检查三个连续子窗及去最大贡献周的组合净值差。',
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
        vols = short.completed_volatility(minutes, short.session_windows(days, clocks), read_json(short.RUN / 'warmup.json'))
        basket, checks, levels = e.setup_week(prices, days)
        switches = {opening for opening, _ in clocks.values() if long.feed.START < opening < long.feed.END}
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
            control = archived[cost][CONTROL]
            shift, flow = j.simulate(clocks[long.FIRST][1], clocks[e.LAST][1], assets, minutes, st, sr, sf, (), sm,
                offset=short.quote_function('V7', feature, scale, st_origin, vols), fee=rate, participation=capacity, weekend=False)
            assert flow == control['v7']
            semi = j.corrected_semi(ext[cost] | {'recent_market': positions}, clocks, shift, sm, oc, sbook, vcash, cost)
            quote = short.quote_function('crypto', feature, scale, ct_origin, vols)
            ledger[cost] = {'shared_v7': flow}
            periods = (('full', dates[-1], e.LAST), ('overlap', long.FIRST, e.LAST), *long.PERIODS)
            for name, offset in CASES.items():
                simulator = j.simulate if offset is None else deep.with_open_offset(offset)
                cshift, cflow = simulator(long.feed.START, long.feed.END, tuple(ctx[cost][5]), minutes, ct, cr, cf,
                    () if offset is None else switches, cm, offset=quote, fee=fee, participation=capacity, weekend=False)
                crypto = j.raw_crypto(raw, cshift, eq, cm, long.feed.START)
                combo = x.evaluate(crypto, {'semi': semi}, dates, cash, week, cost, anchor)
                portfolio = combo['portfolio']
                if offset is None:
                    assert cflow == control['crypto'] and x.b.matches(portfolio, control['portfolio'])
                    control_crypto = combo['crypto']
                metrics = {k: x.scoring.metric(portfolio, control['portfolio'], 252., start, end) for k, start, end in periods}
                crypto_metrics = x.scoring.metric(combo['crypto'], control_crypto, 365., long.FIRST, e.LAST)
                attribution = short.weekly_attribution([r for r in portfolio if r['date'] >= long.FIRST],
                    [r for r in control['portfolio'] if r['date'] >= long.FIRST])
                results[name][cost] = dict(portfolio=metrics, crypto=execution_metrics(cflow, switches),
                    crypto_metrics=crypto_metrics, v7=j.compact(flow), concentration=attribution)
                ledger[cost][name] = dict(crypto=cflow, crypto_portfolio=combo['crypto'], portfolio=portfolio)
                print(cost, name, '组合账本完成', flush=True)
        render(results)
        jm8_v11.write_frozen(RUN / 'ledger.json', ledger)
        jm8_v11.write_frozen(RUN / 'results.json', dict(strategy_id=ID, strategy_version=VERSION, baseline=CONTROL,
            results=results, protocol_sha256=x.Z1.digest(RUN / 'protocol.json'),
            artifacts_sha256={p: x.Z1.digest(RUN / p) for p in ('report.md', 'ledger.json')}))


def render(results):
    lines = [f'# Z2 三日振幅首挂的加密余量改单 `{ID}@{VERSION}`', '',
        '原生窗口为美国交易日 2026-07-29 至 2026-12-10，共 95 个纽约共同收盘。'
        '各组均用三日振幅 ×1.5 在北京时间 08:00 首挂。V7 路径固定。'
        '加密只在纽约常规盘开盘时对存续余量改价，休市日保留原价。', '',
        '| 方案 | 成本 | 加密改单笔数 | 加密数量完成率 | 锚价费用基点 | 加密累计收益 | 加密最大回撤 | 组合累计收益 | 组合最大回撤 | 相对不改单终值 | 去最佳周 |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name, by_cost in results.items():
        for cost, row in by_cost.items():
            m, a, c = row['portfolio']['overlap'], row['crypto_metrics'], row['crypto']
            lines.append(f"| {name} | {cost} | {c['repriced']} | {c['completion']:.2%} | {c['anchor_cost_bps']:+.2f} | "
                f"{a['total']:+.3%} | {a['drawdown']:.3%} | {m['total']:+.3%} | {m['drawdown']:.3%} | "
                f"{m['relative']:+.3%} | {row['concentration']['ex_strongest_relative']:+.3%} |")
    lines += ['', '偏离以加密原信号收盘标记价为锚，以历史分钟成交作为被动挂牌代理。'
        '回放保留资金费、未成交形成的库存差和组合层调拨。真实盘口队列及前瞻表现待验证。', '']
    atomic_write(RUN / 'report.md', ('\n'.join(lines)).encode())


if __name__ == '__main__':
    run()
