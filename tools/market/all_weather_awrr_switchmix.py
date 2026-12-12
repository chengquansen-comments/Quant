"""Monthly budget and style switch replay. Reuses the audited seven-ETF adapter."""
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
from tools.market import all_weather_awrr_mixgrid as h
from tools.market.all_weather_awrr_mixgrid import dr,save,verified,metrics,sha,js,years,W,COST
from tools.market.all_weather_dest1_analysis import PERIODS,STRESS,s

O=h.OUT.parent/'equity-switch'
V=pd.read_csv(O/'versions.csv').set_index('key')
KEYS=V.index[V.kind=='strategy'].tolist()
OLD={'B':h.B,'ROOM':'safe-R60-Q100','M50':'safe-R50-QMOM'}
def init():
    global m,T,books,guard,signal,rf,span,days,flags
    h.init_data()
    m,T,guard,rf,days,span=h.m,h.ts,h.g,h.rf,h.days,h.span
    books={b:h.allocation(b) for b in (30,35,40,45,50,60)}
    p=m.closes[:,0]
    ratio=m.closes[:,5]/p
    signal={}
    for t in T:
        a,b=make(t,60,1.)
        signal[t]=dict(room=not b,**{'ma'+str(n):p[t]/p[t-n+1:t+1].mean()-1 for n in (180,200,220)},
                  **{'rs'+str(n):ratio[t]/ratio[t-n]-1 for n in (42,63,84)})
    assert sum(z['room'] for z in signal.values())==64

def make(t,b,q):
    w=books[b][t]*h.frac[t]
    w[dr.EQ]=w[dr.EQ].sum()*np.array([1.-q,q])
    return w,h.rc(t,w)[0]>h.limit[t]+2e-9

def build(key):
    b,q,pos=40,.5,0
    book,states={},[]
    for t in T:
        z=signal[t]
        ma=z['ma'+(key[1:] if key in ('J180','J220') else '200')]
        rs=z['rs'+(key[1:] if key in ('J42','J84') else '63')]
        if key in ('ROOM','GQ','GR','FILTER','STEP'):
            yes=z['room'] and (key!='FILTER' or (ma>0 and rs>0))
            pos=min(2,pos+1) if yes else max(0,pos-1)
            d=pos if key=='STEP' else int(yes)*2
            b=40+10*d if key!='GQ' else 40
            q=.5+.25*d if key!='GR' else .5
        elif key=='M50':
            b,q=50,h.split[t]['MOM']
        else:
            if key.startswith('J') or key=='R':
                b+=int(np.clip(40+10*np.sign(ma)-b,-5,5))
            if key.startswith('J') or key in ('Q','REV'):
                q+=np.clip(.5+(.25 if key not in ('REV','JR') else -.25)*np.sign(rs)-q,-.125,.125)
        w,blocked=make(t,b,q)
        if blocked:w=h.parent[t].copy()
        rc,sig,y=h.rc(t,w)
        assert rc<=h.limit[t]+2e-9 and (np.bincount(dr.GROUPS,weights=w)<=dr.ROUTE_CAPS+1e-9).all()
        assert min(w)>=0 and w.sum()<=1+1e-10
        book[t]=w
        states.append(dict(key=key,date=m.dates[t],open=m.dates[t+1],**z,requested_budget=b,requested_q=q,
             blocked=blocked,budget=40 if blocked else b,split=y[5]/(y[0]+y[5]),stock_rc=rc,limit=h.limit[t],
             sigma=sig,**dict(zip(dr.ASSETS,y))))
    return book,pd.DataFrame(states)

def ledger(k,book,g,fee=10,mode='regular',packet=None):
    f,o,p,e=dr.x1.replay(m,k,book,g,fee,mode,packet)
    assert e<1e-7 and abs(o.notional.sum()*fee/1e4-f.cost.sum())<1e-6
    return f,o,p,e

def match(k,book,avg,kind):
    # Full sample holdings, never used in a strategy. Only track weight errors.
    fixed=kind=='FIX'
    g=np.zeros_like(guard) if fixed else guard
    w=avg.copy()
    split=avg[5]/avg[dr.EQ].sum()
    f_q=split
    for i in range(8):
        out={}
        for t,v in book.items():
            if fixed:r=w.copy()
            else:
                r=v.copy()
                r[dr.EQ]=v[dr.EQ].sum()*np.array([1.-f_q,f_q])
            assert min(r)>=0 and r.sum()<=1+1e-9 and (np.bincount(dr.GROUPS,weights=r)<=dr.ROUTE_CAPS+1e-9).all()
            out[t]=r
        f,_,_,_=ledger(k,out,g)
        now=f[W[:-1]].mean().values
        gap=avg-now
        err=split-now[5]/now[dr.EQ].sum()
        if (max(abs(gap)) if fixed else abs(err))<1e-8:break
        if fixed:w+=gap
        else:f_q=float(np.clip(f_q+err,0.,1.))
    return out,g

def opened(f):
    # Prior close positions marked at execution open before exchange of any units.
    lo=np.array(T)+1
    i=lo-m.start
    x=f[W].values[i-1]
    x[0]=np.eye(7)[-1]
    prev=np.r_[1e5,f.nav.to_numpy()][i]
    ret=np.c_[m.opens[lo]/m.closes[lo-1],m.bill_open[lo]/m.bill_close[lo-1]]
    nav=prev*(ret*x).sum(1)
    nav[0]=1e5
    return np.diff(np.log(np.r_[nav,f.nav.iloc[-1]]))

def path(key):
    book,st=build(key)
    bank,rows=[],[]
    for kind in ('strategy','SPLIT','FIX'):
        k=key if kind=='strategy' else kind+'-'+key
        if k==key:target,g=book,guard
        else:target,g=match(k,book,avg,kind)
        breach=0
        for t,v in target.items():
            y=v.copy()
            if g[t]:y[4]*=.5
            a=h.full(y)
            c=a*(h.cov[t]@a)
            breach+=int(c[dr.EQ].sum()/c[:-1].sum()>h.limit[t]+2e-9)
        if k==key:assert breach==0
        for fee,mode in COST if k==key else COST[:1]:
            f,o,packet_out,e=ledger(k,target,g,fee,mode,None if mode=='regular' else packet)
            if fee==10 and mode=='regular':
                packet=packet_out
                if k==key:
                    avg=f[W[:-1]].mean().values
                    save(O/f'orders/{k}.csv.gz',o)
                    st['log_net']=opened(f)
                    assert abs(st.log_net.sum()-np.log(f.nav.iloc[-1]/100000))<1e-10
                    save(O/f'months/{k}.csv',st)
                bank.append(f.assign(key=k))
            if k in OLD:
                name=OLD[k]
                b=name.split('-R')[1][:2]
                with np.load(h.OUT/f'book/nav{b}.npz') as z: ref=z[f'{name}_{fee}_{mode}']
                np.testing.assert_allclose(f.nav,ref,atol=1e-6,rtol=0)
            r=metrics.returns(f)
            w=f[W[:-1]].mean().values
            rows.append(dict(key=k,kind=kind,version=V.at[k,'version'],fee=fee,mode=mode,**metrics.risk_metrics(r,rf,span),
                delta_weight_max=max(abs(w-avg)),stock=w[0]+w[5],qqq=w[5],split=w[5]/(w[0]+w[5]),bil=1-w.sum(),
                target_rc_breaches=breach,order_count=len(o),funding_error=e,turnover=f.turnover.iloc[1:].sum()/span,
                fees=f.cost.sum(),beta=np.cov(r,m.returns[m.start:,0])[0,1]/np.var(m.returns[m.start:,0],ddof=1)))
            if k==key and (fee!=10 or mode!='regular'):bank.append(f[['date','nav']].assign(key=k+'_'+str(fee)+'_'+mode))
    save(O/f'daily/{key}.csv.gz',pd.concat(bank,ignore_index=True))
    print(key,'ok',flush=True)
    return rows

def run():
    assert sha(O/'protocol.json')=='1dbfd98e65e31c790faa59a97a273e41f2f07f0c9b3f5d5d91818675b26d15d7'
    assert sha(O/'versions.csv')=='0ab0f59cfcf79e9b44a74c2f66f6a527aee28d4377af769ca2aafc1142dcc32b'
    with ProcessPoolExecutor(max_workers=4,initializer=init) as pool:
        rows=[r for k in OLD for r in pool.submit(path,k).result()]
        rows.extend(r for arr in pool.map(path,KEYS[3:]) for r in arr)
    save(O/'replay.csv',pd.DataFrame(rows))

if __name__=='__main__':run()
