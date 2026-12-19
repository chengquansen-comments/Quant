"""Research short reserves on pre-drawdown, portfolio-level sleeve concentration."""

from collections import deque
from itertools import product
from math import fsum,isclose,sqrt
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_incomplete_recovery_guard as parent, z2_drawdown_btc_rotation as rotation
from .backtest_catalog import catalog_lock,read_json

ID,VERSION='z2-preemptive-concentration','0.1.0'
RUN=parent.RUN.parent/f'{ID}_20261205'
CLOCK,BASE,PH,Z1,GOAL=parent.CLOCK,parent.BASE,parent.PH,parent.Z1,parent.GOAL
REF=CLOCK.REF
ANCHOR='z2-incomplete-recovery-16@0.1.0'
CASES={f'z2-pre-concentration-{i:02d}@{VERSION}':dict(nominal=nominal,risk=risk,size=size,hold=hold)
       for i,(nominal,risk,size,hold) in enumerate(product((.72,.85),('notional','split_vol'),(.10,.20),(2,4)),1)}


def schedule(rows,paths,anchor,spec):
    histories=[deque(maxlen=20),deque(maxlen=20)]
    high=0.
    expires=-1
    chosen=None
    previous_prices=None
    previous=False
    result=[{},{}]
    for i,row in enumerate(rows):
        d=row['date'];nav=row['equity']
        high=max(high,nav)
        depth=1.-nav/high
        marks=[a[d] for a in paths]
        share=[row['crypto_equity']/nav,row['v7_equity']/nav]
        nominal=[share[j]*marks[j][1] for j in (0,1)]
        if previous_prices is not None:
            for j in (0,1):
                histories[j].append(marks[j][0]/previous_prices[j]-1.)
        previous_prices=[m[0] for m in marks]
        j=max(range(2),key=nominal.__getitem__)
        split=0.
        if len(histories[j])==20:
            recent=list(histories[j])
            short=sqrt(fsum(x*x for x in recent[-5:])/5.)
            long=sqrt(fsum(x*x for x in recent[:-5])/15.)
            split=short/max(long,1e-12)
        hit=nominal[j]>=spec['nominal'] and depth<.035 and (spec['risk']=='notional' or split>=1.15)
        if chosen is None and hit and not previous:
            chosen=j;expires=i+spec['hold']
        if chosen is not None and (i>=expires or nominal[chosen]<.52):
            chosen=None
        previous=hit
        for j in (0,1):
            v=1.-spec['size']*(.5 if i+1==expires else 1.) if j==chosen else 1.
            result[j][d]=min(v,anchor[j].get(d,1.))
    return result


def anchors_from_sources():
    # Stage one stores the actual mark inputs once, so later clock/risk diagnostics can reuse them.
    cache=RUN/'anchor_marks.json'
    provided=RUN/'anchor_marks_binding.json'
    if cache.is_file() and provided.is_file():
        binding=read_json(provided)
        assert Z1.digest(cache)==binding['sha256']
        Z1.verify_hashes({Z1.REPO/p:h for p,h in binding['evidence'].items()})
        saved=read_json(cache)
        clocks={d:tuple(t) for d,t in saved['clocks'].items()}
        return saved['record'],saved['days'],clocks,saved['anchors'],{Z1.REPO/p:h for p,h in binding['evidence'].items()}
    record,days,clocks,anchors,evidence=CLOCK.anchor_inputs()
    RUN.mkdir(parents=True,exist_ok=True)
    jm8_v11.write_frozen(cache,dict(record=record,days=days,clocks=clocks,anchors=anchors))
    jm8_v11.write_frozen(provided,dict(sha256=Z1.digest(cache),evidence={p.relative_to(Z1.REPO).as_posix():h for p,h in evidence.items()}))
    return record,days,clocks,anchors,evidence


def run():
    old=read_json(parent.RUN/'results.json')
    rotation_result=read_json(rotation.RUN/'results.json')
    hashes={parent.RUN/'protocol.json':old['protocol_sha256'],rotation.RUN/'protocol.json':rotation_result['protocol_sha256'],
            **{parent.RUN/n:h for n,h in old['artifacts_sha256'].items()},
            **{rotation.RUN/n:h for n,h in rotation_result['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    record,days,clocks,anchors,saved=anchors_from_sources()
    hashes.update(saved)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    previous=read_json(parent.RUN/'ledger.json')['schedule']
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(anchor=ANCHOR,cutover=CLOCK.SEAM,limits=GOAL.LIMITS),
                  execution='用完成收盘后的实际名义权重，峰值附近某一袖套名义集中时暂留少量现金。'
                            '原弱势处理继续，两阶段共用；可加 5/15 日波动扩张确认。'
                            '加密后一个小时、V7 下次开盘估值代理，原现金保护、资本与调拨时点沿用。',
                  scoring='双成本四项硬门槛。加密再迟一小时、V7 更晚同日收盘仅为分开执行敏感性。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       input_sha256=Z1.digest(RUN/'anchor_marks.json')))
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个前置名义集中风险版本已冻结',flush=True)
        metrics,books,orders,schedules={},{},{},{}
        for c,a in anchors.items():
            m,l,t,s={},{},{},{}
            m[BASE],l[BASE],t[BASE]=CLOCK.prior.CASH.evaluate(days,a['base_crypto'],a['v7'],Z1.FEES[c])
            m[REF],l[REF],t[REF]=CLOCK.simulate(days,clocks,a,c,[{},{}])
            s[ANCHOR]=previous[c][ANCHOR]
            m[ANCHOR],l[ANCHOR],t[ANCHOR]=CLOCK.simulate(days,clocks,a,c,s[ANCHOR])
            for n in (BASE,ANCHOR):
                old_result=old['metrics'][c][n]
                assert isclose(m[n]['whole']['ending'],old_result['whole']['ending'],rel_tol=1e-12)
                assert (m[n]['episodes'],m[n]['deep_closes'])==(old_result['episodes'],old_result['deep_closes'])
            for n,spec in CASES.items():
                s[n]=schedule(l[REF],(a['crypto'],a['reference_v7']),s[ANCHOR],spec)
                m[n],l[n],t[n]=CLOCK.simulate(days,clocks,a,c,s[n])
            metrics[c],books[c],orders[c],schedules[c]=m,l,t,s
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passing=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        keep=[n for n,g in gates.items() if all(v['ending'] for v in g.values())]
        rank=lambda n:(sum(sum(x.values()) for x in gates[n].values()),min(1.-m[n]['deep_closes']/m[BASE]['deep_closes'] for m in metrics.values()))
        diagnostic={}
        for n in sorted(passing,key=rank,reverse=True) or [max(keep or list(CASES),key=rank)]:
            diagnostic[n]={}
            for c,a in anchors.items():
                m,l,_=CLOCK.simulate(days,clocks,a,c,schedules[c][n],crypto_lag=2,v7_late_close=True)
                diagnostic[n][c]=dict(metrics=m,ledger=l,gates=GOAL.risk_gates(m,metrics[c][BASE],c))
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passing,
                    diagnostic=diagnostic,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=books,orders=orders,schedule=schedules))
        lines=['# Z2 高点附近的名义集中度防守','',
               '以较大袖套名义过高作为先行预警，在没有进入深回撤时做短期保护。'
               '原组合连续窗口、两侧资金归位、HYPE 接管、已有保护与分资产成交代理不变。','',
               '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
               '|---|---:|---:|---:|---:|']
        for n in (BASE,ANCHOR,*CASES):
            a,b=(metrics[c][n] for c in ('main','stress'))
            ret=[x['whole']['ending']/metrics[c][BASE]['whole']['ending']-1 for c,x in (('main',a),('stress',b))]
            lines.append(f"| {n} | {ret[0]:+.3%}／{ret[1]:+.3%} | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                         f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} |")
        lines+=['',f'双成本历史全通过 {len(passing)} 个。已见历史。','']
        atomic_write(RUN/'report.md',('\n'.join(lines)).encode())
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md','anchor_marks.json','anchor_marks_binding.json')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
