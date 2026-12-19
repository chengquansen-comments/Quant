"""Paired review of Z3.07-09 forecast stress limits."""
from datetime import date,timedelta
from pathlib import Path
import numpy as np
from tools.market import jm8_v11
from tools.data_center.storage import atomic_write
from . import z3_dynamic_cap as dyn
from . import z1_execution_capacity_audit as capacity
from .backtest_catalog import catalog_lock,read_json

x,z,gate,engine,BASE,FIX=dyn.x,dyn.z,dyn.gate,dyn.engine,dyn.BASE,dyn.FIX
ROOT=z.pool.source.ROOT
RUN=ROOT/'z3-pretrade_20261219'
INPUT=ROOT/'z3-pretrade-inputs_20261219'
CASES={f'Z3.07-t{v}@0.1.0':(7,v,0) for v in (10,20,30)}
CASES.update({f'Z3.{m:02d}-p{v}@0.1.0':(m,30 if m==9 else 0,v) for m in (8,9) for v in (60,70,80)})
MAIN='Z3.09-p70@0.1.0'
SHOCK=np.array(dyn.prior.SHOCKS['joint'])


def charge(w):
    return -w@SHOCK+.1*abs(w*(1+SHOCK)).sum(axis=1)


def intentions(book,c,old,tail):
    dates=book['dates']
    clocks=x.PH.F.schedule(dates[0],dates[-1])
    targets=read_json(INPUT/f'{c}.json')
    planned=np.zeros((len(dates),7))
    for i,d in enumerate(dates):
        cutoff=d if clocks[d][1]>=x.r.closes(d) else (date.fromisoformat(d)-timedelta(days=1)).isoformat()
        assert x.r.closes(cutoff)<=clocks[d][1]
        planned[i,:4]=[targets[cutoff].get(s,0)*book['shares'][i][0] for s in z.pool.source.CRYPTO]
    market=old['market']|tail['market']
    rows={v['date']:v for v in old['book']['ledger']+tail['book']}
    seeds,_,_=capacity.infer_seeds(old,'2026-07-29','2026-11-18')
    count=0
    for o in old['orders']+tail['orders']:
        d=o['signal_date']
        if d not in clocks or not o['stages']:
            continue
        first=o['stages'][0]
        if first['phase']!='pre' or first['from_minute']!=clocks[d][1]:
            continue
        i=dates.index(d)
        slot=capacity.LAYOUT.index((o['leg'],o['gauge']))
        unit=market[d]['units'][slot]*rows[d]['units']
        if o['leg']=='short':
            unit/=seeds[o['gauge']]
        s=o['asset']
        px=market[d]['close_signed_notional'][s]/market[d]['close_signed_quantity'][s]
        planned[i,z.pool.source.ASSETS.index(s)]+=first['quantity']*unit*px/rows[d]['nav']*book['shares'][i][1]
        count+=1
    print(c,'V7 pre',count,flush=True)
    return planned


def prepare(book,c,planned,depth,lag):
    data,exp,scores,signed,fee=dyn.load(book,c)
    tilt=z.plan(exp,scores,2,depth/100,lag)
    tilt[:,4:]=0
    nav,gross,turn=z.drift.replay(book,data,tilt,fee)
    weights=np.einsum('ij,ijk->ik',1+tilt,signed)
    proposed=weights.copy()
    proposed[:,:4]=planned[:,:4]*(1+scores[:,2,:4]*depth/100)
    proposed[:,4:]+=planned[:,4:]
    # Do not rely on an unconfirmed reduction to create more room.
    forecast=np.maximum(charge(proposed),charge(weights))
    return nav,gross,turn,weights,charge(weights),forecast


def limits(risk,cap,lag=1):
    m=np.full(len(risk),1.05)
    if cap:
        goal=np.minimum(1.05,cap/100/np.maximum(risk,1e-9))
        for i in range(lag,len(m)):
            m[i]=min(goal[i-lag],m[i-1]+.05)
    return m


def replay(context,fee,m):
    nav,gross,turn,w,risk,_=context
    path,extra=dyn.prior.scale(nav,gross,fee,m)
    return path,w*m[:,None],m,extra+turn*m[1:],risk


def run():
    folders=(z.pool.source.RUN,dyn.RUN,dyn.prior.RUN)
    hashes={p.name:z.pool.shared.old.verified(p) for p in folders}
    original=read_json(dyn.RUN/'results.json')
    books=read_json(z.pool.source.RUN/'ledger.json')
    old,tail=z.pool.source.OLD,z.pool.source.TAIL
    sources=[Path(__file__),Path(dyn.__file__),Path(dyn.prior.__file__),old,tail,*[INPUT/f'{c}.json' for c in books]]
    protocol=dict(strategy_id='z3-pretrade',strategy_version='0.1.0',baseline=BASE,variants=CASES,
        controls=[FIX,'matched','trend_matched'],capital=x.Z1.SEED,costs=x.Z1.FEES,windows=['2021-10-06','2026-07-29','2026-12-10'],
        parameters=dict(primary=MAIN,shocks=dyn.prior.SHOCKS,margin=.1,restore=.05,base=1.05,blocks=[5,20,60,126],samples=10000,
            support='此前主成本60/70/80点压力以上54/30/6日，10/10/4段，80点仅2025年。连续压缩不按单点清仓。'),
        execution='纽约共同收盘决策，下一共同收盘生效。07加密趋势与恒定倍数，08以现有仓位压力约束倍数，09取当前及拟执行压力较高者。拟执行用已完成UTC20加密目标、当期资金份额、已有V7与可核验pre首段净意图。保留V7未决条件及早期代理限制。上限为预算除以压力，立即限制，恢复每天最多5点。',
        scoring='双成本较低Calmar，组内另两档，126收益块撤销，保护段隔五日合并。预热60后504训练，每126重选；配对等名义对照。历史和重排均为已见诊断。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False,blocks=[6,8]),
        data_visibility=dict(hashes=hashes,inputs={str(p.relative_to(x.Z1.REPO)):x.Z1.digest(p) for p in sources}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        prior=read_json(old)
        suffix=read_json(tail)['scenario']
        results,history,daily,boot={},{},{},{}
        for c,book in books.items():
            dates=book['dates']
            fee=x.Z1.FEES[c]
            base=np.array(book['base'])
            planned=intentions(book,c,prior[c],suffix[c])
            ctx={(v,lag):prepare(book,c,planned,v,lag) for v in (0,10,20,30) for lag in (1,2)}
            ref=ctx[0,1]
            sims={BASE:replay(ref,fee,np.ones(len(base))),FIX:replay(ref,fee,np.full(len(base),1.05))}
            np.testing.assert_allclose(sims[BASE][0],base,rtol=1e-10)
            results[c]={k:dyn.metrics(dates,s,base,fee) for k,s in sims.items()}
            history[c]={}
            panel=[]
            for key,(mode,depth,cap) in CASES.items():
                core=ctx[depth,1]
                risk=core[5 if mode==9 else 4]
                m=limits(risk,cap)
                sim=replay(core,fee,m)
                nav=sim[0]
                a=dyn.metrics(dates,sim,base,fee)
                if cap:
                    assert max(m[1:]*risk[:-1])<=cap/100+1e-10
                a['actual_excess_days']=int(sum(m*core[4]>cap/100+1e-10)) if cap else None
                a['limited_days']=int(sum(m<1.05-1e-10))
                for label,other in [('matched',ref),('trend_matched',core)]:
                    mult=a['average']/other[1].mean()
                    control=replay(other,fee,np.full(len(base),mult))
                    a[label]=dyn.metrics(dates,control,base,fee)
                    assert abs(a[label]['average']-a['average'])<1e-10
                    if key==MAIN:
                        sims[label]=control
                slow=ctx[depth,2]
                a['delay']=dyn.metrics(dates,replay(slow,fee,limits(slow[5 if mode==9 else 4],cap,2)),base,fee)
                a['windows']={f'{n}-{end}':gate.windows(dates[60:],nav[60:],base[60:],n,end=='tail')
                              for n in (126,252) for end in ('head','tail')}
                delta=np.diff(np.log(nav/base))
                blocks={dates[i]:float(delta[i:i+126].sum()) for i in range(0,len(delta),126)}
                a['concentration']=gate.concentration(blocks)
                a['omit']={}
                for i in range(0,len(delta),126):
                    returns=np.diff(nav)/nav[:-1]
                    returns[i:i+126]=(np.diff(base)/base[:-1])[i:i+126]
                    a['omit'][dates[i]]=engine.nav_stats(np.r_[1.,np.cumprod(1+returns)],dates)['calmar']
                a['remove_cap']={}
                active=np.flatnonzero(m<1.05-1e-10)
                for part in np.split(active,np.where(np.diff(active)>6)[0]+1):
                    if len(part):
                        test=m.copy()
                        test[part]=1.05
                        a['remove_cap'][dates[part[0]]]=engine.nav_stats(replay(core,fee,test)[0],dates)['calmar']
                panel.append(np.diff(nav)/nav[:-1])
                results[c][key]=a
                history[c][key]=dict(nav=nav.tolist(),multiple=m.tolist(),forecast=risk.tolist(),actual=(m*core[4]).tolist())
                if key in (MAIN,'Z3.08-p70@0.1.0','Z3.07-t30@0.1.0'):
                    sims[key]=sim
            for k,legacy in [(BASE,BASE),(FIX,FIX),('Z3.07-t30@0.1.0','trend105')]:
                np.testing.assert_allclose(results[c][k]['full']['ending'],original['results'][c][legacy]['full']['ending'],rtol=1e-10)
            daily[c]=np.column_stack(panel)[60:]
            boot[c]=dyn.prior.bootstrap({k:v[0] for k,v in sims.items() if k!=BASE},base)
            print(c,'verified',flush=True)
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        picks={}
        for i in range(564,len(dates)-1,126):
            def score(k):
                return min(engine.nav_stats(t[k]['nav'][60:i+1],dates[60:i+1])['calmar'] for t in history.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for c,t in history.items():
            ret=np.zeros(len(dates)-1)
            for i,k in picks.items():
                nav=np.array(t[k]['nav'])
                ret[i+1:i+127]=(np.diff(nav)/nav[:-1])[i+1:i+127]
            sample=np.r_[1.,np.cumprod(1+ret[565:])]
            walk[c]=dict(selected=engine.nav_stats(sample,dates[565:]),base=engine.nav_stats(books[c]['base'][565:],dates[565:]))
        def better(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in results.values())
        audit={}
        for i,(k,(m,d,h)) in enumerate(CASES.items()):
            neighbors=[better(o) for o,v in CASES.items() if v[0]==m and o!=k]
            dsr={c:gate.dsr(panel,i,len(CASES)) for c,panel in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in results.items()},dsr,pbo['8']['pbo'],neighbors,
                all(t[k]['full']['calmar']>max(t[k][q]['full']['calmar'] for q in ('matched','trend_matched')) for t in results.values()),
                all(t[k]['delay']['full']['calmar']>t[BASE]['full']['calmar'] for t in results.values()),better(k),
                original_limits=all(t[k]['full']['relative']>=0 for t in results.values()))
            audit[k].update(dsr=dsr,neighbors=neighbors)
        lines=['# Z3.07–09 目标仓位压力约束 v0.1.0','','2021-10-06 至 2026-12-10。历史含代理，压力按七腿收盘库存计算。','',
            '|版本|成本|年化|最大回撤|≥10%次数|Calmar|平均名义|最差日|联合冲击|严重冲击|严重缓冲不足日|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,FIX,*CASES,'matched','trend_matched'):
            for c,t in results.items():
                a=t[MAIN][k] if k in ('matched','trend_matched') else t[k]
                m,s=a['full'],a['stress']
                lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{a['average']:.2%}|{s['1']['loss']:.2%}|{s['joint']['worst']:.2%}|{s['severe']['worst']:.2%}|{s['severe']['breaches']}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=history))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},
            results=results,audit=audit,pbo=pbo,walk=walk,picks=picks,bootstrap=boot))


if __name__=='__main__':
    run()
