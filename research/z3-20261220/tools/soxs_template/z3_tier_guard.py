"""Z3.09 USDT-only tiered stress and counterfactual incremental order guards."""
from pathlib import Path
import numpy as np
from tools.market import jm8_v11
from tools.data_center.storage import atomic_write
from . import z3_pretrade as p
from .backtest_catalog import catalog_lock,read_json

z,x,gate,engine=p.z,p.x,p.gate,p.engine
ROOT=p.ROOT
RUN=ROOT/'z3-tier-guard-state_20261219'
TIERS=ROOT/'z3-pm-tiers_20261219/tiers.json'
BASE='Z3.07-t30@0.1.0'
CASES={f'Z3.09-{mode}-{limit}@0.2.1':(mode,limit/100) for mode in ('add','both') for limit in (80,85,90)}
SIZES=(70000,100000,1000000)
SHOCKS=p.dyn.prior.SHOCKS | {'severe110':[v*1.10 for v in p.dyn.prior.SHOCKS['severe']]}
SEVERE=np.array(SHOCKS['severe'])
SYMS=[s if s.endswith('USDT') else s+'USDT' for s in z.pool.source.ASSETS]


def tiers():
    info=read_json(TIERS)['assets']
    table=[]
    for s in SYMS:
        rows=info[s]['brackets']
        assert info[s].get('notionalCoef',1)==1 and rows[0]['notionalFloor']==0
        for a,b in zip(rows,rows[1:]):
            assert a['notionalCap']==b['notionalFloor']
            assert abs((b['maintMarginRatio']-a['maintMarginRatio'])*b['notionalFloor']+a['cum']-b['cum'])<1e-6
        table.append(tuple(np.array([v[k] for v in rows]) for k in ('notionalCap','maintMarginRatio','cum')))
    return table


def stress(weights,shock,size,table):
    nominal=abs(weights*(1+shock))*np.asarray(size)[...,None]
    mm=np.zeros(len(weights))
    for v,(caps,rates,cum) in zip(nominal.T,table):
        idx=np.searchsorted(caps,v)
        if np.any(idx>=len(caps)):
            raise ValueError('名义超过已验证档位')
        mm+=v*rates[idx]-cum[idx]
    return -weights@shock+1.05*mm/size


def guard(current,goal,mode,limit,size,table):
    # Only increases can be blocked in add mode. Existing reductions are retained.
    keep=np.where(current*goal>0,np.sign(goal)*np.minimum(abs(current),abs(goal)),0.) if mode=='add' else np.zeros_like(goal)
    increment=goal-keep
    lo=np.zeros(len(current))
    hi=np.ones(len(current))
    for _ in range(36):
        mid=(lo+hi)/2
        ok=stress(keep+mid[:,None]*increment,SEVERE,size,table)<=limit
        lo=np.where(ok,mid,lo)
        hi=np.where(ok,hi,mid)
    lo[stress(goal,SEVERE,size,table)<=limit]=1.
    approved=keep+lo[:,None]*increment
    scale=np.divide(approved,goal,out=np.ones_like(goal),where=abs(goal)>1e-12)
    assert np.min(scale)>-1e-10 and np.max(scale)<=1+1e-10
    if mode=='add':
        assert np.all(abs(approved)>=abs(keep)-1e-10)
    else:
        scale[:]=lo[:,None]
    return scale,approved


def overview(usage,dates):
    hit=usage>=1.
    return dict(days=int(hit.sum()),episodes=int(hit[0])+int(sum(hit[1:]&~hit[:-1])),
        min_buffer=float(1-usage.max()),date=dates[int(usage.argmax())],dates=[d for d,f in zip(dates,hit) if f])


def stateful(current,goal,mode,cap,size,table,lag=1):
    if mode=='both':
        return guard(current,goal,mode,cap,size,table)
    ratio=np.ones_like(goal)
    approved=goal.copy()
    needs=np.flatnonzero(stress(goal,SEVERE,size,table)>cap)
    for i in needs:
        held=current[i] if i<lag else current[i]*ratio[i-lag]
        adjusted,allowed=guard(held[None,:],goal[i:i+1],mode,cap,size,table)
        ratio[i]=adjusted[0]
        approved[i]=allowed[0]
        keep=np.where(held*goal[i]>0,np.minimum(abs(held),abs(goal[i])),0.)
        assert np.all(abs(approved[i])+1e-10>=keep)
    return ratio,approved


def reconstruct(book,c,old,tail,lag):
    plan=p.intentions(book,c,old,tail)
    inputs=p.dyn.load(book,c)
    data,exp,scores,signed,fee=inputs
    core=p.prepare(book,c,plan,30,lag)
    trend=z.plan(exp,scores,2,.30,lag)
    trend[:,4:]=0
    current=core[3]*1.05
    goal=current.copy()
    goal[:,:4]=plan[:,:4]*(1+.30*scores[:,2,:4])*1.05
    goal[:,4:]+=plan[:,4:]*1.05
    return data,trend,current,goal,fee


def replay(book,ctx,scale):
    data,trend,current,goal,fee=ctx
    # Map each contract's authorized fraction back to its constituent strategies.
    mask=abs(data[3])>0
    factor=np.einsum('ijk,ik->ij',mask,scale-1)+1
    tilt=(1+trend)*factor-1
    anchor,gross,turn=z.drift.replay(book,data,tilt,fee)
    nav,extra=p.dyn.prior.scale(anchor,gross,fee,1.05)
    actual=current*scale
    np.testing.assert_allclose(abs(actual).sum(axis=1),1.05*gross,atol=1e-10)
    return nav,actual,turn*1.05+extra


def study(book,c,table,old,tail):
    dates=book['dates']
    ctx=reconstruct(book,c,old,tail,1)
    late=reconstruct(book,c,old,tail,2)
    _,_,current,goal,fee=ctx
    neutral=np.ones_like(goal)
    base,_,_=replay(book,ctx,neutral)
    results,history,panel={},{},[]
    for name,(mode,cap) in {BASE:('base',1.),**CASES}.items():
        sensitivity={}
        for size in SIZES:
            if name==BASE:
                ratio,approved=neutral,goal
            else:
                ratio,approved=stateful(current,goal,mode,cap,size,table)
            scale=np.vstack([neutral[:1],ratio[:-1]])
            nav,actual,turn=replay(book,ctx,scale)
            pre=stress(approved[:-1],SEVERE,size,table)
            post=stress(actual,SEVERE,size,table)
            sensitivity[str(size)]=dict(pre=overview(pre,dates[:-1]),post=overview(post,dates),
                relative=float(nav[-1]/base[-1]-1),restricted=int(sum(np.any(ratio[:-1]<1-1e-10,axis=1))),
                above_budget=int(sum(pre>cap+1e-9)),post_above_budget=int(sum(post>cap+1e-9)))
            if size==100000:
                central=nav,actual,turn,scale,pre,post,approved
        nav,actual,turn,scale,pre,post,approved=central
        gross=abs(actual).sum(axis=1)
        a=dict(full=z.stats(dates,nav,base),sizes=sensitivity,mean_gross=float(gross.mean()),turnover=float(turn.sum()),
            nominal_cost_sum=float(fee*turn.sum()),native=engine.nav_stats(nav[-95:],dates[-95:]),
            shocks={k:overview(stress(actual,np.array(v),100000,table),dates) for k,v in SHOCKS.items()})
        a['full']['duration']=int(np.diff(np.r_[np.flatnonzero(nav==np.maximum.accumulate(nav)),len(nav)]).max()-1)
        history[name]=dict(nav=nav.tolist(),post=post.tolist(),pre=pre.tolist(),scale=scale.tolist(),approved=approved.tolist())
        if name!=BASE:
            delayed,_=stateful(late[2],late[3],mode,cap,100000,table,2)
            slow=replay(book,late,np.vstack([neutral[:2],delayed[:-2]]))[0]
            a['delay']=z.stats(dates,slow,base)
            multiplier=gross.mean()/abs(current).sum(axis=1).mean()
            flat=p.dyn.prior.scale(base,abs(current).sum(axis=1),fee,multiplier)[0]
            a['matched']=z.stats(dates,flat,base)
            a['matched_multiplier']=multiplier
            groups={}
            omitted={}
            active=np.flatnonzero(np.any(scale<1-1e-10,axis=1))
            delta=np.diff(np.log(nav/base))
            for group in np.split(active,np.where(np.diff(active)>6)[0]+1):
                if not len(group):
                    continue
                i,j=group[0],group[-1]+1
                groups[dates[i]]=float(delta[i-1:j].sum())
                test=scale.copy()
                test[i:j]=1.
                omitted[dates[i]]=engine.nav_stats(replay(book,ctx,test)[0],dates)['calmar']
            a.update(events=groups,concentration=gate.concentration(groups),omitted=omitted,
                windows={f'{w}-{side}':gate.windows(dates[60:],nav[60:],base[60:],w,side=='tail')
                         for w in (126,252) for side in ('head','tail')})
            panel.append(np.diff(nav)/nav[:-1])
        results[name]=a
        print(c,name,sensitivity['100000'],flush=True)
    return results,history,np.column_stack(panel)[60:]


def run():
    evidence={d.name:z.pool.shared.old.verified(d) for d in (z.pool.source.RUN,p.RUN)}
    frozen=read_json(p.RUN/'protocol.json')
    x.Z1.verify_hashes({x.Z1.REPO/k:v for k,v in frozen['data_visibility']['inputs'].items()})
    books=read_json(z.pool.source.RUN/'ledger.json')
    previous=read_json(p.RUN/'ledger.json')
    protocol=dict(strategy_id='z3-tier-guard',strategy_version='0.2.1',baseline=BASE,variants=CASES,capital=x.Z1.SEED,
        costs=x.Z1.FEES,windows=['2021-10-06','2026-07-29','2026-12-10'],parameters=dict(primary=.85,sizes=SIZES,
            shocks=SHOCKS,threshold=1.05,symbols=SYMS,precheck='拟执行严重冲击损失70/80/90点主成本以上58/36/10天，12/11/4段。'),
        execution='按冻结07路径和上一轮可见目标，纽约共同日收盘在拟委托上限额，下一共同收盘实施。add以前次限制后当日持仓作存量，保留同向存量并同比压缩增加量；both按压力上限同比压缩全部拟仓。每日重新核定。按执行后合约净额映射回策略腿并扣额外调节费。每日固定账户规模重估档位，净值复利。',
        scoring='双成本较小Calmar；同组两邻档，延迟一收盘，等名义，间隔五空日内合并、逐段撤销。60日后504收益训练每126重选，拼接预先运行的净收益。假定USDT单一抵押、无其他持仓及负债。仅压力代理。另加严重冲击幅度乘1.10。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False,blocks=[6,8]),
        data_visibility=dict(source=evidence,tiers=x.Z1.digest(TIERS),script=x.Z1.digest(Path(__file__))))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        table=tiers()
        old=read_json(z.pool.source.OLD)
        tail=read_json(z.pool.source.TAIL)['scenario']
        results,ledger,daily={},{},{}
        for c,b in books.items():
            dates=b['dates']
            results[c],ledger[c],daily[c]=study(b,c,table,old[c],tail[c])
            np.testing.assert_allclose(ledger[c][BASE]['nav'],previous['paths'][c][BASE]['nav'],rtol=1e-11)
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        def improves(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in results.values())
        audit={}
        for i,(k,(m,h)) in enumerate(CASES.items()):
            neighbor=[improves(o) for o,v in CASES.items() if v[0]==m and o!=k]
            dsr={c:gate.dsr(panel,i,len(CASES)) for c,panel in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in results.items()},dsr,pbo['8']['pbo'],neighbor,
                all(t[k]['full']['calmar']>t[k]['matched']['calmar'] for t in results.values()),
                all(t[k]['delay']['calmar']>t[BASE]['full']['calmar'] for t in results.values()),improves(k),
                original_limits=all(t[k]['full']['relative']>=0 for t in results.values()))
            audit[k].update(dsr=dsr,neighbors=neighbor)
        picks={}
        for i in range(564,len(dates)-1,126):
            def score(k):
                return min(engine.nav_stats(t[k]['nav'][60:i+1],dates[60:i+1])['calmar'] for t in ledger.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for c,t in ledger.items():
            r=np.zeros(len(dates)-1)
            for i,k in picks.items():
                v=np.array(t[k]['nav'])
                r[i+1:i+127]=(np.diff(v)/v[:-1])[i+1:i+127]
            walk[c]=dict(selected=engine.nav_stats(np.r_[1.,np.cumprod(1+r[565:])],dates[565:]),
                base=engine.nav_stats(t[BASE]['nav'][565:],dates[565:]))
        lines=['# Z3.09 分档保证金 v0.2.1','','10 万 USDT 同规模压力代理。触线为严重冲击后权益不高于 1.05 倍维持保证金。','',
            '|方案|成本|年化|回撤|Calmar|期末差|拟仓触线日|实施后触线日|实施后最低缓冲|受限日|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,*CASES):
            for c,t in results.items():
                m=t[k]['full']
                a=t[k]['sizes']['100000']
                lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|{m['relative']:+.2%}|{a['pre']['days']}|{a['post']['days']}|{a['post']['min_buffer']:.2%}|{a['restricted']}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=ledger))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.2.1',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},
            results=results,audit=audit,pbo=pbo,walk=walk,picks=picks))


if __name__=='__main__':
    run()
