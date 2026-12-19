"""Measure partial crypto restoration and the resulting outer review decisions."""

from math import isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_concentration_bounce_release as parent
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-fractional-bounce-release','0.1.0'
P,CLOCK,BASE,PH,Z1,GOAL=parent.P,parent.CLOCK,parent.BASE,parent.PH,parent.Z1,parent.GOAL
RUN=parent.RUN.parent/f'{ID}_20261205'
SOURCE=parent.extension.RUN
CONTROL=parent.CONTROL
FAMILY='z2-concentration-hold-06@0.1.0'
CASES={f'z2-fractional-release-{i:02d}@{VERSION}':dict(fraction=f,fall=.10,rebound=.04)
       for i,f in enumerate((.125,.25,.375,.50,.625,.75,.875,1.),1)}


def mix_targets(original,release,fraction):
    desired={}
    x=y=1.
    for time in sorted(set(original)|set(release)):
        x=original.get(time,x)
        y=release.get(time,y)
        assert y>=x-1e-12
        desired[time]=x+fraction*(y-x)
    return desired


def evaluate(days,clocks,a,c,original,released,fraction,semi):
    close={t[1]:d for d,t in clocks.items()}
    marks={t:a['crypto'][d] for t,d in close.items()}
    target=mix_targets(original,released,fraction)
    for t in target:
        i=(t-PH.CRYPTO_START)//PH.HOUR
        if 0<=i<len(a['crypto_hour']) and t not in marks:
            marks[t]=tuple(a['crypto_hour'][i])
    crypto,fills=CLOCK.overlay(marks,target,close,Z1.FEES[c])
    m,l,t=CLOCK.prior.CASH.evaluate(days,crypto,semi,Z1.FEES[c])
    return m,l,dict(crypto=fills,outer=t)


def run():
    original=read_json(SOURCE/'results.json')
    fast=read_json(parent.RUN/'results.json')
    hashes={SOURCE/'protocol.json':original['protocol_sha256'],parent.RUN/'protocol.json':fast['protocol_sha256'],
            **{SOURCE/n:h for n,h in original['artifacts_sha256'].items()},
            **{parent.RUN/n:h for n,h in fast['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    record,days,clocks,anchors,sources=P.anchors_from_sources()
    hashes.update(sources)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    s=read_json(SOURCE/'ledger.json')
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(anchor=FAMILY,cutover=CLOCK.SEAM,limits=GOAL.LIMITS),
                  execution='只改变反弹已确认后的加密释放比例。V7 原净值和执行代理固定，组合归位仍由原规则对新净值逐日判定。',
                  scoring='按四项门槛，额外记录归位日期是否偏移，避免将其误读为单纯减少现金机会成本。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       input_sha256=Z1.digest(P.RUN/'anchor_marks.json')))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        metrics,ledgers,orders={},{},{}
        for c,a in anchors.items():
            m,l,o={},{},{}
            for n in (BASE,CONTROL,FAMILY):
                m[n],l[n]=original['metrics'][c][n],s['regular'][c][n]
            reference=s['schedule'][c][CONTROL][0];extra=s['schedule'][c][FAMILY][0]
            raw,_=parent.bounce_release(days,clocks,a['crypto_hour'],reference,extra,dict(fall=9.,rebound=9.))
            release,_=parent.bounce_release(days,clocks,a['crypto_hour'],reference,extra,CASES[next(iter(CASES))])
            semi=parent.semi_path(days,clocks,a,c,s['orders'][c][FAMILY]['v7'])
            assert isclose(evaluate(days,clocks,a,c,raw,release,0.,semi)[0]['whole']['ending'],
                           m[FAMILY]['whole']['ending'],rel_tol=1e-12)
            for n,spec in CASES.items():
                m[n],l[n],o[n]=evaluate(days,clocks,a,c,raw,release,spec['fraction'],semi)
            assert isclose(m[next(reversed(CASES))]['whole']['ending'],
                           fast['metrics'][c]['z2-concentration-release-09@0.1.0']['whole']['ending'],rel_tol=1e-12)
            metrics[c],ledgers[c],orders[c]=m,l,o
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passed=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        r=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passed,
               protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 反弹后的部分风险恢复','',
               '只改变已冻结的集中度额外保护在小时反弹后的恢复比例。保留原调拨边界，记录因此产生的实际调整路径。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|']
        for n in (BASE,CONTROL,FAMILY,*CASES):
            a,b=(metrics[c][n] for c in ('main','stress'))
            gain=[x['whole']['ending']/metrics[c][BASE]['whole']['ending']-1. for c,x in (('main',a),('stress',b))]
            lines.append(f"| {n} | {gain[0]:+.3%}／{gain[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                         f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} |")
        lines+=['',f'历史全门槛通过 {len(passed)} 个。已见历史。','']
        atomic_write(RUN/'report.md',('\\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,orders=orders))
        r['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',r)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
