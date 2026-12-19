"""Z3 research only: unified equity with sleeve and module risk adjustments."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z3_sleeves as source
from .backtest_catalog import catalog_lock, read_json

shared=source.shared
gate,engine,x,BASE=shared.gate,shared.engine,shared.x,shared.BASE
RUN=source.ROOT/'z3-pool_20261219'
FLAT='z3-common@0.1.0'
CASES={f'z3-{mode}-{depth}@0.1.0':(mode,depth/100)
       for mode in ('sleeves','crypto','v7','eight') for depth in (10,20,30)}


def features(panel):
    dates=panel['dates']
    signed=np.array(panel['signed'])
    pnl=np.array(panel['parts'])
    returns=np.array(panel['returns'])
    remainder=np.array(panel['remainder'])
    np.testing.assert_allclose(pnl.reshape(-1,2,4).sum(axis=2)+remainder,returns,atol=1e-12)
    dates_idx=[i for i,d in enumerate(dates) if i>=60 and d[:7]!=dates[i-1][:7]]
    tilt=np.zeros((len(dates),10))
    live=np.abs(signed).sum(axis=2)
    for i in dates_idx:
        sample=returns[i-60:i]
        cov=np.cov(sample.T)
        rc=np.maximum(cov.sum(axis=1),0.)
        if rc.sum()>0:
            tilt[i,:2]=1-2*rc/rc.sum()
        for j in (0,4):
            subset=slice(j,j+4)
            history=pnl[i-60:i,subset]
            component=np.maximum(np.cov(history.T).sum(axis=1),0.)
            valid=(np.std(history,axis=0)>1e-10)&(live[i,subset]>1e-10)
            if valid.sum()<2 or component[valid].sum()<=1e-10:
                continue
            relative=component[valid]*valid.sum()/component[valid].sum()
            score=(1-relative)/(1+relative)
            score-=np.average(score,weights=live[i,subset][valid])
            tilt[i,2+j+np.flatnonzero(valid)]=score/max(1.,max(abs(score)))
    return dates,dates_idx,tilt,signed,pnl,returns,remainder


def policy(data,mode,depth,lag=1,skip=None):
    dates,updates,tilt,*_=data
    factors=np.full((len(dates),10),.5)
    for i in updates:
        if i+lag>=len(dates) or i==skip:
            continue
        outer=.5*(1+depth*tilt[i,:2])
        legs=np.repeat(outer,4)
        for j,label in enumerate(('crypto','v7')):
            if mode in ('eight',label):
                k=2+j*4
                legs[j*4:j*4+4]*=1+depth*tilt[i,k:k+4]
        factors[i+lag]=np.r_[outer,legs]
    reset=np.zeros(len(dates),dtype=int)
    for i in updates:
        if i!=skip and i+lag<len(dates):
            reset[i+lag]=i+lag
    return factors[np.maximum.accumulate(reset)]


def replay(data,factors,fee,residual='cash'):
    dates,_,_,signed,pnl,returns,rem=data
    outer,legs=factors[:,:2],factors[:,2:]
    assets=np.einsum('ij,ijk->ik',legs,signed)
    gross=np.abs(assets).sum(axis=1)
    base=(outer[:-1]*returns).sum(axis=1)
    difference=legs[:-1]-np.repeat(outer[:-1],4,axis=1)
    if residual=='proportional':
        exposure=np.abs(signed[:-1]).sum(axis=2).reshape(-1,2,4)
        proportions=exposure/np.maximum(exposure.sum(axis=2,keepdims=True),1e-12)
        pnl=pnl+(proportions*rem[:,:,None]).reshape(-1,8)
    gain=base+(difference*pnl).sum(axis=1)
    # Underlying trades are paid in sleeve returns. Only incremental net resizing is charged.
    drift=legs[:-1]*(1+np.repeat(returns,4,axis=1))/(1+gain[:,None])
    delta=np.einsum('ij,ijk->ik',legs[1:]-drift,signed[1:])
    turnover=abs(delta).sum(axis=1)
    growth=(1+gain)*(1-fee*turnover)
    assert min(growth)>0 and min(gross)>=0
    return x.Z1.SEED*np.r_[1.,growth.cumprod()],gross,turnover


def metrics(dates,nav,ref):
    m=shared.tail.risk.metrics(nav,dates,ref)
    m['relative']=float(nav[-1]/ref[-1]-1)
    m['duration']=int(np.diff(np.r_[np.flatnonzero(nav==np.maximum.accumulate(nav)),len(nav)]).max()-1)
    return m


def run():
    hashes=shared.old.verified(source.RUN)
    parent=shared.old.verified(shared.SOURCE)
    protocol=dict(strategy_id='z3-pool',strategy_version='0.1.0',baseline=BASE,variants={FLAT:['sleeves',0],**CASES},
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=['2021-10-06','2025-09-05','2026-07-29','2026-12-10'],
        parameters=dict(primary=.2,lookback=60,precheck='连续风险系数，沿用实际已开腿，至少两腿有历史方差才在仓内倾斜。'),
        execution='统一权益，两仓初始系数各半。每月首个纽约共同收盘计算近60个已完成收益的正方差贡献，下一共同收盘换系数。两仓系数各半乘以1加幅度乘以1减两倍贡献占比。分腿取相对平均贡献r的(1-r)/(1+r)，按当时名义居中，绝对值最多1。每日日终合并同标的后对额外系数及漂移调整扣费。母仓内部成本及风险保护按原账本保留。无逐单和保证金验证。',
        scoring='按主压较低Calmar排序，邻域同架构另外两档；126收益块归因，逐月撤销，等平均名义和迟一日，504个收益后每126重选。历史含代理。残差按仓及按名义分摊分别检验。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False,blocks=[6,8]),
        data_visibility=dict(panel=hashes,original=parent,code=x.Z1.digest(Path(__file__)),gate=x.Z1.digest(Path(gate.__file__))))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        panels=read_json(source.RUN/'ledger.json')
        costs=x.Z1.FEES
        records,history,daily,inputs,policies={},{},{},{},{}
        for c,book in panels.items():
            data=inputs[c]=features(book)
            dates,updates,tilt,signed,pnl,returns,rem=data
            ref=np.array(book['base'])
            original=shared.prepare(read_json(shared.SOURCE/'ledger.json')[c],c)
            assert dates==original[0]
            np.testing.assert_allclose(ref,original[1]['nav'])
            np.testing.assert_allclose(np.abs(np.einsum('ij,ijk->ik',np.repeat(np.array(book['shares']),4,axis=1),signed)).sum(axis=1),original[1]['gross'],atol=1e-8)
            records[c]={BASE:dict(full=metrics(dates,ref,ref),gross=float(original[1]['gross'].mean()),
                                  native=engine.nav_stats(ref[-95:],dates[-95:]))}
            policies[c],history[c],series={},{},[]
            for name,(mode,depth) in {FLAT:('sleeves',0),**CASES}.items():
                coeff=policies[c][name]=policy(data,mode,depth)
                nav,gross,turnover=replay(data,coeff,costs[c])
                if name!=FLAT:
                    series.append(np.diff(nav)/nav[:-1])
                alternative=replay(data,coeff,costs[c],'proportional')[0]
                lagged=replay(data,policy(data,mode,depth,2),costs[c])[0]
                ratio=gross.mean()/original[1]['gross'].mean()
                flat=ref[0]*np.r_[1.,np.cumprod(1+ratio*np.diff(ref)/ref[:-1])]
                delta=np.diff(np.log(nav/ref))
                events={dates[i]:float(delta[i:i+126].sum()) for i in range(0,len(delta),126)}
                omitted={}
                for i in updates:
                    if i+1>=len(dates) or np.allclose(coeff[i],coeff[i+1]):
                        continue
                    path=replay(data,policy(data,mode,depth,skip=i),costs[c])[0]
                    omitted[dates[i]]=engine.nav_stats(path,dates)['calmar']
                split=dates.index('2025-09-05')
                records[c][name]=dict(full=metrics(dates,nav,ref),delay=metrics(dates,lagged,ref),
                    matched=metrics(dates,flat,ref),gross=float(gross.mean()),turnover=float(turnover.sum()),
                    fee_sum_rates=float(turnover.sum()*costs[c]),alternative=metrics(dates,alternative,ref),omit=omitted,
                    concentration=gate.concentration(events),native=engine.nav_stats(nav[-95:],dates[-95:]),
                    before=engine.nav_stats(nav[:split+1],dates[:split+1]),after=engine.nav_stats(nav[split:],dates[split:]),
                    windows={f'{n}-{end}':gate.windows(dates,nav,ref,n,end=='tail') for n in (126,252) for end in ('head','tail')})
                history[c][name]=dict(nav=nav.tolist(),gross=gross.tolist(),changes={dates[i+1]:coeff[i+1].tolist() for i in updates if i+1<len(dates)})
                print(c,name,round(records[c][name]['full']['calmar'],3),flush=True)
            daily[c]=np.column_stack(series)
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        picks={}
        for i in range(504,len(dates)-1,126):
            def score(k):
                return min(engine.nav_stats(h[k]['nav'][:i+1],dates[:i+1])['calmar'] for h in history.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for c,data in inputs.items():
            coeff=policies[c][FLAT].copy()
            chosen=FLAT
            for i in range(len(dates)-1):
                chosen=picks.get(i,chosen)
                coeff[i+1]=policies[c][chosen][i+1] if i in data[1] else coeff[i]
            path=replay(data,coeff,costs[c])[0]
            walk[c]={k:engine.nav_stats(v[504:],dates[504:]) for k,v in [('selected',path),('base',panels[c]['base'])]}
        def better(n):
            return all(t[n]['full']['calmar']>t[BASE]['full']['calmar'] for t in records.values())
        audit={}
        for i,(k,(mode,depth)) in enumerate(CASES.items()):
            neighbors=[better(o) for o,(m,d) in CASES.items() if m==mode and d!=depth]
            dsr={c:gate.dsr(panel,i,len(CASES)) for c,panel in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in records.items()},dsr,pbo['8']['pbo'],neighbors,
                all(t[k]['full']['calmar']>t[k]['matched']['calmar'] for t in records.values()),
                all(t[k]['delay']['calmar']>t[BASE]['full']['calmar'] for t in records.values()),better(k),
                original_limits=all(t[k]['full']['relative']>=0 for t in records.values()))
            audit[k].update(dsr=dsr,neighbors=neighbors)
        lines=['# Z3 统一资金池研究 v0.1.0','','2021-10-06 至 2026-12-10。按组合权益计，主压双成本。对照为 Z2 v1.3.0。','',
            '|版本|成本|年化|回撤|≥10%次数|Calmar|平均名义|上行捕获|原生段收益|相对终值|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for name in (BASE,FLAT,*CASES):
            for c,t in records.items():
                a=t[name]
                m=a['full']
                lines.append(f"|{name}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{a['gross']:.2%}|{m['capture']:.2%}|{a['native']['total']:.2%}|{m['relative']:+.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=history))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},
            results=records,audit=audit,pbo=pbo,walk=walk,picks=picks))


if __name__=='__main__':
    run()
