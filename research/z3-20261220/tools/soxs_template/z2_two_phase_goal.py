"""Frozen, dual-cost search for shallower and less persistent Z2 drawdowns."""

from hashlib import sha256
from itertools import product
from math import fsum, log1p
from pathlib import Path
from statistics import median
from types import FunctionType, SimpleNamespace

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm7_btc_no_intraday, jm8_v11

from . import z2_carry_execution_timing as timing, z2_two_phase_defense as phase, z2_two_phase_drawdown as dd
from .backtest_catalog import catalog_lock, read_json
from .outer_research_study import save

ID, VERSION = 'z2-two-phase-goal', '0.1.0'
ORIGINAL_RUN = phase.RUN.parent / f'{ID}_20261205'
RUN = phase.RUN.parent / f'{ID}-retry_20261205'
C, F, CORE, Z1 = phase.C, phase.F, phase.CORE, phase.Z1
pre = phase.pre
BASE, SEAM, HOUR = phase.BASE, phase.SEAM, phase.HOUR
LIMITS = {'main': (23, 422), 'stress': (24, 456)}
COMPARISONS = {'peak': 'BTC 高位跌破 SMA10', 'ema': 'BTC 快线转弱与山寨币广度', 'both': '上述两类预警同时成立'}
CASES = {f'z2-goal-{i:02d}@{VERSION}': dict(warning=warning, left_cut=cut, min_gross=gross,
            right_memory=memory, right_recovery=recovery, btc_transfer=rotate)
         for i, (warning, (cut, gross), (memory, recovery), rotate) in enumerate(product(
             COMPARISONS, ((.10, .75), (.15, 1.25)), ((3, .25), (2, .50)), (False, True)), 1)}


def transfer_signal(prices):
    symbols = tuple(prices)
    days = sorted(set.intersection(*(set(v) for v in prices.values())))
    signals = {}
    for i,d in enumerate(days[15:], start=15):
        returns = {s: log1p(prices[s][d] / prices[s][days[i-15]] - 1.) for s in symbols}
        btc = returns[CORE.BTC]
        relative = btc - median(returns[s] for s in symbols if s != CORE.BTC)
        signals[d] = .30 * C.RAMP.ramp(relative, 0., log1p(.08)) if btc > 0 else 0.
    return signals


def plan_for(raw, flag, pressures, states, vote, case):
    left_flags = {d: {'guard': flag[d][case['warning']] and fsum(raw[d].values()) >= case['min_gross']}
                  for d in raw if d >= pre.START}
    left = pre.ema_retention(raw, left_flags, 'guard', 1. - case['left_cut'])
    ramp = FunctionType(C.RAMP.overlay.__code__, {**C.RAMP.overlay.__globals__,
                        'core': SimpleNamespace(START=pre.START, BOTTOM=CORE.BOTTOM), 'RECOVERY':case['right_recovery']})
    _, right = ramp(raw, states, pressures, 1., case['right_memory'])
    plans = {}
    for day, weights in raw.items():
        factor = min(left[day], right[day])
        row = {s:w*factor for s,w in weights.items()}
        if case['btc_transfer'] and day >= pre.START and not row[CORE.BTC]:
            share = vote.get(day, 0.)
            row = {s: w*(1.-share) for s,w in row.items()}
            row[CORE.BTC] = fsum(weights.values()) * factor * share
        assert np.isclose(fsum(row.values()), fsum(weights.values()) * factor, rtol=1e-12, atol=1e-15)
        plans[day] = row
    return plans


def all_plans(pre_targets, post_targets, states, pre_flags, post_flags, pressures, early, votes):
    three = {d:w for d,w in pre_targets.items() if d <= SEAM}
    four = {d:{s:2*w for s,w in row.items()} for d,row in post_targets.items()}
    raw = three | {d:w for d,w in four.items() if d > SEAM}
    guard = FunctionType(CORE.overlay.__code__, {**CORE.overlay.__globals__, 'START': F.SWITCH})
    warmed, _ = guard(four, states, post_flags, CORE.RULES[F.z2_v11.CASE])
    control = (three, warmed)
    flags = {d:dict(peak=pre_flags[d]['peak'], ema=early[d], both=pre_flags[d]['peak'] and early[d])
             for d in raw if d >= pre.START}
    targets = {BASE: control}
    for label, case in CASES.items():
        plan = plan_for(raw, flags, pressures, states, votes, case)
        targets[label] = ({d:plan[d] for d in three}, {d:warmed[d] if d <= SEAM else plan[d] for d in four})
    return targets


def delayed_three(start):
    """Use the shared timing patch with the original three-leg daily compiler."""
    original = jm7_btc_no_intraday.study.book
    engine_source = SimpleNamespace(study=SimpleNamespace(book=original), ratio=None)

    def factory():
        compiler = jm8.study.book.make_replay
        baseline = SimpleNamespace(hourly_risk=jm7_btc_no_intraday.study.jm7.hourly_risk, RULE=None)
        return FunctionType(compiler.__code__, {**compiler.__globals__, 'baseline':baseline})()

    builder = FunctionType(factory.__code__, {**factory.__globals__, 'jm8':engine_source})
    return timing.execution_replay(builder, 1, start)


def risk_gates(stats, baseline, cost):
    limit_count, limit_days = LIMITS[cost]
    return dict(ending=stats['whole']['ending'] >= baseline['whole']['ending'] * (1.-1e-12),
                maximum=stats['whole']['drawdown'] <= baseline['whole']['drawdown'] + 1e-12,
                episodes=stats['episodes'] <= limit_count, deep_closes=stats['deep_closes'] <= limit_days)


def simulate(cases, context, delay=False):
    cfg, cost, slip, pre_env, pre_market, market, opts, closes, archived, build, sealed = context
    if delay:
        first = CORE.utc_stamp('2022-01-04')
        pre_env = {**pre_env, 'engine':delayed_three(first)}
        replay = timing.execution_replay(build, 1, CORE.utc_stamp(SEAM) + 24*HOUR)
    else:
        replay = build()
    items = phase.stitch(cases, pre_env, pre_market, cfg, market, opts, replay, closes, archived, cost, slip, Z1.FEES[cost])
    dates = sorted(closes)
    scored = [d for d in dates if phase.OUTER_START <= d <= phase.OUTER_END]
    index = scored.index(SEAM)
    metrics, ledgers = {}, {}
    for label, row in items.items():
        simulation, all_stats = F.evaluate(dates, phase.OUTER_START, phase.OUTER_END, row['marks'], sealed['v7'][cost], Z1.FEES[cost])
        assert not any(d == SEAM for d, *_ in simulation['trades'])
        ledger = [dict(date=d, equity=float(n), crypto_equity=float(w[0]), v7_equity=float(w[1]))
                  for d,n,w in zip(scored, simulation['nav'], simulation['leg'], strict=True)]
        risk = dd.profile(ledger, SEAM)
        assert np.isclose(risk['max_drawdown'], all_stats['drawdown'], atol=1e-12)
        before = F.engine.nav_stats(simulation['nav'][:index+1], scored[:index+1])
        after = F.engine.nav_stats(simulation['nav'][index:], scored[index:])
        metrics[label] = dict(whole=all_stats, pre=before, post=after, episodes=risk['counts']['0.1'], deep_closes=risk['closes_at_10'],
                              ulcer=risk['ulcer_index'], recovery_days=risk['median_full_recovery_10_days'],
                              cutover_crypto_share=ledger[index]['crypto_equity'] / ledger[index]['equity'])
        ledgers[label] = ledger
    return metrics, ledgers


def changed_stage(plan, reference, ledger, base):
    a, b = (dict(x[0]) | {d:w for d,w in x[1].items() if d > SEAM} for x in (plan, reference))
    changed = [d for d,row in a.items() if phase.OUTER_START < d <= phase.OUTER_END and row != b[d]]
    blocks = C.episode_blocks(changed)
    if not blocks:
        return None
    days = [r['date'] for r in ledger]
    ratio = [r['equity']/q['equity'] for r,q in zip(ledger,base,strict=True)]
    def impact(block):
        start = max(i for i,d in enumerate(days) if d < block[0])
        end = min(len(days)-1, next((i for i,d in enumerate(days) if d > block[-1]), len(days)-1))
        return ratio[end] / ratio[start] - 1.
    return max(blocks, key=impact)


def neighbors(label):
    selected = CASES[label]
    axes = (('warning',), ('left_cut','min_gross'), ('right_memory','right_recovery'), ('btc_transfer',))
    out = []
    for axis in axes:
        axis_match = [n for n,v in CASES.items() if n != label and all(v[k] == selected[k] for k in selected if k not in axis)]
        out.extend(axis_match[:1])
    return out


def check_candidates(metrics, ledgers, contexts, plans):
    gates = {n:{cost:risk_gates(m[n], m[BASE], cost) for cost,m in metrics.items()} for n in CASES}
    def score(n):
        return min(1.-m[n]['deep_closes']/m[BASE]['deep_closes'] for m in metrics.values())
    passed = sorted((n for n in gates if all(all(g.values()) for g in gates[n].values())), key=score, reverse=True)
    # With no historical pass, diagnose the closest candidate that preserves both terminal equities when available.
    return_ok = [n for n,g in gates.items() if all(x['ending'] for x in g.values())]
    def rank(n):
        return sum(sum(x.values()) for x in gates[n].values()), score(n)
    shortlist = passed or [max(return_ok or list(CASES), key=rank)]
    checks, diagnostic_ledgers, accepted = {}, {}, []
    for label in shortlist:
        nearby = neighbors(label)
        check = dict(neighbors={n:gates[n] for n in nearby}, timing={}, omission={})
        diagnostic_ledgers[label] = {}
        for c,ctx in contexts.items():
            alt, d = simulate({n:plans[c][n] for n in (BASE,label)}, ctx, delay=True)
            timing_gate = risk_gates(alt[label], alt[BASE], c)
            check['timing'][c] = dict(metrics=alt[label], control=alt[BASE], gates=timing_gate)
            diagnostic_ledgers[label][c] = {'delay1':d}
            block = changed_stage(plans[c][label], plans[c][BASE], ledgers[c][label], ledgers[c][BASE])
            if block:
                restored = tuple(p | {d:b[d] for d in block if d in p} for p,b in zip(plans[c][label],plans[c][BASE],strict=True))
                ablated, v = simulate({label:restored}, ctx)
                control = metrics[c][BASE]
                m = ablated[label]
                check['omission'][c] = dict(start=block[0], through=block[-1], days=len(block), metrics=m,
                                            gates=risk_gates(m, control, c),
                                            calmar_gain=m['whole']['calmar']-control['whole']['calmar'])
                diagnostic_ledgers[label][c]['restored'] = v[label]
        protocol_pass = (label in passed and bool(nearby)
                         and any(all(all(g.values()) for g in gates[n].values()) for n in nearby)
                         and all(all(x['gates'].values()) for x in check['timing'].values())
                         and len(check['omission']) == len(contexts)
                         and all(all(x['gates'].values()) and x['calmar_gain'] > 0 for x in check['omission'].values()))
        checks[label] = dict(**check, robust_pass=protocol_pass)
        if protocol_pass:
            accepted.append(label)
            break
    return gates, passed, checks, diagnostic_ledgers, accepted


def report(metrics, gates, passes, checks, accepted):
    lines = ['# Z2 双成本降回撤目标验收', '', f'研究 `{ID}@{VERSION}`。'
             '2022-01-03 至 2026-11-18 的连续账本在同一日期接入 HYPE，V7 和外层规则一致。'
             '评价采用整段纽约共同收盘，均为已见历史。', '',
             '四个门槛依次为期末净值不低于基准、最大回撤不超过基准、10% 独立回撤至多 23／24 次、10% 水下收盘至多 422／456 个。', '',
             '| 版本 | 期末净值相对基准 主／压 | 最大回撤 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 | 过关项 主／压 |',
             '|---|---:|---:|---:|---:|---:|']
    for label in (BASE,*CASES):
        m,s = (metrics[c][label] for c in ('main','stress'))
        relative = [x['whole']['ending']/metrics[c][BASE]['whole']['ending']-1 for x,c in ((m,'main'),(s,'stress'))]
        pair = '／'.join(str(sum(gates[label][c].values())) for c in ('main','stress')) if label in gates else '—'
        lines.append(f"| `{label}` | {relative[0]:+.3%}／{relative[1]:+.3%} | {m['whole']['drawdown']:.3%}／{s['whole']['drawdown']:.3%} | "
                     f"{m['episodes']}／{s['episodes']} | {m['deep_closes']}／{s['deep_closes']} | {pair} |")
    lines += ['', f'历史通过 {len(passes)} 组，稳健性通过 {len(accepted)} 组。', '',
              '## 三腿期与四腿期累计收益', '',
              '| 版本 | 三腿期 主／压 | 四腿期 主／压 |', '|---|---:|---:|']
    for label in (BASE,*CASES):
        cells = ['／'.join(f"{metrics[c][label][key]['total']:.2%}" for c in ('main','stress')) for key in ('pre','post')]
        lines.append(f'| `{label}` | ' + ' | '.join(cells) + ' |')
    lines += ['', '## 稳健性复核', '',
              '延迟按同样晚一小时的基准比较。贡献最大的候选变更段按共同收盘相对收益挑选，恢复该段基准目标后从头复跑。'
              '邻档取已冻结的一轴变动。延迟、阶段恢复和至少一个邻档均通过全部门槛，且阶段恢复后的 Calmar 双成本为正增量，才列为稳健通过。', '',
              '| 版本 | 成本 | 延迟后 4 项通过 | 剔除的阶段 | 剔除后 4 项通过 | 剔除后 ΔCalmar |',
              '|---|---|---:|---|---:|---:|']
    for label, check in checks.items():
        for c, r in check['timing'].items():
            a = check['omission'].get(c)
            lines.append(f"| `{label}` | {c} | {sum(r['gates'].values())} | "
                         + (f"{a['start']} 至 {a['through']} | {sum(a['gates'].values())} | {a['calmar_gain']:+.3f} |" if a else '— | — | — |'))
        local_passes = [n for n,g in check['neighbors'].items() if all(all(c.values()) for c in g.values())]
        lines.extend(['', f"`{label}` 通过历史门槛的已测邻档为 " + ('、'.join(local_passes) or '无') + '。', ''])
    atomic_write(RUN / 'report.md', ('\n'.join(lines) + '\n').encode())


def run():
    accepted_baseline, hashes = phase.evidence()
    original = read_json(phase.RUN / 'results.json')
    risk_reference = read_json(dd.RUN / 'results.json')
    hashes.update({d:Z1.digest(d) for d in (Path(__file__), Path(phase.__file__), Path(dd.__file__), Path(timing.__file__),
                  phase.RUN/'protocol.json', phase.RUN/'results.json', dd.RUN/'protocol.json', dd.RUN/'results.json')})
    Z1.verify_hashes({phase.RUN / 'protocol.json':original['protocol_sha256'],
                      **{phase.RUN/n:h for n,h in original['artifacts_sha256'].items()},
                      dd.RUN / 'protocol.json':risk_reference['protocol_sha256'],
                      **{dd.RUN/n:h for n,h in risk_reference['artifacts_sha256'].items()}})
    record, pre_env, pre_market, pre_targets, saved = pre.inputs()
    hashes.update(saved)
    source = jm8_v11.source_tool()
    groups, env, market, opts, _, post_targets, bars, _ = phase.crash.prepare(source)
    sealed = read_json(Z1.MARKS)
    closes = sealed['closes']
    archived = read_json(pre.RUN/'ledger.json')
    archived['paired'] = sealed['jm8']
    prices = {s:{d:v for d,v,*_ in pre_env['daily'][s]} for s in (pre.ETH, pre.SOL)}
    prices[CORE.BTC] = {d.isoformat():v for d,_,v,*_ in pre_env['tape']}
    three = pre.indicators(prices)
    four = CORE.signals(env, bars)
    moves = C.RAMP.quorum.three_day_changes(env,bars)
    pressures = {d:v['pressure'] for d,v in three.items() if d <= SEAM}
    pressures.update({d:v for d,v in C.RAMP.pressure(moves,C.RAMP.causal_vol(moves),'vol-late').items() if d > SEAM})
    early = phase.ema_flags(env,bars,three)
    votes = {d:v for d,v in transfer_signal(prices).items() if d <= SEAM}
    votes.update({d:v for d,v in transfer_signal({**prices,'HYPEUSDT':{d:v for d,v,*_ in bars}}).items() if d > SEAM})
    plans = {c:all_plans(pre_targets[c],post_targets[c],cfg['states'],three,four,pressures,early,votes) for cfg,c,_,_ in groups}
    original_protocol = read_json(ORIGINAL_RUN/'protocol.json')
    target_hash = sha256(canonical(plans)).hexdigest()
    assert original_protocol['variants'] == CASES
    assert original_protocol['data_visibility']['targets_sha256'] == target_hash
    hashes[ORIGINAL_RUN/'protocol.json'] = Z1.digest(ORIGINAL_RUN/'protocol.json')
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=BASE, variants=CASES, windows=(phase.OUTER_START,phase.OUTER_END),
                    capital=Z1.SEED, costs=dict(outer=Z1.FEES, slip=record['slippage'], fee=record['fee'], migration=accepted_baseline['costs']['one_off']),
                    parameters=dict(cutover=SEAM, outer=accepted_baseline['parameters']['outer'], mark=F.NATIVE, risk_limits=LIMITS,
                                    pressure='1.25–3 倍三日波动，山寨币确认数两币', warning=COMPARISONS,
                                    rotation='BTC 15 日自身正收益并跑赢当期山寨币中位数时等名义转配，上限 30%，原生 BTC 优先'),
                    data_visibility=dict(evidence_class='已见历史', sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                         targets_sha256=target_hash),
                    execution='两段共同均线预警、急跌渐进与分步恢复。沿用原 V7、纽约共同收盘、完整资金费与迁仓费。',
                    scoring='双成本各四项，合格按较小的深回撤收盘降幅排序。邻档每轴固定取首个已测试相邻版本。'
                            '延后一小时、剔除最大贡献段和至少一个邻档须通过全门槛，剔除后两档 Calmar 增量仍为正。无历史通过时复核保住双成本终值且最接近的版本。')
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'已冻结 {len(CASES)} 个版本',flush=True)
        metrics, ledgers, contexts = {}, {}, {}
        for cfg,cost,slip,_ in groups:
            ctx = cfg,cost,slip,pre_env,pre_market,market,opts,closes,archived,source.old.four_leg_engine,sealed
            contexts[cost] = ctx
            metrics[cost], ledgers[cost] = simulate(plans[cost],ctx)
            m, frozen = metrics[cost][BASE], original['metrics'][cost][BASE]
            assert np.isclose(m['whole']['ending'],frozen['whole']['ending'],rtol=1e-12)
            assert np.isclose(m['whole']['drawdown'],frozen['whole']['drawdown'],rtol=1e-12)
            assert m['deep_closes'] == risk_reference['metrics'][cost][BASE]['closes_at_10']
            assert m['episodes'] == risk_reference['metrics'][cost][BASE]['counts']['0.1']
            print(f'{cost}：基准与 {len(CASES)} 个候选已复算',flush=True)
        gates, passed, checks, diagnostic, accepted = check_candidates(metrics,ledgers,contexts,plans)
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers, diagnostic=diagnostic, targets=plans))
        report(metrics,gates,passed,checks,accepted)
        jm8_v11.write_frozen(RUN/'forward_observation.json',dict(status='PENDING' if accepted else 'NO_ELIGIBLE_VERSION',
                                 candidates=accepted, evidence_class='独立未来观察尚未评分', minimum_calendar_days=90,
                                 minimum_independent_trigger_stages=3, baseline=BASE))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION, metrics=metrics, gates=gates,
            history_pass=passed, diagnostics=checks, robust_pass=accepted, protocol_sha256=Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md','forward_observation.json')}))
    print(RUN/'report.md',flush=True)


if __name__ == '__main__':
    try:
        run()
    except Exception as exc:
        if (RUN/'protocol.json').exists() and not (RUN/'results.json').exists():
            save(RUN,'failed_run.json',dict(error=repr(exc),protocol_sha256=Z1.digest(RUN/'protocol.json')))
        raise
