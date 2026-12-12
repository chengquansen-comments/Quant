"""016–021 point-in-time target generation and independent funded replays."""
from dataclasses import replace
import json

import numpy as np
import pandas as pd

from tools.market.all_weather_awrr_alpha_inputs import FACTORS,OUT,PREV,ROOT
from tools.market.all_weather_awrr_batch import base
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import js,sha
from tools.market.all_weather_v21 import engine,metrics


PLAN='c5a7e115e4dae0be8c5e58789f895b76766ba5f3'
SYMBOLS=[*base.FULL[:-1],*FACTORS,'HYG','LQD','EFA','EEM']
FULL=SYMBOLS+['BIL']
IDX={k:i for i,k in enumerate(FULL)}
STOCK=[IDX[k] for k in ['SPY','QQQ',*FACTORS,'EFA','EEM']]
GROUPS=[(STOCK,.65),([1,2],.65),([3],.30),([4],.30),([11,12],.20)]
MODES=base.dr.MODES
SCENARIOS=[(10,'regular'),(20,'regular'),(10,MODES[1]),(10,MODES[2])]
SLOTS=['SPY','EFA','EEM','IEF','GLD','DBC']
PRIMARY={'FACTOR':'B','ROT':'FACTOR','CARRY':'CASH','TREND':'HOLD','RISK':'FIX'}


def get_inputs():
    meta=json.loads((OUT/'input_receipt.json').read_text('utf8'))
    for file,digest in meta['files'].items():
        assert sha(ROOT/file)==digest,file
    original,_,g=base.dr.x2.load_frozen()
    b=pd.read_csv(PREV/'base_targets.csv',float_precision='round_trip')
    panel=pd.read_csv(PREV/'panel.csv.gz',float_precision='round_trip').set_index('date')
    factors=pd.read_csv(OUT/'factor_prices.csv.gz',float_precision='round_trip').set_index('date')
    assert panel.index.tolist()==original.dates and np.array_equal(panel.guard,g)
    panel=panel.join(factors,how='left')
    start=original.dates.index(meta['first_open'])
    assert original.dates[start-1]==meta['first_signal'] and len(original.dates)-start==meta['dates']
    opens=panel[['open_'+a for a in SYMBOLS]].to_numpy()
    close=panel[['close_'+a for a in SYMBOLS]].to_numpy()
    assert np.isfinite(opens[start-253:]).all() and np.isfinite(close[start-253:]).all()
    volume=panel[['volume_'+s for s in SYMBOLS[6:]]].to_numpy()
    assert np.all(volume[start-253:]>0)
    positions={original.dates.index(row.date):np.r_[row[1:],np.zeros(len(SYMBOLS)-6)].astype(float)
               for row in b.itertuples(index=False) if meta['first_signal']<=row.date<meta['end']}
    assert min(positions)==start-1 and len(positions)==131
    m=replace(original,opens=opens,closes=close,start=start,month_ends=tuple(positions))
    reference=base.verified('paths/A0-targets.csv')
    a0=pd.read_csv(reference,float_precision='round_trip').set_index('date')
    a={}
    for t in positions:
        row=a0.loc[original.dates[t]]
        w=np.zeros(len(SYMBOLS))
        w[:5]=[row.Equity,row.TLT,row.IEF,row.GLD,row.DBC*(2 if g[t] else 1)]
        a[t]=w
    return m,g,positions,a,original


def cap(w):
    pre=w.copy()
    for ix,limit in GROUPS:
        if pre[ix].sum()>limit:pre[ix]*=limit/pre[ix].sum()
    assert pre.min()>=0 and pre.sum()<=1.+1e-10
    return pre


def guarded(w,on):
    v=w.copy()
    if on:v[4]*=.5
    return np.r_[v,1.-v.sum()]


def build(m,g,base_book,a0,write=True):
    books={}
    targets,signals,budgets=[],[],[]
    c=np.c_[m.closes,m.bill_close]
    for t,parent in base_book.items():
        day=m.dates[t]
        ret=c[t-125:t+1]/c[t-126:t]-1.
        momentum=np.log(c[t]/c[t-126])-np.log(c[t,0]/c[t-126,0])
        ranked=sorted(FACTORS,key=lambda k:(-momentum[IDX[k]],k))
        equity=parent[0]+parent[5]
        factor=parent.copy()
        factor[[0,5]]*=.5
        half=factor.copy()
        half[0]+=equity/2
        rot=factor.copy()
        for i,k in enumerate(ranked):
            factor[IDX[k]]=equity/10
            rot[IDX[k]]=equity*(5-i)/30
        credit=np.zeros_like(parent)
        credit[[11,12]]=.5
        rates=np.zeros_like(parent)
        rates[[1,2]]=.5
        trend=np.zeros_like(parent)
        passive=np.zeros_like(parent)
        gap=np.log(c[t]/c[t-252])-np.log(c[t,-1]/c[t-252,-1])
        for k in SLOTS:
            j=IDX[k]
            passive[j]=1./6
            trend[j]=(gap[j]>0.)/6.
        signals.append(dict(date=day,trade=m.dates[t+1],ranked='|'.join(ranked),
               **{'rel126_'+k:momentum[IDX[k]] for k in FACTORS},**{'rel252_'+k:gap[IDX[k]] for k in SLOTS}))
        subs=np.stack([guarded(w,g[t]) for w in (rot,credit,trend)])
        covariance=np.cov(subs@ret.T,ddof=1)*252.
        vol=np.sqrt(np.maximum(0.,np.diag(covariance)))
        fixed=np.array([.8,.1,.1])
        allocation=fixed/np.maximum(vol,.01)
        allocation/=allocation.sum()
        allocation[1:]=np.clip(allocation[1:],.05,.15)
        allocation[0]=1.-allocation[1:].sum()
        core,carry,follow=allocation
        combine=core*rot+carry*credit+follow*trend
        candidates={'A0':a0[t],'B':parent,'HALF-SPY':half,'FACTOR':factor,'ROT':rot,
            'CASH':.8*parent,'CARRY':.8*parent+.2*credit,'RATES':.8*parent+.2*rates,
            'TREND':.8*parent+.2*trend,'HOLD':.8*parent+.2*passive,
            'FIX':.8*rot+.1*credit+.1*trend,'RISK':combine,
            'NO-CARRY':core*rot+follow*trend,'NO-TREND':core*rot+carry*credit,
            'NO-FACTOR':core*parent+carry*credit+follow*trend}
        for k in ['TLT','IEF','GLD','DBC']:
            drop=parent.copy()
            drop[IDX[k]]=0.
            candidates['NO-'+k]=drop
        for k,weight in [('RISK',allocation),('FIX',fixed)]:
            contribution=weight*(covariance@weight)
            variance=contribution.sum()
            euler=contribution/variance
            assert abs(euler.sum()-1)<1e-12
            joint=guarded(candidates[k],g[t])
            np.testing.assert_allclose(weight@subs,joint,atol=2e-12,rtol=0)
            np.testing.assert_allclose(np.std(ret@joint,ddof=1)**2*252.,variance,atol=1e-12,rtol=0)
            budgets.append(dict(date=day,route=k,sigma=np.sqrt(variance),
                 **{name+'_'+sleeve:v[i] for name,v in [('capital',weight),('vol',vol),('rc',euler)]
                    for i,sleeve in enumerate(('ROT','credit','trend'))},
                 **{name:covariance[i,j]/(vol[i]*vol[j]) if vol[i]*vol[j]>0 else np.nan
                    for name,i,j in [('corr_rot_credit',0,1),('corr_rot_trend',0,2),('corr_credit_trend',1,2)]}))
        if t==m.start-1:
            candidates['SPY']=np.eye(1,len(SYMBOLS))[0]
        for k,v in candidates.items():
            pre=v if k=='SPY' else cap(v)
            post=guarded(pre,g[t])
            assert post.min()>=-1e-10
            books.setdefault(k,{})[t]=pre
            targets.append(dict(date=day,trade=m.dates[t+1],route=k,active_guard=bool(g[t] and pre[4]>0.),
                                pre_DBC=pre[4],clipped=v.sum()-pre.sum(),**dict(zip(FULL,post,strict=True))))
    if write:
        save(OUT/'targets.csv',pd.DataFrame(targets))
        save(OUT/'signals.csv',pd.DataFrame(signals))
        save(OUT/'budget_euler.csv',pd.DataFrame(budgets))
    return books


def replay(m,g,book,k,bps,mode,orders=None):
    units=np.zeros(len(SYMBOLS))
    nav=cash=engine.CAPITAL
    rate=bps/1e4
    lag=1 if mode=='regular' else 2
    packets={} if mode=='regular' else orders
    dbc=None
    daily,fills=[],[]
    error=0.
    for t in range(m.start-1,len(m.dates)):
        if t>=m.start:
            previous=nav
            o,c=m.opens[t],m.closes[t]
            carry=cash*(m.bill_open[t]/m.bill_close[t-1]-1)
            cash+=carry
            pnl=units*(o-m.closes[t-1])
            fee=notional=0.
            signal=t-lag
            if signal in packets:
                goal,plan=packets[signal]
                if k=='SPY' and mode=='regular':
                    plan=cash*goal/o
                    packets[signal]=(goal,plan)
                if mode==MODES[2]:plan=previous*goal/m.closes[t-1]
                new,cash,notional,fee=engine.fill(units,cash,plan,o,rate,rate,False)
                delta=new-units
                money=delta*o
                assert abs((abs(money).sum()+abs(money.sum()))*rate-fee)<1e-8
                after=new*o/(cash+new@o)
                scheduled=signal in book
                if not scheduled:assert np.max(abs(np.delete(delta,4)))<1e-8 or mode!=MODES[0]
                fills.append((m.dates[signal],m.dates[t],scheduled,fee,notional,after[STOCK].sum(),
                       any(goal[ix].sum()>limit+1e-10 for ix,limit in GROUPS),
                       any(after[ix].sum()>limit+1e-10 for ix,limit in GROUPS),*goal,*delta))
                units=new
            intraday=cash*(m.bill_close[t]/m.bill_open[t]-1)
            cash+=intraday
            pnl+=units*(c-o)
            nav=float(cash+units@c)
            error=max(error,abs(nav-previous-pnl.sum()-carry-intraday+fee))
            assert cash>=0. and nav>0 and units.min()>=0. and error<1e-7
            held=units*c/nav
            daily.append((m.dates[t],nav,fee,notional/previous,cash,carry+intraday,pnl[STOCK].sum(),
                      pnl.sum()-pnl[STOCK].sum(),*held,cash/nav))
        if mode!='regular' or t+1==len(m.dates):continue
        if t in book:
            goal=book[t].copy()
            dbc=goal[4]
            if g[t]:goal[4]*=.5
        elif g[t]!=g[t-1] and dbc>0:
            goal=base.forced_weights(held,dbc,g[t],g[t-1])
        else:continue
        assert goal.min()>=0 and goal.sum()<=1.+1e-9
        packets[t]=(goal,nav*goal/m.closes[t])
    f=pd.DataFrame(daily,columns=['date','nav','cost','turnover','cash','reserve_pnl','stock_pnl','other_pnl',
                                  *['w_'+s for s in FULL]])
    trades=pd.DataFrame(fills,columns=['signal','trade','scheduled','fee','notional','stock_after','target_breach',
                   'after_breach',*['target_'+s for s in SYMBOLS],*['change_'+s for s in SYMBOLS]])
    calendar={d:t for t,d in enumerate(m.dates)}
    assert trades.trade.is_unique and (trades.trade.map(calendar)-trades.signal.map(calendar)==lag).all()
    assert abs(f.cost.sum()-trades.fee.sum())<1e-7
    if k!='SPY':assert not (trades.scheduled & trades.target_breach).any()
    return f,trades,packets,error


def main():
    m,g,parent,a0,original=get_inputs()
    books=build(m,g,parent,a0)
    from tools.market.all_weather_awrr_alpha_analysis import run
    run(m,g,parent,a0,original,books)


if __name__=='__main__':main()
