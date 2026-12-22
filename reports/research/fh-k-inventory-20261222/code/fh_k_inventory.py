"""FH-K-INVENTORY. Offline full-ledger action decomposition and bounded feedback."""
from pathlib import Path
from types import SimpleNamespace
import json
import math
import sys
import numpy as np
from tools.soxs_template import fh_dual_k_run as r, fh_dual_k_audit as a
from tools.soxs_template.z6_k_rules_r2 import clone

OUT=r.ROOT.with_name("fh-k-inventory_20261222")
VERSION="1.0.0"
COSTS=a.COSTS
BOOKS=["S117","G","G_book"]
GATE=a.gate
TRIALS=["guard","low","high","rolling504","expanding"]
FAM={"S117":["parent","dual","up_only",*[f"mix{i:02}" for i in range(1,15)],"staged","room","variance",*TRIALS]}
for b in BOOKS[1:]:
    FAM[b]=["parent","dual","stock_only","unchanged","decay","clock","cap","fixed_cap",*TRIALS]
ID=lambda b,k: f"FH-KI-{b}-{k}@{VERSION}"
save=clone(r.write_csv,ROOT=OUT)
clip=r.metals.model.clip

def states(books):
    """Each t uses exactly the n returns ending at t-1."""
    out={}
    for s,m in books.items():
        x=np.diff(np.log(m.price))
        if s=="SOXS":
            x=-x
        for orient in (1,-1):
            for n in (5,63):
                z=np.full(len(m.days),np.nan)
                z[n+1:]=np.convolve(np.minimum(orient*x,0)**2,np.ones(n)/n,"valid")[:-1]
                out[s,orient,n]=z
    return out

def ratio(v,s,sign,i):
    x,y=[v[s,sign,n][i] for n in (5,63)]
    return x/y if y>0 and np.isfinite(x) else 1.

def split(q,t,u):
    keep=max(0.,min(q,u)-t)
    add=max(0.,u-t)-keep
    cut=min(0.,u-t)
    return keep,add,cut

def soxs(arm,cost,window,signals,v,mode="normal",level=1.,omit=None,trace=False):
    short=r.short
    raw=short.pack(cost,window,"S",mode=="maker")
    days,px,_,_,_,phase,_=raw
    n=len(days)
    info=short.info(window)
    signal=signals["SOXS"][arm if arm in ("rolling504","expanding") else "up_only"][-n:]
    cfg=short.cfg[short.global4]
    assert cfg[0]==0 and cfg[3]==.2
    i=-1
    last=False
    log=[]
    def plan(state,x,q,pnl,price,eq,base,sign,arch,band,force):
        nonlocal i
        i+=1
        dk=float(signal[i]) if i and px[i]>px[i-1] and pnl<0 and not (omit and omit[0]<=i<omit[1]) else 0.
        def apply(st,active,held,profit,p,e,old,side,route,threshold,retry):
            nonlocal last
            s0,s1=dict(st),dict(st)
            t,b0,d0=short.model.plan(cfg,s0,active,held,profit,p,e,old,retry)
            u,b1,d1=short.model.plan(cfg,s1,active,held,profit,p,e,old+dk,retry)
            keep,add,cut=split(held,t,u)
            unit=3*p/e
            ceiling=min(max(0.,5.1-3*active[1]),active[0]+(.0 if active[8] else .2))
            room=clip((ceiling-held*unit)/.2,0.,1.)
            vol=ratio(v,"SOXS",1,i-n)
            scale={"low":.75,"high":1.25}.get(arm,1.)
            # Only retain part of a cover. The next eligible session must be consecutive.
            fraction=(1. if last else .5)*(room if arm not in ("staged","variance") else 1.)
            if arm not in ("staged","room"):
                fraction/=1+scale*vol
            last=keep*unit>1.e-10 and room>0
            mask=int(arm[3:]) if arm.startswith("mix") else {"up_only":15,"parent":0}.get(arm,-1)
            if mask>=0:
                goal=t+sum(z for bit,z in enumerate((keep,add,cut)) if mask&(1<<bit))
                if mask==15:
                    goal=u
            else:
                goal=t+fraction*keep
                assert goal<=max(held,t)+1.e-10/unit
            assert min(t,u)-1.e-10/unit<=goal<=max(t,u)+1.e-10/unit
            use_queue=mask>=0 and mask&8
            st["pending"]=(s1 if use_queue else s0)["pending"]
            reason=b1 if goal!=t or mask==15 else b0
            if trace:
                log.append(dict(k0=old,proposal=old+dk,exposure=held*unit,limit=ceiling,
                        a0=t*unit,a1=u*unit,L=keep*unit,A=add*unit,C=cut*unit,
                        Q=(s1["pending"]-s0["pending"])*unit,short_long=vol,room=room,
                        g=fraction if mask<0 else None,actual=goal*unit,delta_action=(goal-t)*unit))
            return goal,reason,d1 if use_queue else d0
        return short.old.alt(state,x,q,pnl,price,eq,base,sign,arch,band,force,
            phase[max(0,i-1)],info[i],short.old.everyone[short.dynamic],apply)[0]
    fees=short.fill(cost,"S","hits" if mode=="maker" else mode)
    values,tape=short.ledger(raw,short.controls,short.ten,plan,fees,info,mode=mode,scale=level,trace=trace)
    z=np.asarray(values)
    if trace:
        for row,extra in zip(tape,log,strict=True):
            row.update(extra)
    return dict(nav=z[:,0],turn=z[:,1],exposure=z[:,2],fee=z[:,3]*np.r_[1.,z[:-1,0]],borrow=z[:,4],
        carry=z[:,5],trace=tape,calendar=z[:,0],fills=z[:,12],requested=z[:,11],stress50=z[:,13]*.5)

def metal(book,arm,cost,window,signals,v,**kw):
    if arm in ("parent","dual","stock_only"):
        return r.metal(book,arm,cost,window,signals,**kw)
    memory=[0.,0.]
    log=[]
    def wrap(data,tape,limit,**args):
        n=len(tape)
        i=-1
        def allocate(family,before,move,B,fee,vol,tilt,active,full,eligible,week,building,continued):
            nonlocal i
            i+=1
            j=1-active
            if not eligible:
                memory[:]=[0.,0.]
            speed=clip(ratio(v,"RATIO",1 if j==0 else -1,i-n),.25,4.)
            h={"low":3,"high":10}.get(arm,5)
            decay=1. if arm in ("cap","unchanged") else 2**(-(1 if arm in ("decay","fixed_cap") else speed)/h)
            goal,tilt,rel=r.metals.model.allocate("three",before,move,B,fee,vol,tilt*decay,
                          active,full,eligible,week,building,continued)
            if eligible and full:
                for k in range(2):
                    memory[k]=clip(memory[k]+continued[k]*clip(move[k],-.05,.05),-goal[k],.25*B)
                    goal[k]+=memory[k]
            risk=[math.sqrt(v[s,1,63][i-n]) for s in ("GLD","SLV")]
            total=sum(goal)
            limit=.25
            if all(np.isfinite(risk)) and sum(risk)>0:
                limit=min(.25,risk[active]/(risk[active]+3*risk[j]))
            excess=0.
            if full and arm not in ("unchanged","decay","clock"):
                excess=max(0.,goal[j]-limit*total)
                goal[j]-=excess
                goal[active]+=excess
                tilt=min(tilt,limit)
                assert abs(sum(goal)-total)<1.e-10 and goal[j]<=limit*total+1.e-10
            if args["trace"]:
                log.append(dict(secondary=j,ratio_clock=speed,retention=decay,limit_share=limit,
                                released=excess,secondary_goal=goal[j],gross_goal=total))
            return goal,tilt,rel
        custom=clone(r.metals.model.blend,allocate=allocate)
        rewrite=[(*x[:2],"inventory",*x[3:]) for x in tape]
        return custom(data,rewrite,limit,omission=None,schedule=None,**args)
    proxy=SimpleNamespace(**(vars(r.metals)|dict(model=SimpleNamespace(blend=wrap))))
    name=arm if arm in ("expanding","rolling504") else "dual"
    y=clone(r.metal,metals=proxy)(book,name,cost,window,signals,**kw)
    if kw.get("trace"):
        for row,extra in zip(y["trace"],log,strict=True):
            row.update(extra)
    return y

def replay(b,k,c,sig,w="test",**kw):
    signals,v=sig
    if b=="S117":
        if k=="dual":
            return r.soxs(b,k,c,w,signals,**kw)
        return soxs(k,c,w,signals,v,**kw)
    return metal(b,k,c,w,signals,v,**kw)

def protocol():
    prev=json.loads((r.ROOT/"protocol.json").read_bytes())
    parents=[r.ROOT,a.ROOT,r.ROOT.with_name("fh-dual-k-checks-r1_20261222")]
    return dict(strategy_id="FH-K-INVENTORY",strategy_version=VERSION,orders_enabled=False,
        baseline=r.PARENTS,controls=r.COMPARATORS,variants={b:[ID(b,k) for k in FAM[b]] for b in BOOKS},
        primary="guard against parent; dual and stock_only as incremental hurdles. No re-selection.",
        data_visibility=dict(mode="consumed_development",parents={p.name:r.parent.verify(p) for p in parents},
            signals=r.parent.sha(r.ROOT/"signals.npz"),inherited=prev["data_visibility"],
            code={Path(f).name:r.parent.sha(Path(f)) for f in (__file__,r.__file__,a.__file__,r.metals.model.__file__,r.short.model.__file__)}),
        **{k:prev[k] for k in ("execution","capital","windows","costs")},
        parameters=dict(prior="FH-DUAL-K@1.0.1; no refit; signals from lagged features and mature labels only",
            support="prior S117 dual 37/27 positive/negative loss-side moves (24/19 clusters); ratio tilt above .025 to .20 concentrated in one episode. No event-fitted thresholds.",
            SOXS="rise and short loss only; mask L=1 retain cover A=2 additional short C=4 smaller short Q=8 pending update. 0 parent, 15 up_only. guard L * staged (.5 first,1 next consecutive actionable with room) * room * 1/(1+a*U5^2/U63^2), a=1 (.75,1.25), U on instrument. No extra pending.",
            metals="keep stock corrections. decay relative memory with half-life 5 (3,10), clock clipped .25..4 lagged adverse relative 5/63 semivariance ratio. secondary share bounded at min(.25,Dp/(Dp+3Ds)) by lagged 63d downside RMS before execution. No timing thresholds.",
            robustness=GATE.LIMITS,events=r.metals.first.spans,matched="ex post diagnostic only; 0.5% tolerance",modes="normal, delay, maker SOXS or funded book",
            omitted="replay primary with parent signal on each block; keep inventory; SOXS suppress incremental response. Full and primary histories.",
            neighbors=["low","high"],sensitivity=["rolling504","expanding"],selection="6/8-block PBO, DSR including recovered history; duplicates collapsed. No independent sample."),
        scoring="CAGR, MDD, both cost Calmar, 126/252 head/tail, event attribution, matched exposure and 1-day delay. SOXS exact log wealth Shapley. No promotion. One run; stop at fixed family.")


def check_tape(b,y,days):
    rows=y["trace"]
    assert len(rows)==len(days)-1
    assert all(x["signal"]==days[i] and x.get("execution",x.get("day"))==days[i+1] for i,x in enumerate(rows))
    if b=="S117":
        gain=np.array([x["price_pnl"]-x["fee"]-x["borrow"]+x["fund"] for x in rows])
        err=max(abs(gain-a.daily(y["nav"])))
        np.testing.assert_allclose(np.cumsum([x["trade"] for x in rows])+rows[0]["held"]-rows[0]["trade"],
                                   [x["held"] for x in rows],atol=1e-9)
    else:
        gain=np.array([x["metal"]+x["core"] for x in rows])
        err=max(abs(gain-np.diff(y["nav"]))/y["nav"][:-1])
        for s in ("GLD","SLV"):
            np.testing.assert_allclose(np.cumsum([x[s+"_filled"] for x in rows]),[x[s+"_qty"] for x in rows],atol=1e-7)
    assert err<1.e-9
    return err

def matrix(books,sig):
    scores={}
    paths={}
    ledger={}
    extras={}
    for b in BOOKS:
        for c in COSTS:
            panels={}
            tape=[]
            for w in (["test","all"] if b!="G_book" else ["test"]):
                days=r.metals.ds if w=="test" else books["SOXS"].days if b=="S117" else r.metals.prev.solo_dates
                prior=a.load(b,c,w)
                normal={}
                for k in FAM[b]:
                    tr=w=="test" and k in ("parent","guard","up_only","dual","stock_only")
                    y=replay(b,k,c,sig,w,trace=tr)
                    x=np.column_stack([y[z] for z in ("nav","turn","exposure","fee")])
                    assert np.isfinite(x).all() and x[:,0].min()>0
                    if k in ("parent","up_only","stock_only","dual","unchanged"):
                        np.testing.assert_allclose(x,prior["dual" if k=="unchanged" else k],rtol=1.e-9,atol=1.e-10)
                    normal[k]=x
                    scores[b,c,w,"normal",k]=r.metrics(y,days,normal["parent"][:,0])
                    if tr:
                        ledger[ID(b,k)+"/"+c]=check_tape(b,y,days)
                        tape.extend([dict(arm=k,**x) for x in y["trace"]])
                panels[w]=np.stack(list(normal.values()),axis=1)
                panels[w+"_dates"]=np.array(days)
                if w=="test":
                    paths[b,c]=normal
            for mode in ["delay"]+({"S117":["maker"],"G":[],"G_book":["funded"]}[b]):
                for k in ["parent","guard","dual",("up_only" if b=="S117" else "stock_only")]:
                    y=replay(b,k,c,sig,mode=mode)
                    panels[mode+"_"+k]=y["nav"]
                    scores[b,c,"test",mode,k]=r.metrics(y,r.metals.ds,panels[mode+"_parent"])
            save(f"{b}_{c}_ledger.csv",tape)
            r.short.store(OUT/f"{b}_{c}.npz",**panels)
            print("reconciled",b,c,flush=True)
    save("metrics.csv",[dict(book=b,cost=c,window=w,mode=m,arm=k,version=ID(b,k),**stats)
                         for (b,c,w,m,k),stats in scores.items()])
    return scores,paths,ledger

def shapley(path):
    z=[math.log(path[k][-1,0]) for k in ["parent",*[f"mix{i:02}" for i in range(1,15)],"up_only"]]
    out={}
    for j,key in enumerate("LACQ"):
        out[key]=sum((z[i+(1<<j)]-z[i])/(4*math.comb(3,i.bit_count())) for i in range(16) if not i&(1<<j))
    assert abs(sum(out.values())-z[-1]+z[0])<1.e-11
    return out

def selection(b,paths):
    grp=next(g for g in a.FAMILIES if b in g)
    prior,keys=a.soxs_family.prior_matrices() if b=="S117" else a.archive_cash() if b=="G" else a.archive_book()
    n=len(prior["main"])
    old=[r.label(f,k) for f in grp for k in r.family(f)]
    here=[ID(b,k) for k in FAM[b]]
    names=keys+old+here
    m={}
    for c in COSTS:
        x=np.column_stack([p[:,0] for f in grp for p in a.load(f,c).values()]+[p[:,0] for p in paths[b,c].values()])
        m[c]=np.column_stack((prior[c],a.daily(x)[-n:]))
    out={}
    for label,data,ids in [("local",{c:a.daily(np.column_stack([p[:,0] for p in paths[b,c].values()])) for c in COSTS},here),
                           ("recoverable",m,names)]:
        uniq,labels=a.soxs_family.prev.memory.unique(data,ids)
        j=ids.index(ID(b,"guard"))
        matches=[i for i in range(len(labels)) if all(np.array_equal(uniq[c][:,i],data[c][:,j]) for c in COSTS)]
        assert matches
        out[label]=dict(paths=len(ids),unique=len(labels),n=len(data["main"]),
            pbo={str(z):GATE.audit.pbo(uniq,z,labels)["pbo"] for z in (6,8)},
            dsr={c:GATE.dsr(uniq[c],matches[0],len(ids)) for c in COSTS})
    return out

def audit(b,paths,scores,sig):
    days=r.metals.ds
    sel=selection(b,paths)
    def score(c,k="guard",mode="normal"):
        return scores[b,c,"test",mode,k]
    def good(c,k="guard",mode="normal"):
        return bool(score(c,k,mode)["calmar"]>score(c,"parent",mode)["calmar"]+1.e-10)
    by={}
    best=set()
    for c in COSTS:
        p=paths[b,c]
        y,base=[p[k][:,0] for k in ("guard","parent")]
        values=np.log(y/base)
        event={days[i]:float(values[j]-values[i]) if abs(values[j]-values[i])>1.e-11 else 0. for i,j in r.metals.first.spans}
        con=GATE.concentration(event)
        if con["best"]:
            best.add(con["best"])
        def proxy(book,key,cost,signals,**kw):
            return replay(book,"guard" if key=="dual" else key,cost,signals,**kw)
        temp=clone(a.match,run=SimpleNamespace(replay=proxy,metals=r.metals))
        matched=temp(b,c,sig,{"parent":p["parent"],"dual":p["guard"]})
        matched["guard"]=matched.pop("dual")
        omissions={}
        navs={}
        for i,j in r.metals.first.spans:
            nav=replay(b,"guard",c,sig,omit=(i,j))["nav"]
            navs[days[i]]=nav
            stat=GATE.engine.nav_stats(nav,days)
            omissions[days[i]]=dict(calmar=stat["calmar"],cagr=stat["cagr"],drawdown=stat["drawdown"],relative=nav[-1]/base[-1]-1)
        r.short.store(OUT/f"{b}_{c}_omit.npz",**navs)
        limits=score(c)["cagr"]>=score(c,"parent")["cagr"] and score(c)["drawdown"]<=score(c,"parent")["drawdown"] and (b!="S117" or score(c)["annual_turnover"]<=20)
        by[c]=dict(events=event,concentration=con,matched=matched,omissions=omissions,limits=limits,
            windows={f"{w}-{z}":GATE.windows(days,y,base,w,z=="tail") for w in (126,252) for z in ("head","tail")},
            shapley=shapley(p) if b=="S117" else None)
    match=None
    if all(by[c]["matched"][k]["error"]<=.005 for c in COSTS for k in ("guard","parent")):
        match=all(by[c]["matched"]["guard"]["calmar"]>by[c]["matched"]["parent"]["calmar"]+1.e-10 for c in COSTS)
    om={c:{day:by[c]["omissions"][day]["calmar"]>score(c,"parent")["calmar"]+1.e-10 and
           by[c]["omissions"][day]["relative"]>1.e-10 for day in best} for c in COSTS}
    result=GATE.decide({c:by[c]["windows"] for c in COSTS},sel["recoverable"]["dsr"],
        max(max(x["pbo"].values()) for x in sel.values()),[all(good(c,k) for c in COSTS) for k in ("low","high")],match,
        all(good(c,mode="delay") for c in COSTS),all(good(c) for c in COSTS),complete=False,
        independent_events={c:by[c]["events"] for c in COSTS},omissions=om,
        walk_forward=all(good(c,k) for c in COSTS for k in ("rolling504","expanding")),
        forward=None,original_limits=all(by[c]["limits"] for c in COSTS))
    print(b,result,flush=True)
    return dict(by_cost=by,selection=sel,gates=result)

def main():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        books=r.sources()
        assert (r.ROOT/"signals.npz").is_file()
        sig=r.compute_signals(books),states(books)
        for n in (65,551,1200):
            for key,value in states({k:x.prefix(n) for k,x in books.items()}).items():
                np.testing.assert_allclose(value,sig[1][key][:n])
        r.write_frozen(OUT/"protocol.json",r.clean(protocol()))
        print("frozen",r.parent.sha(OUT/"protocol.json"),flush=True)
        if "--freeze-only" in sys.argv:
            return
        try:
            scores,paths,ledgers=matrix(books,sig)
            tests={b:audit(b,paths,scores,sig) for b in BOOKS}
            r.short.finish(OUT,r.clean(dict(paths=len(scores),ledgers=ledgers,tests=tests)),r.parent.sha(Path(__file__)))
            print(r.parent.verify(OUT))
        except Exception as exc:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id="FH-K-INVENTORY",strategy_version=VERSION,
                    protocol_sha256=r.parent.sha(OUT/"protocol.json"),error=str(exc)[:500]))
            raise

if __name__=="__main__":
    main()
