"""Test a brief reserve when a partial recovery remains far from its prior peak."""

from hashlib import sha256
from itertools import product
from math import fsum,isclose
from pathlib import Path

from tools.data_center.storage import atomic_write,canonical
from tools.market import jm8_v11

from . import z2_second_pulse_neighborhood as prior
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-incomplete-recovery-guard','0.1.0'
RUN=prior.RUN.parent/f'{ID}_20261205'
PULSE,CLOCK=prior.parent,prior.parent.clock
BASE,PH,Z1,GOAL=CLOCK.BASE,CLOCK.PH,CLOCK.Z1,CLOCK.GOAL
ANCHOR='z2-pulse-near-18@0.1.0'
CASES={f'z2-incomplete-recovery-{i:02d}@{VERSION}':dict(min_depth=depth,retrace=retrace,reserve=reserve,hold=hold)
       for i,(depth,retrace,reserve,hold) in enumerate(product((.05,.06),(.15,.25),(.12,.20),(3,5)),1)}


def targets(rows,quotes,initial,spec):
    dates=[r['date'] for r in rows]
    original=[dict(x) for x in initial]
    out=[{},{}]
    high=low=0.
    until=-1
    used=prior_guard=False
    side=None
    contribution=[0.,0.]
    for i,row in enumerate(rows):
        day=row['date'];nav=row['equity']
        if nav>=high:
            high=low=nav;used=prior_guard=False;side=None;contribution=[0.,0.]
        else:
            low=min(low,nav)
            for j,key in enumerate(('crypto_equity','v7_equity')):
                p=quotes[j]
                contribution[j]+=rows[i-1][key]*(p[day][0]/p[dates[i-1]][0]-1.)
        depth=1.-nav/high
        if depth>=.10:
            used=True
        if side is not None and (i>=until or depth<.03):
            side=None
        early=any(x.get(day,1.)<1. for x in original)
        prior_guard=prior_guard or early
        recovery=(nav-low)/(high-low) if high>low else 0.
        if prior_guard and not used and not early and depth>=spec['min_depth'] and recovery>=spec['retrace']:
            losses=[max(0.,-x) for x in contribution]
            candidate=max(range(2),key=losses.__getitem__)
            name=('crypto_equity','v7_equity')[candidate]
            gross=quotes[candidate][day][1]*row[name]/nav
            if fsum(losses)>0. and losses[candidate]>=.65*fsum(losses) and gross>=.25:
                side=candidate;until=i+spec['hold'];used=True
        for j in range(2):
            value=1.-spec['reserve']*(.5 if i==until-1 else 1.) if side==j else 1.
            out[j][day]=min(original[j].get(day,1.),value)
    return out


def run():
    original=read_json(prior.RUN/'results.json')
    hashes={prior.RUN/'protocol.json':original['protocol_sha256'],**{prior.RUN/n:h for n,h in original['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    record,days,clocks,anchors,sources=CLOCK.anchor_inputs()
    hashes.update(sources)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    old=read_json(prior.RUN/'ledger.json')['schedule']
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(reference=ANCHOR,cutover=CLOCK.SEAM,limits=GOAL.LIMITS),
                  execution='原首警报后，从已见谷底反弹但仍保有显著回撤时，由从前高至当日亏损贡献占多数的侧短暂保护。'
                            '同一前高最多再新增一次，不在越过10%后开始，恢复时分步解除。'
                            '加密后一个小时，V7 下次开盘估值代理，原 18 号风险日历仍继续。',
                  scoring='同一四个双成本验收门槛。更晚的成交时间为单独敏感性，不能替代 V7 小时证据。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       input_sha256=sha256(canonical(anchors)).hexdigest()))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个未充分恢复预警版本已冻结',flush=True)
        metrics,ledgers,orders,signals={},{},{},{}
        for c,a in anchors.items():
            m,l,t,s={},{},{},{}
            m[BASE],l[BASE],t[BASE]=CLOCK.prior.CASH.evaluate(days,a['base_crypto'],a['v7'],Z1.FEES[c])
            m[CLOCK.REF],l[CLOCK.REF],t[CLOCK.REF]=CLOCK.simulate(days,clocks,a,c,[{},{}])
            s[ANCHOR]=old[c][ANCHOR]
            m[ANCHOR],l[ANCHOR],t[ANCHOR]=CLOCK.simulate(days,clocks,a,c,s[ANCHOR])
            for n in (BASE,CLOCK.REF,ANCHOR):
                ref=original['metrics'][c][n]
                assert isclose(m[n]['whole']['ending'],ref['whole']['ending'],rel_tol=1e-12)
                assert (m[n]['episodes'],m[n]['deep_closes'])==(ref['episodes'],ref['deep_closes'])
            for n,spec in CASES.items():
                s[n]=targets(l[CLOCK.REF],(a['crypto'],a['reference_v7']),s[ANCHOR],spec)
                m[n],l[n],t[n]=CLOCK.simulate(days,clocks,a,c,s[n])
            metrics[c],ledgers[c],orders[c],signals[c]=m,l,t,s
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passes=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        keep=[n for n,g in gates.items() if all(v['ending'] for v in g.values())]
        rank=lambda n:(sum(sum(x.values()) for x in gates[n].values()),min(1.-m[n]['deep_closes']/m[BASE]['deep_closes'] for m in metrics.values()))
        diagnostic={}
        for n in sorted(passes,key=rank,reverse=True) or [max(keep or list(CASES),key=rank)]:
            diagnostic[n]={}
            for c,a in anchors.items():
                m,l,_=CLOCK.simulate(days,clocks,a,c,signals[c][n],crypto_lag=2,v7_late_close=True)
                diagnostic[n][c]=dict(metrics=m,closing_proxy=l,gates=GOAL.risk_gates(m,metrics[c][BASE],c))
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passes,
                    diagnostic=diagnostic,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,orders=orders,schedule=signals))
        lines=['# Z2 未充分恢复的二次短保护','',
               '两段沿用同一保护。在首轮减仓后只要已确认反弹但组合仍深于目标回撤、且亏损集中，可再保护一次。'
               '使用同一封存期末、两侧资本、成本、调拨和分资产成交代理。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|']
        for n in (BASE,ANCHOR,*CASES):
            m,x=(metrics[c][n] for c in ('main','stress'))
            ret=[v['whole']['ending']/metrics[c][BASE]['whole']['ending']-1 for c,v in (('main',m),('stress',x))]
            lines.append(f"| {n} | {ret[0]:+.3%}／{ret[1]:+.3%} | {m['whole']['drawdown']:.3%}／{x['whole']['drawdown']:.3%} | "
                         f"{m['episodes']}／{x['episodes']} | {m['deep_closes']}／{x['deep_closes']} |")
        lines+=['',f'历史四项通过 {len(passes)} 个。均为已见历史。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
