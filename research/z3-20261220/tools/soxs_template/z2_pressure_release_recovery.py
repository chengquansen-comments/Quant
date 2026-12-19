"""Release stale pressure memory only after a broad rebound and low current pressure."""

from collections import deque
from hashlib import sha256
from itertools import product
from math import fsum, isclose
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_v7_weighted_reserve as weighted, z2_bear_recovery_probe as probe
from .backtest_catalog import catalog_lock, read_json

ID,VERSION='z2-pressure-release-recovery','0.1.0'
RUN=probe.RUN.parent/f'{ID}_20261205'
PH,BASE,SEAM,GOAL,Z1=probe.PH,probe.BASE,probe.SEAM,probe.GOAL,probe.Z1
ANCHOR='z2-v7-weighted-06@0.1.0'
CASES={f'z2-pressure-release-{i:02d}@{VERSION}':dict(btc_rebound=reb,max_live_pressure=p,recovery_step=step)
       for i,(reb,p,step) in enumerate(product((.03,.05,.08),(.05,.20),(.50,.75)),1)}


def rebound_flags(prices):
    change={}
    for s,rows in prices.items():
        dates=sorted(rows)
        change[s]={day:rows[day]/rows[prev]-1. for prev,day in zip(dates,dates[1:])}
    out={}
    for d,r in change[PH.CORE.BTC].items():
        universe=PH.CORE.ALTS if d>SEAM else (probe.GOAL.pre.ETH,probe.GOAL.pre.SOL)
        out[d]=(r, sum(change[s].get(d,0.)>0. for s in universe))
    return out


def targets(raw, priority, probe_plan, flags, scores, states, accepted, pressure, breadth, spec):
    three,four=raw
    combined=three|{d:v for d,v in four.items() if d>SEAM}
    anchor=probe_plan[0]|{d:v for d,v in probe_plan[1].items() if d>SEAM}
    starts=probe.GOAL.pre.START
    early={d:dict(warning=flags[d]['peak'] and accepted[d] and fsum(w.values())>=.75)
           for d,w in combined.items() if d>=starts}
    retained=GOAL.pre.ema_retention(combined,early,'warning',.90)
    regular,adapted=deque(maxlen=2),deque(maxlen=2)
    std,adjust=1.,1.
    out,interventions={},[]
    for d,w in combined.items():
        if d<starts or states[d] not in PH.CORE.BOTTOM or fsum(w.values())<=0:
            regular.clear();adapted.clear()
            std,adjust=1.,1.
            out[d]=anchor[d]
            continue
        p=pressure[d]; r,votes=breadth[d]
        release=(max(adapted,default=0.)>p and p<=spec['max_live_pressure'] and r>=spec['btc_rebound'] and votes>=2)
        if release:
            adapted.clear()
        regular.append(p);adapted.append(p)
        std=min(1.-max(regular),std+.5)
        adjust=min(1.-max(adapted),adjust+(spec['recovery_step'] if release else .5))
        before=min(std,retained[d]); after=min(adjust,retained[d])
        assert isclose(fsum(anchor[d].values()),fsum(w.values())*before,abs_tol=1e-11)
        if after>before+1e-12:
            out[d]=probe.peak.study.assign(w,{s:x*after for s,x in w.items()},scores,d,1.)
            interventions.append(d)
        else:
            out[d]=anchor[d]
    return ({d:out[d] for d in priority[0]}, {d:w if d<=SEAM else out[d] for d,w in priority[1].items()}),interventions


def prepare():
    record,pre_env,pre_market,_,evidence=GOAL.pre.inputs()
    model=jm8_v11.source_tool()
    groups,env,market,opts,_,post,bars,_=PH.crash.prepare(model)
    prices={s:{d:v for d,v,*_ in env['daily'][s]} for s in GOAL.pre.SYMBOLS if s!=PH.CORE.BTC}
    prices[PH.CORE.BTC]={d.isoformat():v for d,_,v,*_ in env['tape']}
    early=GOAL.pre.indicators(prices)
    flags=PH.ema_flags(env,bars,early)
    prices['HYPEUSDT']={d:v for d,v,*_ in bars}
    quotes=probe.peak.study.readings(prices)[15,False]
    moves=PH.C.RAMP.quorum.three_day_changes(env,bars)
    pressure={d:v['pressure'] for d,v in early.items() if d<=SEAM}
    pressure.update({d:v for d,v in PH.C.RAMP.pressure(moves,PH.C.RAMP.causal_vol(moves),'vol-late').items() if d>SEAM})
    sealed=read_json(Z1.MARKS)
    archived=read_json(GOAL.pre.RUN/'ledger.json'); archived['paired']=sealed['jm8']
    frozen=read_json(GOAL.RUN/'ledger.json')['targets']
    btc_flags=probe.flags_for(env['tape'])
    bounce=rebound_flags(prices)
    contexts,plans,activation={},{},{}
    for cfg,c,slip,_ in groups:
        base=frozen[c][BASE]
        raw=(base[0],{d:{s:2*w for s,w in row.items()} for d,row in post[c].items()})
        priority=probe.peak.study.targets_for(frozen[c][probe.peak.study.ANCHOR],raw,quotes,1.)
        recovered=probe.adapt(priority,cfg['states'],btc_flags,probe.CASES[weighted.REFERENCE])
        cases={BASE:base,weighted.REFERENCE:recovered}
        changes={}
        for n,spec in CASES.items():
            cases[n],changes[n]=targets(raw,priority,recovered,early,quotes,cfg['states'],flags,pressure,bounce,spec)
        contexts[c]=cfg,c,slip,pre_env,pre_market,market,opts,sealed['closes'],archived,model.old.four_leg_engine,sealed
        plans[c],activation[c]=cases,changes
    return record,sealed,prices[PH.CORE.BTC],contexts,plans,activation,evidence


def run():
    frozen=read_json(weighted.RUN/'results.json')
    evidence={weighted.RUN/'protocol.json':frozen['protocol_sha256'],**{weighted.RUN/n:h for n,h in frozen['artifacts_sha256'].items()}}
    Z1.verify_hashes(evidence)
    record,sealed,btc,contexts,plans,activation,saved=prepare()
    evidence.update(saved)
    evidence[Path(__file__)]=Z1.digest(Path(__file__))
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),windows=(PH.OUTER_START,PH.OUTER_END),
                  parameters=dict(anchor=ANCHOR,cutover=SEAM,limits=GOAL.LIMITS),
                  execution='保留 V7 加权短保护和 12 号恢复仓。只有两币反弹、BTC 同步回升且当前跌压已降时才释放三日模型的旧压力记忆。'
                            '未减弱的当前压力继续限制目标。BTC 与山寨币用已完成的原日线信号。',
                  scoring='按四项双成本门槛比较。V7 保留上一轮的共同收盘成交代理。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in evidence.items()},
                                       targets_sha256=sha256(canonical(plans)).hexdigest()))
    RUN.mkdir(parents=True,exist_ok=True)
    days=sorted(sealed['closes'])
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个反弹恢复版本已冻结，改仓日范围 {min(map(len,activation["main"].values()))}–{max(map(len,activation["main"].values()))}',flush=True)
        results,ledgers,orders={},{},{}
        cash=weighted.JOINT.cash
        control=weighted.CASES[ANCHOR]
        for c,ctx in contexts.items():
            cfg,c,slip,pre_env,pre_market,market,opts,closes,archive,build,sealed=ctx
            joined=PH.stitch(plans[c],pre_env,pre_market,cfg,market,opts,build(),closes,archive,c,slip,Z1.FEES[c])
            v7=sealed['v7'][c]
            m,l,f={},{},{}
            m[BASE],l[BASE],f[BASE]=cash.evaluate(days,joined[BASE]['marks'],v7,Z1.FEES[c])
            assert isclose(m[BASE]['whole']['ending'],frozen['metrics'][c][BASE]['whole']['ending'],rel_tol=1e-12)
            for label,row in joined.items():
                if label==BASE: continue
                quotes=row['marks']
                _,screen,_=cash.evaluate(days,quotes,v7,Z1.FEES[c])
                share={v['date']:v['v7_equity']/v['equity'] for v in screen}
                context={d:(v,g*share.get(d,0.)/control['threshold']) for d,(v,g) in v7.items()}
                signal=weighted.study.rules(days,quotes,context,btc,control)
                m[label],l[label],f[label]=weighted.JOINT.evaluate(days,quotes,v7,Z1.FEES[c],signal)
            assert isclose(m[weighted.REFERENCE]['whole']['ending'],frozen['metrics'][c][ANCHOR]['whole']['ending'],rel_tol=1e-12)
            assert m[weighted.REFERENCE]['deep_closes']==frozen['metrics'][c][ANCHOR]['deep_closes']
            m[ANCHOR]=m.pop(weighted.REFERENCE)
            l[ANCHOR]=l.pop(weighted.REFERENCE)
            f[ANCHOR]=f.pop(weighted.REFERENCE)
            results[c],ledgers[c],orders[c]=m,l,f
            print(f'{c}：基准与加权 06 已复现，恢复候选已复算',flush=True)
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in results.items()} for n in CASES}
        passes=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        output=dict(strategy_id=ID,strategy_version=VERSION,metrics=results,gates=gates,history_pass=passes,
                    signal_days=activation,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 反弹确认后释放旧压力','',
               '2022 年 6 月下跌后，两币与 BTC 同步反弹时当日压力已归零；11 月反弹时当日压力仍满。'
               '本轮仅在前一类状态释放记忆，保留原弱腿优先和组合名义短保护。','',
               '| 版本 | 期末相对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|']
        for n in (BASE,ANCHOR,*CASES):
            a,b=(results[c][n] for c in ('main','stress'))
            z=[x['whole']['ending']/results[c][BASE]['whole']['ending']-1 for c,x in (('main',a),('stress',b))]
            lines.append(f"| `{n}` | {z[0]:+.3%}／{z[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                         f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} |")
        lines+=['',f'历史全门槛通过 {len(passes)} 个。所有样本均已见。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,trades=orders))
        output['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',output)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
