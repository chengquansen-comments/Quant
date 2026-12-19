"""Test leg-local protection after attributing the longest Z2 drawdowns."""

from hashlib import sha256
from itertools import product
from pathlib import Path
from types import FunctionType

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm4_decline_guard as decline, jm6_v7, jm8_v11

from . import z2_deep_drawdown_attribution as attribution, z2_two_phase_goal as goal
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-leg-defense', '0.1.0'
RUN = goal.RUN.parent / f'{ID}_20261205'
BASE, F, CORE, Z1, SEAM = goal.BASE, goal.F, goal.CORE, goal.Z1, goal.SEAM
ANCHOR = 'z2-goal-19@0.1.0'
ALT = CORE.ALTS
BTC = CORE.BTC
CASES = {f'z2-leg-{i:02d}@{VERSION}': dict(signal=signal, cap=cap, stage=stage, anchor=anchor)
         for i,(signal,cap,stage,anchor) in enumerate(
             product(('relative','volume','either'),(.50,.75),('normal','any'),(ANCHOR,)),1)}


def inputs():
    _, hashes = goal.phase.evidence()
    for folder in (goal.RUN, attribution.RUN):
        R = read_json(folder/'results.json')
        hashes.update({folder/'protocol.json':R['protocol_sha256'],folder/'results.json':Z1.digest(folder/'results.json'),
                       **{folder/n:h for n,h in R['artifacts_sha256'].items()}})
    Z1.verify_hashes(hashes)
    hashes.update({Path(m.__file__):Z1.digest(Path(m.__file__)) for m in (goal,decline,jm6_v7)})
    hashes[Path(__file__)] = Z1.digest(Path(__file__))
    return hashes


def price_information(env, hype):
    bars = {s: hype if s == 'HYPEUSDT' else env['daily'][s] for s in ALT}
    btc = {d.isoformat():v for d,_,v,*_ in env['tape']}
    information = {}
    for s,daily in bars.items():
        sol = s == 'SOLUSDT'
        span, window, threshold = (18,15,.06) if sol else (24,20,.04)
        prices = {d:v for d,v,*_ in daily}
        shape = decline.price_features(prices,span)
        bounds = jm6_v7.break_features(daily)
        days = list(prices)
        out = {}
        for i, day in enumerate(days[window:],start=window):
            earlier = days[i-window]
            if day not in shape or earlier not in btc or day not in btc or day not in bounds:
                continue
            rel = prices[day]/prices[earlier]/(btc[day]/btc[earlier])-1.
            near, volume, breakdown, recovery = bounds[day]
            out[day] = dict(relative=shape[day][0] and rel <= -threshold,
                            volume=near >= (.86 if sol else .88) and volume >= 1.15 and breakdown,
                            above=not shape[day][0], reset=recovery)
        information[s] = out
    return information


def trim(goals, flags, states, spec):
    before, after = goals
    full = before | {d:w for d,w in after.items() if d > SEAM}
    active = {s:None for s in ALT}
    clear = dict.fromkeys(ALT,0)
    result = {}
    for i,(day,row) in enumerate(full.items()):
        edited = row.copy()
        for s in ALT:
            f = flags[s].get(day)
            enabled = day >= goal.pre.START and f and row.get(s,0.) > spec['cap'] and (
                spec['stage'] == 'any' or states[day] in ('normal','spot_only'))
            if not enabled:
                active[s],clear[s] = None,0
                continue
            hit = f['relative'] or f['volume'] if spec['signal'] == 'either' else f[spec['signal']]
            clear[s] = 0 if hit else clear[s]+1
            if hit:
                active[s] = i if active[s] is None else active[s]
            if active[s] is not None and (clear[s] >= 2 or (spec['signal'] == 'volume' and (f['reset'] or i-active[s] >= 5))):
                active[s] = None
            if active[s] is not None:
                edited[s] = spec['cap']
        result[day] = edited
    return ({d:result[d] for d in before},{d:w if d <= SEAM else result[d] for d,w in after.items()})


def report(data):
    m, g = data['metrics'], data['gates']
    lines = ['# Z2 深回撤归因后的分腿防守研究', '', '在连续三腿接四腿上沿用冻结对照与外层配置。'
             '起因是 2024-05-28 和 2024-12-06 开始的两段合计占 174／187 个深回撤收盘，到谷底时加密侧分别损失总高点权益约 16%–18%。'
             '在既有渐进压力路径上，为走弱的 ETH、SOL、HYPE 单独限仓。以 BTC 相对弱势均线和 V7 量价破位作为触发输入，分别比较正常档与原仓有持仓的范围。', '',
             '| 版本 | 期末净值对基准 主／压 | 最大回撤 主／压 | ≥10% 回撤次数 主／压 | ≥10% 回撤收盘 主／压 | 门槛通过 主／压 |',
             '|---|---:|---:|---:|---:|---:|']
    for n in (BASE,ANCHOR,*CASES):
        a,b = m['main'][n],m['stress'][n]
        ra,rb = (r['whole']['ending']/m[c][BASE]['whole']['ending']-1 for c,r in (('main',a),('stress',b)))
        cells = '／'.join(str(sum(g[n][c].values())) for c in ('main','stress')) if n in g else '—'
        lines.append(f"| `{n}` | {ra:+.3%}／{rb:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                     f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} | {cells} |")
    lines.extend(['', f"历史通过 {len(data['history_pass'])} 个，稳健性通过 {len(data['robust_pass'])} 个。", '',
                  '逐日账本、两阶段收益和延迟、剔除最大贡献阶段、邻档复核详见结构化结果。所有历史已见。', ''])
    atomic_write(RUN/'report.md', '\n'.join(lines).encode())


def run():
    hashes = inputs()
    record, pre_env, pre_market, _, sources = goal.pre.inputs()
    hashes.update(sources)
    source = jm8_v11.source_tool()
    groups, env, market, opts, _, _, bars, _ = goal.phase.crash.prepare(source)
    sealed = read_json(Z1.MARKS)
    archived = read_json(goal.pre.RUN/'ledger.json')
    archived['paired'] = sealed['jm8']
    prior = read_json(goal.RUN/'ledger.json')['targets']
    information = price_information(env,bars)
    prefix = '2024-01-01'
    shortened = {**env,'daily':{s:[row for row in rows if row[0] < prefix] for s,rows in env['daily'].items()},
                 'tape':[row for row in env['tape'] if row[0].isoformat() < prefix]}
    previous = price_information(shortened, [row for row in bars if row[0] < prefix])
    assert all(plan == {d:v for d,v in information[s].items() if d < prefix} for s,plan in previous.items())
    contexts, plans = {}, {}
    for cfg,cost,slip,_ in groups:
        contexts[cost] = cfg,cost,slip,pre_env,pre_market,market,opts,sealed['closes'],archived,source.old.four_leg_engine,sealed
        plans[cost] = {n:prior[cost][n] for n in (BASE,ANCHOR)} | {
            n:trim(prior[cost][spec['anchor']],information,cfg['states'],spec) for n,spec in CASES.items()}
    protocol = dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                   windows=(goal.phase.OUTER_START,goal.phase.OUTER_END), costs=dict(outer=Z1.FEES, slip=record['slippage'],fee=record['fee']),
                   execution='冻结迁仓日、资本份额规则和 V7；左侧分腿均线与量价警戒，保留底本急跌加深和分步恢复。执行仍沿用原小时撮合。',
                   data_visibility=dict(evidence_class='已见历史', evidence_sha256={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                        targets_sha256=sha256(canonical(plans)).hexdigest()),
                   parameters=dict(anchor=ANCHOR, threshold=goal.LIMITS, cutover=SEAM, recovery=dict(clear_days=2,volume_max_days=5),
                                   relative=dict(ETH=(24,20,.04),SOL=(18,15,.06),HYPE=(24,20,.04)),
                                   volume=dict(ETH_HYPE_prior_high=.88,SOL_prior_high=.86, turnover=1.15)),
                   scoring='按活动目标的四项双成本硬门槛验收。延迟、最大贡献阶段剔除及固定邻档复核使用第一轮相同定义。'
                           '在保住双成本终值的版本中按门槛通过数、较小的深回撤收盘降幅排序。')
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        protocol_file=RUN/'protocol.json'
        if protocol_file.is_file():
            sealed_protocol=read_json(protocol_file)
            code_path=Path(__file__).relative_to(Z1.REPO).as_posix()
            protocol['data_visibility']['evidence_sha256'][code_path]=sealed_protocol['data_visibility']['evidence_sha256'][code_path]
            assert canonical(protocol)==protocol_file.read_bytes()
        else:
            jm8_v11.write_frozen(protocol_file,protocol)
        print(f'分腿实验 {len(CASES)} 个版本已冻结',flush=True)
        ledger_file=RUN/'ordinary_ledger.json'
        screen_file=RUN/'screening.json'
        if ledger_file.is_file() and screen_file.is_file():
            l,screen=(read_json(f) for f in (ledger_file,screen_file))
            assert screen['ledger_sha256']==Z1.digest(ledger_file)
            metrics,ledgers=screen['metrics'],l
        else:
            metrics,ledgers={},{}
            previous=read_json(goal.RUN/'results.json')['metrics']
            for c,ctx in contexts.items():
                metrics[c],ledgers[c]=goal.simulate(plans[c],ctx)
                for n in (BASE,ANCHOR):
                    assert metrics[c][n]==previous[c][n]
                print(f'{c} 已逐项复现基准和 19 号，分腿候选已复算',flush=True)
            jm8_v11.write_frozen(ledger_file,ledgers)
            jm8_v11.write_frozen(screen_file,dict(metrics=metrics,ledger_sha256=Z1.digest(ledger_file)))

        def neighbors(n):
            v=CASES[n]
            return [k for k,p in CASES.items() if sum(v[x]!=p[x] for x in v)==1]

        review=FunctionType(goal.check_candidates.__code__,{**goal.check_candidates.__globals__,'CASES':CASES,'neighbors':neighbors})
        gate,passed,checks,diagnostic,accepted=review(metrics,ledgers,contexts,plans)
        gate[ANCHOR]={c:goal.risk_gates(m[ANCHOR],m[BASE],c) for c,m in metrics.items()}
        results=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gate,history_pass=passed,
                     diagnostics=checks,robust_pass=accepted,protocol_sha256=Z1.digest(protocol_file),
                     report_and_resume_sha256=Z1.digest(Path(__file__)))
        jm8_v11.write_frozen(RUN/'review_ledger.json',diagnostic)
        report(results)
        results['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ordinary_ledger.json','screening.json','review_ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',results)
    print(RUN/'report.md',flush=True)


if __name__ == '__main__':
    run()
