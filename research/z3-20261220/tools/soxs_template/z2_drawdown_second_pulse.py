"""Re-arm a short drawdown guard only after a substantive partial recovery."""

from hashlib import sha256
from itertools import product
from math import fsum,isclose
from pathlib import Path

from tools.data_center.storage import atomic_write,canonical
from tools.market import jm8_v11

from . import z2_drawdown_execution_clock as clock
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-drawdown-second-pulse','0.1.0'
RUN=clock.RUN.parent/f'{ID}_20261205'
BASE,REF,PH,Z1,GOAL=clock.BASE,clock.REF,clock.PH,clock.Z1,clock.GOAL
ANCHOR='z2-clock-guard-09@0.1.0'
CASES={f'z2-second-pulse-{i:02d}@{VERSION}':dict(early=early,retrace=retrace,local_drop=drop,reserve=reserve)
       for i,(early,retrace,drop,reserve) in enumerate(product((False,True),(.35,.55),(.015,.025),(.10,.18)),1)}


def schedule(ledger,prices,case):
    days=[r['date'] for r in ledger]
    output=[{},{}]
    high=0.
    pulses=0
    side=None
    until=tier=0
    recovery_low=0.
    local_high=None
    amount=0.
    for i,row in enumerate(ledger):
        day=row['date']; equity=row['equity']
        if equity>=high:
            high=equity;pulses=0;side=None;recovery_low=equity;local_high=None
        depth=1.-equity/high
        if depth>=.10:
            pulses=2
            local_high=None
        if side is not None and (i>=until or depth<.0225):
            side=None
        if pulses==1 and side is None:
            recovery_low=min(recovery_low,equity)
            span=high-recovery_low
            if local_high is None and span>0. and equity-recovery_low>=case['retrace']*span:
                local_high=equity
            elif local_high is not None:
                local_high=max(local_high,equity)
        loss=[]
        for j,k in enumerate(('crypto_equity','v7_equity')):
            marks=prices[j]
            loss.append(max(0.,-fsum(ledger[u-1][k]*(marks[days[u]][0]/marks[days[u-1]][0]-1.)
                                      for u in range(max(1,i),i+1))))
        largest=max(range(2),key=loss.__getitem__)
        gross=prices[largest][day][1]*row[('crypto_equity','v7_equity')[largest]]/equity
        eligible=loss[largest]>0 and loss[largest]>=.65*fsum(loss) and gross>=.25
        entry=.03 if case['early'] and largest==0 else .045
        if eligible and not pulses and depth>=entry:
            pulses=1; side=largest; until=i+2; tier=1; amount=.10; recovery_low=equity
        if eligible and pulses==1 and side is None and local_high is not None and equity/local_high-1.<=-case['local_drop']:
            pulses=2; side=largest; until=i+3; tier=1; amount=case['reserve']
        if side is not None and side==largest and eligible and depth>=.075:
            tier=2
        for j in range(2):
            output[j][day]=1.-amount*tier/2. if side==j else 1.
    return output


def run():
    history=read_json(clock.RUN/'results.json')
    names={clock.RUN/'protocol.json':history['protocol_sha256'],**{clock.RUN/n:h for n,h in history['artifacts_sha256'].items()}}
    Z1.verify_hashes(names)
    record,days,clocks,anchors,sources=clock.anchor_inputs()
    names.update(sources)
    names[Path(__file__)]=Z1.digest(Path(__file__))
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(anchor=ANCHOR,cutover=clock.SEAM,limits=GOAL.LIMITS),
                  execution='沿用首警报与原成交时钟。首段结束后，只有从已见谷底反弹超过指定比例，'
                            '且随后再次下跌并由同一时点的某一侧主导，才允许额外三日短保护。整个前高区间最多两次。',
                  scoring='原四项双成本硬门槛。加密另列第二小时，半导体用更晚同日收盘代理。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in names.items()},
                                       input_sha256=sha256(canonical(anchors)).hexdigest()))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个二次警报版本已冻结',flush=True)
        metric,books,orders,schedules={},{},{},{}
        for c,a in anchors.items():
            m,l,t,s={},{},{},{}
            m[BASE],l[BASE],t[BASE]=clock.prior.CASH.evaluate(days,a['base_crypto'],a['v7'],Z1.FEES[c])
            m[REF],l[REF],t[REF]=clock.simulate(days,clocks,a,c,[{},{}])
            s[ANCHOR]=clock.schedule(l[REF],(a['crypto'],a['reference_v7']),clock.CASES[ANCHOR])
            m[ANCHOR],l[ANCHOR],t[ANCHOR]=clock.simulate(days,clocks,a,c,s[ANCHOR])
            for n in (BASE,REF,ANCHOR):
                v=history['metrics'][c][n]
                assert isclose(m[n]['whole']['ending'],v['whole']['ending'],rel_tol=1e-12)
                assert (m[n]['episodes'],m[n]['deep_closes'])==(v['episodes'],v['deep_closes'])
            for n,spec in CASES.items():
                s[n]=schedule(l[REF],(a['crypto'],a['reference_v7']),spec)
                m[n],l[n],t[n]=clock.simulate(days,clocks,a,c,s[n])
            metric[c],books[c],orders[c],schedules[c]=m,l,t,s
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metric.items()} for n in CASES}
        passes=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        keep=[n for n,g in gates.items() if all(v['ending'] for v in g.values())]
        rank=lambda n:(sum(sum(x.values()) for x in gates[n].values()),min(1.-m[n]['deep_closes']/m[BASE]['deep_closes'] for m in metric.values()))
        diagnostics={}
        for n in sorted(passes,key=rank,reverse=True) or [max(keep or list(CASES),key=rank)]:
            diagnostics[n]={}
            for c,anchor in anchors.items():
                m,l,_=clock.simulate(days,clocks,anchor,c,schedules[c][n],crypto_lag=2,v7_late_close=True)
                diagnostics[n][c]=dict(metrics=m,ledger=l,gates=GOAL.risk_gates(m,metric[c][BASE],c))
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metric,gates=gates,history_pass=passes,
                    diagnostic=diagnostics,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=books,orders=orders,schedule=schedules))
        lines=['# Z2 有恢复确认的第二次警报','',
               '在首轮短保护后观察实际反弹幅度。只有反弹后再次下跌且风险集中才允许第二次保护。'
               '沿用同一冻结组合、期末、定期调拨、三腿四腿接管及分资产成交代理。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|']
        for n in (BASE,REF,ANCHOR,*CASES):
            a,b=(metric[c][n] for c in ('main','stress'))
            gain=[x['whole']['ending']/metric[c][BASE]['whole']['ending']-1 for c,x in (('main',a),('stress',b))]
            lines.append(f"| {n} | {gain[0]:+.3%}／{gain[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                         f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} |")
        lines+=['',f'双成本历史全门槛通过 {len(passes)} 个。全部历史已见。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
