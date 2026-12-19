"""Test partial hourly recovery on candidates with genuine breadth confirmation."""

from itertools import product
from math import isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_breadth_filtered_concentration as breadth, z2_fractional_bounce_release as fractional
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-breadth-rebound-release','0.1.0'
RUN=breadth.RUN.parent/f'{ID}_20261205'
BASE,PH,Z1,GOAL=breadth.BASE,breadth.PH,breadth.Z1,breadth.GOAL
CONTROL=breadth.CONTROL
SOURCES=('z2-breadth-extension-07@0.1.0','z2-breadth-extension-08@0.1.0')
CASES={f'z2-breadth-release-{i:02d}@{VERSION}':dict(source=source,fraction=fraction,fall=.10,rebound=.04)
       for i,(source,fraction) in enumerate(product(SOURCES,(.125,.25,.375,.50,.625,.75,1.)),1)}


def run():
    parent=read_json(breadth.RUN/'results.json')
    neighbours=read_json(fractional.RUN/'results.json')
    hashes={breadth.RUN/'protocol.json':parent['protocol_sha256'],fractional.RUN/'protocol.json':neighbours['protocol_sha256'],
            **{breadth.RUN/n:h for n,h in parent['artifacts_sha256'].items()},
            **{fractional.RUN/n:h for n,h in neighbours['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    record,days,clocks,anchors,saved=breadth.P.anchors_from_sources()
    hashes.update(saved)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    data=read_json(breadth.RUN/'ledger.json')
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(anchor=CONTROL,cutover=breadth.CLOCK.SEAM,limits=GOAL.LIMITS),
                  execution='保留原弱势确认的跌前保护，仅当大跌后观察到小时反弹才解除一部分额外集中风险保护。'
                            '不改 V7 信号、全段资本、外层检查与双成本。',
                  scoring='双成本原四项共同收盘门槛。报告调拨路径与保护结果；V7 沿用冻结代理。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       input_sha256=Z1.digest(breadth.P.RUN/'anchor_marks.json')))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        metrics,ledgers,orders,release_days={},{},{},{}
        for c,a in anchors.items():
            m,l,o,d={},{},{},{}
            for n in (BASE,CONTROL,*SOURCES):
                m[n],l[n]=parent['metrics'][c][n],data['regular'][c][n]
            before=data['schedule'][c][CONTROL][0]
            cached={}
            for n,spec in CASES.items():
                source=spec['source']; after=data['schedule'][c][source][0]
                if source not in cached:
                    semi=fractional.parent.semi_path(days,clocks,a,c,data['orders'][c][source]['v7'])
                    unchanged,_=fractional.parent.bounce_release(days,clocks,a['crypto_hour'],before,after,dict(fall=9.,rebound=9.))
                    release,events=fractional.parent.bounce_release(days,clocks,a['crypto_hour'],before,after,spec)
                    baseline,_,_=fractional.evaluate(days,clocks,a,c,unchanged,release,0.,semi)
                    assert isclose(baseline['whole']['ending'],m[source]['whole']['ending'],rel_tol=1e-12)
                    assert (baseline['episodes'],baseline['deep_closes'])==(m[source]['episodes'],m[source]['deep_closes'])
                    cached[source]=unchanged,release,semi,events
                q,r,semi,events=cached[source]
                m[n],l[n],o[n]=fractional.evaluate(days,clocks,a,c,q,r,spec['fraction'],semi)
                d[n]=list(events.values())
            metrics[c],ledgers[c],orders[c],release_days[c]=m,l,o,d
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passes=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passes,
                    release_days=release_days,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 确认弱势后的小时反弹恢复','',
               '07 号已压低回撤次数但收益略低。本轮保留原跌前防守，仅按成本与原归位口径测试部分恢复。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|']
        for n in (BASE,CONTROL,*SOURCES,*CASES):
            a,b=(metrics[c][n] for c in ('main','stress'))
            gains=[x['whole']['ending']/metrics[c][BASE]['whole']['ending']-1 for c,x in (('main',a),('stress',b))]
            lines.append(f'| {n} | {gains[0]:+.3%}／{gains[1]:+.3%} | {a["whole"]["drawdown"]:.3%}／{b["whole"]["drawdown"]:.3%} | '
                         f'{a["episodes"]}／{b["episodes"]} | {a["deep_closes"]}／{b["deep_closes"]} |')
        lines+=['',f'历史全门槛通过 {len(passes)} 个。已见历史。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,orders=orders))
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
