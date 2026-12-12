"""AW-DR DR-4 research replay with independent defense sleeves."""
import argparse
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_awdr as dr
from tools.market.all_weather_awdr2 import moment
from tools.market.all_weather_stage1r import csv, js, sha
from tools.market.all_weather_v21 import engine, metrics, pipe_a

OUT=dr.REPORT.parent/'dr-4'
PIN='9873338b8db2837bebcfa00b0671c8c7ef406940'
DR2_PIN='45676560ae93fe288f516021f8d1e7135b9a613e'
DEF=np.array([1,2,3,4])
EQ=np.array(dr.EQ)
MODELS=('DEF-COND','DEF-COND105','DEF-COND147','DEF-TREND','DEF-EULER','DEF-BIL')
MATCHES=('CASH-UNIFORM','CASH-LEGS','STOCK-BIL','STOCK-IEF','VOL-MATCH','BETA-MATCH')
BASE=('A0','RB40','SPY')
FAMILY=('A0','RB40',*MATCHES)
FEE=dr.COSTS
MODES=dr.MODES
BOOK_COL=['w_'+a for a in dr.ASSETS]


def freeze(out,decision):
    ticket=json.loads(decision.read_text('utf8'))
    assert ticket['review_id']=='AW-DR-DR2-REVIEW-4567656-v1'
    assert ticket['next_task']['authorization']=='AUTHORIZED' and ticket['next_task']['primary']=='DEF-COND'
    spec=dict(execution_protocol='1.0.2',decision=ticket,input_commit=PIN,upstream_dr2=DR2_PIN,
      windows=['2008-06-02','2026-11-30'],primary='DEF-COND',
      variants={k:f'awdr4-{k.lower()}@1.0.0' for k in (*MODELS,*MATCHES,'FIXED')},
      stats=dict(references=FAMILY,blocks=[21,63,126],draws=2000,seed=20261211,
                 correction='Two-sided Bonferroni within the eight DEF-COND paired reference contrasts, per block length. A0 is the stage gate.',
                 walk_forward='Annual evaluations of the single chronological replay use only the original fixed past-close rules. Same already-seen history, no fitted year coefficients.'),
      clock='Completed close, next regular open. Month marks merge all eligible instructions. Defense-only events preserve all other actual shares. Freeze-share delay keeps shares, freeze-target delay re-sizes only order-eligible legs on defense-only events.',
      euler='210-day 25% diagonal shrink covariance of seven assets including BIL. Use the unmodified current RB40 monthly order target after its original commodity guard. The history median uses only prior valid closes.',
      matches='All retrospective fits use 10bp realized exposure only. Cash controls retain the parent route and apply constant defense coefficients. The leg ratio is DEF-COND mean actual leg / RB40 mean actual leg; fit one common scalar to mean BIL with scales clipped to [0,1]. Static BIL/IEF use fixed RB40 mean stock split and fit actual mean stock. IEF cannot exceed 65%, and any remainder earns BIL. Vol/Beta controls use the RB40 mean risky composition and one scalar fitted to their respective exposure. Reuse fits across fees and delays.',
      events='Maximal contiguous periods with at least one DEF-COND cut known at the executed next open; group simultaneous cuts; exclude sample endpoints for complete-event count. Predefined pressure windows and joint daily pressure used for descriptive conditioning.',
      attribution='Frozen close-to-close path decomposition: apply parent starting weights to asset returns, then isolate intended defense-to-BIL overlay, residual implementation/drift, and execution and fee bridges. Separately report realized defense, stock, BIL and costs. Use exact daily linked wealth for strategy comparisons.',
      stage='Original DR-1/DR-2 gates including ES95, DD, costs, delays, segments, neighbors, leaveouts and multiple comparison. Final also requires SPY CAGR and Calmar.',
      reuse='FIXED reuses exact RB40 reference. No additional experiment for evidence mapping or C/D protocol.')
    p=out/'protocol.json'
    spec=json.loads(json.dumps(spec))
    if p.exists():assert json.loads(p.read_text('utf8'))==spec
    else:js(p,spec)
    return spec


def conditional(r,t,n):
    sample=r[max(0,t-n+1):t+1][:,[0,5,*DEF]]
    if len(sample)!=n:return np.full(4,np.nan),0
    complete=sample[np.isfinite(sample).all(axis=1)]
    eq=complete[:,:2].mean(axis=1)
    take=eq<0.
    table=complete[take,2:]
    count=int(take.sum())
    if count<20:return np.full(4,np.nan),count
    x=eq[take]-eq[take].mean()
    y=table-table.mean(axis=0)
    den=np.sqrt((x@x)*np.sum(y*y,axis=0))
    return np.divide(x@y,den,out=np.full(4,np.nan),where=den>0.),count


def signals(m,parent_packets):
    asset=np.c_[m.returns,m.cash_returns].copy()
    asset[0]=np.nan
    arrays={k:np.ones((len(m.dates),4)) for k in MODELS}
    monthly={}
    history=[[] for _ in DEF]
    for t in m.month_ends:
        row={}
        for model,n in [('DEF-COND',126),('DEF-COND105',105),('DEF-COND147',147)]:
            score,count=conditional(asset,t,n)
            row[model]=np.where(score>0,.75,1.)
            row[model+'_corr']=score
            row[model+'_n']=count
        score=row['DEF-COND_corr']
        row['DEF-BIL']=np.full(4,.75 if np.all(np.isfinite(score)&(score>0)) else 1.)
        obj=np.ones(4)
        marginal=np.full(4,np.nan)
        if t>=210 and np.isfinite(asset[t-209:t+1]).all():
            covariance=pipe_a.estimate(asset,t)
            w=dr.full(parent_packets[t][0])
            p=covariance@w
            if w@p>0:
                marginal=p[DEF]/np.sqrt(w@p)
                for j,x in enumerate(marginal):
                    h=history[j]
                    obj[j]=.75 if len(h)>=12 and x>0 and w[DEF[j]]*x>0 and x>np.median(h[-12:]) else 1.
                    h.append(x)
        row['DEF-EULER']=obj
        row['marginal']=marginal
        monthly[t]=row
    for k in MODELS:
        if k=='DEF-TREND':continue
        cur=np.ones(4)
        for t in range(len(asset)):
            if t in monthly:cur=monthly[t][k]
            arrays[k][t]=cur
    closes=pd.DataFrame(m.closes[:,DEF])
    mean=closes.rolling(126,min_periods=126).mean()
    below=(closes<mean).rolling(2).sum().eq(2).to_numpy()
    above=(closes>mean).rolling(3).sum().eq(3).to_numpy()
    state=np.ones(4)
    for t in range(len(asset)):
        state=np.where(below[t],.75,np.where(above[t],1.,state))
        arrays['DEF-TREND'][t]=state
    return arrays,monthly


def orders(m,book,guard,scales,bps,mode='regular',packets=None):
    """Replay dated orders and preserve frozen share/dollar delay semantics."""
    dates=m.dates
    ratio=bps/1e4
    shares=np.zeros(6)
    cash=nav=engine.CAPITAL
    opening=None
    packet={} if packets is None else packets
    held=np.zeros(6)
    daily,executions=[],[]
    months=set(book)
    residual=0.
    def build(t):
        nonlocal opening
        if t in months:
            opening=book[t].copy()
            goal=opening.copy()
            if guard[t]:goal[4]*=.5
            goal[DEF]*=scales[t]
            active=np.ones(6,dtype=bool)
        else:
            changed=scales[t]!=scales[t-1]
            guard_changed=guard[t]!=guard[t-1] and opening[4]>0.
            active=np.zeros(6,dtype=bool)
            active[DEF]=changed
            active[4]|=guard_changed
            if not active.any():return
            goal=held.copy()
            desired=opening[DEF]*scales[t]
            desired[-1]*=.5 if guard[t] else 1.
            for j,k in enumerate(DEF):
                if not active[k]:continue
                decrease=changed[j] and scales[t,j]<scales[t-1,j] or k==4 and guard_changed and guard[t]
                goal[k]=min(goal[k],desired[j]) if decrease else max(goal[k],desired[j])
            # Funding limits apply only to the intended new buys on defense-only closes.
            floor=np.minimum(goal,held)
            added=goal-floor
            for group,cap in [([1,2],.65),([3],.30),([4],.30)]:
                n=added[group].sum()
                if n>0:added[group]*=min(1.,max(0.,cap-floor[group].sum())/n)
            n=added.sum()
            if n>0:added*=min(1.,max(0.,1.-floor.sum())/n)
            goal=floor+added
            assert np.array_equal(goal[EQ],held[EQ])
        assert np.isfinite(goal).all() and goal.sum()<=1.+1e-10 and goal.min()>=0.
        packet[t]=(goal,nav*goal/m.closes[t],active)
    lag=1 if mode=='regular' else 2
    if mode=='regular':build(m.start-1)
    for t in range(m.start,len(dates)):
        prev=nav
        o,c=m.opens[t],m.closes[t]
        carry=cash*(m.bill_open[t]/m.bill_close[t-1]-1.)
        cash+=carry
        pnl=shares*(o-m.closes[t-1])
        charge=notional=0.
        clock=''
        signal=t-lag
        if signal in packet:
            goal,desired,active=packet[signal]
            desired=desired.copy()
            if mode==MODES[2]:desired[active]=nav*goal[active]/m.closes[t-1,active]
            desired[~active]=shares[~active]
            after,cash,notional,charge=engine.fill(shares,cash,desired,o,ratio,ratio,False)
            trade=(after-shares)*o
            np.testing.assert_allclose(charge,(abs(trade).sum()+abs(trade.sum()))*ratio,atol=5e-9,rtol=0.)
            if not active[EQ].any():assert np.array_equal(after[EQ],shares[EQ])
            clock=dates[signal]
            executions.append((clock,dates[t],charge,notional,signal in months,*goal,*desired,*(after-shares)))
            shares=after
        inner=cash*(m.bill_close[t]/m.bill_open[t]-1.)
        cash+=inner
        pnl+=shares*(c-o)
        nav=float(cash+shares@c)
        residual=max(residual,abs(nav-prev-pnl.sum()-carry-inner+charge))
        assert residual<1e-7 and cash>=0 and nav>0 and shares.min()>=0
        held=shares*c/nav
        daily.append((dates[t],t,nav,charge,notional/prev,cash,carry+inner,clock,*held,cash/nav,*pnl))
        if mode=='regular':build(t)
    assets=dr.ASSETS[:-1]
    f=pd.DataFrame(daily,columns=['date','t','nav','cost','turnover','cash','reserve_pnl','signal_date',
                                  *BOOK_COL,*['pnl_'+k for k in assets]])
    o=pd.DataFrame(executions,columns=['signal_date','execution_date','fee','notional','scheduled',
              *[f'{j}_{k}' for j in ('target','planned_shares','shares_delta') for k in assets]])
    np.testing.assert_allclose(f[BOOK_COL].sum(axis=1),1.,atol=3e-12,rtol=0.)
    assert abs(o.fee.sum()-f.cost.sum())<1e-7
    return f,o,packet,residual


def replay(bank,m,key,b,guard,book,scales):
    f,o,p,e=orders(m,book,guard,scales,b)
    bank[key,b,'regular']=f,o,e
    for mode in MODES[1:]:
        f,o,_,e=orders(m,book,guard,scales,b,mode,p)
        bank[key,b,mode]=f,o,e


def bisect(test,target,low,high,increasing):
    best=(float('inf'),low)
    for value in (low,high):
        best=min(best,(abs(test(value)-target),value))
    for _ in range(15):
        middle=(low+high)/2
        observed=test(middle)
        best=min(best,(abs(observed-target),middle))
        if (observed<target)==increasing:low=middle
        else:high=middle
    return best[1]


def matches(m,bank,guard,parent):
    f=bank['DEF-COND',10,'regular'][0]
    rb=bank['RB40',10,'regular'][0]
    q=f[BOOK_COL].to_numpy()
    ref=rb[BOOK_COL].mean().to_numpy()
    qmean=q.mean(axis=0)
    rf=m.cash_returns[m.start:]
    spy=metrics.returns(bank['SPY',10,'regular'][0])
    desired=moment(metrics.returns(f),q,spy,rf)
    result,fit=[],[]
    blank=np.zeros_like(guard)
    ones=np.ones((len(m.dates),4))
    for k in ('CASH-UNIFORM','CASH-LEGS'):
        legs=np.ones(4) if k=='CASH-UNIFORM' else np.minimum(1.,qmean[DEF]/ref[DEF])
        def setup(x):return np.broadcast_to(np.minimum(1.,x*legs),ones.shape).copy()
        def value(x):return orders(m,parent,guard,setup(x),10)[0].w_BIL.mean()
        v=bisect(value,desired['CASH'],0.,max(1.,float(np.max(1./np.maximum(legs,1e-9)))),False)
        scales=setup(v)
        result.append((k,parent,guard,scales))
        fit.append(dict(route=k,metric='CASH',target=desired['CASH'],parameter=v,
                        **{f'scale_{dr.ASSETS[ix]}':float(s) for ix,s in zip(DEF,scales[0],strict=True)}))
    stock=ref[EQ]/ref[EQ].sum()
    parent_composition=ref[:-1]/ref[:-1].sum()
    for k,g in [('STOCK-BIL','STOCK'),('STOCK-IEF','STOCK'),('VOL-MATCH','VOL'),('BETA-MATCH','BETA')]:
        def book(value):
            if g=='STOCK':
                w=np.zeros(6)
                w[EQ]=value*stock
                if k=='STOCK-IEF':w[2]=min(.65,1.-value)
            else:w=value*parent_composition
            return {t:w.copy() for t in m.month_ends}
        def val(value):
            tmp=dr.x1.replay(m,k,book(value),blank,10)[0]
            return moment(metrics.returns(tmp),tmp[BOOK_COL].to_numpy(),spy,rf)[g]
        low,high=(0.,.65) if g=='STOCK' else (0.,1.)
        v=bisect(val,desired[g],low,high,True)
        result.append((k,book(v),blank,ones))
        fit.append(dict(route=k,metric=g,target=desired[g],parameter=v))
    return result,fit


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=OUT)
    ap.add_argument('--decision',type=Path,default=OUT/'planning-decision.json')
    args=ap.parse_args()
    out=args.out
    out.mkdir(parents=True,exist_ok=True)
    spec=freeze(out,args.decision)
    frozen=json.loads((dr.REPORT/'manifest.sha256.json').read_text('utf8'))
    for n in ('daily_nav_all.csv.gz','strategy_comparison.csv'):assert sha(dr.REPORT/n)==frozen['files'][n]
    for p,h in frozen['sources'].items():assert sha(dr.ROOT/p)==h,p
    m,base,guard=dr.x2.load_frozen()
    books,flags,_=dr.make_books(m,base,guard)
    bank={}
    for k in BASE:
        for b in FEE:dr.ledger_one(k,books[k],flags[k],m,b,bank)
    prior=pd.read_csv(dr.REPORT/'daily_nav_all.csv.gz').query('route in @BASE')
    error=0.
    for key,q in prior.groupby(['route','bps','mode']):
        f=bank[key][0]
        assert q.date.tolist()==f.date.tolist()
        error=max(error,float(np.max(abs(q.nav.to_numpy()-f.nav.to_numpy()))))
    assert len(prior)==27*(len(m.dates)-m.start) and error<2e-7
    _,_,parent_packet,_=dr.x1.replay(m,'RB40',books['RB40'],guard,10)
    scales,month=signals(m,parent_packet)
    one=np.ones_like(scales['DEF-COND'])
    unity=orders(m,books['RB40'],guard,one,10)[0]
    np.testing.assert_allclose(unity.nav,bank['RB40',10,'regular'][0].nav,atol=2e-7,rtol=0.)
    prefixes=[]
    for stop in ('2009-03-12','2018-02-06','2022-06-14','2025-04-09'):
        end=m.dates.index(stop)+1
        sub=replace(m,dates=m.dates[:end],returns=m.returns[:end],cash_returns=m.cash_returns[:end],
                    closes=m.closes[:end],month_ends=tuple(t for t in m.month_ends if t<end))
        test,_=signals(sub,parent_packet)
        for k in MODELS:
            assert np.array_equal(test[k],scales[k][:end])
            prefixes.append(dict(route=k,through=stop,sessions=end-m.start,identical=True))
    csv(out/'prefix_checks.csv',prefixes)
    js(out/'baseline_reproduction.json',dict(status='PASS',maximum_nav_error_usd=error,paths=27,fixed_alias='RB40',regular_unity_exact=True))
    print('Frozen A0, RB40 and SPY reproduced',flush=True)
    for k,t in list(bank.items()):
        if k[0]=='RB40':bank['FIXED',k[1],k[2]]=t
    for k in MODELS:
        for b in FEE:replay(bank,m,k,b,guard,books['RB40'],scales[k])
    controls,fit=matches(m,bank,guard,books['RB40'])
    for k,book,g,signals_matrix in controls:
        for b in FEE:replay(bank,m,k,b,g,book,signals_matrix)
    from tools.market.all_weather_awdr4_analysis import analyze
    analyze(out,m,bank,month,scales,fit,spec)


if __name__=='__main__':main()
