"""Release the additional concentration reserve after a verified hourly rebound."""

from itertools import product
from math import isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_concentration_persistence as extension
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-concentration-bounce-release','0.1.0'
RUN=extension.RUN.parent/f'{ID}_20261205'
P=extension.parent
CLOCK,BASE,PH,Z1,GOAL=P.CLOCK,P.BASE,P.PH,P.Z1,P.GOAL
CONTROL=extension.ANCHOR
FAMILIES=('z2-concentration-hold-03@0.1.0','z2-concentration-hold-06@0.1.0')
CASES={f'z2-concentration-release-{i:02d}@{VERSION}':dict(source=source,fall=fall,rebound=up)
       for i,(source,fall,up) in enumerate(product(FAMILIES,(.06,.10,.15),(.04,.07)),1)}
H=PH.HOUR


def bounce_release(days,clock,hourly,base,added,case,lag=1):
    first=PH.CRYPTO_START
    at_close={t[1]:d for d,t in clock.items()}
    # Detect on completed hourly marks only. Preserve both the original warning and fee clock.
    events={}
    for d,v in CLOCK.changed(base,days):
        events.setdefault(clock[d][1]+H,{})['base']=v
    starts={t+H:added.get(d,1.)<base.get(d,1.) for t,d in at_close.items()}
    for d,v in CLOCK.changed(added,days):
        events.setdefault(clock[d][1]+H,{})['added']=v
    lifts={}
    for t,d in at_close.items():
        if not starts[t+H]:
            continue
        i=(t-first)//H
        if i<24 or i+6>=len(hourly):
            continue
        before=hourly[i-24][0]; observed=hourly[i][0]
        if observed/before-1. > -case['fall']:
            continue
        low=observed
        for j in range(i+1,i+7):
            value=hourly[j][0];low=min(low,value)
            if value/low-1.>=case['rebound']:
                known=first+j*H
                fill=known+lag*H
                if fill<first+len(hourly)*H:
                    events.setdefault(fill,{})['release']=True
                    lifts[fill]=dict(date=d,signal_time=known,fill_time=fill,fall=observed/before-1.,rebound=value/low-1.)
                break
    desired={}
    current_base=current_added=1.;freeze=False
    for t in sorted(events):
        e=events[t]
        current_base=e.get('base',current_base)
        if t in starts and not starts[t]:
            freeze=False
        elif 'added' in e and e['added']>=current_base:
            freeze=False
        current_added=e.get('added',current_added)
        if e.get('release'):
            freeze=True
        desired[t]=current_base if freeze else min(current_base,current_added)
    return desired,lifts


def calculate(days,clocks,a,c,base,added,case,semi,lag=1):
    known={t[1]:d for d,t in clocks.items()}
    quotes={t:a['crypto'][d] for t,d in known.items()}
    target,triggers=bounce_release(days,clocks,a['crypto_hour'],base[0],added[0],case,lag)
    for t in target:
        i=(t-PH.CRYPTO_START)//H
        if 0<=i<len(a['crypto_hour']) and t not in quotes:
            quotes[t]=tuple(a['crypto_hour'][i])
    crypto,fills=CLOCK.overlay(quotes,target,known,Z1.FEES[c])
    m,l,t=CLOCK.prior.CASH.evaluate(days,crypto,semi,Z1.FEES[c])
    return m,l,dict(crypto=fills,outer=t,releases=list(triggers.values()))


def semi_path(days,clocks,a,c,reference_trades):
    at_close={t[1]:d for d,t in clocks.items()}
    marks={t:a['v7'][d] for t,d in at_close.items()}
    opens={t[0]:d for d,t in clocks.items()}
    for row in reference_trades:
        t=row['timestamp']
        if t not in marks:
            marks[t]=a['v7_open'][opens[t]]
    return CLOCK.overlay(marks,{x['timestamp']:x['target'] for x in reference_trades},at_close,Z1.FEES[c])[0]


def run():
    original=read_json(extension.RUN/'results.json')
    hashes={extension.RUN/'protocol.json':original['protocol_sha256'],
            **{extension.RUN/n:h for n,h in original['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    record,days,clocks,anchors,saved=P.anchors_from_sources()
    hashes.update(saved)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    previous=read_json(extension.RUN/'ledger.json')
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,
                  capital=record['seed'],windows=(PH.OUTER_START,PH.OUTER_END),
                  costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(reference=CONTROL,cutover=CLOCK.SEAM,limits=GOAL.LIMITS),
                  execution='仅解除额外集中保护。当收盘跌幅过线，随后六个完整小时内再次从已见低点反弹达到阈值，'
                            '其后一个小时恢复至原防守目标。原 V7、原核心保护、接管和调拨不变。',
                  scoring='双成本原四门槛；加密额外延后一小时另列，V7 仍是原成交代理。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       input_sha256=Z1.digest(P.RUN/'anchor_marks.json')))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个反弹解除版本已冻结',flush=True)
        metrics,ledgers,orders,market={},{},{},{}
        family=(BASE,CONTROL,*FAMILIES)
        for c,a in anchors.items():
            m,l,o,s={},{},{},{}
            for n in family:
                m[n],l[n]=original['metrics'][c][n],previous['regular'][c][n]
            for n,spec in CASES.items():
                family_name=spec['source']
                if family_name not in s:
                    s[family_name]=semi_path(days,clocks,a,c,previous['orders'][c][family_name]['v7'])
                    check,_,_=calculate(days,clocks,a,c,previous['schedule'][c][CONTROL],
                                        previous['schedule'][c][family_name],dict(fall=9.,rebound=9.),s[family_name])
                    existing=m[family_name]
                    assert isclose(check['whole']['ending'],existing['whole']['ending'],rel_tol=1e-12)
                    assert (check['episodes'],check['deep_closes'])==(existing['episodes'],existing['deep_closes'])
                m[n],l[n],o[n]=calculate(days,clocks,a,c,previous['schedule'][c][CONTROL],
                                         previous['schedule'][c][family_name],spec,s[family_name])
            metrics[c],ledgers[c],orders[c],market[c]=m,l,o,s
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passed=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        keep=[n for n,g in gates.items() if all(v['ending'] for v in g.values())]
        rank=lambda n:(sum(sum(x.values()) for x in gates[n].values()),min(1.-m[n]['deep_closes']/m[BASE]['deep_closes'] for m in metrics.values()))
        checks={}
        for n in sorted(passed,key=rank,reverse=True) or [max(keep or list(CASES),key=rank)]:
            spec=CASES[n];family_name=spec['source']
            checks[n]={}
            for c,a in anchors.items():
                m,l,_=calculate(days,clocks,a,c,previous['schedule'][c][CONTROL],
                                previous['schedule'][c][family_name],spec,market[c][family_name],2)
                checks[n][c]=dict(metrics=m,ledger=l,gates=GOAL.risk_gates(m,metrics[c][BASE],c))
        r=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passed,
               diagnostic=checks,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,orders=orders))
        lines=['# Z2 急跌后反弹解除额外集中保护','',
               '保留跌前保护与已冻结 V7。额外加密集中保护只在先见到大跌、再见到真实小时标记反弹后解除，'
               '恢复到原防守允许名义。组合接管、资金口径与成本未变。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 | 释放 主／压 |',
               '|---|---:|---:|---:|---:|---:|']
        for n in (*family,*CASES):
            a,b=(metrics[c][n] for c in ('main','stress'))
            gain=[x['whole']['ending']/metrics[c][BASE]['whole']['ending']-1. for c,x in (('main',a),('stress',b))]
            count='／'.join(str(len(orders[c][n]['releases'])) for c in ('main','stress')) if n in CASES else '—'
            lines.append(f"| {n} | {gain[0]:+.3%}／{gain[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                         f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} | {count} |")
        lines+=['',f'历史全门槛通过 {len(passed)} 个。均为已见历史。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        r['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',r)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
