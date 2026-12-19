"""Z2 outer allocation parameter surface and paired moving-block simulation."""
from dataclasses import replace
from datetime import date
from itertools import product
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_capital_restarts as prior
from .backtest_catalog import catalog_lock,read_json

x,engine,gate,BASE=prior.x,prior.engine,prior.gate,prior.BASE
SOURCE=prior.ramp.parent.RUN
RUN=SOURCE.with_name('z2-surface-bootstrap_20261219')
GRID={(BASE if (n,b,u)==(252,25,65) else f'z2-surface-{n}-{b}-{u}@0.1.0'):(n,b,u)
      for n,b,u in product((180,252,320),(15,25,35),(55,65,75))}
BLOCKS=(5,20,60,126)
FIXED='z2-alloc-fixed50-b25@0.1.0'
HOLD='z2-initial-hold@0.1.0'
START=321
SEED=20261219


def replay(days,marks,fee,start=START):
    prices,gross=marks[:,:,0],marks[:,:,1]
    vol={n:engine.vol_weights(prices,n,0.,1.) for n in (180,252,320)}
    dates=days[start:]
    reviews=engine.clocks(days)
    targets={k:np.clip(vol[n],1-u/100,u/100) for k,(n,b,u) in GRID.items()}
    targets[FIXED]=np.full(len(days),.5)
    targets[HOLD]=targets[BASE]
    def simulate(k,lag=1,skip=(),selection=None):
        band=1. if k==HOLD else GRID.get(k,(252,25,65))[1]/100
        rule=replace(x.Z1.RULE,band=band)
        return engine.outer(days,prices,gross,rule,start=start,fee_rate=fee,seed=x.Z1.SEED,
                            vol=targets[k],delay=lag,skip=skip,reviews=reviews,detail=True)
    ref=simulate(BASE)
    nav=ref['nav']
    results,curves={},{}
    for k in targets:
        sim=simulate(k)
        v=sim['nav']
        curves[k]=v
        relative=np.diff(np.log(v/nav))
        factor=sim['gross'].mean()/ref['gross'].mean()
        flat=nav[0]*np.r_[1.,np.cumprod(1+factor*(nav[1:]/nav[:-1]-1))]
        events={dates[i]:float(relative[i:i+126].sum()) for i in range(0,len(relative),126)}
        results[k]=dict(full=prior.ramp.summarize(sim,dates,nav),delay=engine.stats(simulate(k,2),dates),
            matched=engine.nav_stats(flat,dates),trades=sim['trades'],concentration=gate.concentration(events),
            omit={d:engine.stats(simulate(k,skip=(d,)),dates)['calmar'] for _,d,_,_ in sim['trades']},
            windows={f'{w}-{end}':gate.windows(dates,v,nav,w,end=='tail') for w in (126,252) for end in ('head','tail')})
    return results,curves,targets


def batch(returns,gross,checks,years,fee):
    # Each row is an independent return path. Index i denotes the close after i returns.
    def weight(i):
        a,b=returns[:,i-252:i,:].std(axis=1,ddof=1).T
        a,b=np.maximum(a,1e-6),np.maximum(b,1e-6)
        return np.clip(b/(a+b),.35,.65)
    w=weight(START-1)
    a=np.stack([w,np.full_like(w,.5),w])
    b=1-a
    peak=np.ones_like(a)
    dd=np.zeros_like(a)
    counts=np.zeros_like(a)
    review=set(checks)
    pending=None
    for i in range(START+1,returns.shape[1]+1):
        a*=1+returns[:,i-1,0]
        b*=1+returns[:,i-1,1]
        total=a+b
        if pending is not None:
            goal,active=pending
            # Solve the same proportional transaction-cost balance as engine.settle.
            ga,gb=gross[:,i-1,:].T
            direction=np.sign(total*goal-a)
            cost=np.abs(total*goal-a)*(ga+gb)/(1+fee*direction*(ga*goal-gb*(1-goal)))*fee
            new=total-cost
            a=np.where(active,new*goal,a)
            b=np.where(active,new*(1-goal),b)
            counts+=active
            total=a+b
            pending=None
        peak=np.maximum(peak,total)
        dd=np.maximum(dd,1-total/peak)
        if i in review:
            desired=weight(i)
            goal=np.stack([desired,np.full_like(w,.5),w])
            active=np.abs(a/total-goal)>.25+1e-12
            active[2]=False
            pending=goal,active
    cagr=total**(1/years)-1
    return np.stack([cagr,dd,cagr/dd,counts,total],axis=2)


def bootstrap(days,marks,fee,block,reference):
    prices=marks[:,:,0]
    ret=prices[1:]/prices[:-1]-1
    gross=marks[1:,:,1]
    checks=[i for i,row in enumerate(engine.clocks(days)) if i>START and '2month' in row]
    years=(date.fromisoformat(days[-1])-date.fromisoformat(days[START])).days/365.25
    test=batch(ret[None,:,:],gross[None,:,:],checks,years,fee)
    for i,k in enumerate((BASE,FIXED,HOLD)):
        m=reference[k]['full']
        np.testing.assert_allclose(test[i,0],[m['cagr'],m['drawdown'],m['calmar'],m['trades'],m['ending']/x.Z1.SEED],rtol=1e-10)
    rng=np.random.default_rng(SEED+block)
    paths=[]
    for _ in range(20):
        starts=rng.integers(0,len(ret)-block+1,size=(500,(len(ret)+block-1)//block))
        index=(starts[:,:,None]+np.arange(block)).reshape(500,-1)[:,:len(ret)]
        paths.append(batch(ret[index],gross[index],checks,years,fee))
    sample=np.concatenate(paths,axis=1)
    assert sample.shape==(3,10000,5) and np.isfinite(sample).all()
    out={}
    for i,k in enumerate((BASE,FIXED,HOLD)):
        distribution=np.percentile(sample[i],[2.5,50,90,95,97.5],axis=0)
        out[k]=dict(percentiles=distribution.tolist())
        if i:
            delta=sample[0]-sample[i]
            out[k].update(calmar_win=float(np.mean(delta[:,2]>1e-10)),return_win=float(np.mean(delta[:,0]>1e-10)),
                joint=float(np.mean((delta[:,0]>=0)&(delta[:,1]<0))),calmar_diff=np.percentile(delta[:,2],[2.5,50,97.5]).tolist())
    return out


def walk(days,books,curves,targets):
    dates=days[START:]
    picks={}
    for i in range(504,len(dates)-1,126):
        def score(k):
            return min(engine.nav_stats(t[k][:i+1],dates[:i+1])['calmar'] for t in curves.values())
        picks[i]=max(GRID,key=score)
    result={}
    for c,book in books.items():
        prices=np.array(book['marks'])[START:]
        a=x.Z1.SEED*targets[c][BASE][START-1]
        b=x.Z1.SEED-a
        nav=[a+b]
        pending=None
        current=BASE
        for i,d in enumerate(dates[1:],1):
            a*=prices[i,0,0]/prices[i-1,0,0]
            b*=prices[i,1,0]/prices[i-1,1,0]
            if pending is not None:
                a,b,_,_=engine.settle((a,b),(pending,1-pending),prices[i,:,1],x.Z1.FEES[c])
                pending=None
            current=picks.get(i,current)
            if d[:7]!=dates[i-1][:7] and int(d[5:7])%2:
                goal=targets[c][current][START+i]
                if abs(a/(a+b)-goal)>GRID[current][1]/100+1e-12:
                    pending=goal
            nav.append(a+b)
        result[c]={k:engine.nav_stats(v[504:],dates[504:]) for k,v in [('selected',nav),('base',curves[c][BASE])]}
    return dict(selection=picks,metrics=result)


def run():
    hashes=prior.verified(SOURCE)
    books=read_json(SOURCE/'ledger.json')
    days=books['main']['sessions']
    assert days==books['stress']['sessions']
    protocol=dict(strategy_id='z2-surface-bootstrap',strategy_version='0.1.0',baseline=BASE,variants=GRID,
        controls=[FIXED,HOLD],capital=x.Z1.SEED,costs=x.Z1.FEES,windows=[days[START],days[-1]],
        parameters=dict(blocks=BLOCKS,paths=10000,seed=SEED,grid_axes=['配对收益数','偏离百分点','加密上限百分比，下限对称'],
            precheck='上轮原账31次检查，15、25、35点以上各12、5、2次，35点只覆盖2025和2026，硬门槛仅作正式参数敏感性诊断。',
            percentiles=[2.5,50,90,95,97.5],columns=['CAGR','MDD','Calmar','transfers','wealth_multiple']),
        execution='前收预热，奇数月首个纽约共同收盘严格超带，下一共同收盘扣费执行。联合抽取两仓日收益和当日总名义，等概率抽连续非循环块并截断。保留原交易日历。每条路径重新预热、复利和调拨。',
        scoring='以双成本较低Calmar排序。轴向相邻一档。首尾非重叠窗口、126日贡献、逐次撤销、同敞口、额外延迟、504收益训练后每126收益重选。模拟仅比较正式版、五五目标同门槛和同初始比例不调拨。牛熊状态以前收两仓各63个共同收益的累计正负分类。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False,blocks=[6,8]),
        data_visibility=dict(hashes=hashes,source=SOURCE.name,code=x.Z1.digest(Path(__file__)),dependencies={p.name:x.Z1.digest(p)
            for p in (Path(engine.__file__),Path(gate.__file__),Path(prior.ramp.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        tables,curves,targets,daily,mc,regimes={},{},{},{},{},{}
        for c,book in books.items():
            marks=np.array(book['marks'])
            fee=x.Z1.FEES[c]
            old=days.index(book['dates'][0])
            check=engine.outer(days,marks[:,:,0],marks[:,:,1],x.Z1.RULE,start=old,seed=x.Z1.SEED,
                vol=prior.ramp.parent.prev.targets(marks[:,:,0])['vol252'],fee_rate=fee)
            np.testing.assert_allclose(check['nav'],book['base'],rtol=1e-11)
            tables[c],curves[c],targets[c]=replay(days,marks,fee)
            daily[c]=np.column_stack([np.diff(curves[c][k])/curves[c][k][:-1] for k in GRID])
            signs=marks[START:-1,:,0]>marks[START-63:-64,:,0]
            regimes[c]={}
            for a,b in product((False,True),repeat=2):
                mask=(signs[:,0]==a)&(signs[:,1]==b)
                regimes[c][str((a,b))]=dict(count=int(mask.sum()),mean={k:float(np.mean(np.diff(np.log(curves[c][k]))[mask])) for k in (BASE,FIXED,HOLD)})
            mc[c]={}
            for block in BLOCKS:
                mc[c][block]=bootstrap(days,marks,fee,block,tables[c])
                print(c,block,mc[c][block][FIXED]['calmar_win'],flush=True)
        pbo={str(n):gate.audit.pbo(daily,n,list(GRID)) for n in (6,8)}
        checks={}
        def improves(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in tables.values())
        for i,(k,params) in enumerate(GRID.items()):
            neighbors=[n for n,u in GRID.items() if sum(v!=w for v,w in zip(params,u))==1 and
                all(abs(v-w)<=maxdiff for v,w,maxdiff in zip(params,u,(72,10,10)))]
            dsr={c:gate.dsr(panel,i,len(GRID)) for c,panel in daily.items()}
            checks[k]=dict(neighbors=neighbors,dsr=dsr)
            if k!=BASE:
                checks[k].update(gate.decide({c:t[k]['windows'] for c,t in tables.items()},dsr,pbo['8']['pbo'],
                    [improves(n) for n in neighbors],all(t[k]['full']['calmar']>t[k]['matched']['calmar'] for t in tables.values()),
                    all(t[k]['delay']['calmar']>t[BASE]['full']['calmar'] for t in tables.values()),improves(k),
                    original_limits=all(t[k]['full']['relative']>=0 for t in tables.values())))
        lines=['# Z2 联合参数和分块模拟 v0.1.0','',f'{days[START]} 至 {days[-1]}。含代理。每档一万条两仓配对路径，胜率指正式版 Calmar 严格超过对照。','',
            '|成本|块长度|相对五五胜率|相对不调拨胜率|正式年化中位数|回撤中位数|回撤P95|','|---|---:|---:|---:|---:|---:|---:|']
        for c,series in mc.items():
            for n,row in series.items():
                q=row[BASE]['percentiles']
                lines.append(f"|{c}|{n}|{row[FIXED]['calmar_win']:.2%}|{row[HOLD]['calmar_win']:.2%}|{q[1][0]:.2%}|{q[1][1]:.2%}|{q[3][1]:.2%}|")
        lines+=['','|版本|成本|年化|回撤|Calmar|调拨|延迟Calmar|同敞口Calmar|','|---|---|---:|---:|---:|---:|---:|---:|']
        for k in (*GRID,FIXED,HOLD):
            for c,t in tables.items():
                row=t[k]
                m=row['full']
                lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|{m['trades']}|{row['delay']['calmar']:.3f}|{row['matched']['calmar']:.3f}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={'report.md':x.Z1.digest(RUN/'report.md')},
            results=tables,bootstrap=mc,audit=checks,pbo=pbo,walk=walk(days,books,curves,targets),regimes=regimes))


if __name__=='__main__':
    run()
