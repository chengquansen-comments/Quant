"""Separate the cost of earlier V7 reductions from earlier restorations."""

from itertools import product
from math import isclose
from pathlib import Path
from types import FunctionType

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_release_reserve_open_execution as opening, z2_release_reserve_robustness as robust
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-reserve-asymmetric-clock','0.1.0'
RUN=opening.RUN.parent/f'{ID}_20261205'
BASE,PH,Z1,GOAL,CLOCK=opening.BASE,opening.PH,opening.Z1,opening.GOAL,opening.CLOCK
LEADS=('z2-release-reserve-05@0.1.0','z2-release-reserve-10@0.1.0','z2-release-reserve-15@0.1.0')
CASES={f'z2-asymmetric-clock-{i:02d}@{VERSION}':dict(parent=parent,early=mode)
       for i,(parent,mode) in enumerate(product(LEADS,('cut','restore','large_cut')),1)}


def path(days,clocks,a,schedule,fee,scale,mode):
    close={t[1]:d for d,t in clocks.items()}
    marks={t:a['v7'][d] for t,d in close.items()}
    core=dict(CLOCK.changed(a['v7_existing'],days))
    extra=dict(CLOCK.changed(schedule,days))
    p=q=previous=1.
    targets={}
    for d,next_day in zip(days,days[1:]):
        # The established short-guard and extra open-guard signals keep their respective origins.
        if d not in core and d not in extra:
            continue
        old_core=p
        if d in core:
            p=1.-scale*(1.-core[d])
        q=extra.get(d,q)
        open_stamp,close_stamp=clocks[next_day]
        target=min(p,q)
        opening_target=(target<previous if mode=='cut' else target>previous if mode=='restore'
                        else target<previous and previous-target>=.16 if mode=='large_cut' else False)
        if d in extra:
            # Old next-open extra sleeve changes remain effective even when the core layer uses the close.
            marks[open_stamp]=a['v7_open'][next_day]
            targets[open_stamp]=target if opening_target else min(old_core,q)
        if d in core:
            stamp=open_stamp if opening_target else close_stamp
            if opening_target:
                marks[stamp]=a['v7_open'][next_day]
            targets[stamp]=target
        previous=target
    return CLOCK.overlay(marks,targets,close,fee)


def calculate(days,clocks,a,c,before,after,spec,mode):
    def replace_clock(days,clocks,a,schedule,fee,scale,late=False):
        assert not late
        return path(days,clocks,a,schedule,fee,scale,mode)
    globals_for_run={**opening.parent.evaluate.__globals__,'v7_curve':replace_clock}
    return FunctionType(opening.parent.evaluate.__code__,globals_for_run)(days,clocks,a,c,before,after,spec)


def run():
    parent=read_json(opening.parent.RUN/'results.json')
    hashes={}
    for folder in (opening.parent.RUN,opening.RUN,robust.RUN):
        r=read_json(folder/'results.json')
        hashes.update({folder/'protocol.json':r['protocol_sha256'],**{folder/n:h for n,h in r['artifacts_sha256'].items()}})
    Z1.verify_hashes(hashes)
    record,days,clocks,anchors,checked=opening.parent.P.anchors_from_sources()
    hashes.update(checked)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    schedules=read_json(opening.parent.release.breadth.RUN/'ledger.json')['schedule']
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(cutover=CLOCK.SEAM,limits=GOAL.LIMITS),
                  execution='V7 原收盘仓位调整中，仅提早减仓、仅提早恢复、或只提早大幅减仓分别测试。'
                            '原另一路开盘短保护、加密、成本、共同收盘和资金调拨保留。',
                  scoring='双成本原四项门槛。比较两个方向的时间敏感性，开盘为冻结估值。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       input_sha256=Z1.digest(opening.parent.P.RUN/'anchor_marks.json')))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        metrics,rows,orders={},{},{}
        for c,a in anchors.items():
            m,l,t={},{},{}
            m[BASE],l[BASE],t[BASE]=CLOCK.prior.CASH.evaluate(days,a['base_crypto'],a['v7'],Z1.FEES[c])
            assert isclose(m[BASE]['whole']['ending'],parent['metrics'][c][BASE]['whole']['ending'],rel_tol=1e-12)
            table=schedules[c]; before=table[opening.parent.release.CONTROL]
            for ref in LEADS:
                spec=opening.parent.CASES[ref]
                opts=opening.parent.release.CASES.get(spec['anchor'],dict(source=opening.parent.BREADTH,fraction=0.,fall=.10,rebound=.04))
                m[ref],l[ref],t[ref]=calculate(days,clocks,a,c,before,table[opts['source']],{**opts,**spec},'neither')
                assert isclose(m[ref]['whole']['ending'],parent['metrics'][c][ref]['whole']['ending'],rel_tol=1e-12)
            for n,s in CASES.items():
                spec=opening.parent.CASES[s['parent']]
                opts=opening.parent.release.CASES.get(spec['anchor'],dict(source=opening.parent.BREADTH,fraction=0.,fall=.10,rebound=.04))
                m[n],l[n],t[n]=calculate(days,clocks,a,c,before,table[opts['source']],{**opts,**spec},s['early'])
            metrics[c],rows[c],orders[c]=m,l,t
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passes=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        out=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passes,
                 protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 V7 减仓与恢复分开提早','',
               '原组合信号、迁仓、加密与成本不改，分开测试 V7 收盘风险动作的两个方向。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|']
        for n in (BASE,*LEADS,*CASES):
            a,b=(metrics[c][n] for c in ('main','stress'))
            t=[x['whole']['ending']/metrics[c][BASE]['whole']['ending']-1 for c,x in (('main',a),('stress',b))]
            lines.append(f"| {n} | {t[0]:+.3%}／{t[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                         f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} |")
        lines+=['',f'历史四项全通过 {len(passes)} 个。已见历史，V7 日期估值代理。','']
        atomic_write(RUN/'report.md',('\\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=rows,orders=orders))
        out['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',out)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
