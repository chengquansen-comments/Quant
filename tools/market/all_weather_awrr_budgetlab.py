"""AW-RR-BUDGET. Pre-solve signal transfers and post-guard risk capacity."""
import json
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
from tools.market import all_weather_awrr_switchmix as a
from tools.market.all_weather_awrr_switchmix import h,dr,save,metrics,sha,js,verified,years,COST,W,PERIODS,STRESS,s

O=h.OUT.parent/'momentum-budget'
V=pd.concat([pd.read_csv(O/f) for f in ('versions.csv','translation.csv')]).set_index('key')
B='W-FIX'
LEGS=['EQ','TLT','IEF','GLD','DBC']
GROUP=np.array([0,1,1,2,3])
LEVELS=list(range(25,61,5))

def rotate(w,mask,capital):
    fund=w[~mask].sum()
    if mask.any() and fund>0.:
        inc=mask*min(.1,fund)/mask.sum()
        if capital:
            for i in np.unique(GROUP[mask]):
                choose=GROUP==i
                inc[choose]*=min(1.,max(0.,dr.ROUTE_CAPS[i]-w[choose].sum())/inc[choose].sum())
        w[~mask]*=1-inc.sum()/fund
        w+=inc
    return w

def solve(arch,t,b):
    C,sg,rv=features[t]
    prior=np.r_[b/100,(1.-b/100)*np.array([3.,2.,5.,5.])/15.]
    d=prior.copy()
    tilt=1+.4375*sg
    if arch in ('M','U','S','T'):
        d*=tilt**2 if arch in ('S','T') else tilt
        d/=d.sum()
    if arch in ('V','U','T'):rotate(d,rv,False)
    if min(d)<=1e-14:
        # The full RV transfer exhausts the funding sleeves. Keep the positive ERC domain.
        return dict(ok=False,infeasible='zero_budget',d=d,b=b)
    raw=dr.erc(C,d)
    w=dr.cap(raw,GROUP)
    if arch in ('W','V'):w=dr.cap(w*tilt,GROUP)
    shift=min(.05,w[1],max(0.,.30-w[3]))
    w[1]-=shift
    w[3]+=shift
    if arch in ('W','M','S'):rotate(w,rv,True)
    v=dr.x1.expand(w,[.5,.5])*h.frac[t]
    rc,vol,y=h.rc(t,v)
    assert v.min()>=0 and v.sum()<=1+1e-9
    assert (np.bincount(dr.GROUPS,weights=v)<=dr.ROUTE_CAPS+1e-9).all()
    return dict(v=v,y=y,rc=rc,vol=vol,ok=rc<=h.limit[t]+2e-9,d=d,b=b)

def init():
    global features,base,original
    a.init()
    m=h.templates
    obs=dr.x1.s.rv.observations(m,126)
    features={}
    base={}
    for t in h.ts:
        rv=dr.x1.s.rv.candidates(obs[t],'relative_high_vol')
        rv[4]&=not h.g[t]
        features[t]=(dr.pipe_a.estimate(m.returns,t),np.sign(m.log_index[t-21]-m.log_index[t-210]),rv)
        z=solve('W',t,40)
        np.testing.assert_allclose(z['v'],h.parent[t],rtol=0,atol=1e-10)
        assert z['ok']
        base[t]=z
    original=pd.read_csv(verified('comparison.csv')).query("window=='全期' and route=='A0'").set_index(['bps','mode'])

def create(arch,rule,threshold,grid,mean=None):
    prev=40
    book,rows={},[]
    for t in h.ts:
        G=grid[t]
        ref=base[t]
        good=[j for j in LEVELS if G[j]['ok']]
        equal=[j for j in good if G[j]['vol']<=ref['vol']+1e-10]
        if rule=='ROOM':
            z=G[60].copy()
            v=z['v'].copy()
            v[5]+=v[0];v[0]=0.
            rc,vol,y=h.rc(t,v)
            z.update(v=v,y=y,rc=rc,vol=vol)
            req=60
            if rc>h.limit[t]+2e-9:z=ref
        else:
            if rule=='FIX':req=40
            elif rule=='MAX':req=60
            elif rule=='AVG':req=mean
            elif rule=='EQ':req=max(equal,default=40)
            else:
                high=ref['vol']>threshold
                if high and rule!='UP':req=max(30,prev-5)
                elif prev<40:req=prev+5
                elif rule=='DOWN':req=40
                else:
                    nxt=min(60,prev+5)
                    req=nxt if not high and G[nxt]['ok'] and G[nxt]['vol']<=threshold else max(40,prev-5)
            if rule=='EQ':
                z=G[req] if equal else ref
            elif rule=='AVG' and G[req]['ok']:z=G[req]
            else:z=G[max([j for j in good if j<=req],default=0)] if any(j<=req for j in good) else ref
        b=z['b']
        prev=max(30,b)
        book[t]=z['v']
        assert z['rc']<=h.limit[t]+2e-9
        rows.append(dict(signal=h.m.dates[t],execution=h.m.dates[t+1],requested=req,chosen=b,back_to_B=z is ref,
            headroom=h.limit[t]-ref['rc'],B_vol=ref['vol'],B_rc=ref['rc'],limit=h.limit[t],max_feasible=max(good,default=0),
            stock_sign=features[t][1][0],rv_stock=features[t][2][0],vol=z['vol'],rc=z['rc'],remaining=h.limit[t]-z['rc'],
            **{'budget_'+l:v for l,v in zip(LEGS,z['d'])},**dict(zip(dr.ASSETS,z['y']))))
    return book,pd.DataFrame(rows)

def simulate(k,book,g,static=False):
    rows=[]
    nav={}
    for fee,mode in (COST[:1] if static else COST):
        f,o,p,e=a.ledger(k,book,g,fee,mode,None if mode=='regular' else pack)
        if (fee,mode)==COST[0]:
            pack=p
            main=f
            save(O/f'orders/{k}.csv.gz',o)
        if k in (B,'ROOM'):
            with np.load(h.OUT/('book/nav40.npz' if k==B else 'book/nav60.npz')) as ref:
                token='raw-R40-Q50' if k==B else 'safe-R60-Q100'
                np.testing.assert_allclose(f.nav,ref[f'{token}_{fee}_{mode}'],atol=1e-6,rtol=0)
        r=metrics.returns(f)
        met=metrics.risk_metrics(r,h.rf,h.span)
        es=original.at[(fee,mode),'daily_es95']*1.05
        nav[str(fee)+'_'+mode]=f.nav.values
        rows.append(dict(key=k,version=V.at[k,'version'],fee=fee,mode=mode,**met,
            stock=(f.w_SPY+f.w_QQQ).mean(),cash=f.w_BIL.mean(),QQQ=f.w_QQQ.mean(),
            beta=np.cov(r,h.m.returns[h.m.start:,0])[0,1]/np.var(h.m.returns[h.m.start:,0],ddof=1),
            cap_drift=((f.w_SPY+f.w_QQQ)>.65+1e-10).sum(),fee_usd=f.cost.sum(),turnover=f.turnover.iloc[1:].sum()/h.span,
            funding_error=e,es_limit=es,risk_ok=met['max_drawdown']<=.157748 and met['daily_es95']<=es))
    save(O/f'daily/{k}.csv.gz',main.assign(**nav))
    return rows,main

def opened(f):
    ix=np.array(h.ts)+1
    dt=ix-h.m.start
    held=f[W].values[dt-1].copy()
    held[0]=np.eye(7)[-1]
    mult=np.c_[h.m.opens[ix]/h.m.closes[ix-1],h.m.bill_open[ix]/h.m.bill_close[ix-1]]
    op=np.r_[1e5,f.nav.values][dt]*(held*mult).sum(1)
    op[0]=1e5
    return np.diff(np.log(np.r_[op,f.nav.iloc[-1]]))

def run_family(arch):
    init()
    grid={t:{b:solve(arch,t,b) for b in LEVELS} for t in h.ts}
    if arch=='T':
        save(O/'zero_budget.csv',pd.DataFrame([dict(date=h.m.dates[t],budget=b,
             **dict(zip(LEGS,v['d']))) for t in h.ts for b,v in grid[t].items() if 'infeasible' in v]))
    results=[]
    for k,row in V[V.architecture==arch].iterrows():
        if row.rule=='STATIC':
            w=average.copy()
            g=np.zeros_like(h.g)
            for _ in range(8):
                book={t:w.copy() for t in h.ts}
                f,*_=a.ledger(k,book,g)
                diff=average-f[W[:-1]].mean().values
                if abs(diff).max()<1e-8:break
                w+=diff
            assert w.min()>=0 and w.sum()<=1 and abs(diff).max()<1e-7
            rows,_=simulate(k,book,g,True)
            c=h.full(w)
            def excess(t):
                e=c*(h.cov[t]@c)
                return e[dr.EQ].sum()/e[:-1].sum()>h.limit[t]+2e-9
            rows[0].update(static_gap=abs(diff).max(),static_excess=sum(excess(t) for t in h.ts))
            results.extend(rows)
            continue
        if row.rule=='AVG':
            for t in h.ts:grid[t][mean]=solve(arch,t,mean)
        book,q=create(arch,row.rule,row.threshold,grid,mean if row.rule=='AVG' else None)
        rows,f=simulate(k,book,h.g)
        q['log_net']=opened(f)
        assert abs(q.log_net.sum()-np.log(f.nav.iloc[-1]/1e5))<1e-10
        save(O/f'months/{k}.csv',q)
        if row.rule=='DUAL':
            mean=q.chosen.mean()
            average=f[W[:-1]].mean().values
        results.extend(rows)
    print(arch,'OK',flush=True)
    return results

def run():
    assert sha(O/'protocol.json')=='de8e7f9cc8b95991a2ebba010568dccfa26438e92751ba8ec676eee8137be40a'
    assert sha(O/'versions.csv')=='c6a850f508917714e3a3606e87e20f026688dd4a1f3df6fea4f78ba792b5f5d7'
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=pool.submit(run_family,'W').result()
        rows.extend(v for res in pool.map(run_family,'MVUNST') for v in res)
    save(O/'replay.csv',pd.DataFrame(rows))
if __name__=='__main__':run()
