"""Audit FH-DUAL-K 1.0.1 using independent scalar roots and position reconstruction."""
from datetime import date
import math
from pathlib import Path

import numpy as np

from tools.soxs_template import fh_dual_k_run as experiment
from tools.soxs_template import fh_dual_k_audit as review

OUT=experiment.ROOT.with_name("fh-dual-k-checks-r1_20261222")


def signal_state(p, short):
    r=np.diff(np.log(p))*(-1 if short else 1)
    # Compute each statistic from an independent slice, not the training code's prefix sums.
    def series(end):
        pairs=[]
        for n in (5,21,63,252):
            v=r[end-1-n:end-1]
            pairs.append([np.mean(np.maximum(v,0.)**2),np.mean(np.minimum(v,0.)**2)])
        return np.array(pairs)
    def ratio(a,b):
        return np.divide(a-b,a+b,out=np.zeros_like(a),where=a+b>1e-20)
    def slopes(square):
        return ratio(square[:-1],square[1:]).T.flatten()
    out=[]
    for t in range(258,len(p)):
        powers=series(t)
        side=ratio(powers[:,1],powers[:,0])
        u=slopes(powers)
        out.append(np.r_[u,side[1],-np.diff(side),.5*(u-slopes(series(t-5)))])
    return np.array(out)


def secondary_solver(m,state,t,side):
    idx=np.arange(max(258,t-761),t-5)
    prices=m.price
    i=idx[(prices[idx]-prices[idx-1])*side>0]
    if len(i)<30:
        return 0.
    weight=np.exp(-math.log(2)*(t-6-i)/252.)
    delta=state[i-258]-state[t-258]
    w=weight*np.exp(-.5*np.sum(delta**2,axis=1))
    w=w/w.sum()
    if 1./np.sum(w**2)<30:
        return 0.
    prev,current=prices[i-1],prices[i]
    x=1.-prev/current
    a,b=m.opening[i+1],m.opening[i+6]
    y=(b-a)/current
    c=.001*(a+b)/current
    if m.symbol=="SOXS":
        x=-x/3
        calendar=np.array(m.days,dtype="datetime64[D]")
        holding=sum((calendar[i+k+1]-calendar[i+k]).astype(float)*prices[i+k]/current for k in range(1,6))
        y=(-y-.03*holding/365.)/3.
        c/=3.
    if m.symbol=="RATIO":
        a=m.pair_open[i+1]/m.pair_close[i]
        b=m.pair_open[i+6]/m.pair_close[i]
        y=(b[:,0]-a[:,0])-(b[:,1]-a[:,1])
        c=.001*np.sum(a+b,axis=1)
    y=y-np.average(y,weights=weight)
    def derivative(k,sign):
        slope=-x*y-sign*np.abs(x)*c
        return float(np.sum(w*(slope/(1+k*slope)-k*x**2)))
    if derivative(0,1)>0:
        l,h,sign=0.,4.,1
    elif derivative(0,-1)<0:
        l,h,sign=-4.,0.,-1
    else:
        return 0.
    for _ in range(48):
        mid=(l+h)/2
        if derivative(mid,sign)>0:
            l=mid
        else:
            h=mid
    return (l+h)/2


def compare_price_fit(market,krows):
    periods=market.days
    start=periods.index(experiment.START)
    state=signal_state(market.price,market.symbol=="SOXS")
    chosen=[]
    for i in range(start,len(periods)-1):
        row=krows[i]
        assert row["day"]==periods[i] and int(row["ready"])==int(int(row["price_direction"])!=0)
        for name in ("up","down"):
            assert row[name+"_last_label"]<=periods[i]
        if (i-start)%21==0 or i==len(periods)-2:
            for sign,label in [(1,"up"),(-1,"down")]:
                k=secondary_solver(market,state,i,sign)
                chosen.append(abs(k-float(row[label])))
    assert max(chosen)<1e-7
    groups=[]
    for sign,side in [(1,"up"),(-1,"down")]:
        ix=np.array([i for i in range(start,len(periods)-1) if int(krows[i]["price_direction"])==sign])
        measured=state[ix-258]
        vals=np.array([float(krows[i]["active"]) for i in ix])
        for key,mask in {"all":np.ones(len(ix),bool),"up5_and_down5_expand":(measured[:,0]>0)&(measured[:,3]>0),
                         "only_up5_expands":(measured[:,0]>0)&(measured[:,3]<=0),
                         "only_down5_expands":(measured[:,0]<=0)&(measured[:,3]>0),
                         "both_contract":(measured[:,0]<=0)&(measured[:,3]<=0)}.items():
            part=vals[mask]
            if len(part):
                groups.append(dict(symbol=market.symbol,side=side,state=key,n=len(part),minimum=float(part.min()),
                                   p10=float(np.quantile(part,.1)),median=float(np.median(part)),mean=float(part.mean()),
                                   p90=float(np.quantile(part,.9)),maximum=float(part.max()),
                                   positive=int(sum(part>0)),negative=int(sum(part<0)),flat=int(sum(part==0))))
    return dict(independent_roots=len(chosen),max_abs_error=max(chosen),states=groups)


def positions(book,cost,arm,markets):
    records=[r for r in experiment.short.read(experiment.ROOT/f"{book}_{cost}_ledger.csv") if r["arm"]==arm]
    n=len(records)+1
    nav=np.empty(n)
    if book.startswith("S"):
        market=markets["SOXS"]
        c,o=market.price[-n:],market.opening[-n:]
        share=float(records[0]["held"])-float(records[0]["trade"])
        nav[0]=1.
        cash=nav[0]-share*c[0]
        for i,r in enumerate(records):
            after=float(r["held"])
            delta=after-share
            traded=abs(delta*o[i+1])
            natural=(date.fromisoformat(r["execution"])-date.fromisoformat(r["signal"])).days
            borrow=-share*c[i]*natural*experiment.parent.COSTS[cost][1]/365.
            cash-=delta*o[i+1]+traded*experiment.parent.COSTS[cost][0]+borrow
            nav[i+1]=cash+after*c[i+1]
            share=after
    else:
        ctx=experiment.metals.first.ctx[cost]
        cl=np.asarray(ctx.close)
        op=np.asarray(ctx.op)
        q=np.zeros(2)
        nav[0]=cash=100000.
        for i,r in enumerate(records):
            nxt=np.array([float(r[s+"_qty"]) for s in ["GLD","SLV"]])
            fee=np.sum(abs(nxt-q)*op[i+1])*ctx.fee
            cash-=float((nxt-q)@op[i+1])+fee
            if book.endswith("_book"):
                cash+=nav[i]*(ctx.nav[i+1]/ctx.nav[i]-1)
            assert cash>=-1e-5
            nav[i+1]=cash+nxt@cl[i+1]
            q=nxt
    observed=np.asarray([float(r["nav"]) for r in records])
    err=float(np.max(abs(nav[1:]/observed-1)))
    assert err<1e-8
    return dict(account=book,cost=cost,arm=arm,n=len(records),max_relative_error=err)


def compare_versions():
    v0=experiment.ROOT.with_name("fh-dual-k_20261222")
    old=experiment.short.read(v0/"metrics.csv")
    new=experiment.short.read(experiment.ROOT/"metrics.csv")
    metadata=["book","cost","window","mode","arm"]
    drift=[]
    for left,right in zip(old,new,strict=True):
        assert all(left[k]==right[k] for k in metadata)
        if any(left[k]!=right[k] for k in left if k!="version"):
            drift.append({k:right[k] for k in metadata})
    assert all(r["book"].startswith("F") and (r["window"]=="all" or r["arm"]=="narrow") for r in drift)
    for book in experiment.BOOKS:
        for c in experiment.checks.COSTS:
            with np.load(v0/f"{book}_{c}_test.npz") as p:
                np.testing.assert_array_equal(p["data"][:,1],review.load(book,c)["dual"])
    with np.load(v0/"signals.npz") as a,np.load(experiment.ROOT/"signals.npz") as b:
        assert all(np.array_equal(a[k],b[k]) for k in a.files)
    return dict(changed=drift,primary_common_paths_equal=12,original_signals_unchanged=True)


def run():
    OUT.mkdir(exist_ok=True)
    with experiment.catalog.catalog_lock(OUT):
        markets=experiment.sources()
        roots=[experiment.ROOT,review.ROOT,experiment.ROOT.with_name("fh-dual-k_20261222"),
               review.ROOT.with_name("fh-dual-k-audit_20261222")]
        protocol=dict(strategy_id="FH-DUAL-K-CHECKS-R1",strategy_version=experiment.VERSION,
                      baseline=experiment.PARENTS,windows=[experiment.START,experiment.END],
                      costs=experiment.parent.COSTS,code_sha256=experiment.parent.sha(Path(__file__)),
                      data_visibility={r.name:experiment.parent.verify(r) for r in roots},
                      execution="Offline secondary calculation using direct slices, bracketed bisection, historical cash and position checks.",
                      scoring="Recalculate both sides every 21 sessions and at the last decision. All daily positions with a new cash book. Version deltas and conditional K observations.")
        experiment.write_frozen(OUT/"protocol.json",protocol)
        if not (OUT/"results.json").exists():
            tape=experiment.short.read(experiment.ROOT/"K.csv")
            checks={s:compare_price_fit(m,[r for r in tape if r["symbol"]==s]) for s,m in markets.items()}
            accounts=[positions(b,c,k,markets) for b in experiment.BOOKS
                      for c in experiment.checks.COSTS for k in ["parent","dual"]]
            results=dict(model=checks,accounts=accounts,correction=compare_versions())
            experiment.short.finish(OUT,experiment.clean(results),code=experiment.parent.sha(Path(__file__)))
        print(experiment.parent.verify(OUT))


if __name__=="__main__":
    run()
