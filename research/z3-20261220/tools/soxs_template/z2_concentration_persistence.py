"""Hold a concentration warning while the crypto sleeve is still unusually volatile."""

from itertools import product
from math import fsum,isclose,sqrt
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_preemptive_concentration as parent
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-concentration-persistence','0.1.0'
RUN=parent.RUN.parent/f'{ID}_20261205'
CLOCK,BASE,REF,PH,Z1,GOAL=parent.CLOCK,parent.BASE,parent.REF,parent.PH,parent.Z1,parent.GOAL
ANCHOR='z2-pre-concentration-15@0.1.0'
CASES={f'z2-concentration-hold-{i:02d}@{VERSION}':dict(hold=hold,ratio=ratio,reserve=reserve)
       for i,(hold,ratio,reserve) in enumerate(product((2,4,6),(1.25,1.50),(.15,.25,.35)),1)}


def extend(days,ledger,quotes,initial,spec):
    rows={r['date']:r for r in ledger}
    up=initial[0].copy()
    last=1.;end=-1
    moves=[];previous=None
    for i,d in enumerate(days):
        old=initial[0].get(d,1.)
        nav,gross=quotes[d]
        if previous is not None:
            moves.append(nav/previous-1.)
        previous=nav
        ratio=0.
        if len(moves)>=20:
            a=sqrt(fsum(x*x for x in moves[-5:])/5.)
            b=sqrt(fsum(x*x for x in moves[-20:-5])/15.)
            ratio=a/max(b,1e-12)
        row=rows.get(d)
        nominal=gross*row['crypto_equity']/row['equity'] if row else 0.
        keep=nominal>=.80 and ratio>=spec['ratio']
        if last<1. and old==1. and keep:
            end=i+spec['hold']
        if not keep or old<1.:
            end=-1
        if i<end:
            up[d]=1.-spec['reserve']*(.5 if i+1==end else 1.)
        last=old
    return [up,initial[1]]


def run():
    old=read_json(parent.RUN/'results.json')
    hashes={parent.RUN/'protocol.json':old['protocol_sha256'],**{parent.RUN/n:h for n,h in old['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    record,days,clocks,anchors,saved=parent.anchors_from_sources()
    hashes.update(saved)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    existing=read_json(parent.RUN/'ledger.json')['schedule']
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(anchor=ANCHOR,cutover=CLOCK.SEAM,limits=GOAL.LIMITS,crypto_nominal_floor=.8),
                  execution='集中度警报到期时，加密在组合中的实际名义仍高且短期波动仍扩张，才保留少量加密现金。'
                            '原 V7 完全相同；加密按原后一小时的标记净值。解除时分步恢复。',
                  scoring='原四项双成本验收；历史通过后另做一小时、最大贡献段、邻档。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       input_sha256=Z1.digest(parent.RUN/'anchor_marks.json')))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个集中波动延续版本已冻结',flush=True)
        metrics,ledgers,orders,schedule={},{},{},{}
        for c,a in anchors.items():
            m,l,t,s={},{},{},{}
            m[BASE],l[BASE],t[BASE]=CLOCK.prior.CASH.evaluate(days,a['base_crypto'],a['v7'],Z1.FEES[c])
            m[REF],l[REF],t[REF]=CLOCK.simulate(days,clocks,a,c,[{},{}])
            s[ANCHOR]=existing[c][ANCHOR]
            m[ANCHOR],l[ANCHOR],t[ANCHOR]=CLOCK.simulate(days,clocks,a,c,s[ANCHOR])
            for n in (BASE,REF,ANCHOR):
                r=old['metrics'][c][n]
                assert isclose(m[n]['whole']['ending'],r['whole']['ending'],rel_tol=1e-12)
                assert (m[n]['episodes'],m[n]['deep_closes'])==(r['episodes'],r['deep_closes'])
            for n,spec in CASES.items():
                s[n]=extend(days,l[REF],a['crypto'],s[ANCHOR],spec)
                m[n],l[n],t[n]=CLOCK.simulate(days,clocks,a,c,s[n])
            metrics[c],ledgers[c],orders[c],schedule[c]=m,l,t,s
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passing=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        r=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passing,
               protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 名义集中与短波动延续','',
               '沿用前置 15 号。原保护到期后，只有当前加密名义与短期波动扩张仍超过阈值才短时延续保护。'
               'V7 不改目标。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|']
        for n in (BASE,ANCHOR,*CASES):
            a,b=(metrics[c][n] for c in ('main','stress'))
            gain=[v['whole']['ending']/metrics[c][BASE]['whole']['ending']-1 for c,v in (('main',a),('stress',b))]
            lines.append(f"| {n} | {gain[0]:+.3%}／{gain[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                         f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} |")
        lines+=['',f'历史全门槛通过 {len(passing)} 个。所有历史已见。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,orders=orders,schedule=schedule))
        r['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',r)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
