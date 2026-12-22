"""Executable K, a read-only adapter over the existing Z6.117 and Z7.24 simulators."""
import inspect
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from functools import lru_cache
import numpy as np
from tools.soxs_template import fh_k_path as p, fh_k_path_probe as probe

r,ki,a,clone,gate=p.r,p.ki,p.a,p.clone,p.gate
COSTS=gate.COSTS
BOOKS=p.BOOKS
OUT=p.OUT.with_name("fh-k-executable_20261222")
VERSION="1.0.0"
STEPS=np.array([.25,-.25,.5,-.5,1.,-1.])
ARMS=["parent","simple","previous","raw","preview","direct","guard","low","high","time","rise","fall","rolling504","expanding","no_veto"]
FAM={b:ARMS for b in BOOKS}
save=clone(r.write_csv,ROOT=OUT)
def label(b,k):
    return f"FH-KE-{b}-{k}@{VERSION}"

def description():
    parents=[p.OUT,probe.OUT,p.prev.OUT,p.f.OUT,ki.OUT,r.ROOT,a.ROOT]
    checks={x.name:r.parent.verify(x) for x in parents}
    assert checks[p.OUT.name]=="e849e874b9b9f4d899e1ecc049e36b1ec40a3ae43d7d2ec4fe17d506743298ea"
    assert checks[probe.OUT.name]=="ad427f870ba1a298971b17ad13e3989a26c477d4e4964eb3ff3204014e414860"
    spec=json.loads((p.OUT/"protocol.json").read_bytes())
    for name,h in spec["data_visibility"]["parents"].items():
        assert checks[name]==h
    files=[Path(__file__)]+[Path(q.__file__) for q in (r,r.short.model,r.metals.model,p,ki,gate)]
    return dict(strategy_id="FH-K-EXECUTABLE",strategy_version=VERSION,orders_enabled=False,
        variants={b:[label(b,k) for k in ARMS] for b in BOOKS},
        **{k:spec[k] for k in ("windows","costs","capital","execution","baseline")},
        controls="parent Z6.117 or Z7.24 K0. simple=FH-KP simple. previous=FH-KP guard. All anchored to archived paths.",
        data_visibility=dict(type="consumed_development",parents=checks,code={q.name:r.parent.sha(q) for q in files}),
        parameters=dict(steps=STEPS,events=r.metals.first.spans,limits=gate.LIMITS,
            support="Prior +/-1 non-overlap 6d active observations per side: SOXS 68/68 up 96/96 down; GLD 115/0 up 0/110 down; SLV 11/0 up 0/10 down concentrated in 1 year. No change to $500 minimum or 5% queue.",
            action="At most one active metal leg per decision. No ratio. Compare exact signed K corrections at 1/4,1/2 and 1 versus no extra action. First <=1/2, full only after nonzero same-sign selection on same instrument side within 6 sessions. Forced orders unchanged. Exclude unchanged targets and SOXS clip-state changes in guard. Use same-close price preview for metal execution, realized next open only in accounting. G_book uses own states, no $500 solo filter.",
            learning="Primary six-close exact signed incremental log wealth in bp from mother snapshots under main costs. S117 and G long-history parent, G_book only own common history. No reuse of current outcome; i+6<t. Same side within 756d, eligible historical previews, greedy non-overlap 6d from earliest origin in window. >=8 Kish and >=2 signal years. FH-KP state/time weights. WSE from weighted variance with concentration adjustment; utility mean minus one SE, require positive after removing best payoff. Prefer smaller abs K on ties; otherwise retain parent action.",
            ablations="raw: every same-side training day, no order mask, no penalty. preview: same training as raw, require feasible order now. direct: match historical execution masks too, no penalty. guard: add uncertainty and deletion test. low/high penalty .75/1.25. time: age only. rise/fall separately. rolling504/expanding. no_veto: admit SOXS clipping transitions. All retain support and staging.",
            stop="One fixed family, no tuning. 15 per book, 2 costs, 2 histories (G_book primary only); extra delay, SOXS maker and funded G_book. 13 omissions per cost vs parent and previous. Historical diagnostics only."),
        scoring="guard must improve Calmar and not surrender CAGR or drawdown under both costs vs parent and previous. Keep equal and inactive outcomes. No authorization or forward claim.")

def proxy(obj,**kwargs):
    return SimpleNamespace(**(vars(obj)|kwargs))

def load():
    markets=r.sources()
    assert (r.ROOT/"signals.npz").is_file()
    old=r.compute_signals(markets)
    co=r.short.read(p.OUT/"coefficients.csv")
    previous={}
    for sym,m in markets.items():
        v=np.zeros(len(m.days))
        z=[x for x in co if x["symbol"]==sym]
        assert [x["day"] for x in z]==m.days[258:]
        if sym!="RATIO":
            v[258:]=[float(x["guard"]) for x in z]
        previous[sym]=dict(guard=v,ready_guard=v!=0)
    return SimpleNamespace(markets=markets,old=old,prior=(old,previous),learn={},predict={})

@lru_cache(None)
def metal_functions():
    """Use the native sizing and funding code both for preview and execution."""
    mod=r.metals.model
    src=inspect.getsource(mod.blend)
    left=src.index("        B=min(limit")
    right=src.index("        amount=sum",left)
    core=src[left:right]
    assert "d.op" not in core and "end" not in core
    # Only current holdings, limits, fee, close and a supplied hypothetical fill price.
    header="""def estimate(ctx,asset,dk,op):
        i,stage,week,before,u,prior_units,cl,eq,prev,last,cor0,tilt,building,limit,level,solo,vol,ret,fee,room=ctx
        d=SimpleNamespace(fee=fee,room={i:room})
        family=previous_family='three'
        lag=1
        omission=None
        cor=list(cor0)
        moves=[0.,0.,0.]
        moves[asset]=-dk*ret/(1.+ret)
"""
    ns=dict(vars(mod),SimpleNamespace=SimpleNamespace)
    exec(compile(header+core+"        return np.asarray(units), np.asarray(planned)\n","<K:close-only preview>","exec"),ns)
    at="        # The current bar has closed"
    assert src.count(at)==1
    inject="""        active=int(stage==1)
        ret=codes[active][0]
        ctx=(i,stage,week,tuple(z*cl[j]/eq for j,z in enumerate(u)),tuple(u),tuple(prior_units),tuple(cl),eq,prev,last,tuple(cor),tilt,building,limit,level,solo,vol,ret,d.fee,d.room[i])
        correction=pick(ctx,active)
        codes=list(codes)
        codes[active]=(ret,correction,-correction*ret/(1.+ret))
"""
    code=compile(src.replace(at,inject+at),"<K:metal decision>","exec")
    return ns["estimate"],code

def symbols(book):
    return ("SOXS",) if book=="S117" else ("GLD","SLV")

def index_for(book,w,sig):
    return sig.markets["SOXS"].days if w=="all" and book=="S117" else r.metals.prev.solo_dates if w=="all" else r.metals.ds

def play(b,arm,c,sig,w="test",mode="normal",level=1.,trace=False,omit=None,against="parent",one=None):
    if arm in ("parent","previous","simple"):
        return p.replay(b,"guard" if arm=="previous" else arm,c,sig.prior,w,mode=mode,level=level,trace=trace)
    days=index_for(b,w,sig)
    n=len(days)
    offset=(len(sig.markets["SOXS"].days) if b=="S117" else len(sig.markets["GLD"].days))-n
    masks=np.zeros((n,6),dtype=np.int8)
    eligible=np.zeros_like(masks)
    decisions=[]
    memo={}
    def decide(i,s,side,changed,safe):
        masks[i]=changed
        eligible[i]=safe
        key=(side,s)
        prev,when=memo.get(key,(0.,-99))
        cap=1. if i-when<=6 else .5
        select=arm
        if omit and omit[0]<=i<omit[1]:
            select=against
        best=0.
        dk=0.
        flag="no_order"
        pre=0.
        if one is not None:
            dk=one[2] if (i,s)==one[:2] else 0.
        elif select=="previous":
            dk=sig.prior[1][s]["guard"][i+offset] if side else 0.
        elif select not in ("parent","scan") and side and not (select=="rise" and side<0 or select=="fall" and side>0):
            lookup={"rise":"guard","fall":"guard","preview":"raw"}.get(select,select)
            score=sig.predict[b,s,lookup][i+offset]
            allowed=changed if select=="no_veto" else safe
            if select=="raw":
                allowed=np.ones(6,dtype=bool)
            if np.any(allowed):
                flag="support"
            for j,step in enumerate(STEPS):
                if not allowed[j] or not np.isfinite(score[j]):
                    continue
                if flag=="support":
                    flag="utility"
                if score[j]<=0:
                    continue
                pre=max(pre,score[j])
                if abs(step)>.5 and (cap<1. or prev*step<=0):
                    if not dk:
                        flag="stage"
                    continue
                if score[j]>best+1.e-12:
                    dk,best,flag=step,score[j],"acted"
        if side:
            memo[key]=dk,i
        if trace:
            decisions.append(dict(day=days[i],symbol=s,side=side,dk=dk,action=flag,score=best,
                real_options=int(sum(changed)),safe_options=int(sum(safe)),best_unstaged=pre))
        return dk

    if b=="S117":
        short=r.short
        prices=sig.markets["SOXS"].price[-n:]
        calls=0
        def plan(cfg,state,x,q,pnl,price,e,K,force):
            nonlocal calls
            i=calls//2 if trace else calls
            shadow=trace and calls%2==0
            calls+=1
            if shadow:
                return short.model.plan(cfg,state,x,q,pnl,price,e,K,force)
            d=int(np.sign(prices[i]-prices[i-1])) if i else 0
            ok=d*pnl<0
            original=short.model.plan(cfg,dict(state),x,q,pnl,price,e,K,force)
            base,why=original[:2]
            changed=np.zeros(6,dtype=bool)
            safe=changed.copy()
            unit=3*price/e
            if ok and why in ("hold","boundary","k"):
                for j,k in enumerate(STEPS):
                    alt,reason,_=short.model.plan(cfg,dict(state),x,q,pnl,price,e,K+k,force)
                    changed[j]=abs(alt-base)*unit>1.e-10
                    safe[j]=changed[j] and (why=="boundary")== (reason=="boundary")
            dk=decide(i,"SOXS",d if ok else 0,changed,safe)
            z=short.model.plan(cfg,state,x,q,pnl,price,e,K+dk,force)
            if trace:
                decisions[-1].update(k0=K,target_effect=(z[0]-base)*unit,base_action=why,new_action=z[1])
            return z
        control=proxy(short,model=SimpleNamespace(plan=plan))
        path=clone(r.soxs,short=control)(b,"custom",c,w,{"SOXS":{"custom":np.zeros(n)}},mode=mode,level=level,trace=trace)
        assert calls==(n-1)*(2 if trace else 1)
        if trace:
            for row,detail in zip(path["trace"],decisions,strict=True):
                row["applied_k"]=detail["k0"]+detail["dk"]
                row["delta"]=detail["dk"]
                assert abs(row["order_effect"]-detail["target_effect"])<1.e-9
    else:
        estimate,code=metal_functions()
        acted=[]
        def pick(ctx,j):
            i,stage,week,before,u,prior,cl,eq,previous,last,cor,tilt,building,limit,lvl,solo,vol,ret,fee,room=ctx
            s=("GLD","SLV")[j]
            usable=stage in (0,1) and previous==stage and last>0 and i>0 and ret!=0
            delta=np.zeros(6)
            if usable:
                start=estimate(ctx,j,0.,cl)[0]
                for h,k in enumerate(STEPS):
                    finish=estimate(ctx,j,k,cl)[0]
                    delta[h]=(finish[j]-start[j])*cl[j]/eq
            changed=abs(delta)>1.e-10
            dk=decide(i,s,int(np.sign(ret)) if usable else 0,changed,changed)
            if trace and mode!="delay":
                acted.append((ctx,j,dk))
            return dk
        ns=dict(vars(r.metals.model),pick=pick)
        exec(code,ns)
        def wrapper(data,tape,limit,**args):
            assert all(z[2]=="three" and z[5]==0 and z[6]==7 and z[7]==0 for z in tape)
            y=ns["blend"](data,tape,limit,**args)
            if trace and mode!="delay":
                # Only after completing the whole path: reconcile the next-open counterfactual.
                for i,(ctx,j,dk) in enumerate(acted):
                    op=data.op[i+1]
                    v=estimate(ctx,j,dk,op)[0]
                    ref=estimate(ctx,j,0.,op)[0]
                    z=estimate(ctx,j,dk,ctx[6])[0]
                    z0=estimate(ctx,j,0.,ctx[6])[0]
                    q=y["trace"][i]
                    assert max(abs(v[0]-q["GLD_qty"]),abs(v[1]-q["SLV_qty"]))<1.e-7
                    decisions[i].update(target_effect=(z[j]-z0[j])*ctx[6][j]/ctx[7],
                         fill_effect=(v[j]-ref[j])*op[j]/ctx[7])
            return y
        adapter=proxy(r.metals,model=SimpleNamespace(blend=wrapper))
        path=clone(r.metal,metals=adapter)(b,"parent",c,w,sig.old,mode=mode,level=level,trace=trace)
    path.update(masks=masks,safe=eligible,decisions=decisions)
    return path

def checkpoints(book,sig):
    if book=="S117":
        return p.short_engine(sig.markets["SOXS"])
    if book=="G":
        return p.metal_engine(sig.old)
    def own(b,k,c,w,old):
        return clone(r.metal,metals=metals)("G_book",k,c,"test",old)
    return clone(p.metal_engine,r=proxy(r,metal=own))(sig.old)

def preflight(sig):
    for book in BOOKS:
        w="test" if book=="G_book" else "all"
        baseline,pulse=checkpoints(book,sig)
        scan=play(book,"scan","main",sig,w,trace=True)
        assert len(scan["decisions"])==len(baseline)-1
        with np.load(p.OUT/f"{book}_main.npz") as z:
            target=z[w][:,0,0]
        for arr in (baseline,scan["nav"]):
            np.testing.assert_allclose(arr,target,rtol=1.e-10)
        t=len(baseline)-57
        np.testing.assert_allclose(pulse(t,0,0.)[1:],baseline[t+1:t+22],rtol=1.e-10)
        print("anchors ok",book,flush=True)

def prior_samples(book,sig):
    w="test" if book=="G_book" else "all"
    baseline,pulse=checkpoints(book,sig)
    scan=play(book,"scan","main",sig,w,trace=True)
    days=index_for(book,w,sig)
    checks=[]
    meta=scan["decisions"]
    n=len(days)
    for j,s in enumerate(symbols(book)):
        m=sig.markets[s]
        offset=len(m.days)-n
        assert days==m.days[offset:]
        start=max(0,258-offset)
        data=np.full((n,6),np.nan)
        data[start:n-6]=0.
        active=np.array([q["symbol"]==s and q["side"]!=0 for q in meta]+[False])
        for i in np.flatnonzero(active):
            if i<start or i>=n-6:
                continue
            for col,step in enumerate(STEPS):
                v=pulse(i,j,step)
                data[i,col]=1.e4*np.log(v[6]/baseline[i+6])
        for col in range(len(STEPS)):
            points=np.flatnonzero(np.isfinite(data[:,col]) & (abs(data[:,col])>1.e-9))
            if len(points):
                i=int(points[len(points)//2])
                actual=play(book,"scan","main",sig,w,one=(i,s,STEPS[col]))["nav"]
                np.testing.assert_allclose(actual[i+1:i+7],pulse(i,j,STEPS[col])[1:7],rtol=1.e-10,atol=1.e-10)
                checks.append([s,col,days[i]])
        close=np.diff(m.price,prepend=m.price[0])
        state=p.path_state(m)[:,:9]*np.repeat(np.sqrt(np.array([5,21,63])/21),3)
        features=np.column_stack([r.model.features(m.price,s=="SOXS")["all"],state])[offset:]
        sig.learn[book,s]=dict(start=start,offset=offset,side=np.sign(close[offset:]).astype(int),
                    labels=data,dates=np.array(days),features=features,
                    mask=scan["masks"]*active[:,None],safe=scan["safe"]*active[:,None])
        print("signed outcomes",book,s,flush=True)
    return checks

SCORE_KEYS=["raw","direct","guard","low","high","time","rolling504","expanding","no_veto"]
def train(sample,stop=None):
    dates=sample["dates"]
    first=sample["start"]
    N=len(dates)
    n=stop or N
    out={k:np.full((n,6),np.nan) for k in SCORE_KEYS}
    info=np.zeros((n,6,6))
    y=sample["labels"]
    valid=sample["safe"]
    side=sample["side"]
    years=np.array([int(d[:4]) for d in dates])
    features=sample["features"]
    def disjoint(ids):
        keep=[]
        for i in ids:
            if not keep or i>=keep[-1]+6:
                keep.append(i)
        return np.array(keep,dtype=int)
    def estimate(ids,wt,t,j,dest):
        if len(ids)<8:
            return
        a=disjoint(ids)
        if len(a)<8 or len(set(years[a]))<2:
            return
        assert a[-1]+6<t
        gains=y[a,j]
        assert np.isfinite(gains).all()
        w=wt[a]
        if w.sum()<=0:
            return
        w=w/w.sum()
        h=float(w@w)
        if h>1/8:
            return
        mean=float(w@gains)
        se=float(np.sqrt(w@((gains-mean)**2)*h/(1-h)))
        best=int(gains.argmax())
        without=(mean-w[best]*gains[best])/(1-w[best])
        if dest=="raw":
            out["raw"][t,j]=mean
            return
        if dest=="guard":
            out["direct"][t,j]=mean
            info[t,j]=[len(a),1/h,mean,se,without,a[-1]+6]
        options=[("guard",1.),("low",.75),("high",1.25)] if dest=="guard" else [(dest,1.)]
        for key,factor in options:
            out[key][t,j]=mean-factor*se if without>0 else min(0.,mean-factor*se)
    for t in range(first+7,n):
        if not side[t]:
            continue
        allids=np.flatnonzero(side[first:t-6]==side[t])+first
        if len(allids)<8:
            continue
        diff=features[allids]-features[t]
        age=np.zeros(n)
        age[allids]=np.exp2((allids+7-t)/252.)
        w=np.zeros(n)
        w[allids]=age[allids]*np.exp(-.5*np.einsum("ij,ij->i",diff,diff))
        ix=allids[allids>=t-6-756]
        for j in range(6):
            full=allids[valid[allids,j]>0]
            near=ix[valid[ix,j]>0]
            estimate(ix,w,t,j,"raw")
            estimate(near,w,t,j,"guard")
            estimate(near,age,t,j,"time")
            estimate(near[near>=t-6-504],w,t,j,"rolling504")
            estimate(full,w,t,j,"expanding")
            estimate(ix[sample["mask"][ix,j]>0],w,t,j,"no_veto")
    return out,info

def fit(sig):
    checks=[]
    for b in BOOKS:
        checks.extend(prior_samples(b,sig))
    arrays={}
    for (b,s),sample in sig.learn.items():
        out,info=train(sample)
        stop=len(sample["dates"])-355
        damaged=sample["labels"].copy()
        damaged[stop-6:]=np.nan
        prefix,meta=train(dict(sample,labels=damaged),stop)
        np.testing.assert_allclose(info[:stop],meta,equal_nan=True)
        for k in out:
            np.testing.assert_allclose(out[k][:stop],prefix[k],equal_nan=True)
            sig.predict[b,s,k]=np.vstack([np.full((sample["offset"],6),np.nan),out[k]])
        for name,v in (sample|out|{"stats":info}).items():
            arrays[f"{b}-{s}-{name}"]=v
        print("trained",b,s,flush=True)
    r.short.store(OUT/"labels_scores.npz",**arrays)
    return checks

def matrix(sig):
    metrics={}
    paths={}
    logs=[]
    audit={}
    for b in BOOKS:
        for c in COSTS:
            data={}
            for w in (["test"] if b=="G_book" else ["test","all"]):
                days=index_for(b,w,sig)
                data[w+"_dates"]=np.array(days)
                block={}
                with np.load(p.OUT/f"{b}_{c}.npz") as old:
                    frozen=old[w]
                for k in ARMS:
                    trace=w=="test"
                    y=play(b,k,c,sig,w,trace=trace)
                    block[k]=np.column_stack([y[x] for x in ("nav","turn","exposure","fee")])
                    if k in ("parent","previous","simple"):
                        col=p.FAM[b].index("guard" if k=="previous" else k)
                        np.testing.assert_allclose(block[k],frozen[:,col],rtol=1.e-10,atol=1.e-11)
                    metrics[b,c,w,"normal",k]=r.metrics(y,days,block["parent"][:,0])
                    if trace:
                        audit[f"{b}/{c}/{k}"]=ki.check_tape(b,y,days)
                        if k in ("parent","previous","simple"):
                            continue
                        for t,q in zip(y["trace"],y["decisions"],strict=True):
                            assert q["day"]==t["signal"]
                            if b=="S117":
                                q.update(fill_effect=q["target_effect"],net=t["price_pnl"]-t["fee"]-t["borrow"]+t["fund"])
                            else:
                                q.update(net=t["metal"]+t["core"])
                            if k!="raw" and q["dk"]:
                                assert abs(q["target_effect"])>1.e-10
                            logs.append(dict(book=b,cost=c,arm=k,execution=t.get("execution",t.get("day")),**q))
                data[w]=np.stack(list(block.values()),axis=1)
                if w=="test":
                    paths[b,c]=block
            for mode in (["maker","delay"] if b=="S117" else ["funded","delay"] if b=="G_book" else ["delay"]):
                for k in ("parent","previous","simple","raw","preview","direct","guard"):
                    y=play(b,k,c,sig,mode=mode)
                    data[mode+"_"+k]=y["nav"]
                    metrics[b,c,"test",mode,k]=r.metrics(y,r.metals.ds,data[mode+"_parent"])
            r.short.store(OUT/f"{b}_{c}.npz",**data)
            print("paths",b,c,flush=True)
    save("metrics.csv",[dict(book=b,cost=c,window=w,mode=m,arm=k,version=label(b,k),**v)
              for (b,c,w,m,k),v in metrics.items()])
    save("decisions.csv",logs)
    return metrics,paths,audit

def selection(b,paths):
    # Include the full prior path study along with its previously recovered family.
    def additional(previous):
        old,ids=previous()
        for c in COSTS:
            with np.load(p.OUT/f"{b}_{c}.npz") as z:
                old[c]=np.column_stack((old[c],a.daily(z["test"][:,:,0])[-len(old[c]):]))
        return old,ids+[p.label(b,k) for k in p.FAM[b]]
    patched=proxy(a,archive_cash=lambda:additional(a.archive_cash),archive_book=lambda:additional(a.archive_book),
           soxs_family=proxy(a.soxs_family,prior_matrices=lambda:additional(a.soxs_family.prior_matrices)))
    return clone(p.selection,a=patched,FAM=FAM,ID=label)(b,paths)

def run():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        sig=load()
        standard=description()
        preflight(sig)
        if "--preflight" in sys.argv:
            return
        r.write_frozen(OUT/"protocol.json",r.clean(standard))
        print("frozen",r.parent.sha(OUT/"protocol.json"),flush=True)
        if "--freeze-only" in sys.argv:
            return
        try:
            checks=fit(sig)
            metrics,paths,audit=matrix(sig)
            tests={}
            compare=clone(p.compare,OUT=OUT,replay=play)
            for b in BOOKS:
                sel=selection(b,paths)
                tests[b]=dict(selection=sel,**{ref:compare(b,paths,metrics,sig,ref,sel) for ref in ("parent","previous")})
            r.short.finish(OUT,r.clean(dict(paths=len(metrics),reconciliation=audit,tests=tests,checks=checks)),
                      code=r.parent.sha(Path(__file__)))
            print(r.parent.verify(OUT))
        except Exception as exc:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id=standard["strategy_id"],strategy_version=VERSION,
                        protocol_sha256=r.parent.sha(OUT/"protocol.json"),error=str(exc)[:500]))
            raise
if __name__=="__main__":
    run()
