"""SOXS, gold and silver: conditional log-wealth from mature account interventions."""
from pathlib import Path
from types import SimpleNamespace
from collections import Counter
import inspect
import json
import sys
import numpy as np
from tools.soxs_template import fh_k_continuity as prev, z6_ahk45 as proxy, z6_indicator_run as ind

r,ki,a,f,gate,clone=prev.r,prev.ki,prev.a,prev.f,prev.gate,prev.clone
OUT=prev.OUT.with_name("fh-k-path_20261222")
VERSION="1.0.0"
COSTS=gate.COSTS
BOOKS=["S117","G","G_book"]
SYMS=["SOXS","GLD","SLV","RATIO"]
FIT=["guard","vol","time","no_eff","no_serial","no_cluster","low","high","rolling504","expanding","long21"]
ARMS=["parent","old","simple",*FIT,"rise","fall"]
FAM={b:ARMS+([] if b=="S117" else ["pair","with_pair"]) for b in BOOKS}
save=clone(r.write_csv,ROOT=OUT)
def label(b,k):
    return f"FH-KP-{b}-{k}@{VERSION}"

def contract(m):
    priors=[prev.OUT,f.OUT,ki.OUT,r.ROOT,a.ROOT]
    links={p.name:r.parent.verify(p) for p in priors}
    assert links[prev.OUT.name]=="822c363cac75cde45679f2e32d29a6d5e94f3ec8886aed77f5c59ec18dd0f0e6"
    assert links[f.OUT.name]=="e4a97220211862780846724f90f7b6f4f7a8856836c7125959283ccd78f9b027"
    old=json.loads((prev.OUT/"protocol.json").read_bytes())
    for p in priors[2:]:
        assert links[p.name]==old["data_visibility"]["evidence"][p.name]
    files=[Path(q.__file__) for q in (prev,f,ki,a,r,r.model,ind,ind.ex.model,r.metals.model,proxy,r.short.model,gate)]+[Path(__file__)]
    source=json.loads((r.ROOT/"protocol.json").read_bytes())
    return dict(strategy_id="FH-K-PATH",strategy_version=VERSION,orders_enabled=False,
        variants={b:[label(b,k) for k in FAM[b]] for b in BOOKS},
        baseline=r.PARENTS,controls={b:[r.label(b,x) for x in ("dual","up_only" if b=="S117" else "stock_only")] for b in BOOKS},
        data_visibility=dict(mode="consumed_development",parents=links,SOXX_raw=m["raw"],
             code={p.name:r.parent.sha(p) for p in files},**{"price_source":source["data_visibility"]["signal"]}),
        **{k:source[k] for k in ["windows","capital","execution","costs"]},
        parameters=dict(events=r.metals.first.spans,limits=gate.LIMITS,
            sample="Per instrument and sign; 21d efficiency >=1/sqrt(21) vs lower, using prior day. Prior disjoint counts SOXS +78/100 -84/104 GLD +83/107 -83/102 SLV +89/98 -86/100 RATIO +79/107 -79/107. SLV own inventory concentrated in one year.",
            path="Preceding 5/21/63 signed net-to-absolute move in current direction, lag-one correlations of r and abs(r), 16 FH-DK semivariance coordinates. Vol-only omits nine path fields. Time-only drops all features. Gaussian distance with path components scaled by sqrt(lookback/21) capped at 2, half-life 252.",
            wealth="One signed unit dK at t in actual main-cost long-history parent state. Continue parent through t+6 and t+21 close. Main label Wpulse/Wbase-1. Hard risk control and original pending unchanged in logic. SOXS only agrees with settled P&L. Solo metal responses transferred to book; ratio excluded except explicit diagnostics.",
            solve="Max weighted log(1+u*Ysign) less 0.5*lambda*u^2*weighted mean max absolute paired response; 0<=u<=1. Piecewise interpolation is a surrogate. Flat if edge<=0. lambda=1, neighbors .75/1.25. Real dK, actual ledger rescored.",
            sample_gate="Origins i>=258 and i+H<t. Window 756, rolling504, expanding. Same side, n and Kish >=30, >=8 non-overlapping active labels spanning >=2 signal years, active iff max abs response >1e-10. Half first unless same direction correction confirmed within 6 sessions on that side. No promotion.",
            matching="Master test window, greedy time-ordered disjoint 6d origins within side, date of first usable price not conditioned on later response. Pair high/low ER21 on 21d log-return RMS within 10% (maximum/minimum), closest first without replacement. Describe also silent interventions. Trend vs oscillation bins only diagnostics.",
            attribution="SOXX proxy. Log SOXS decomposed into -3 times log proxy, exact theoretical reset remainder and discrepancy. Exact daily price P&L bridge, fees, borrow, opening changes; no trading feasibility claim.",
            budget="One family; S117 16, G/G_book 18 each. Both costs, long restart except book. One extra day, SOXS maker proxy, capital-funded book. 13 block withdrawals vs parent and vol. Old and simple controls; no refit after viewing results."),
        scoring="Primary guard must improve Calmar, non-lower CAGR and no higher drawdown vs parent and vs vol at both costs. Also report old and simple, period windows, matched exposure, best block removed, delay, DSR and PBO of recoverable family. No fresh independent sample.")

def hook(text,env,insert,after):
    """Instrument loop bounds and snapshot I/O only in a process-local copy."""
    loop="    for i in range(n-1):"
    assert text.count(loop)==1 and text.count(after[0])==1
    text=text.replace(loop,insert).replace(*after)
    ns=dict(env)
    exec(compile(text,"<FH-K-PATH checkpoint>","exec"),ns)
    return ns

def short_engine(m):
    source=inspect.getsource(ind.ex.model.run)
    # The exact two Z6.109 substitutions from ind.build(), then only resume and stop.
    source=source.replace("memory=(8.,8.)","memory=(10.,10.)").replace("<=gain<=12+","<=gain<=13+")
    insert="""    if restore is not None:
        q,equity,cash,state,priorprofit,retry,queue,last,memory=snap[restore]
        state=state.copy()
    for i in range(0 if restore is None else restore,stop):
        if restore is None:
            snap.append((q,equity,cash,state.copy(),priorprofit,retry,queue,last,memory))"""
    ns=hook(source,r.short.ledger.__globals__,insert,("    return out,detail","    return out,detail"))
    raw=r.short.pack("main","all","S")
    days,px,_,_,_,phase,_=raw
    assert days==m.days
    info=r.short.info("all")
    config=r.short.cfg[r.short.global4]
    fees=r.short.fill("main","S","normal")
    ns.update(snap=[],restore=None,stop=len(days)-1)
    def run(t=None,bump=0.):
        ns.update(restore=t,stop=min(t+21,len(days)-1) if t is not None else len(days)-1)
        j=(t or 0)-1
        def plan(state,x,q,pnl,price,eq,base,sign,arch,band,force):
            nonlocal j
            j+=1
            change=bump if t==j and j and (px[j]-px[j-1])*pnl<0 else 0.
            def apply(st,active,held,profit,p,e,old,side,route,threshold,retry):
                return r.short.model.plan(config,st,active,held,profit,p,e,old+change,retry)
            return r.short.old.alt(state,x,q,pnl,price,eq,base,sign,arch,band,force,phase[max(0,j-1)],
                    info[j],r.short.old.everyone[r.short.dynamic],apply)[0]
        vals,_=ns["run"](raw,r.short.controls,r.short.ten,plan,fees,info)
        return np.array([z[0] for z in vals])
    nav=run()
    return nav,lambda t,channel,dk:run(t,dk)

def metal_engine(sig):
    capture={}
    def wrap(data,tape,limit,**args):
        capture.update(data=data,tape=tape,limit=limit,args=args)
        return r.metals.model.blend(data,tape,limit,**args)
    proxy=SimpleNamespace(**(vars(r.metals)|dict(model=SimpleNamespace(blend=wrap))))
    clone(r.metal,metals=proxy)("G","parent","main","all",sig)
    data,tape=capture["data"],capture["tape"]
    assert all(x[2]=="three" and x[5]==0 and x[6]==7 and x[7]==0 for x in tape)
    # No learned correction is used by this family; feedback is identically zero.
    source=inspect.getsource(r.metals.model.blend)
    insert="""    if restore is not None:
        nav[restore],u,prior_units,queue,last,tilt,prev,building,avg,cor,previous_family,rel=snap[restore]
        u,prior_units,queue,avg,cor=[list(z) for z in (u,prior_units,queue,avg,cor)]
    for i in range(0 if restore is None else restore,stop):
        if restore is None:
            snap.append((nav[i],u[:],prior_units[:],queue[:],last,tilt,prev,building,avg[:],cor[:],previous_family,rel))"""
    ns=hook(source,vars(r.metals.model),insert,("    ex=x.sum(1)","    return nav[(restore or 0):stop+1].copy()\n    ex=x.sum(1)"))
    ns.update(snap=[],restore=None,stop=len(tape)-1)
    def run():
        return ns["blend"](data,tape,capture["limit"],**capture["args"])
    nav=run()
    def pulse(t,channel,dk):
        ns.update(restore=t,stop=min(t+21,len(tape)-1))
        orig=tape[t]
        codes=list(orig[3])
        move=codes[channel][0]
        codes[channel]=(move,dk,-dk*move/(1+move))
        tape[t]=(*orig[:3],codes,*orig[4:])
        try:
            return run()
        finally:
            tape[t]=orig
    return nav,pulse

def path_state(m):
    ret=np.diff(np.log(m.price))
    out=np.zeros((len(m.days),10))
    for i in range(64,len(m.days)):
        for j,n in enumerate((5,21,63)):
            x=ret[i-n-1:i-1]
            er=x.sum()/max(1.e-15,np.abs(x).sum())
            def rho(v):
                v1=v[:-1]-v[:-1].mean()
                v2=v[1:]-v[1:].mean()
                return v1@v2/max(1.e-15,np.linalg.norm(v1)*np.linalg.norm(v2))
            out[i,3*j:3*j+3]=er,rho(x),rho(abs(x))
            if n==21:
                out[i,-1]=np.sqrt(np.mean(x*x))
    return out

def labels(books,sig,preflight=False):
    train={}
    checked=[]
    for key in ("SOXS","GLD"):
        b="S117" if key=="SOXS" else "G"
        m=books[key]
        n=len(m.days)
        base,pulse=short_engine(m) if b=="S117" else metal_engine(sig)
        prevnav=a.load(b,"main","all")["parent"][:,0]
        np.testing.assert_allclose(base,prevnav,rtol=1e-10,atol=1e-11)
        for t in [258,n-280,n-25]:
            np.testing.assert_allclose(pulse(t,0,0.)[1:],base[t+1:t+22],rtol=1e-10,atol=1e-11)
        if preflight:
            continue
        for channel,s in enumerate(["SOXS"] if b=="S117" else SYMS[1:]):
            mat=np.full((n,2,2),np.nan)
            for t in range(258,n-6):
                for ix,dk in enumerate((1.,-1.)):
                    v=pulse(t,channel,dk)
                    for j,h in enumerate((6,21)):
                        if t+h<n:
                            mat[t,ix,j]=v[h]/base[t+h]-1
                    if t in (678,1381,n-271,n-119):
                        temp={z:dict(probe=np.zeros(len(mm.days)),ready_probe=np.ones(len(mm.days),bool)) for z,mm in books.items()}
                        temp[s]["probe"][t]=dk
                        actual=r.replay(b,"probe","main",temp,"all")["nav"]
                        np.testing.assert_allclose(actual[t+1:t+len(v)],v[1:],rtol=1.e-10,atol=1.e-10)
                        checked.append([s,m.days[t],dk])
            assert np.isfinite(mat[258:n-21]).all()
            train[s]=mat
            print("labels",s,len(mat),flush=True)
    return train,checked

def solve(y,w,penalty):
    reg=penalty*float(w@np.max(abs(y),axis=1))
    best,answer=0.,0.
    if reg<1.e-14:
        return 0.
    for j,sign in enumerate((1.,-1.)):
        q=y[:,j]
        edge=float(w@q)
        if edge<=0.:
            continue
        u=min(1.,edge/reg)
        for _ in range(10):
            slope=q/(1+u*q)
            delta=w@slope-reg*u
            if abs(delta)<=1.e-12*reg or (u==1 and delta>=0):
                break
            u=max(0.,min(1.,u+delta/(reg+w@(slope*slope))))
        value=w@np.log1p(u*q)-.5*reg*u*u
        if value>best:
            best,answer=value,sign*u
    return answer

def matched(m,states,side,y):
    rows=[]
    for sign in (1,-1):
        origins=[]
        for i in range(m.days.index(r.START),len(side)-6):
            if side[i]==sign and (not origins or i-origins[-1]>=6):
                origins.append(i)
        strong=[i for i in origins if abs(states[i,3])>=1/np.sqrt(21)]
        weak=[i for i in origins if i not in strong]
        rank=sorted((abs(np.log(states[i,9]/states[j,9])),i,j) for i in strong for j in weak)
        used=set()
        for distance,i,j in rank:
            if i in used or j in used or distance>np.log(1.1):
                continue
            used.update([i,j])
            row=dict(symbol=m.symbol,side=sign,ratio=np.exp(distance))
            for name,ix in (("high",i),("low",j)):
                u,v=1e4*np.log1p(y[ix,:,0])
                fields=dict(day=m.days[ix],rms=states[ix,9],eff=states[ix,3],serial=states[ix,4],cluster=states[ix,5],
                    plus=u,minus=v,contrast=u-v,continuation=sign*(m.opening[ix+6]/m.opening[ix+1]-1))
                row.update({name+"_"+k:val for k,val in fields.items()})
            rows.append(row)
    return rows

def fit(m,y):
    n=len(m.days)
    side=np.sign(np.diff(m.price,prepend=m.price[0])).astype(int)
    V=r.model.features(m.price,m.symbol=="SOXS")["all"]
    raw=path_state(m)
    P=raw[:,:9]*np.repeat(np.sqrt(np.array([5,21,63])/21),3)
    years=np.array([int(day[:4]) for day in m.days])
    pred={k:np.zeros(n) for k in FIT}
    last={}
    rows=[]
    for i in range(258,n):
        row=dict(symbol=m.symbol,day=m.days[i],side=side[i],n=0,kish=0.,active=0,years=0,latest="",proposal=0.,stage=0.)
        for j,name in enumerate(("eff","serial","cluster")):
            for l,h in enumerate((5,21,63)):
                row[name+str(h)]=raw[i,j+3*l]
        row["rms21"]=raw[i,9]
        for h,j in ((6,0),(21,1)):
            if i+h<n:
                row.update({f"plus{h}":y[i,0,j],f"minus{h}":y[i,1,j]})
        if side[i]:
            all_ix=np.flatnonzero(side[258:i]==side[i])+258
            dv=V[all_ix]-V[i]
            dv=np.einsum("ij,ij->i",dv,dv)
            delta=(P[all_ix]-P[i])**2
            dp=delta.reshape(-1,3,3).sum(1)
            path=dp.sum(1)
            both=dv+path
            dist={"vol":dv,"time":np.zeros_like(dv),"no_eff":both-dp[:,0],
                  "no_serial":both-dp[:,1],"no_cluster":both-dp[:,2]}
            for window,h,keys in ((756,6,FIT[:-3]),(504,6,["rolling504"]),(0,6,["expanding"]),(756,21,["long21"])):
                left=all_ix.searchsorted(i-h-window) if window else 0
                right=all_ix.searchsorted(i-h)
                ids=all_ix[left:right]
                if len(ids)<30:
                    continue
                assert ids[-1]+h<i and ids[0]>=258
                payoff=y[ids,:,int(h==21)]
                active=ids[np.max(abs(payoff),axis=1)>1.e-10]
                sep=[]
                for t in active:
                    if not sep or t-sep[-1]>=h:
                        sep.append(t)
                ny=len(set(years[sep]))
                if "guard" in keys:
                    row.update(n=len(ids),latest=m.days[ids[-1]+h],active=len(sep),years=ny)
                if len(sep)<8 or ny<2:
                    continue
                tw=np.exp2((ids+h+1-i)/252.)
                for k in keys:
                    w=tw*np.exp(-.5*dist.get(k,both)[left:right])
                    w/=w.sum()
                    kish=1./(w@w)
                    if k=="guard":
                        row["kish"]=kish
                    if kish<30:
                        continue
                    correction=solve(payoff,w,{"low":.75,"high":1.25}.get(k,1.))
                    prior,when=last.get((k,side[i]),(0.,-100))
                    stage=1. if correction*prior>0. and i-when<=6 else .5
                    last[k,side[i]]=correction,i
                    pred[k][i]=correction*stage
                    if k=="guard":
                        row.update(proposal=correction,stage=stage)
        row.update({k:pred[k][i] for k in FIT})
        rows.append(row)
    return pred,rows,matched(m,raw,side,y)

def signals(books,old,train):
    data={}
    checks={}
    rows=[]
    matched_rows=[]
    for sym,m in books.items():
        pr,obs,matched_set=fit(m,train[sym])
        rows+=obs
        matched_rows+=matched_set
        q={}
        side=np.sign(np.diff(m.price,prepend=m.price[0]))
        for k in FAM["G"]:
            v=pr.get(k,pr["guard"]).copy()
            if k=="rise":
                v[side<=0]=0.
            elif k=="fall":
                v[side>=0]=0.
            elif k=="pair" and sym!="RATIO":
                v[:]=0.
            if sym=="RATIO" and k not in ("pair","with_pair"):
                v[:]=0.
            q[k]=v
            q["ready_"+k]=v!=0
        data[sym]=q
        # Refit on truncated inputs with all unavailable future payoffs destroyed.
        stop=len(side)-517
        masked=train[sym][:stop].copy()
        masked[-6:,:,0]=np.nan
        masked[-21:,:,1]=np.nan
        prefix=fit(m.prefix(stop),masked)[0]
        for k in FIT:
            np.testing.assert_allclose(prefix[k],pr[k][:stop],rtol=1e-9,atol=1e-11)
        checks[sym]=m.days[stop-1]
        print("fit",sym,flush=True)
    save("coefficients.csv",rows)
    save("pairs.csv",matched_rows)
    r.short.store(OUT/"training.npz",**{s+"_labels":y for s,y in train.items()},
                  **{s+"_features":r.model.features(m.price,s=="SOXS")["all"] for s,m in books.items()})
    return (old,data),checks

def replay(b,k,c,sig,w="test",*,mode="normal",level=1.,trace=False,omit=None,against="parent"):
    if k in ("parent","old","simple"):
        name={"parent":"parent","old":"dual","simple":"up_only" if b=="S117" else "stock_only"}[k]
        return r.replay(b,name,c,sig[0],window=w,mode=mode,level=level,trace=trace)
    data=sig[1]
    if omit:
        data={s:d.copy() for s,d in data.items()}
        for s,d in data.items():
            t=d[k].copy()
            j=len(t)-len(r.metals.ds)
            ix=slice(j+omit[0],j+omit[1])
            t[ix]=d[against][ix] if against!="parent" else 0.
            d[k]=t
            d["ready_"+k]=t!=0
    return r.replay(b,k,c,data,window=w,mode=mode,level=level,trace=trace)

def attribution(c,k,m,index,nav,tape):
    ix=np.asarray(index[-len(nav):])
    p=m.price[-len(nav):]
    ret=ix[1:]/ix[:-1]-1.
    assert np.min(1.-3*ret)>0
    trend=-3*np.log1p(ret)
    reset=np.log1p(-3*ret)-trend
    actual=np.diff(np.log(p))
    mismatch=actual-trend-reset
    daily=a.daily(nav)
    result=[]
    for i,t in enumerate(tape):
        q=-(t["held"]-t["trade"])
        factor=-q*p[i]/nav[i]*(np.expm1(actual[i])/actual[i] if actual[i] else 1.)
        trade=t["trade"]*(p[i+1]-t["open"])/nav[i]
        vals=np.array([factor*trend[i],factor*reset[i],factor*mismatch[i],trade,-t["fee"],-t["borrow"],t["fund"]])
        assert abs(vals.sum()-daily[i])<1.e-10
        vals*=np.log1p(daily[i])/daily[i] if daily[i] else 1.
        result.append(dict(signal=t["signal"],day=t["execution"],cost=c,arm=k,**dict(zip(
            ("index","reset","residual","intraday_trade","fee","borrow","carry"),vals)),log_return=np.log1p(daily[i])))
    return result

def matrix(books,sig,index):
    scores={}
    paths={}
    ledgers=[]
    tests={}
    breakdown=[]
    for b in BOOKS:
        for c in COSTS:
            data={}
            for w in (["test"] if b=="G_book" else ["test","all"]):
                past=a.load(b,c,w)
                days=r.metals.ds if w=="test" else books["SOXS"].days if b=="S117" else r.metals.prev.solo_dates
                data[w+"_dates"]=np.array(days)
                block={}
                for k in FAM[b]:
                    trace=w=="test" and k in ("parent","vol","guard")
                    y=replay(b,k,c,sig,w,trace=trace)
                    x=np.column_stack([y[j] for j in ("nav","turn","exposure","fee")])
                    assert np.isfinite(x).all() and x[:,0].min()>0
                    if k in ("parent","old","simple"):
                        ref={"parent":"parent","old":"dual","simple":"up_only" if b=="S117" else "stock_only"}[k]
                        np.testing.assert_allclose(x,past[ref],rtol=1.e-10,atol=1.e-11)
                    block[k]=x
                    scores[b,c,w,"normal",k]=r.metrics(y,days,block["parent"][:,0])
                    if trace:
                        tests[f"{b}/{c}/{k}"]=ki.check_tape(b,y,days)
                        if b=="S117":
                            breakdown+=attribution(c,k,books["SOXS"],index,y["nav"],y["trace"])
                        for row in y["trace"]:
                            fields=("price_pnl","fee","borrow","fund","base_k","applied_k","order_effect") if b=="S117" else ("core","metal","fee","GLD_K","SLV_K","ratio_K","tilt")
                            ledgers.append(dict(book=b,arm=k,cost=c,signal=row["signal"],day=row.get("execution",row.get("day")),
                                              **{j:row[j] for j in fields}))
                data[w]=np.stack(list(block.values()),axis=1)
                if w=="test":
                    paths[b,c]=block
            for mode in (["delay","maker"] if b=="S117" else ["delay","funded"] if b=="G_book" else ["delay"]):
                for k in ("parent","vol","guard","old","simple"):
                    y=replay(b,k,c,sig,mode=mode)
                    data[mode+"_"+k]=y["nav"]
                    scores[b,c,"test",mode,k]=r.metrics(y,r.metals.ds,data[mode+"_parent"])
            r.short.store(OUT/f"{b}_{c}.npz",**data)
            print("accounts",b,c,flush=True)
    save("metrics.csv",[dict(book=b,cost=c,window=w,mode=m,arm=k,version=label(b,k),**s)
                    for (b,c,w,m,k),s in scores.items()])
    save("ledger.csv",ledgers)
    save("bridge.csv",breakdown)
    return paths,scores,tests

def selection(b,paths):
    def extra(previous,books):
        old,keys=previous()
        names=list(keys)
        cols={c:[old[c]] for c in COSTS}
        for folder,book,arms,ids in books:
            for c in COSTS:
                with np.load(folder/(book+c+".npz")) as z:
                    cols[c].append(a.daily(z["test"][:,:,0])[-len(old[c]):])
            names+=ids
        return {c:np.column_stack(cols[c]) for c in COSTS},names
    source=[(ki.OUT,b+"_",ki.FAM[b],[ki.ID(b,k) for k in ki.FAM[b]])]
    overrides={}
    if b=="S117":
        source.extend((o.OUT,"",o.ARMS,[o.label(b,k) for k in o.ARMS]) for o in (f,prev))
        overrides["soxs_family"]=SimpleNamespace(prev=a.soxs_family.prev,prior_matrices=lambda:extra(a.soxs_family.prior_matrices,source))
    elif b=="G":
        overrides["archive_cash"]=lambda:extra(a.archive_cash,source)
    else:
        overrides["archive_book"]=lambda:extra(a.archive_book,source)
    select=clone(ki.selection,a=SimpleNamespace(**(vars(a)|overrides)),FAM=FAM,ID=label)
    return select(b,paths)

def compare(b,cached,scores,sig,ref,sel):
    def run(book,k,c,signals,**kw):
        return replay(book,ref if k=="parent" else k,c,signals,against=ref,**kw)
    local={(b,c):dict(cached[b,c],parent=cached[b,c][ref]) for c in COSTS}
    stats={key:scores[(*key[:-1],ref)] if key[-1]=="parent" else s for key,s in scores.items() if key[0]==b}
    def store(path,**data):
        r.short.store(path.with_name(ref+"_"+path.name),**data)
    adapter=SimpleNamespace(metals=r.metals,short=SimpleNamespace(store=store))
    audit=clone(ki.audit,OUT=OUT,r=adapter,selection=lambda b,p:sel,shapley=lambda p:None,replay=run)
    verdict=audit(b,local,stats,sig)
    verdict.pop("selection")
    return verdict

def run():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print("verified",r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        books=r.sources()
        assert (r.ROOT/"signals.npz").is_file()
        index,_,meta=proxy.quotes(books["SOXS"].days)
        old=r.compute_signals(books)
        protocol=contract(meta["SOXX"])
        r.write_frozen(OUT/"protocol.json",r.clean(protocol))
        print("frozen",r.parent.sha(OUT/"protocol.json"),flush=True)
        if "--freeze-only" in sys.argv:
            return
        try:
            y,checked=labels(books,old)
            sig,prefix=signals(books,old,y)
            paths,scores,account=matrix(books,sig,index[:,0])
            tests={}
            for b in BOOKS:
                sel=selection(b,paths)
                tests[b]=dict(selection=sel,**{ref:compare(b,paths,scores,sig,ref,sel) for ref in ("parent","vol")})
            r.short.finish(OUT,r.clean(dict(paths=len(scores),account=account,prefix=prefix,probes=checked,tests=tests)),
                         code=r.parent.sha(Path(__file__)))
            print(r.parent.verify(OUT))
        except Exception as exc:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id=protocol["strategy_id"],strategy_version=VERSION,
                    protocol_sha256=r.parent.sha(OUT/"protocol.json"),error=str(exc)[:500]))
            raise

if __name__=="__main__":
    run()
