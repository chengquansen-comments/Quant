"""Test modest changes to the already-triggered V7 reserve after breadth release."""

from itertools import product
from math import isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_breadth_rebound_release as release
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-breadth-release-reserve-calibration','0.1.0'
RUN=release.RUN.parent/f'{ID}_20261205'
BASE,PH,Z1,GOAL=release.BASE,release.PH,release.Z1,release.GOAL
P=release.breadth.P
CLOCK=P.CLOCK
BREADTH='z2-breadth-extension-07@0.1.0'
ANCHORS=(BREADTH,'z2-breadth-release-01@0.1.0','z2-breadth-release-02@0.1.0')
CASES={f'z2-release-reserve-{i:02d}@{VERSION}':dict(anchor=anchor,v7_scale=scale)
       for i,(anchor,scale) in enumerate(product(ANCHORS,(1.125,1.25,1.375,1.5,1.75)),1)}


def v7_curve(days,clocks,a,schedule,fee,scale=1.,late=False):
    at_close={x[1]:d for d,x in clocks.items()}
    mark={t:a['v7'][d] for t,d in at_close.items()}
    next_day={d:days[i+1] for i,d in enumerate(days[:-1])}
    original={clocks[next_day[d]][1]:1.-scale*(1.-w) for d,w in CLOCK.changed(a['v7_existing'],days) if d in next_day}
    extra={}
    for d,w in CLOCK.changed(schedule,days):
        if d in next_day:
            following=next_day[d]
            t=clocks[following][1] if late else clocks[following][0]
            if not late:
                mark[t]=a['v7_open'][following]
            extra[t]=w
    desired={}
    core=active=1.
    for t in sorted(set(original)|set(extra)):
        core=original.get(t,core);active=extra.get(t,active)
        desired[t]=min(core,active)
    return CLOCK.overlay(mark,desired,at_close,fee)


def evaluate(days,clocks,a,c,base,added,spec):
    release_parent=release.fractional.parent
    original,_=release_parent.bounce_release(days,clocks,a['crypto_hour'],base[0],added[0],dict(fall=9.,rebound=9.))
    alternative,_=release_parent.bounce_release(days,clocks,a['crypto_hour'],base[0],added[0],spec)
    semi,vfills=v7_curve(days,clocks,a,added[1],Z1.FEES[c],spec.get('v7_scale',1.),spec.get('late',False))
    m,l,actions=release.fractional.evaluate(days,clocks,a,c,original,alternative,spec['fraction'],semi)
    return m,l,actions|{'v7':vfills}


def run():
    old=read_json(release.RUN/'results.json')
    previous=read_json(release.breadth.RUN/'results.json')
    hashes={release.RUN/'protocol.json':old['protocol_sha256'],release.breadth.RUN/'protocol.json':previous['protocol_sha256'],
            **{release.RUN/n:h for n,h in old['artifacts_sha256'].items()},
            **{release.breadth.RUN/n:h for n,h in previous['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    record,days,clocks,anchors,source=P.anchors_from_sources()
    hashes.update(source)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    schedules=read_json(release.breadth.RUN/'ledger.json')['schedule']
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(anchors=ANCHORS,cutover=CLOCK.SEAM,limits=GOAL.LIMITS),
                  execution='维持原 V7 保护触发和解除时点，仅在已确认的保护段短时校准同袖套现金比例。'
                            '加密原保护和恢复分别取三个已冻结配置。原资金、调拨规则和双成本不变。',
                  scoring='同四个双成本验收门槛。达到后还需要延迟、最大贡献段、邻档与独立前瞻。',
                  data_visibility=dict(evidence_class='已见历史，V7 开盘与收盘代理',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       input_sha256=Z1.digest(P.RUN/'anchor_marks.json')))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个 V7 警报减仓幅度版本已冻结',flush=True)
        metrics,ledgers,orders={},{},{}
        for c,a in anchors.items():
            table=schedules[c]; before=table[release.CONTROL]
            m,l,t={},{},{}
            m[BASE],l[BASE],t[BASE]=CLOCK.prior.CASH.evaluate(days,a['base_crypto'],a['v7'],Z1.FEES[c])
            for n in ANCHORS:
                conf=release.CASES.get(n,dict(source=BREADTH,fraction=0.,fall=.10,rebound=.04))
                m[n],l[n],t[n]=evaluate(days,clocks,a,c,before,table[conf['source']],conf)
                source=old['metrics'][c][n]
                assert isclose(m[n]['whole']['ending'],source['whole']['ending'],rel_tol=1e-12)
                assert (m[n]['episodes'],m[n]['deep_closes'])==(source['episodes'],source['deep_closes'])
            for n,s in CASES.items():
                conf=release.CASES.get(s['anchor'],dict(source=BREADTH,fraction=0.,fall=.10,rebound=.04))
                m[n],l[n],t[n]=evaluate(days,clocks,a,c,before,table[conf['source']],{**conf,**s})
            metrics[c],ledgers[c],orders[c]=m,l,t
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passes=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        r=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passes,
               protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 弱势反弹恢复与 V7 警报幅度校准','',
               '在已知触发时点不变的前提下，尝试增加少量 V7 风险缓冲。保留两个成本、连续资本和迁仓。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|']
        for n in (BASE,*ANCHORS,*CASES):
            x,y=(metrics[c][n] for c in ('main','stress'))
            z=[a['whole']['ending']/metrics[c][BASE]['whole']['ending']-1 for c,a in (('main',x),('stress',y))]
            lines.append(f"| {n} | {z[0]:+.3%}／{z[1]:+.3%} | {x['whole']['drawdown']:.3%}／{y['whole']['drawdown']:.3%} | "
                         f"{x['episodes']}／{y['episodes']} | {x['deep_closes']}／{y['deep_closes']} |")
        lines+=['',f'历史全门槛通过 {len(passes)} 个。均为已见历史，V7 为冻结估值代理。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,orders=orders))
        r['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',r)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
