"""Offline FH-DUAL-K replay. The existing Z6 and Z7 account engines own execution."""
from collections import Counter
from datetime import date
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
import argparse
import csv
import io
import json
import math
import time

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market.jm8_v11 import write_frozen
from tools.soxs_template import backtest_catalog as catalog
from tools.soxs_template import fh_k_marginal as parent
from tools.soxs_template import fh_dual_k_model as model
from tools.soxs_template import z2_robustness as checks
from tools.soxs_template import z6_control_run_r1 as short
from tools.soxs_template import z7_inventory_run as metals
from tools.soxs_template import z7_timing_run as timing


ROOT=catalog.ROOT/"fh-dual-k-r1_20261222"
VERSION="1.0.1"
START="2021-10-06"
END="2026-12-10"
FLOW=metals.key("flow",504,504,0)
THREE=metals.key("three",504,504,0)
PARENTS={"S4":short.global4, "S117":short.dynamic, "G":THREE+"-K0", "F":FLOW}
BOOKS={"S4":"S4","S117":"S117","G":"G","F":"F","G_book":"G","F_book":"F"}
PAIRS=["stock_only","ratio_only"]
COMPARATORS={"S4":[short.ten,short.dynamic,short.v7],"S117":[short.global4,short.ten,short.v7],
             "G":[metals.severe,FLOW],"F":[metals.severe],
             "G_book":[metals.core,metals.defid,FLOW],"F_book":[metals.core,metals.defid]}
INPUTS=[*parent.SOURCES,metals.root,metals.prev.root,timing.root,
        catalog.ROOT/"fh-k-regimes_20261222",catalog.ROOT/"fh-k-state-bounds_20261222"]


def clean(value):
    return json.loads(json.dumps(value,default=lambda v:v.tolist(),allow_nan=False))


def write_csv(name,rows):
    buffer=io.StringIO(newline="")
    writer=csv.DictWriter(buffer,list(dict.fromkeys(k for row in rows for k in row)))
    writer.writeheader()
    writer.writerows(rows)
    payload=buffer.getvalue().encode("utf-8-sig")
    path=ROOT/name
    if path.exists():
        assert path.read_bytes()==payload,name
    else:
        atomic_write(path,payload)


def label(book,arm):
    return f"FH-DK-{book}-{arm}@{VERSION}"


def family(book):
    return model.VARIANTS+([] if book.startswith("S") else PAIRS)


def sources():
    metals.init()
    ds,px,op,*_=short.pack("main","all","S")
    assert ds[-1301:]==metals.ds and ds[0]=="2017-01-03" and ds[-1]==END
    f,opening,closes,_,_=metals.first.source["sip"]
    assert f[1:]==ds and f[0]=="2016-12-30"
    p=np.asarray(closes)
    o=np.asarray(opening)
    books={"SOXS":model.Market(ds,np.array(px),np.array(op),"SOXS")}
    for j,s in enumerate(["GLD","SLV"]):
        books[s]=model.Market(f,p[:,j],o[:,j],s)
    books["RATIO"]=model.Market(f,p[:,0]/p[:,1],o[:,0]/o[:,1],"RATIO",p,o)
    assert np.min(p)>0 and np.isfinite(o).all()
    return books


def support(books):
    counts={}
    for symbol,m in books.items():
        r=np.diff(np.log(m.price),prepend=np.log(m.price[0]))
        start=m.days.index(START)
        for sign in (1,-1):
            hit=sign*r>0
            idx=np.flatnonzero(hit & (np.arange(len(r))>=start) & (np.arange(len(r))<len(r)-1))
            starts=idx[np.diff(idx,prepend=-100)>5]
            keep=[]
            for i in idx:
                if i+6<len(m.days) and (not keep or i>=keep[-1]+5):
                    keep.append(int(i))
            counts[f"{symbol}/{sign}"]=dict(days=len(idx),nonoverlap=len(keep),
                clusters=len(starts),years=dict(Counter(m.days[i][:4] for i in starts)),
                min_prior504=int(min(hit[i-509:i-5].sum() for i in range(start,len(r)-1))))
    return counts


def freeze(books):
    files=[Path(__file__),Path(model.__file__),Path(short.__file__),Path(short.model.__file__),
           Path(metals.__file__),Path(metals.model.__file__),Path(checks.__file__),
           Path(short.old.ex.model.__file__),Path(metals.prev.model.__file__)]
    sources_verified={p.name:parent.verify(p) for p in INPUTS}
    events=metals.first.spans
    assert events==short.qc.partitions() or [list(p) for p in short.qc.partitions()]==events
    protocol=dict(strategy_id="FH-DUAL-K",strategy_version=VERSION,
        prior_run=parent.verify(catalog.ROOT/"fh-dual-k_20261222"),
        correction="Restore the parent K for insufficiently supported F sleeve observations. A fitted zero remains zero. No estimator or selection threshold change.",
        baseline=PARENTS,controls=COMPARATORS,variants={book:[label(book,k) for k in family(book)] for book in BOOKS},
        capital={"SOXS":1,"metal_cash":100000,"frozen_core":100000},orders_enabled=False,
        windows={"SOXS":"2017-01-03 to 2026-12-10","metal":"2016-12-30 close, first open 2017-01-03 to 2026-12-10",
                 "primary_reset":[START,END],"early_through":"2021-10-05","common_daily_returns":1300},
        costs={"main":{"turnover":.001,"short_annual":.03},"stress":{"turnover":.003,"short_annual":.08},
               "model":"Shared main fee for ex ante estimation. Charge actual simulated main or stress cost on the full account.",
               "alternative_SOXS":"inherited maker-touch proxy with historical distributions and contract funding only as sensitivity"},
        execution="New York close decision. Next regular open. G and F are cash-only with original G1.09.57 gates, USD 500 filter as in inventory engine. Book is a conditional Z3.73-20 third sleeve with 50% ceiling, staged 2.5/5pp additions and inherited collateral room. SOXS absolute short shares use inherited risk and pending control, gross exposure in 3x-equivalent units. No live orders. Full account compound paths.",
        parameters=dict(support=support(books),events=events,variants=model.MODELS,neighbor=model.NEIGHBORS,
           fit="Split by sign of each instrument return or GLD/SLV. SOXS upward price means loss for a short. Penalized conditional log gain centered by same-side recency mean. All labels enter on or after the sixth subsequent open. First feature t=258. Exponential half-life 252; start of trailing window is t-5-width. n>=30 and Kish>=30. Kernel score uses prior up/down semivariances over 5/21/63/252 days, downside shares and their differences plus five-day changes of both slopes. Delta capped at 4. Parent response until supported. No price or future sample assigned to prior dates.",
           orders="S4 base 4. S117 adds delta to existing combine1. Both use settled price P&L only if consistent with today's instrument return; no adjustment on disagreement. G replaces zero K in Z7.24 three channels. F replaces Z7.26 price-only response with new level. On disabled sides always keep respective parent. Lag maintains original hard limits. No re-fit on reviewed metrics.",
           trials="Up/down ablations; pooled; time-only; total-vol-only; only upside/downside; remove change; no long horizon; zero cost forecast; uncentered; bandwidth .75/1.25; penalty .75/1.25; rolling 504 and expanding. Metals add two asset channel ablations.",
           risk="cash, positivity, timing, realized amount and fees; point-in-time prefix checks; event replays replace K with parent, not remove market returns. Same-account exposure scaled to lower average, max mismatch .5%."),
        data_visibility={"type":"consumed_development","parents":sources_verified,
            "code":{p.name:parent.sha(p) for p in files},
            "signal":"SOXS split/adjusted archive. GLD/SLV original SIP history plus ten-day archived continuation. No real point-in-time claim."},
        scoring="Predeclared primary dual per book. Compare to matched parent, strong baselines separately. Both-cost Calmar improvement required. Profit, risk, robustness reported separately. z2-robustness@1.0.0: 126 and 252 head/tail, concentration, best-episode replays, neighbors, 1d delay, matched exposure, chronological expansion and rolling. Local 6/8-block PBO and DSR; cumulative same-clock where recoverable. Full selection history not independently verifiable; prospective pending. No promotion.",
        stop="One finite family. One audit and reconciliation. Preserve all failures, report whichever comparison fails. No retuning by results.")
    write_frozen(ROOT/"protocol.json",clean(protocol))
    return protocol


def compute_signals(books):
    ready=ROOT/"signals.npz"
    if ready.exists():
        expected=json.loads((ROOT/"signal_check.json").read_bytes())
        assert parent.sha(ready)==expected["sha256"]
        with np.load(ready) as blob:
            return {s:{k:blob[s+"_"+k] for k in [*model.VARIANTS,*["ready_"+v for v in model.VARIANTS]]} for s in books}
    signals={}
    arrays={}
    rows=[]
    checks_done=[]
    for s,m in books.items():
        fit=model.train(m)
        signals[s]={**fit["chosen"],**{"ready_"+k:v for k,v in fit["available"].items()}}
        for k,v in signals[s].items():
            arrays[s+"_"+k]=v
        both=fit["both"]["dual"]
        n=fit["support"]
        for ix in [m.days.index(START),len(m.days)-380,len(m.days)-23]:
            cut=model.train(m.prefix(ix+1),{"dual":model.MODELS["dual"]})
            np.testing.assert_allclose(cut["both"]["dual"],both[:ix+1],rtol=1e-11,atol=1e-12)
            checks_done.append([s,m.days[ix]])
        assert np.all(n[:,:,2]<=np.arange(len(n))[:,None])
        for i,day in enumerate(m.days):
            row=dict(symbol=s,day=day,price_direction=int(np.sign(fit["change"][i])),
                     up=both[i,0],down=both[i,1],active=signals[s]["dual"][i],
                     natural=model.NATURAL[s],ready=int(fit["available"]["dual"][i]),n_up=int(n[i,0,0]),n_down=int(n[i,1,0]),
                     kish_up=n[i,0,1],kish_down=n[i,1,1],
                     up_last_label=m.days[int(n[i,0,2])] if n[i,0,0] else "",
                     down_last_label=m.days[int(n[i,1,2])] if n[i,1,0] else "")
            rows.append(row)
        print("fit",s,len(m.days),flush=True)
    write_csv("K.csv",rows)
    short.store(ready,**arrays)
    write_frozen(ROOT/"signal_check.json",dict(sha256=parent.sha(ready),prefix=checks_done,
        k_sha256=parent.sha(ROOT/"K.csv"),model=parent.sha(Path(model.__file__))))
    return signals


def soxs(book,arm,cost,window,signals,mode="normal",level=1.,omit=None,trace=False):
    data=short.pack(cost,window,"S",mode=="maker")
    days,px,_,_,_,phase,_=data
    info=short.info(window)
    signal=signals["SOXS"][arm][-len(days):]
    i=-1
    audit=[]
    def plan(state,x,q,pnl,price,eq,base,sign,arch,band,force):
        nonlocal i
        i+=1
        change=signal[i]
        if i==0 or (px[i]-px[i-1])*pnl>=0 or (omit and omit[0]<=i<omit[1]):
            change=0.
        def apply(st,active,held,profit,p,e,old,side,route,threshold,retry):
            inherited=old if book=="S117" else 4.
            k=inherited+change
            if trace:
                shadow=short.model.plan(short.cfg[short.global4],dict(st),active,held,profit,p,e,inherited,retry)
            actual=short.model.plan(short.cfg[short.global4],st,active,held,profit,p,e,k,retry)
            if trace:
                audit.append(dict(base_k=inherited,applied_k=k,delta=change,
                    order_effect=(actual[0]-shadow[0])*3*p/e,reason=actual[1],
                    direction=int(np.sign(px[i]-px[i-1])) if i else 0))
            return actual
        if book=="S4":
            return apply(state,x,q,pnl,price,eq,4.,sign,arch,band,force)
        return short.old.alt(state,x,q,pnl,price,eq,base,sign,arch,band,force,
                             phase[max(0,i-1)],info[i],short.old.everyone[short.dynamic],apply)[0]
    fees=short.fill(cost,"S","hits" if mode=="maker" else mode)
    values,records=short.ledger(data,short.controls,short.ten,plan,fees,info,mode=mode,scale=level,trace=trace)
    arr=np.asarray(values)
    assert len(arr)==len(days) and np.isfinite(arr).all() and arr[:,0].min()>0
    if trace:
        for r,details in zip(records,audit,strict=True):
            r.update(details)
    if arm=="parent" and level==1 and omit is None:
        baseline=short.path(cost,PARENTS[book],window,mode)
        np.testing.assert_allclose(arr,baseline,rtol=1e-10,atol=1e-11)
    return dict(nav=arr[:,0],turn=arr[:,1],exposure=arr[:,2],fee=arr[:,3]*np.r_[1.,arr[:-1,0]],
                borrow=arr[:,4],carry=arr[:,5],trace=records,calendar=arr[:,0],fills=arr[:,12],
                requested=arr[:,11],stress50=arr[:,13]*.5)


@lru_cache(4)
def metal_source(family):
    return metals.source(THREE if family=="G" else FLOW,"sip",True)


def metal(book,arm,cost,window,signals,mode="normal",level=1.,omit=None,trace=False):
    solo=not book.endswith("_book")
    family=BOOKS[book]
    long=window=="all"
    n=len(metals.prev.solo_dates) if long else len(metals.ds)
    data=(metals.prev.solo_ctx if solo else metals.prev.contexts)["sip",cost]
    if solo and not long:
        # Restart with new cash and flat positions instead of splicing an older inventory.
        data=SimpleNamespace(ds=metals.ds,nav=data.nav[-n:],calendar=data.calendar[-n:],ix=list(range(n)),
                             fee=data.fee,op=data.op[-n:],close=data.close[-n:],gross=data.gross[-n:],
                             stress=data.stress[-n:],room=data.room[-n:])
    source=metal_source(family)[-n:]
    tape=[]
    for i,row in enumerate(source):
        stage,week,method,codes,vol,_,mask,_=row
        selected=[]
        for j,s in enumerate(["GLD","SLV","RATIO"]):
            r,previous,_=codes[j]
            ref=previous if family=="F" else 0.
            use=(arm!="parent" and not (omit and omit[0]<=i<omit[1]) and
                 not (arm=="up_only" and r<=0 or arm=="down_only" and r>=0) and
                 not (arm=="stock_only" and j==2 or arm=="ratio_only" and j!=2))
            name="dual" if arm in PAIRS else arm
            k=float(signals[s][name][i-n]) if use and signals[s]["ready_"+name][i-n] else ref
            selected.append((r,k,-k*r/(1+r)))
        tape.append((stage,week,method,selected,vol,0,mask,0))
    y=metals.model.blend(data,tape,1. if solo else .5,lag=2 if mode=="delay" else 1,
                         level=level,trace=trace,solo=solo,funded=mode=="funded")
    nav=y["nav"]
    assert len(nav)==n and nav.min()>0 and np.isfinite(nav).all()
    np.testing.assert_allclose(nav,y["calendar"][data.ix],rtol=1e-11)
    expected=np.diff(data.nav)/data.nav[:-1]*nav[:-1]
    if mode=="funded":
        expected*=1-y["exposure"][:-1]
    np.testing.assert_allclose(np.diff(nav),expected+y["pnl"][1:].sum(1),atol=1e-6,rtol=1e-10)
    if arm=="parent" and family=="F" and not solo and mode=="normal" and level==1:
        with np.load(metals.root/(cost+".npz")) as saved:
            original=saved["data"][:,metals.keys.index(FLOW),0]
        np.testing.assert_allclose(nav,original,rtol=1e-10)
    return y


def replay(book,arm,cost,signals,window="test",**kwargs):
    fn=soxs if book.startswith("S") else metal
    return fn(book,arm,cost,window,signals,**kwargs)


def metrics(y,days,ref=None):
    nav=y["nav"]
    out=checks.engine.nav_stats(nav,days,y["exposure"],y["turn"])
    years=(date.fromisoformat(days[-1])-date.fromisoformat(days[0])).days/365.25
    charge=y["fee"][1:]/nav[:-1]
    calendar=y["calendar"]
    drawdown=1-calendar/np.maximum.accumulate(calendar)
    out.update(metals.first.risk(calendar))
    out.update(calendar_dd=float(drawdown.max()),calendar_calmar=out["cagr"]/max(drawdown.max(),1e-15),
               avg_exposure=float(y["exposure"][:-1].mean()),annual_fee=float(charge.sum()/years),
               annual_borrow=float(y["borrow"].sum()/years) if "borrow" in y else 0.,
               annual_carry=float(y["carry"].sum()/years) if "carry" in y else 0.,
               transactions_days=int(sum(y["turn"]>0)),cash_error=float(y.get("max_error",0)),
               stress50_peak=float(max(y["stress50"])) if "stress50" in y else None,
               coverage=float(y["fills"].sum()/y["requested"].sum()) if "fills" in y and y["requested"].sum()>0 else None)
    if ref is not None:
        base=np.diff(ref)/ref[:-1]
        r=np.diff(nav)/nav[:-1]
        for side,gain in [("up_capture",base>0),("down_capture",base<0)]:
            out[side]=float(r[gain].sum()/base[gain].sum()) if np.any(gain) else None
    return out


def matrix(books,signals):
    rows=[]
    for book in BOOKS:
        for cost in checks.COSTS:
            for window in (["test"] if book.endswith("_book") else ["test","all"]):
                days=metals.ds if window=="test" else books["SOXS"].days if book.startswith("S") else metals.prev.solo_dates
                fields=[]
                ledgers=[]
                ref=None
                for arm in family(book):
                    trace=window=="test" and arm in ("parent","dual")
                    y=replay(book,arm,cost,signals,window,trace=trace)
                    if ref is None:
                        ref=y["nav"]
                    rows.append(dict(book=book,cost=cost,window=window,mode="normal",arm=arm,
                                     version=label(book,arm),**metrics(y,days,ref)))
                    fields.append(np.column_stack([y[k] for k in ("nav","turn","exposure","fee")]))
                    if trace:
                        ledgers.extend([dict(arm=arm,**r) for r in y["trace"]])
                short.store(ROOT/f"{book}_{cost}_{window}.npz",data=np.stack(fields,axis=1))
                if ledgers:
                    write_csv(f"{book}_{cost}_ledger.csv",ledgers)
            for mode in (["delay","maker"] if book.startswith("S") else ["delay","funded"] if book.endswith("_book") else ["delay"]):
                base=None
                for arm in ("parent","dual","up_only","down_only"):
                    y=replay(book,arm,cost,signals,mode=mode)
                    if base is None:
                        base=y["nav"]
                    rows.append(dict(book=book,cost=cost,window="test",mode=mode,arm=arm,
                                     version=label(book,arm),**metrics(y,metals.ds,base)))
        print("replay",book,flush=True)
    write_csv("metrics.csv",rows)
    return rows


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--freeze-only",action="store_true")
    parser.add_argument("--fit-only",action="store_true")
    args=parser.parse_args()
    ROOT.mkdir(exist_ok=True)
    with catalog.catalog_lock(ROOT):
        books=sources()
        freeze(books)
        print("frozen",parent.sha(ROOT/"protocol.json"),flush=True)
        if args.freeze_only:
            return
        if (ROOT/"results.json").exists():
            print("verified",parent.verify(ROOT))
            return
        signals=compute_signals(books)
        if args.fit_only:
            return
        rows=matrix(books,signals)
        short.finish(ROOT,dict(paths=len(rows),variants=sum(len(family(b)) for b in BOOKS),trial="development"),
                     code=parent.sha(Path(__file__)))
        print(parent.verify(ROOT))


if __name__=="__main__":
    main()
