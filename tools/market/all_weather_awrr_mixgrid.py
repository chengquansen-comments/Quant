"""Joint equity-budget / QQQ share diagnostic. No live order or production path."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import numpy as np
import pandas as pd
from tools.market.all_weather_awrr_skip_support import load_inputs,dr,full,verified
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import sha,years,js
from tools.market.all_weather_v21 import metrics

OUT=dr.ROOT/'reports/research/all-weather-return-risk-allocation/codex-loops/equity-budget-grid'
ARCH=OUT.parent/'history-2008'
B='raw-R40-Q50'
COST=[(10,'regular'),(20,'regular'),(5,'regular'),(10,dr.MODES[1]),(10,dr.MODES[2])]
V=pd.read_csv(OUT/'versions.csv',dtype={'qqq':str}).set_index('route')
W=['w_'+s for s in dr.ASSETS]

def init_data():
    global m,g,parent,cov,limit,ts,templates,frac,split,rf,span,days
    m,g,parent,cov,limit=load_inputs()
    ts=[t for t in parent if t+1<len(m.dates)]
    assert len(ts)==222
    days=pd.Series(m.dates[m.start:])
    span=years(days)
    rf=m.cash_returns[m.start:]
    prop,erc,mom=dr.x1.inner_mix(m)
    templates=dr.x1.sleeve_market(m,prop)
    frac={t:round(parent[t].sum(),2) for t in ts}
    assert list(frac.values()).count(.95)==188 and list(frac.values()).count(1.)==34
    split={}
    pos=0
    p=m.closes[:,dr.EQ]
    for t in ts:
        above=(p[t]/p[t-199:t+1].mean(0)>1).astype(int)
        direction=above[1]-above[0]
        pos=int(np.clip(pos+(direction if direction else -np.sign(pos)),-2,2))
        split[t]=dict(ERC=erc[t][1],MOM=mom[t][1],MA200=.5+.05*pos)

def allocation(b):
    outer=dr.core_risk(templates,g,b/100.)
    if b==40:
        for t in ts:
            np.testing.assert_allclose(outer[t]*frac[t],parent[t],atol=1e-10,rtol=0)
    return outer

def rc(t,v):
    u=v.copy()
    if g[t]:u[4]*=.5
    y=full(u)
    e=y*(cov[t]@y)
    return e[dr.EQ].sum()/e[:-1].sum(),np.sqrt(e.sum()),y

def targets(key,outer):
    row=V.loc[key]
    book,rows={},[]
    for t in ts:
        q=float(row.qqq)/100 if row.qqq.isdigit() else split[t][row.qqq]
        w=frac[t]*outer[t]
        w[dr.EQ]=w[dr.EQ].sum()*np.array([1-q,q])
        req,_,_=rc(t,w)
        fail=req>limit[t]+2e-9
        back=fail and row.policy=='safe'
        if back:w=parent[t].copy()
        actual,vol,y=rc(t,w)
        assert row.policy=='raw' or actual<=limit[t]+2e-9
        assert min(w)>=0 and w.sum()<=1+1e-10 and (np.bincount(dr.GROUPS,weights=w)<=dr.ROUTE_CAPS+1e-9).all()
        book[t]=w
        rows.append(dict(route=key,signal=m.dates[t],execution=m.dates[t+1],qqq_requested=q,
            qqq_actual=w[5]/w[dr.EQ].sum(),gross_before_guard=frac[t],dbc_guard=g[t],limit=limit[t],
            requested_rc=req,breach=fail,fallback=back,stock_rc=actual,forecast_vol=vol,**dict(zip(dr.ASSETS,y))))
    return book,pd.DataFrame(rows)

def anchor():
    init_data()
    raw=allocation(40)
    check=[]
    for key,name in [(B,'B'),('raw-R40-Q25','HALF-SPY')]:
        book,q=targets(key,raw)
        archived=pd.read_csv(ARCH/'daily'/(name+'.csv.gz'),float_precision='round_trip')
        for fee,mode in COST:
            if fee==5:continue
            f,o,p,err=dr.x1.replay(m,key,book,g,fee,mode,None if mode=='regular' else packet)
            if (fee,mode)==COST[0]:packet=p
            ref=archived[(archived.bps==fee)&(archived['mode']==mode)]
            assert f.date.tolist()==ref.date.tolist()
            diff=np.abs(f[W+['cost','nav']].values-ref[W+['cost','nav']].values)
            assert diff[:,:7].max()<1e-9 and diff[:,7:].max()<1e-6, diff.max(axis=0)
            check.append(dict(route=key,bps=fee,mode=mode,max_weight_error=diff[:,:7].max(),max_usd_error=diff[:,7:].max(),breach=q.breach.sum()))
    print(pd.DataFrame(check).to_string(index=False),flush=True)
    save(OUT/'anchors.csv',pd.DataFrame(check))

def batch(b):
    raw=allocation(b)
    out,orders,goals,bank,hold=[],[],[],{},{}
    for k in V.index[V.budget==b]:
        book,x=targets(k,raw)
        goals.append(x)
        for fee,mode in COST:
            f,o,p,err=dr.x1.replay(m,k,book,g,fee,mode,None if mode=='regular' else packet)
            if (fee,mode)==COST[0]:
                packet=p
                orders.append(o.assign(route=k))
                hold[k]=f[W].to_numpy()
            r=metrics.returns(f)
            assert np.allclose(o.fee.sum(),f.cost.sum(),atol=1e-7,rtol=0)
            bank[k+'_'+str(fee)+'_'+mode]=f.nav.values
            out.append(dict(route=k,bps=fee,mode=mode,capital_stock=(f.w_SPY+f.w_QQQ).mean(),
                capital_qqq=f.w_QQQ.mean(),capital_bil=f.w_BIL.mean(),stock_rc=x.stock_rc.mean(),
                breaches=x.breach.sum(),fallback=x.fallback.sum(),fees=f.cost.sum(),turnover=f.turnover.iloc[1:].sum()/span,
                dates_over65=((f.w_SPY+f.w_QQQ)>.65+1e-9).sum(),funding_error=err,
                beta=np.cov(r,m.returns[m.start:,0])[0,1]/np.var(m.returns[m.start:,0],ddof=1),
                **metrics.risk_metrics(r,rf,span)))
    save(OUT/f'book/targets{b}.csv.gz',pd.concat(goals))
    save(OUT/f'book/orders{b}.csv.gz',pd.concat(orders))
    np.savez_compressed(OUT/f'book/nav{b}.npz',**bank)
    np.savez_compressed(OUT/f'book/weights{b}.npz',**hold)
    print('RB',b,'ok',flush=True)
    return out

def run():
    assert sha(OUT/'protocol.json')=='28f69209db92a1f945b6ebf718e2a77980e17e4fc9ddaeeb2ccca56b47097a3f'
    anchor()
    save(OUT/'days.csv',pd.DataFrame(dict(date=days,bil=rf,spy=m.returns[m.start:,0])))
    with ProcessPoolExecutor(max_workers=4,initializer=init_data) as pool:
        results=[item for rows in pool.map(batch,sorted(V.budget.unique())) for item in rows]
    save(OUT/'replays.csv',pd.DataFrame(results))
if __name__=='__main__':run()
