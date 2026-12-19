"""Compare one continuous Z2 account with three- and four-leg defense phases."""

from hashlib import sha256
from math import fsum
from pathlib import Path
from types import FunctionType, SimpleNamespace

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_carry_crash_events as crash, z2_nohype_left_defense as pre
from .backtest_catalog import catalog_lock, read_json
from .outer_research_study import save

ID, VERSION = 'z2-two-phase-defense', '0.1.0'
RUN = crash.RUN.parent / f'{ID}_20261205'
C, F, CORE, Z1 = crash.C, crash.F, crash.CORE, crash.Z1
SEAM, HOUR = crash.SEAM, crash.HOUR
BASE = C.BASE
RAW, HARD, RAMP, PEAK, EMA, MIX = (f'z2-two-phase-{name}@{VERSION}' for name in (
    'raw', 'shock10', 'ramp3', 'peak75-ramp3', 'ema75-ramp3', 'peak-to-ema-ramp3'))
LABELS = (BASE, RAW, HARD, RAMP, PEAK, EMA, MIX)
OUTER_START, OUTER_END = F.WINDOWS['since2022']
CRYPTO_START = CORE.utc_stamp(pre.START)
BREADTH = {2: 1, 3: 2}


def evidence():
    accepted = F.z2.REGISTRATION.parent / 'Z2-research-carry-v0.1.0.json'
    registered = read_json(accepted)
    hashes = {Z1.REPO / n: h for n, h in registered['evidence'].items()}
    hashes[accepted] = Z1.digest(accepted)
    for study in (pre.RUN, crash.RUN, C.RUN):
        result = read_json(study / 'results.json')
        record = study.parent.with_name('backtest_catalog') / study.name / 'backtest_record.json'
        assert read_json(record)['fingerprint_sources']['协议 · protocol.json'] == result['protocol_sha256']
        hashes.update({study / 'protocol.json': result['protocol_sha256'],
                       **{study / n: h for n, h in result['artifacts_sha256'].items()},
                       study / 'results.json': Z1.digest(study / 'results.json'), record: Z1.digest(record)})
    Z1.verify_hashes(hashes)
    return registered, hashes


def ema_flags(env, bars, three):
    """Match each leg to its own EMA, including ETH's 24 days for HYPE."""
    closes = {s: {day: close for day, close, *_ in (bars if s == 'HYPEUSDT' else env['daily'][s])} for s in CORE.ALTS}
    below = {}
    for symbol, n in (('ETHUSDT', 24), ('SOLUSDT', 18), ('HYPEUSDT', 24)):
        values = closes[symbol]
        line = next(iter(values.values()))
        below[symbol] = {}
        for day, value in values.items():
            line += 2 / (n + 1) * (value - line)
            below[symbol][day] = value / line < 1.
    out = {}
    for day, row in three.items():
        if day <= SEAM:
            out[day] = row['early']
        else:
            votes = sum(below[s][day] for s in CORE.ALTS)
            # Two of three weak alt legs already imply at least one weak ETH/SOL leg.
            out[day] = row['early'] and votes >= BREADTH[3]
    return out


def policy_targets(three_raw, four_raw, states, pre_flags, post_flags, pressures, early):
    three = {d: w for d, w in three_raw.items() if d <= SEAM}
    four = {d: {s: 2 * x for s, x in w.items()} for d, w in four_raw.items()}
    combined = three | {d: w for d, w in four.items() if d > SEAM}
    guard = FunctionType(CORE.overlay.__code__, {**CORE.overlay.__globals__, 'START': pre.START})
    shock_flags = {d: {**f, 'relative_volume': None, 'z10': None, 'breaking_alts': None} for d, f in pre_flags.items() if d <= SEAM}
    shock_flags.update({d: f for d, f in post_flags.items() if d > SEAM})
    hard, _ = guard(combined, states, shock_flags, CORE.Rule('shock', 0., 10, 2))
    original = FunctionType(CORE.overlay.__code__, {**CORE.overlay.__globals__, 'START': F.SWITCH})
    warmed, _ = original(four, states, post_flags, CORE.RULES[F.z2_v11.CASE])
    baseline = three | {d: w for d, w in warmed.items() if d > SEAM}
    ramp_fn = FunctionType(C.RAMP.overlay.__code__, {**C.RAMP.overlay.__globals__,
                           'core': SimpleNamespace(START=pre.START, BOTTOM=CORE.BOTTOM)})
    gradual, retain = ramp_fn(combined, states, pressures, 1., 3)
    flag = {d: dict(peak=pre_flags.get(d, {}).get('peak', False), ema=early.get(d, False),
                     mix=pre_flags.get(d, {}).get('peak', False) if d <= SEAM else early[d]) for d in combined}
    plans = {BASE: baseline, RAW: combined, HARD: hard, RAMP: gradual}
    for name, field in ((PEAK, 'peak'), (EMA, 'ema'), (MIX, 'mix')):
        left = pre.ema_retention(combined, flag, field, .75)
        plans[name] = {d: {s: v * min(left[d], retain[d]) for s, v in w.items()} for d, w in combined.items()}
    assert all(all(fsum(w.values()) <= fsum(combined[d].values()) + 1e-12 for d, w in plan.items()) for plan in plans.values())
    return {n: ({d: w for d, w in path.items() if d <= SEAM},
                {d: warmed[d] if d <= SEAM else path[d] for d in four}) for n, path in plans.items()}


def stitch(cases, pre_env, pre_market, post_cfg, market, opts, replay, closes, archived, cost, slip, outer_fee):
    seam = closes[SEAM]
    assert seam == CORE.utc_stamp(SEAM)
    before_market = {s: [r for r in rows if r[0] < seam] for s, rows in pre_market.items()}
    book0 = archived['costs'][cost][pre.BASE]
    ix = (closes[OUTER_START] - archived['first_hour']) // HOUR
    pre_scale = archived['paired'][cost][OUTER_START][0] / book0['nav'][ix]
    result = {}
    for label, (before_goals, after_goals) in cases.items():
        pre_book, pre_audit = pre_env['engine'](before_market, before_goals, slip, parent_targets=pre_env['parent'],
                                                audit_start=CRYPTO_START-HOUR, audit_stop=seam, **pre_env['opts'])
        post_book, post_audit = replay(market, after_goals, slip, parent_targets=post_cfg['parent'],
                                       audit_start=seam-HOUR, audit_stop=crash.END, **opts)
        if any(b['status'] != 'complete' for b in (pre_book, post_book)) or pre_audit['alerts'] or post_audit['alerts']:
            raise ValueError(f'{cost} {label} 小时回放失败 {pre_book.get("margin_event")} {post_book.get("margin_event")}')
        before = {r['timestamp'] + HOUR: (r['closing']['nav'] * pre_scale, r['closing']['gross_leverage']) for r in pre_audit['audit']}
        # Match the frozen pre-switch allocation ledger's anchored daily marks at UTC 20:00.
        for r in pre_book['ledger']:
            t = CORE.utc_stamp(r['date'])
            if t in before:
                before[t] = (r['nav'] * pre_scale, r['gross_leverage'])
        after = {r['timestamp'] + HOUR: (r['closing']['nav'], r['closing']['gross_leverage']) for r in post_audit['audit']}
        assert set(before) == set(range(CRYPTO_START, seam+HOUR, HOUR))
        assert set(after) == set(range(seam, crash.END+HOUR, HOUR))
        before_nav, before_gross = before[seam]
        after_nav, after_gross = after[seam]
        migration = outer_fee * (before_gross + after_gross)
        assert 0 <= migration < 1.
        scale = before_nav / after_nav
        assert np.isclose(after_nav * scale, before_nav, rtol=1e-14)
        combined = before | {t: (v*scale*(1.-migration), g) for t, (v, g) in after.items() if t > seam}
        marks = {d: combined[t] if t in combined else archived['paired'][cost][d] for d, t in closes.items()}
        result[label] = dict(marks=marks, hourly=np.array(list(combined.values())), fee_on_crypto=migration,
                             seam_crypto_nav=before_nav, seam_old_gross=before_gross, seam_new_gross=after_gross,
                             pre_fills=[r for r in pre_book['fills'] if r['timestamp'] >= CRYPTO_START],
                             post_fills=[r for r in post_book['fills'] if r['timestamp'] >= seam],
                             targets={d: w for d,w in before_goals.items() if d >= pre.START} |
                                     {d: w for d,w in after_goals.items() if d > SEAM})
    return result


def report(results, event_data):
    lines = ['# Z2 三腿接四腿的连续防守研究', '', f'版本 `{ID}@{VERSION}`。'
             '2025-09-04 纽约共同收盘承接原资本，把 BTC／ETH／SOL 扩为 BTC／ETH／SOL／HYPE。'
             '切换沿用冻结迁仓基准的日期与双成本，半导体 V7 连续。各方案承接自身的累计收益与资本份额。',
             '同一结构先靠均线预警保留原目标 75%，急跌时和三日渐进层取较低目标。退出均线警戒需连续两收盘，渐进回补每天最多 25 个百分点。'
             '三腿阶段以 ETH、SOL 中较弱的标准化压力证实同步跌势，四腿阶段以 ETH、SOL、HYPE 中第二大的压力证实。'
             '两段异参方案的均线层先用 BTC 高位跌破 SMA10，接管后用 BTC 快线转弱加三币广度。', '',
             '| 版本 | 组合年化 主／压 | 组合回撤 主／压 | 组合 Calmar 主／压 | 2021 起加密年化 主／压 | 加密回撤 主／压 | 接管后组合累计 主／压 |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for label in LABELS:
        rows = [results[c][label] for c in ('main', 'stress')]
        cells = ['／'.join(format(r[a][b], spec) for r in rows) for a,b,spec in (
            ('whole','cagr','.2%'),('whole','drawdown','.2%'),('whole','calmar','.3f'),('crypto','cagr','.2%'),
            ('crypto','drawdown','.2%'),('after','total','.2%'))]
        lines.append(f'| `{label}` | ' + ' | '.join(cells) + ' |')
    lines += ['', '组合使用 2022-01-03 至 2026-11-18 的纽约共同收盘，2026-07-29 前的 V7 为冻结代理。'
              '加密年化和回撤使用 2021 年起 UTC 20:00 日终，逐事件小时账本延伸至北京时间 2026-12-05 16:00。', '',
              '| 版本 | 三腿期 改善／有仓 | 四腿期 改善／有仓 | 三腿期提前减仓 | 四腿期提前减仓 |',
              '|---|---:|---:|---:|---:|']
    for label in LABELS:
        before, after = (event_data[k]['summary'][label] for k in ('three_legs','four_legs'))
        lines.append(f"| `{label}` | {before['improved']}／{before['positioned']} | {after['improved']}／{after['positioned']} | "
                     f"{before['early']} | {after['early']} |")
    lines += ['', '急跌按 24 小时 BTC 跌幅至少 8% 或当期山寨币腿跌幅中位数至少 10% 筛选。'
              '双成本都比同一条无额外防守路径少回撤至少 1 个百分点算改善。所有区间均为已见历史。', '']
    atomic_write(RUN / 'report.md', '\n'.join(lines).encode())


def run():
    registered, hashes = evidence()
    record, pre_env, pre_market, pre_targets, sources = pre.inputs()
    hashes.update(sources)
    source = jm8_v11.source_tool()
    groups, env, market, opts, _, post_targets, bars, _ = crash.prepare(source)
    sealed = read_json(Z1.MARKS)
    closes = sealed['closes']
    seam = closes[SEAM]
    carry = read_json(C.CARRY.RUN / 'results.json')['metrics']
    assert all(carry[c]['since2022']['cutover'] == SEAM for c in carry)
    archived = read_json(pre.RUN / 'ledger.json')
    archived['paired'] = sealed['jm8']
    prices = {s: {d: x for d, x, *_ in pre_env['daily'][s]} for s in (pre.ETH, pre.SOL)}
    prices[pre.BTC] = {d.isoformat(): close for d, _, close, *_ in pre_env['tape']}
    pre_flags = pre.indicators(prices)
    post_flags = CORE.signals(env, bars)
    moves = C.RAMP.quorum.three_day_changes(env, bars)
    sigma = C.RAMP.causal_vol(moves)
    pressure = {d: row['pressure'] for d, row in pre_flags.items() if d <= SEAM}
    pressure.update({d: x for d, x in C.RAMP.pressure(moves, sigma, 'vol-late').items() if d > SEAM})
    early = ema_flags(env, bars, pre_flags)
    plans = {cost: policy_targets(pre_targets[cost], post_targets[cost], cfg['states'], pre_flags, post_flags, pressure, early)
             for cfg,cost,_,_ in groups}
    for cost, cases in plans.items():
        assert all(row == archived['costs'][cost][pre.CASES['ramp3']]['targets'][d] for d,row in cases[RAMP][0].items() if d >= pre.START)
    pre_crashes = FunctionType(crash.crash_windows.__code__, {**crash.crash_windows.__globals__, 'SYMBOLS': pre.SYMBOLS, 'END': seam})
    event_markets = {'three_legs': {s: [r for r in rows if r[0] < seam] for s, rows in pre_market.items()},
                     'four_legs': {s: [r for r in rows if r[0] >= seam] for s, rows in market.items()}}
    event_windows = {'three_legs': pre_crashes(event_markets['three_legs'], CRYPTO_START, (.08,.10)),
                     'four_legs': crash.crash_windows(event_markets['four_legs'], seam, (.08,.10))}
    hashes[Path(__file__)] = Z1.digest(Path(__file__))
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=BASE, variants=LABELS, capital=Z1.SEED,
                    windows=dict(crypto_start=pre.START, crypto_end=crash.cn(crash.END), outer=(OUTER_START,OUTER_END), cutover=SEAM),
                    parameters=dict(inherited=registered['parameters'], legs_before=pre.SYMBOLS, legs_after=crash.SYMBOLS,
                                    breadth=BREADTH, risk_band=[1.25,3.], peak_memory=3, left_remaining=.75, restore_confirmations=2,
                                    phase_specific=dict(before='BTC 高位跌破 SMA10', after='BTC EMA10/EMA30 转弱及三币中至少两币低于各自均线',
                                                        alt_ema={'ETH':24,'SOL':18,'HYPE':24})),
                    costs=dict(outer=Z1.FEES, migration=registered['costs']['one_off'], crypto_fee=record['fee'], slip=record['slippage']),
                    execution='采用冻结基准的接管日，不同候选承接各自历史权益和资本份额，V7 继续运行。加密新账簿按切换时已有权益比例换算，迁仓费扣在其后第一段，策略左侧与压力状态按合并的日目标递推。',
                    data_visibility=dict(evidence_class='已见历史', native_v7_from=F.NATIVE,
                                         input_sha256=sha256(canonical([plans, closes, pre_market, market])).hexdigest(),
                                         evidence_sha256={p.relative_to(Z1.REPO).as_posix(): h for p,h in hashes.items()}),
                    scoring='完整连续组合绩效与加密两阶段事件比较。2025-09-04 固定为已有基准的迁仓执行共同收盘。全额无额外防守为事件对照。')
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        print('连续接管协议已封存', {k:len(v) for k,v in event_windows.items()}, flush=True)
        results, paths, ledgers = {}, {}, {}
        days = sorted(closes)
        dates = [d for d in days if OUTER_START <= d <= OUTER_END]
        times = np.arange(CRYPTO_START, crash.END + HOUR, HOUR)
        replay = source.old.four_leg_engine()
        for cfg, cost, slip, _ in groups:
            fee = Z1.FEES[cost]
            joined = stitch(plans[cost], pre_env, pre_market, cfg, market, opts, replay, closes, archived, cost, slip, fee)
            results[cost], paths[cost], ledgers[cost] = {}, {}, {}
            for label, row in joined.items():
                sim, whole = F.evaluate(days, OUTER_START, OUTER_END, row['marks'], sealed['v7'][cost], fee)
                assert not any(d == SEAM for d, *_ in sim['trades'])
                post = C.prior.score(dates, sim['nav'], SEAM, OUTER_END, sim['gross'])
                native = C.prior.score(dates, sim['nav'], F.NATIVE, OUTER_END, sim['gross'])
                hourly = row['hourly']
                capital_nav, gross = hourly.T
                day_values = capital_nav[::24]
                day_names = [crash.cn(t)[:10] for t in times[::24]]
                crypto = F.engine.nav_stats(day_values, day_names, annual=365.)
                if label == BASE:
                    frozen_stats = carry[cost]['since2022']['variants'][BASE]
                    for key in C.CARRY.full.METRICS:
                        assert np.isclose(whole[key], frozen_stats[key], rtol=1e-12), (cost,key,whole[key],frozen_stats[key])
                split = dates.index(SEAM)
                seam_meta = {k: row[k] for k in ('seam_crypto_nav','seam_old_gross','seam_new_gross','fee_on_crypto')}
                seam_meta['crypto_capital_share'] = float(sim['leg'][split][0] / sim['nav'][split])
                results[cost][label] = dict(whole=whole, after=post, native=native, crypto=crypto, cutover=seam_meta)
                paths[cost][label] = (capital_nav, gross)
                ledgers[cost][label] = dict(nav=capital_nav.tolist(), gross=gross.tolist(), targets=row['targets'],
                                           pre_fills=row['pre_fills'], post_fills=row['post_fills'], transfers=sim['trades'],
                                           common_closes=[dict(date=d, equity=float(v), crypto_equity=float(q[0]), v7_equity=float(q[1]))
                                                          for d,v,q in zip(dates,sim['nav'],sim['leg'],strict=True)])
            print(f'{cost} 基准复现，{len(joined)} 条连续账本已完成', flush=True)
        event_data = {}
        for phase, windows in event_windows.items():
            rows, summary = [], {}
            for e in windows:
                rows.append(dict(**e, costs={c: {label: crash.assess(e, path, m[RAW], times) for label, path in m.items()}
                                            for c,m in paths.items()}))
            for label in LABELS:
                active = [r['costs'] for r in rows if all(r['costs'][c][label]['base_exposed'] for c in paths)]
                summary[label] = dict(positioned=len(active), improved=sum(all(r[c][label]['avoided_drawdown'] >= .01 for c in paths) for r in active),
                                      early=sum(all(r[c][label]['cut_phase'] in ('start','before_breach') for c in paths) for r in active))
            event_data[phase] = dict(summary=summary, events=rows)
        jm8_v11.write_frozen(RUN / 'ledger.json', dict(first_hour=CRYPTO_START, hour=HOUR, costs=ledgers))
        report(results, event_data)
        jm8_v11.write_frozen(RUN / 'results.json', dict(strategy_id=ID, strategy_version=VERSION, metrics=results, events=event_data,
                            protocol_sha256=Z1.digest(RUN / 'protocol.json'), artifacts_sha256={n: Z1.digest(RUN / n)
                                for n in ('report.md','ledger.json')}))
    print(RUN / 'report.md', flush=True)


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        if (RUN / 'protocol.json').exists() and not (RUN / 'results.json').exists():
            save(RUN, 'failed_run.json', dict(error=repr(error), protocol_sha256=Z1.digest(RUN / 'protocol.json')))
        raise
