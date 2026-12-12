"""Seven independent ETF weights, daily and month-end absolute rebalancing bands."""
import json,subprocess,tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from tools.market import all_weather_awrr_fixedweights as f
from tools.market.all_weather_awrr_fixedweights import dr,save,metrics,verified,sha,js,years,NAMES,DD

O=f.O.parent/'fixed-threshold-2008'
cfg=json.loads((O/'protocol.json').read_text())
ref=np.array(cfg['reference'])
def code(w,g,d='D'):
    return 'F7B-'+d+str(g)+'-W'+'-'.join(map(str,w))+'@1.0.0'

def signals(w,g,d,fee):
    m=f.m
    target=w/100.
    k=fee/1e4
    shares=np.zeros(6)
    wallet=nav=1e5
    book={}
    last=m.start-1
    for t in (range(last,len(m.dates)-1) if d=='D' else f.ts):
        if t>=m.start:
            nav=shares@m.closes[t]+wallet*m.bill_close[t]/m.bill_open[last]
            actual=np.r_[shares*m.closes[t],wallet*m.bill_close[t]/m.bill_open[last]]/nav
            if abs(actual-target).max()<g/100.:continue
        book[t]=target[:6]
        desired=nav*target[:6]/m.closes[t]
        cash=wallet*m.bill_open[t+1]/(m.bill_close[t] if t<m.start else m.bill_open[last])
        shares,wallet,_,_=dr.x1.engine.fill(shares,cash,desired,m.opens[t+1],k,k,False)
        last=t+1
    return book

def replay(w,g,d,tag,anchor=None):
    key=code(w,g,d)
    rows=[]
    m=f.m
    for b,mode in [(10,'regular'),(5,'regular'),(20,'regular'),(10,dr.MODES[1]),(10,dr.MODES[2])]:
        if mode=='regular':book=signals(w,g,d,b)
        frame,o,p,e=dr.x1.replay(m,key,book,np.zeros(len(m.dates),bool),b,mode,None if mode=='regular' else pack)
        stat=metrics.risk_metrics(metrics.returns(frame),m.cash_returns[m.start:],f.span)
        if mode=='regular':
            wt=frame[['w_'+s for s in NAMES]].to_numpy()
            eligible=set(f.ts) if d=='M' else set(range(m.start-1,len(m.dates)-1))
            hits={t for t in eligible if t>=m.start and abs(wt[t-m.start]-w/100.).max()>=g/100.}
            assert hits|{m.start-1}==set(book),key
        if (b,mode)==(10,'regular'):
            pack=p
            if anchor is not None:
                np.testing.assert_allclose([stat['cagr'],stat['max_drawdown'],stat['daily_es95'],len(o)-1],anchor,rtol=0,atol=1e-9)
            save(O/'daily'/(key+'.csv.gz'),frame)
            save(O/'orders'/(key+'.csv.gz'),o)
        rows.append(dict(version=key,tag=tag,clock=d,pp=g,bps=b,mode=mode,**dict(zip(NAMES,w)),**stat,
            meets=stat['max_drawdown']<=DD and stat['daily_es95']<=f.es,rebalance_count=len(o)-1,
            turnover=frame.turnover.iloc[1:].sum()/f.span,total_fees=frame.cost.sum(),nav=frame.nav.iloc[-1],error=e))
    return rows

def run():
    f.init()
    assert NAMES==cfg['assets']
    rows=[]
    monthly=pd.read_csv(f.O/'results.csv').query("selected=='risk_limit' and bps==10 and mode=='regular'").iloc[0]
    for d,g in [('M',0)]+[(d,g) for d in ['D','M'] for g in range(1,6)]:
        r=replay(ref,g,d,'prior')
        if g==0:
            assert abs(r[0]['cagr']-monthly.cagr)<1e-11
        rows+=r
    save(O/'original.csv',pd.DataFrame(rows))
    print('Prior portfolio verified',flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        exe=p/'screen.exe'
        subprocess.run(['go','build','-o',str(exe),str(O/'screen.go')],check=True)
        m=f.m
        panel=np.c_[m.closes,m.bill_close,m.opens,m.bill_open][m.start-1:]
        assert panel.shape==(4655,14)
        panel.astype('<f8').tofile(p/'input')
        coarse=f.compositions(20)*5
        for gap in range(1,6):
            req=coarse
            seen=set()
            total=[]
            step=0
            while True:
                w=np.array([v for v in req if tuple(v) not in seen],dtype=int)
                if not len(w):break
                assert w.min()>=0 and (w.sum(axis=1)==100).all()
                seen.update(map(tuple,w))
                # The fixed gap and each row of integer percents uniquely define its version.
                w.astype('uint8').tofile(p/'weights')
                subprocess.run([str(exe),str(p/'input'),str(p/'weights'),str(gap),str(p/'output')],check=True)
                a=np.fromfile(p/'output','<f8').reshape(-1,4)
                a[:,0]=np.expm1(np.log(a[:,0]/1e5)/f.span)
                total.append(np.c_[w,a,np.full(len(w),step)])
                allrows=np.vstack(total)
                feasible=allrows[(allrows[:,8]<=DD)&(allrows[:,9]<=f.es)]
                top=feasible[np.argmax(feasible[:,7])]
                v=top[:7].astype(int)
                if step==0:
                    req=np.unique(np.vstack([f.ball(v),f.ball(ref)]),axis=0)
                else:
                    eye=np.eye(7,dtype=int)
                    req=(v+eye[:,None,:]-eye[None,:,:]).reshape(-1,7)
                    req=req[(req>=0).all(axis=1)]
                step+=1
            np.savez_compressed(O/f'D{gap}.npz',weights=allrows[:,:7].astype('uint8'),cagr=allrows[:,7],
                mdd=allrows[:,8],es95=allrows[:,9],count=allrows[:,10].astype('int16'),stage=allrows[:,11].astype('int16'))
            print(gap,len(allrows),top,flush=True)
            for z,tag in [(top,'limited'),(allrows[allrows[:,7].argmax()],'unrestricted')]:
                w=z[:7].astype(int)
                rows+=replay(w,gap,'D',tag,z[7:11])
                if tag=='limited':rows+=replay(w,0,'M','monthly_for_D'+str(gap))
            check=allrows[(allrows[:,:7]==ref).all(axis=1)][0]
            old=next(q for q in rows if q['version']==code(ref,gap) and q['mode']=='regular' and q['bps']==10)
            np.testing.assert_allclose([old['cagr'],old['max_drawdown'],old['daily_es95'],old['rebalance_count']],check[7:11],atol=1e-9,rtol=0)
            save(O/'results.csv',pd.DataFrame(rows))
if __name__=='__main__':run()
