"""Z3.01-06: eight-leg comparisons and controls for competing incremental risk."""
from pathlib import Path
import numpy as np
from tools.market import jm8_v11
from tools.data_center.storage import atomic_write
from . import z3_drift as drift
from .backtest_catalog import catalog_lock,read_json

pool,x,gate,engine,BASE=drift.pool,drift.x,drift.gate,drift.engine,drift.BASE
RUN=pool.RUN.with_name('z3-competition_20261219')
CASES={f'Z3.{m:02d}-{v}@0.1.0':(m,v/100) for m in range(1,7)
       for v in ((2.5,5,10) if m==5 else (10,20,30))}
MAIN='Z3.05-5@0.1.0'


def features(book,data):
    dates,_,_,signed,pnl,returns,_=data
    exposure=np.abs(signed).sum(axis=2)*np.repeat(book['shares'],4,axis=1)
    scores=np.zeros((len(dates),7,8))
    for i in range(60,len(dates)):
        past=pnl[i-60:i]
        recent=past[-20:]
        positive=np.maximum(past,0).sum(axis=0)
        negative=-np.minimum(past,0).sum(axis=0)
        payoff=(positive-negative)/np.maximum(positive+negative,1e-12)
        trend=np.tanh(recent.sum(axis=0)/np.maximum(np.linalg.norm(recent,axis=0),1e-12))
        downside=np.linalg.norm(np.minimum(past,0),axis=0)
        centered=past-past.mean(axis=0)
        standardized=centered/np.maximum(np.linalg.norm(centered,axis=0),1e-12)
        correlation=standardized.T@standardized
        np.fill_diagonal(correlation,0.)
        live=(exposure[i]>1e-9)&((abs(past)>1e-10).sum(axis=0)>=10)
        scores[i,5]=np.maximum(payoff,0)*np.maximum(trend,0)*live
        bull=bool(np.all(np.log1p(returns[i-20:i]).sum(axis=0)>0))
        for start in (0,4):
            idx=np.flatnonzero(live[start:start+4])+start
            if len(idx)<2:
                continue
            risk=downside[idx]
            weight=exposure[i,idx]
            low=1-2*risk/np.maximum(risk+risk.mean(),1e-12)
            overlap=-np.maximum(correlation[np.ix_(idx,idx)],0)@weight/weight.sum()
            for m,v in ((1,payoff[idx]),(2,trend[idx]),(3,low),(4,overlap),(6,trend[idx] if bull else low)):
                delta=v-np.average(v,weights=weight)
                scores[i,m,idx]=delta/max(1.,max(abs(delta)))
    return exposure,scores


def plan(exposure,scores,mode,depth,lag=1,proportional=False):
    tilt=np.zeros_like(exposure)
    if mode!=5:
        tilt[lag:]=scores[:-lag,mode]*depth
        return tilt
    last=0.
    for i in range(60,len(tilt)-lag):
        weights=exposure[i]
        score=scores[i,5]
        goal=min(depth,max(0.,.8-weights.sum()),last+.025)
        if score.sum()<=0 or goal<=0:
            last=0.
            continue
        interest=weights*score
        award=np.minimum(goal*interest/interest.sum(),.25*weights)
        last=award.sum()
        if proportional:
            tilt[i+lag]=last/weights.sum()
        else:
            tilt[i+lag]=award/np.maximum(weights,1e-12)
    # At execution only cancel or reduce the original quota if exposure has risen.
    for i in range(lag,len(tilt)):
        current=exposure[i]
        value=current@tilt[i]
        if value>0:
            tilt[i]*=min(1.,max(0.,.8-current.sum())/value,depth/value)
    return tilt


def events(dates,nav,base,tilt,mode):
    if mode==5:
        active=np.flatnonzero(np.any(tilt!=0,axis=1))
        spans=[(int(s[0]),int(s[-1])+1) for s in np.split(active,np.where(np.diff(active)>6)[0]+1) if len(s)]
    else:
        spans=[(i,min(i+126,len(nav))) for i in range(61,len(nav),126)]
    delta=np.diff(np.log(nav/base))
    return {dates[i]:(i,j,float(delta[i-1:j].sum())) for i,j in spans}


def stats(dates,nav,base):
    m=pool.metrics(dates,nav,base)
    m['duration']=int(np.diff(np.r_[np.flatnonzero(nav==np.maximum.accumulate(nav)),len(nav)]).max()-1)
    return m


def run():
    source=pool.source.RUN
    hashes=pool.shared.old.verified(source)
    books=read_json(source/'ledger.json')
    protocol=dict(strategy_id='z3-competition',strategy_version='0.1.0',baseline=BASE,variants=CASES,
        controls=['constant total gross','constant per leg','same timing proportional'],capital=x.Z1.SEED,costs=x.Z1.FEES,
        windows=['2021-10-06','2025-09-05','2026-07-29','2026-12-10'],
        parameters=dict(primary=MAIN,lookback=60,short=20,min_active=10,headroom=.8,step=.025,leg_cap=.25,
            support='主压两档总名义低于80%各824/822日，66/64段。70%与90%邻域主成本72/76段。BTC和HYPE仅50/176日在仓。',
            formulas='01(正收益总量减负收益绝对总量)/绝对总量，02近20日损益和除二范数取tanh，03下行二范数相对均值，04按同仓正相关乘当前名义连续折减，05正01乘正02按名义分摊额外上限，06两仓20日均涨用02否则03。'),
        execution='纽约共同日收盘锁定，下一共同收盘执行。01–04和06同仓按原名义居中后调整，05保留原仓只增量，执行时原仓优先压缩，额外上限每日上调2.5点。冻结原有保护、调拨及资本漂移，按合约净额扣增量费用，残差另测。',
        scoring='双成本较低Calmar，另两档为邻域。05连续段间隔不超过5空日合并，其他按126个收益块诊断。逐段撤销，两档延迟，平均总名义及逐腿匹配。预热60，504收益训练后每126重选，另做05专项，独立前瞻缺失。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False,blocks=[6,8]),
        data_visibility=dict(source=hashes,dependencies={p.name:x.Z1.digest(p) for p in (Path(__file__),Path(drift.__file__),Path(pool.__file__),Path(gate.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        tables,history,inputs,policies,daily={},{},{},{},{}
        for cost,book in books.items():
            data=inputs[cost]=pool.features(book)
            dates=data[0]
            base=np.array(book['base'])
            fee=x.Z1.FEES[cost]
            exposure,scores=features(book,data)
            original=exposure.sum(axis=1)
            np.testing.assert_allclose(original,pool.shared.prepare(read_json(pool.shared.SOURCE/'ledger.json')[cost],cost)[1]['gross'],atol=1e-8)
            zero=np.zeros_like(exposure)
            np.testing.assert_allclose(drift.replay(book,data,zero,fee)[0],base,rtol=1e-11)
            tables[cost]={BASE:dict(full=stats(dates,base,base),gross=float(original.mean()),native=engine.nav_stats(base[-95:],dates[-95:]))}
            history[cost],policies[cost],series={},{},[]
            for name,(mode,depth) in CASES.items():
                tilt=policies[cost][name]=plan(exposure,scores,mode,depth)
                nav,gross,turnover=drift.replay(book,data,tilt,fee)
                series.append(np.diff(nav)/nav[:-1])
                multiplier=gross.mean()/original.mean()
                flat=base[0]*np.r_[1.,np.cumprod(1+multiplier*np.diff(base)/base[:-1])]
                fixed=(tilt*exposure).sum(axis=0)/np.maximum(exposure.sum(axis=0),1e-12)
                per_leg,leg_gross,_=drift.replay(book,data,np.broadcast_to(fixed,tilt.shape),fee)
                assert abs(leg_gross.mean()-gross.mean())<1e-9
                alt=drift.replay(book,data,tilt,fee,True)[0]
                delayed=drift.replay(book,data,plan(exposure,scores,mode,depth,2),fee)[0]
                groups=events(dates,nav,base,tilt,mode)
                omitted={}
                for d,(i,j,_) in groups.items():
                    copy=tilt.copy()
                    copy[i:j]=0
                    dropped=drift.replay(book,data,copy,fee)[0]
                    omitted[d]=engine.nav_stats(dropped,dates)['calmar']
                amounts={d:v[2] for d,v in groups.items()}
                row=dict(full=stats(dates,nav,base),gross=float(gross.mean()),multiplier=float(multiplier),
                    matched=stats(dates,flat,base),per_leg=stats(dates,per_leg,base),delay=stats(dates,delayed,base),
                    residual=stats(dates,alt,base),turnover=float(turnover.sum()),fee_rate_sum=float(turnover.sum()*fee),
                    active=int(sum(np.any(tilt!=0,axis=1))),events=amounts,concentration=gate.concentration(amounts),omit=omitted,
                    native=engine.nav_stats(nav[-95:],dates[-95:]),windows={f'{n}-{end}':gate.windows(dates[60:],nav[60:],base[60:],n,end=='tail')
                        for n in (126,252) for end in ('head','tail')})
                if mode==5:
                    assert tilt.min()>=0 and max(gross-original)<=depth+1e-10
                    same=plan(exposure,scores,mode,depth,proportional=True)
                    same*=((gross-original)/np.maximum((same*exposure).sum(axis=1),1e-12))[:,None]
                    control,control_gross,_=drift.replay(book,data,same,fee)
                    np.testing.assert_allclose(control_gross,gross,atol=1e-9)
                    row['same_day']=stats(dates,control,base)
                    row['allocation']=(tilt*exposure).sum(axis=0).tolist()
                tables[cost][name]=row
                history[cost][name]=dict(nav=nav.tolist(),gross=gross.tolist(),tilts=tilt.tolist())
            daily[cost]=np.column_stack(series)[60:]
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        def better(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in tables.values())
        audit={}
        for i,(k,(m,d)) in enumerate(CASES.items()):
            neighbors=[better(o) for o,(a,b) in CASES.items() if a==m and d!=b]
            dsr={c:gate.dsr(v,i,len(CASES)) for c,v in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in tables.items()},dsr,pbo['8']['pbo'],neighbors,
                all(t[k]['full']['calmar']>max(t[k]['matched']['calmar'],t[k]['per_leg']['calmar']) for t in tables.values()),
                all(t[k]['delay']['calmar']>t[BASE]['full']['calmar'] for t in tables.values()),better(k),
                original_limits=all(t[k]['full']['relative']>=0 for t in tables.values()))
            audit[k].update(dsr=dsr,neighbors=neighbors)
        walk={}
        for family,options in [('all',list(CASES)),('05',[k for k in CASES if CASES[k][0]==5])]:
            picks={}
            for i in range(564,len(dates)-1,126):
                def score(k):
                    return min(engine.nav_stats(t[k]['nav'][60:i+1],dates[60:i+1])['calmar'] for t in history.values())
                picks[i]=max(options,key=score)
            walk[family]=dict(picks=picks)
            for c,book in books.items():
                chosen=policies[c][MAIN].copy()
                for i,k in picks.items():
                    chosen[i+1:i+127]=policies[c][k][i+1:i+127]
                selected=drift.replay(book,inputs[c],chosen,x.Z1.FEES[c])[0]
                walk[family][c]={k:engine.nav_stats(v[564:],dates[564:]) for k,v in [('selected',selected),('base',book['base'])]}
        lines=['# Z3.01–06 八腿分配 v0.1.0','','2021-10-06 至 2026-12-10，历史含代理。05数字为额外名义占权益上限，其余为倾斜强度。','',
            '|版本|成本|年化|最大回撤|≥10%次数|Calmar|等名义恒定Calmar|逐腿匹配Calmar|晚一日Calmar|平均名义|期末差|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,*CASES):
            for c,t in tables.items():
                a=t[k]
                m=a['full']
                lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{a.get('matched',m)['calmar']:.3f}|{a.get('per_leg',m)['calmar']:.3f}|{a.get('delay',m)['calmar']:.3f}|{a['gross']:.2%}|{m['relative']:+.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=history))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},
            results=tables,audit=audit,pbo=pbo,walk=walk))


if __name__=='__main__':
    run()
