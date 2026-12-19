"""Execute confirmed V7 reserves at the next regular open rather than the close."""

from math import isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_breadth_release_reserve_calibration as parent, z2_release_reserve_hour_delay as hours
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-release-reserve-open-execution','0.1.0'
RUN=parent.RUN.parent/f'{ID}_20261205'
BASE,PH,Z1,GOAL=parent.BASE,parent.PH,parent.Z1,parent.GOAL
CLOCK=parent.CLOCK
NEW={f'z2-release-reserve-open-{i:02d}@{VERSION}':dict(**r,parent=n)
     for i,(n,r) in enumerate(parent.CASES.items(),1)}


def v7_open_path(days,clocks,a,schedule,fee,scale,late_quotes=None):
    close={t[1]:d for d,t in clocks.items()}
    marks={t:a['v7'][d] for t,d in close.items()}
    risk=dict(CLOCK.changed(a['v7_existing'],days))
    additional=dict(CLOCK.changed(schedule,days))
    s=t=1.
    target={}
    for d,nxt in zip(days,days[1:]):
        if d not in risk and d not in additional:
            continue
        if d in risk:
            s=1.-scale*(1.-risk[d])
        t=additional.get(d,t)
        op=clocks[nxt][0]
        if late_quotes is None:
            at=op
            marks[at]=a['v7_open'][nxt]
        elif nxt in late_quotes:
            at=op+PH.HOUR
            marks[at]=late_quotes[nxt]
        else:
            at=clocks[nxt][1]
        target[at]=min(s,t)
    return CLOCK.overlay(marks,target,close,fee)


def evaluate(days,clocks,a,c,before,after,spec,delay=False,v7_quotes=None):
    fraction=spec['fraction']
    synth=parent.release.fractional.parent
    q,_=synth.bounce_release(days,clocks,a['crypto_hour'],before[0],after[0],dict(fall=9.,rebound=9.))
    v,_=synth.bounce_release(days,clocks,a['crypto_hour'],before[0],after[0],spec)
    desired=parent.release.fractional.mix_targets(q,v,fraction)
    if delay:
        desired={t+PH.HOUR:w for t,w in desired.items()}
    close={t[1]:d for d,t in clocks.items()}
    marks={t:a['crypto'][d] for t,d in close.items()}
    for t in desired:
        i=(t-PH.CRYPTO_START)//PH.HOUR
        if 0<=i<len(a['crypto_hour']) and t not in marks:
            marks[t]=tuple(a['crypto_hour'][i])
    crypto,cfills=CLOCK.overlay(marks,desired,close,Z1.FEES[c])
    semi,vfills=v7_open_path(days,clocks,a,after[1],Z1.FEES[c],spec['v7_scale'],v7_quotes)
    m,l,t=CLOCK.prior.CASH.evaluate(days,crypto,semi,Z1.FEES[c])
    return m,l,dict(crypto=cfills,v7=vfills,outer=t)


def plan_for(n, schedule):
    spec=NEW[n]
    conf=parent.release.CASES.get(spec['anchor'],dict(source=parent.BREADTH,fraction=0.,fall=.10,rebound=.04))
    return schedule[parent.release.CONTROL],schedule[conf['source']],{**conf,**spec}


def run():
    prior=read_json(parent.RUN/'results.json')
    frozen_hours=read_json(hours.RUN/'results.json')
    hashes={parent.RUN/'protocol.json':prior['protocol_sha256'],hours.RUN/'protocol.json':frozen_hours['protocol_sha256'],
            **{parent.RUN/n:h for n,h in prior['artifacts_sha256'].items()},
            **{hours.RUN/n:h for n,h in frozen_hours['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    record,days,clocks,anchors,known=parent.P.anchors_from_sources()
    hashes.update(known); hashes[Path(__file__)]=Z1.digest(Path(__file__))
    schedules=read_json(parent.release.breadth.RUN/'ledger.json')['schedule']
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=NEW,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(cutover=CLOCK.SEAM,limits=GOAL.LIMITS),
                  execution='已观察日线确认的 V7 短保护，从下一共同收盘改为次日常规开盘估值。'
                            '同日额外保护优先采用更低目标。加密执行时钟、全部成本、资本与 HYPE 接管保持。',
                  scoring='目标四个双成本阈值。V7 开盘后一小时用冻结半小时或分钟标记；不能验证的盘中原成交日按收盘代理。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       input_sha256=Z1.digest(parent.P.RUN/'anchor_marks.json')))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        metrics,ledgers,orders={},{},{}
        for c,a in anchors.items():
            m,l,t={},{},{}
            m[BASE],l[BASE],t[BASE]=CLOCK.prior.CASH.evaluate(days,a['base_crypto'],a['v7'],Z1.FEES[c])
            base=prior['metrics'][c][BASE]
            assert isclose(m[BASE]['whole']['ending'],base['whole']['ending'],rel_tol=1e-12)
            assert (m[BASE]['episodes'],m[BASE]['deep_closes'])==(base['episodes'],base['deep_closes'])
            for n in NEW:
                before,added,spec=plan_for(n,schedules[c])
                m[n],l[n],t[n]=evaluate(days,clocks,a,c,before,added,spec)
            metrics[c],ledgers[c],orders[c]=m,l,t
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in NEW}
        passes=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passes,
                    protocol_sha256=Z1.digest(RUN/'protocol.json'))
        lines=['# Z2 已确认警报早开盘执行','',
               'V7 保持相同警报和保护规模，将动作从下一共同收盘移至下一常规开盘。'
               '加密、资本、迁仓和双成本保留。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|']
        for n in (BASE,*NEW):
            x,y=(metrics[c][n] for c in ('main','stress'))
            gain=[u['whole']['ending']/metrics[c][BASE]['whole']['ending']-1. for c,u in (('main',x),('stress',y))]
            lines.append(f"| {n} | {gain[0]:+.3%}／{gain[1]:+.3%} | {x['whole']['drawdown']:.3%}／{y['whole']['drawdown']:.3%} | "
                         f"{x['episodes']}／{y['episodes']} | {x['deep_closes']}／{y['deep_closes']} |")
        lines+=['',f'历史四项全门槛通过 {len(passes)} 个。V7 使用冻结开盘代理。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,orders=orders))
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
