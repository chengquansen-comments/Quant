"""Fixed, fully funded month-end ETF targets. Search in integer percentage points."""
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
import json
from pathlib import Path
import numpy as np
import pandas as pd
from tools.market.all_weather_awrr_skip_support import dr,verified
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import years,sha,js
from tools.market.all_weather_v21 import metrics
O=dr.ROOT/'reports/research/all-weather-return-risk-allocation/codex-loops/fixed-weights-2008'
NAMES=list(dr.ASSETS)
DD=.157748
def init():
    global m,ts,blocks,span,es
    m,_,_=dr.x2.load_frozen()
    assert NAMES==json.loads((O/'protocol.json').read_text())['order']
    ts=[t for t in m.month_ends if m.start-1<=t<len(m.dates)-1]
    assert len(ts)==222 and m.dates[ts[0]]=='2008-05-30' and m.dates[-1]=='2026-11-30'
    span=years(pd.Series(m.dates[m.start:]))
    es=pd.read_csv(verified('comparison.csv')).query("route=='A0' and window=='全期' and bps==10 and mode=='regular'").iloc[0].daily_es95*1.05
    blocks=[]
    for t,last in zip(ts,ts[1:]+[len(m.dates)-1]):
        sl=slice(t+1,last+1)
        blocks.append((t+1-m.start,last+1-m.start,m.closes[t],m.opens[t+1],m.bill_open[t+1]/m.bill_close[t],
                       np.ascontiguousarray(m.closes[sl].T),m.bill_close[sl]/m.bill_open[t+1]))
def evaluate(weights):
    n=len(weights)
    x=weights[:,:6]*.01
    shares=np.zeros_like(x)
    wallet=np.full(n,1e5)
    nav=np.empty((n,len(m.dates)-m.start+1))
    nav[:,0]=wallet
    k=.001
    for first,end,close,opening,carry,cs,bills in blocks:
        wallet*=carry
        delta=nav[:,first,None]*x/close-shares
        buys=np.maximum(delta,0.)
        sell=np.maximum(-delta,0.)
        amount=buys@opening
        sales=sell@opening
        budget=np.where(wallet>=2*k*sales,(wallet+sales)/(1+2*k),wallet+sales*(1-2*k))
        ratio=np.minimum(1.,np.maximum(0.,budget)/np.maximum(1.e-30,amount))
        shares+=buys*ratio[:,None]-sell
        paid=amount*ratio
        wallet=np.maximum(0.,wallet+sales-paid-k*(sales+paid+abs(sales-paid)))
        nav[:,first+1:end+1]=shares@cs+wallet[:,None]*bills
        wallet*=bills[-1]
    cagr=(nav[:,-1]/1e5)**(1/span)-1
    dd=1-(nav/np.maximum.accumulate(nav,axis=1)).min(axis=1)
    r=nav[:,1:]/nav[:,:-1]-1
    vol=r.std(axis=1,ddof=1)*np.sqrt(252.)
    tail=int(np.ceil(.05*r.shape[1]))
    r.partition(tail-1,axis=1)
    loss=-r[:,:tail].mean(axis=1)
    return np.column_stack([cagr,dd,loss,vol])
def compositions(n,k=7):
    return np.array([np.diff((-1,*v,n+k-1))-1 for v in combinations(range(n+k-1),k-1)],dtype=np.int16)
def ball(x):
    moves=compositions(5).astype(int)
    a=(moves[:,None,:]-moves[None,:,:]+x).reshape(-1,7)
    return np.unique(a[(a>=0).all(axis=1)],axis=0)
def code(w):return 'F7-W'+'-'.join(str(int(v)) for v in w)+'@1.0.0'
def pick(table):
    feasible=table[table['eligible']]
    return [table.cagr.idxmax(),feasible.cagr.idxmax() if len(feasible) else table.dd.idxmin()]
def search():
    init()
    assert sha(O/'protocol.json')=='4085a33d33bad3ba0a29aab22f72ae366f8da411f612549eafd101dbc3e46578'
    seen=set()
    table=pd.DataFrame()
    req=compositions(20)*5
    assert req.shape==(230230,7)
    with ProcessPoolExecutor(max_workers=4,initializer=init) as pool:
        step=0
        while True:
            w=np.array([v for v in req if tuple(v) not in seen],dtype=int)
            if len(w)==0:break
            assert (w.sum(axis=1)==100).all() and w.min()>=0
            ids=[code(v) for v in w]
            seen.update(map(tuple,w))
            print('Stage',step,'identified',len(ids),'fixed versions',flush=True)
            chunks=np.array_split(w,max(1,(len(w)+639)//640))
            scores=np.vstack(list(pool.map(evaluate,chunks)))
            s=pd.DataFrame(w,columns=NAMES)
            s['version']=ids
            s['step']=step
            s[['cagr','dd','es95','vol']]=scores
            s['eligible']=(s.dd<=DD)&(s.es95<=es)
            table=pd.concat([table,s],ignore_index=True)
            ix=pick(table)
            winners=table.loc[ix,NAMES].values
            print(table.loc[ix].to_string(index=False),flush=True)
            if step==0:req=np.unique(np.vstack([ball(v) for v in winners]),axis=0)
            elif step==1:
                assert (O/'refinement.json').exists()
                centers=table.query('step==0 and cagr>=.071 and dd<=.172748')[NAMES].to_numpy(int)
                base=compositions(3)
                moves=np.unique((base[:,None,:]-base[None,:,:]).reshape(-1,7),axis=0)
                req=np.unique(np.vstack([v+moves for v in centers]),axis=0)
                req=req[(req>=0).all(axis=1)]
            else:
                diff=np.eye(7,dtype=int)
                req=np.unique(np.vstack([(v+diff[:,None,:]-diff[None,:,:]).reshape(-1,7) for v in winners]),axis=0)
                req=req[(req>=0).all(axis=1)]
            step+=1
    assert table.version.is_unique
    save(O/'grid.csv.gz',table)
    finalize(table)
def finalize(table):
    best=pick(table)
    picks=dict(max_return=best[0],risk_limit=best[1])
    co=table.query('step==0')
    picks.update(zip(['coarse_return','coarse_risk'],pick(co)))
    scores=[]
    checks=[]
    for idx in sorted(set(picks.values())):
        row=table.loc[idx]
        w=row[NAMES].to_numpy(float)/100.
        book={t:w[:6] for t in ts}
        key=row.version
        g=np.zeros(len(m.dates),bool)
        for fee,mode in [(10,'regular'),(5,'regular'),(20,'regular'),(10,dr.MODES[1]),(10,dr.MODES[2])]:
            f,o,p,err=dr.x1.replay(m,key,book,g,fee,mode,None if mode=='regular' else pack)
            r=metrics.returns(f)
            stat=metrics.risk_metrics(r,m.cash_returns[m.start:],span)
            scores.append(dict(version=key,selected='|'.join(k for k,i in picks.items() if idx==i),bps=fee,mode=mode,
                **dict(zip(NAMES,w)),**stat,terminal=f.nav.iloc[-1],fees=f.cost.sum(),annual_turnover=f.turnover.iloc[1:].sum()/span,
                cash_min=f.cash.min(),reconciliation=err))
            if fee==10 and mode=='regular':
                pack=p
                np.testing.assert_allclose([row.cagr,row.dd,row.es95,row.vol],[stat[k] for k in ['cagr','max_drawdown','daily_es95','volatility']],atol=1e-10,rtol=0)
                save(O/'daily'/(key+'.csv.gz'),f)
                save(O/'orders'/(key+'.csv.gz'),o)
                for y in f.date.str[:4].unique():
                    i=f.date.str.startswith(y).values
                    checks.append(dict(version=key,year=y,**metrics.risk_metrics(r[i],m.cash_returns[m.start:][i],years(f.date[i]))))
    save(O/'results.csv',pd.DataFrame(scores))
    save(O/'annual.csv',pd.DataFrame(checks))
    print('Complete',len(table),'ES limit',es,flush=True)
if __name__=='__main__':search()
