"""One early reserve per drawdown, using the sleeves' separate execution clocks."""

from hashlib import sha256
from itertools import product
from math import fsum, isclose
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_concentrated_drawdown_guard as prior
from .backtest_catalog import catalog_lock, read_json
from .z1_risk_budget_study import fund

ID, VERSION = 'z2-drawdown-execution-clock', '0.1.0'
RUN=prior.RUN.parent/f'{ID}_20261205'
PH,BASE,SEAM,GOAL,Z1=prior.PH,prior.BASE,prior.SEAM,prior.GOAL,prior.Z1
REF=prior.REFERENCE
AUDIT=prior.RUN.parent/'z1-independent-falsification_20261129T131809_284244Z'
CASES={f'z2-clock-guard-{i:02d}@{VERSION}':dict(trigger=trigger,loss_days=length,reserve=reserve,hold=hold)
       for i,(trigger,length,reserve,hold) in enumerate(product((.03,.045),(1,3),(.10,.18),(2,4)),1)}


def anchor_inputs():
    prev=prior.parent
    record,sealed,btc,contexts,plans,_,evidence=prev.prepare()
    source=read_json(AUDIT/'results.json')
    hashes={AUDIT/'protocol.json':source['protocol_sha256'],
            AUDIT/'v7_input_export.json':source['artifacts_sha256']['v7_input_export.json']}
    Z1.verify_hashes(hashes)
    evidence.update(hashes)
    prices=read_json(AUDIT/'v7_input_export.json')
    days=sorted(sealed['closes'])
    calendar=PH.F.schedule(days[0],days[-1])
    clocks={d:calendar[d] for d in days}
    assert all(clocks[d][1]==sealed['closes'][d] for d in days)
    control=prev.weighted.CASES[prev.ANCHOR]
    anchors={}
    for cost,ctx in contexts.items():
        cfg,c,slip,pre_env,pre_market,market,opts,closes,archive,build,_=ctx
        joined=PH.stitch({n:plans[cost][n] for n in (BASE,REF)},pre_env,pre_market,cfg,market,opts,build(),closes,archive,c,slip,Z1.FEES[c])
        v7=sealed['v7'][c]
        crypto=joined[REF]['marks']
        raw_v7={r['date']:r for r in prices[c]['book']['ledger']}
        assert all(tuple(v7[d])==(raw_v7[d]['nav'],raw_v7[d]['gross_close']) for d in days)
        _,screen,_=prior.CASH.evaluate(days,crypto,v7,Z1.FEES[c])
        share={r['date']:r['v7_equity']/r['equity'] for r in screen}
        scaled={d:(v,g*share.get(d,0.)/control['threshold']) for d,(v,g) in v7.items()}
        state=prev.weighted.study.rules(days,crypto,scaled,btc,control)[1]
        adjusted,_=prior.CASH.overlay(days,v7,state,Z1.FEES[c])
        anchors[c]=dict(crypto=crypto,v7=v7,v7_open={d:(raw_v7[d]['before_open'],raw_v7[d]['gross_open_before']) for d in days},
                        base_crypto=joined[BASE]['marks'],crypto_hour=joined[REF]['hourly'].tolist(),
                        v7_existing=state,reference_v7=adjusted)
    return record,days,clocks,anchors,evidence


def schedule(ledger,prices,case):
    days=[r['date'] for r in ledger]
    checks=[{},{}]
    high=0.
    used=False
    side=None
    until=tier=0
    for i,row in enumerate(ledger):
        d=row['date']; total=row['equity']
        if total>=high:
            high=total; used=False; side=None
        depth=1.-total/high
        if depth>=.10:
            used=True
        if side is not None and (i>=until or depth<case['trigger']/2):
            side=None
        losses=[]
        for j,k in enumerate(('crypto_equity','v7_equity')):
            p=prices[j]
            losses.append(max(0.,-fsum(ledger[u-1][k]*(p[days[u]][0]/p[days[u-1]][0]-1.)
                                       for u in range(max(1,i-case['loss_days']+1),i+1))))
        pick=max(range(2),key=losses.__getitem__)
        gross=prices[pick][d][1]*row[('crypto_equity','v7_equity')[pick]]/total
        weak=(i>0 and prices[pick][d][0]<prices[pick][days[i-1]][0] and losses[pick]>0.
              and losses[pick]>=.65*fsum(losses) and gross>=.25)
        if not used and weak and depth>=case['trigger']:
            used=True; side=pick; until=i+case['hold']; tier=1
        if side==pick and weak and depth>=.075:
            tier=2
        for j in range(2):
            checks[j][d]=1.-case['reserve']*tier/2. if j==side else 1.
    return checks


def changed(schedule,days):
    last=1.
    for d in days:
        if schedule.get(d,1.)!=last:
            last=schedule.get(d,1.)
            yield d,last


def overlay(marks,desired,at_close,fee):
    units,idle,old=1.,0.,1.
    output,fills={},[]
    for t,(price,gross) in sorted(marks.items()):
        invested=units*price
        if t in desired and desired[t]!=old:
            invested,idle,notional,cost=fund(invested,idle,desired[t],gross,fee)
            units=invested/price
            old=desired[t]
            fills.append(dict(timestamp=t, target=old, fee=cost, notional=notional))
        if t in at_close:
            nav=invested+idle
            output[at_close[t]]=nav,invested/nav*gross
    return output,fills


def simulate(days,clocks,anchor,c,schedules,crypto_lag=1,v7_late_close=False):
    known={t[1]:d for d,t in clocks.items()}
    first=PH.CRYPTO_START
    crypto_mark={t:anchor['crypto'][d] for t,d in known.items()}
    adjustments={}
    for d,value in changed(schedules[0],days):
        t=clocks[d][1]+crypto_lag*PH.HOUR
        i=(t-first)//PH.HOUR
        if 0<=i<len(anchor['crypto_hour']):
            if t not in known:
                crypto_mark[t]=tuple(anchor['crypto_hour'][i])
            adjustments[t]=value
    crypto,cfills=overlay(crypto_mark,adjustments,known,Z1.FEES[c])
    semi_mark={t:anchor['v7'][d] for t,d in known.items()}
    next_days={d:days[i+1] for i,d in enumerate(days[:-1])}
    extra={}
    for d,amount in changed(schedules[1],days):
        if d in next_days:
            day=next_days[d]
            time=clocks[day][1] if v7_late_close else clocks[day][0]
            if not v7_late_close:
                semi_mark[time]=anchor['v7_open'][day]
            extra[time]=amount
    original={clocks[next_days[d]][1]:value for d,value in changed(anchor['v7_existing'],days) if d in next_days}
    desired={}; old_extra=old_anchor=1.
    for stamp in sorted(set(original)|set(extra)):
        old_extra=extra.get(stamp,old_extra)
        old_anchor=original.get(stamp,old_anchor)
        desired[stamp]=min(old_extra,old_anchor)
    semi,vfills=overlay(semi_mark,desired,known,Z1.FEES[c])
    m,l,t=prior.CASH.evaluate(days,crypto,semi,Z1.FEES[c])
    return m,l,dict(crypto=cfills,v7=vfills,outer=t)


def render(result):
    m=result['metrics']
    lines=['# Z2 回撤阶段首警报与分资产成交时钟','',
           '同一前高到收复只开启一次短保护，只在首次进入 10% 之前且亏损集中时启动。'
           '加密采用信号后的实际小时净值标记，V7 使用原冻结次日开盘估值代理，原 V7 保护继续按原收盘时钟处理。','',
           '| 版本 | 期末对基准 主／压 | MaxDD 主／压 | ≥10% 次数 主／压 | ≥10% 收盘 主／压 |',
           '|---|---:|---:|---:|---:|']
    for n in (BASE,REF,*CASES):
        a,b=(m[c][n] for c in ('main','stress'))
        gain=[100*(x['whole']['ending']/m[c][BASE]['whole']['ending']-1) for c,x in (('main',a),('stress',b))]
        lines.append(f"| {n} | {gain[0]:+.3f}%／{gain[1]:+.3f}% | {a['whole']['drawdown']:.3%}／{b['whole']['drawdown']:.3%} | "
                     f"{a['episodes']}／{b['episodes']} | {a['deep_closes']}／{b['deep_closes']} |")
    lines+=['',f"历史四项全通过 {len(result['history_pass'])} 个。已见历史。V7 晚执行分支只用更晚同日收盘代理。",'']
    atomic_write(RUN/'report.md',('\n'.join(lines)).encode())


def run():
    parent=read_json(prior.parent.RUN/'results.json')
    experiment=read_json(prior.RUN/'results.json')
    hashes={prior.RUN/'protocol.json':experiment['protocol_sha256'],**{prior.RUN/n:h for n,h in experiment['artifacts_sha256'].items()}}
    Z1.verify_hashes(hashes)
    record,days,clock,anchors,saved=anchor_inputs()
    hashes.update(saved)
    hashes[Path(__file__)]=Z1.digest(Path(__file__))
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,capital=record['seed'],
                  windows=(PH.OUTER_START,PH.OUTER_END),costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                  parameters=dict(reference=REF,cutover=SEAM,limits=GOAL.LIMITS,dominant_loss_share=.65,single_episode=True),
                  execution='共同收盘观察，仅保护一次。加密用下一可观测小时标记，V7 用下一常规开盘前仓位的冻结估值。额外名义费用单独计。',
                  scoring='沿用四项双成本门槛。第二小时或 V7 同日更晚收盘另列；V7 为执行代理。',
                  data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()},
                                       input_sha256=sha256(canonical(anchors)).hexdigest()))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(f'{len(CASES)} 个首警报与时钟版本已冻结',flush=True)
        metrics,ledgers,orders,schedules={},{},{},{}
        for c,a in anchors.items():
            m,l,f,s={},{},{},{}
            m[BASE],l[BASE],f[BASE]=prior.CASH.evaluate(days,a['base_crypto'],a['v7'],Z1.FEES[c])
            m[REF],l[REF],f[REF]=simulate(days,clock,a,c,[{},{}])
            for n in (BASE,REF):
                r=parent['metrics'][c][n]
                assert isclose(m[n]['whole']['ending'],r['whole']['ending'],rel_tol=1e-12)
                assert m[n]['episodes']==r['episodes'] and m[n]['deep_closes']==r['deep_closes']
            for n,spec in CASES.items():
                s[n]=schedule(l[REF],(a['crypto'],a['reference_v7']),spec)
                m[n],l[n],f[n]=simulate(days,clock,a,c,s[n])
            metrics[c],ledgers[c],orders[c],schedules[c]=m,l,f,s
        gates={n:{c:GOAL.risk_gates(m[n],m[BASE],c) for c,m in metrics.items()} for n in CASES}
        passed=[n for n,g in gates.items() if all(all(v.values()) for v in g.values())]
        keeps=[n for n,g in gates.items() if all(x['ending'] for x in g.values())]
        def score(n):
            return sum(sum(x.values()) for x in gates[n].values()),min(1.-m[n]['deep_closes']/m[BASE]['deep_closes'] for m in metrics.values())
        diagnostics={}
        for n in passed or [max(keeps or list(CASES),key=score)]:
            diagnostics[n]={}
            for c,a in anchors.items():
                mode,rows,_=simulate(days,clock,a,c,schedules[c][n],crypto_lag=2,v7_late_close=True)
                diagnostics[n][c]=dict(metrics=mode,gates=GOAL.risk_gates(mode,metrics[c][BASE],c),ledger=rows)
        result=dict(strategy_id=ID,strategy_version=VERSION,metrics=metrics,gates=gates,history_pass=passed,
                    diagnostic=diagnostics,protocol_sha256=Z1.digest(RUN/'protocol.json'))
        jm8_v11.write_frozen(RUN/'ledger.json',dict(regular=ledgers,orders=orders,schedule=schedules))
        render(result)
        result['artifacts_sha256']={n:Z1.digest(RUN/n) for n in ('ledger.json','report.md')}
        jm8_v11.write_frozen(RUN/'results.json',result)
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
