"""FH-K-SOXX. Change the factor numeraire; execute only in the existing short ledger."""
from pathlib import Path
import inspect
import json
import numpy as np
from tools.soxs_template import fh_k_standardized as z, fh_k_standardized_r1 as prior, fh_k_standardized_audit_r1 as qa

r,x,p,ki,gate,a,clone=z.r,z.x,z.p,z.ki,z.gate,z.x.a,z.clone
OUT=z.OUT.with_name("fh-k-soxx-r1_20261225")
VERSION="1.0.0"
BOOKS=["S4","S117"]
COSTS=gate.COSTS
STEPS={"S4":np.array([.5,-.5,1.,-1.,2.,-2.,4.,-4.]),"S117":x.STEPS}
ARMS=["parent","native","infer","guard","time","size","trend","same","opposite","multi","full","low","high","rolling504","expanding","rise","fall"]
save=clone(r.write_csv,ROOT=OUT)
def label(b,k):
    return f"FH-KX-{b}-{k}@{VERSION}"

def setup():
    sig=x.load()
    m=sig.markets["SOXS"]
    stock,_,meta=p.proxy.quotes(m.days)
    raw=p.proxy.prev.chart(p.proxy.data/"SOXS.json.gz")
    np.testing.assert_array_equal(m.price,[raw[t] for t in m.days])
    short=np.diff(m.price)/m.price[:-1]
    implied=np.r_[1.,np.cumprod(1.-short/3.)]
    assert np.all(implied>0)
    prices=dict(native=m.price,infer=implied,guard=stock[:,0])
    facts={k:z.factors(x.SimpleNamespace(price=v)) for k,v in prices.items()}
    # Naive log division preserves normalized joint coordinates exactly.
    fake=z.factors(x.SimpleNamespace(price=np.exp(-np.log(m.price)/3)))
    np.testing.assert_allclose(z.coordinates(fake)["guard"][258:],z.coordinates(facts["native"])["guard"][258:],atol=1e-10)
    for k,v in prices.items():
        for field,values in z.factors(x.SimpleNamespace(price=v[:-230])).items():
            np.testing.assert_array_equal(values,facts[k][field][:-230])
    sig.facts=facts
    sig.sign={k:np.sign(v["ret"])*(-1 if k=="native" else 1) for k,v in facts.items()}
    sig.soxx_hash=meta["SOXX"]["raw"]
    sig.dates=m.days
    sig.half=z.partial_engine().__globals__["r"].short
    return sig

def protocol(sig):
    folders=[prior.OUT,qa.OUT,x.OUT,p.OUT,p.prev.OUT,r.ROOT]
    source={d.name:r.parent.verify(d) for d in folders}
    assert source[prior.OUT.name]=="39b3695d5859c2536ec3fef58057e3e744a9ef3eec7f219ad91c0e3fcac00ce1"
    assert source[qa.OUT.name]=="2383597332f1dc2f8d2d21d28b143237e7f53dd5d364b27583c81d9195b0c0cd"
    prior_spec=json.loads((prior.OUT/"protocol.json").read_bytes())
    for d in folders[2:]:
        assert source[d.name]==prior_spec["data_visibility"]["parents"][d.name]
    code=[Path(__file__)]+[Path(q.__file__) for q in (z,p,ki,x,r,r.short.model,gate)]
    return dict(strategy_id="FH-K-SOXX",strategy_version=VERSION,orders_enabled=False,
       audit_revision="1.0.1",correction="Isolate the native order scan from observed SOXX sign veto. Apply that veto to SOXX only. Unchanged rules and costs.",
       first={k:r.parent.sha(OUT.with_name("fh-k-soxx_20261225")/k) for k in ("protocol.json","failed_run.json")},
       variants={b:[label(b,k) for k in ARMS] for b in BOOKS},baseline={b:r.PARENTS[b] for b in BOOKS},
       capital=1.,windows=prior_spec["windows"],costs=prior_spec["costs"],
       data_visibility=dict(mode="consumed_development",parents=source,SOXX_archive=sig.soxx_hash,code={f.name:r.parent.sha(f) for f in code}),
       execution="Adjusted archive close decision, next regular open; SOXS actual archived price path. One-day additional delay, maker-touch proxy and half-fill stress. No live system. Sign disagreement with realized short direction vetoes changes.",
       parameters=dict(steps=STEPS,events=r.metals.first.spans,limits=gate.LIMITS,
        premise="Measure forward semiconductor moves by inverting simple daily SOXS returns first; compare contemporaneous observed SOXX to reconstructed and native factors. Primary actual SOXX joint Z63/T21, compare native and unchanged parent. Test both market sides. No SOXX fills.",
        inputs="Use original close and split/distribution-adjusted returns. Synthetic one-day simple change = -SOXS simple change/3. Compound only after inversion. Prior sample SD63 and prior semivariance, T5/21/63. Freeze prior ZT scale, squared Gaussian distance, 252 half-life.",
        support="Primary 6-day disjoint measured SOXX up 189/down 179, |Z|>=1 57/58, >=2 15/16. Safe 0.5 action around K4 rare (9/3 with <=.05 exposure step). Include inactive days and no adjustment. Same eligibility for controlled comparisons.",
        rules="No hard trigger override or changed clipping status. S4 absolute K=4+d on fixed original Z6.93 risk states. First decision change vs current natural target <=.05 ETF-equivalent x3 exposure, <=.10 only with nonzero same-sign d confirmed on the same market side within six sessions. S117 K=old+d and original .5 then 1 cap on d. No score above zero -> parent. No transfer between training baselines.",
        learning="Signed 6-close parent pulses; t+6 strictly before decision. Candidate schedule fixed. Eligible observations >=6 days apart, >=2 years and Kish >=8. Weighted log lift bp minus one weighted standard error with positive leave-best-out mean. .75/1.25 penalty neighbors, 756/504/expanding windows.",
        diagnostics="S4, S117: independent Z and A, directional U/D, multiple scales. Direction veto on observed SOXX disagreement. Historical main-cost heatmap for observed and inferred, S4 +/-2 and S117 +/-0.5, disallowed side unchanged. Three scale cuts 0.8/1/1.2. Stress both costs and shocks. Omit 13 blocks vs parent and native; extra calendar-year and May 2026 vetoes; single-day withdrawals for primary SOXX. Stop after fixed family."),
       scoring="At both costs require after-cost CAGR, Calmar improvement and no greater DD vs own parent, native and Z6.117; compare prior trend controls. No promotion without further independent evidence.")

def play(b,k,c,sig,w="test",mode="normal",level=1.,trace=False,omit=None,against="parent",pulse=None):
    short=sig.half if mode=="half" else r.short
    n=len(sig.dates) if w=="all" else len(r.metals.ds)
    shift=len(sig.dates)-n
    tape=[]
    calls=0
    mem={}
    steps=STEPS[b]
    mask=np.zeros((n,len(steps)),dtype=bool)
    def plan(cfg,state,active,q,pnl,px,eq,K,force):
        nonlocal calls
        j=calls//2 if trace else calls
        shadow=trace and calls%2==0
        calls+=1
        if shadow:
            return short.model.plan(cfg,state,active,q,pnl,px,eq,K,force)
        i=shift+j
        arm=against if omit and omit[0]<=j<omit[1] else k
        origin="native" if arm=="scan" else arm if arm in ("native","infer") else "guard"
        side=int(sig.sign[origin][i])
        ok=bool(j and side*pnl>0 and side==sig.sign["native"][i])
        mother,why,_=short.model.plan(cfg,dict(state),active,q,pnl,px,eq,K,force)
        factor=3*px/eq
        score=0.
        dk=0.
        reason="no_change"
        if pulse is not None:
            dk=pulse[1] if j==pulse[0] and sig.sign["native"][i]*pnl>0 else 0.
        elif ok and why in ("hold","boundary","k") and arm!="parent":
            prev,t=mem.get(side,(0.,-100))
            for ix,d in enumerate(steps):
                goal,action,_=short.model.plan(cfg,dict(state),active,q,pnl,px,eq,K+d,force)
                amount=abs(goal-mother)*factor
                if amount<=1.e-10 or (action=="boundary")!=(why=="boundary"):
                    continue
                if b=="S4" and amount>.1+1.e-12:
                    continue
                mask[j,ix]=True
                if arm=="scan" or (arm=="rise" and side<0) or (arm=="fall" and side>0):
                    continue
                name="guard" if arm in ("rise","fall") else arm
                value=sig.predict[b,name][i,ix]
                if not np.isfinite(value) or value<=score+1.e-12:
                    continue
                first=amount<=.05+1.e-12 if b=="S4" else abs(d)<=.5
                if not first and (j-t>6 or prev*d<=0):
                    continue
                dk,score,reason=float(d),float(value),"active"
        if ok:
            mem[side]=dk,j
        qty,newwhy,delta=short.model.plan(cfg,state,active,q,pnl,px,eq,K+dk,force)
        if trace:
            tape.append(dict(day=sig.dates[i],side=side,ok=int(ok),k0=K,dk=dk,K=K+dk,advantage=score,decision=reason,
                       effect=(qty-mother)*factor,options=int(mask[j].sum()),base_rule=why,rule=newwhy))
        return qty,newwhy,delta
    control=x.proxy(short,model=x.proxy(short.model,plan=plan))
    y=clone(r.soxs,short=control)(b,"study",c,w,{"SOXS":{"study":np.zeros(n)}},mode="normal" if mode=="half" else mode,level=level,trace=trace)
    assert calls==(n-1)*(2 if trace else 1)
    y.update(mask=mask,actions=tape)
    return y

def natural_engine(sig):
    # Reuse the checkpoint engine with exactly the S4 branch from r.soxs.
    source=inspect.getsource(p.short_engine)
    old=source[source.index("            return r.short.old.alt("):source.index("        vals,_=")].rstrip()
    source=source.replace(old,"            return apply(state,x,q,pnl,price,eq,4.,sign,arch,band,force)")
    ns=dict(vars(p))
    exec(compile(source,"<S4 checkpoint>","exec"),ns)
    return ns["short_engine"](sig.markets["SOXS"])

def training(b,sig):
    n=len(sig.dates)
    if b=="S4":
        mother,pulse=natural_engine(sig)
        np.testing.assert_allclose(mother,a.load("S4","main","all")["parent"][:,0],rtol=1e-10)
        y=np.full((n,len(STEPS[b])),np.nan)
        for i in range(258,n-6):
            for j,step in enumerate(STEPS[b]):
                y[i,j]=1.e4*np.log(pulse(i,0,step)[6]/mother[i+6])
        for j,d in enumerate(STEPS[b]):
            active=np.flatnonzero(abs(y[:,j])>1.e-8)
            i=active[len(active)//2]
            actual=play(b,"parent","main",sig,"all",pulse=(i,d))
            np.testing.assert_allclose(actual["nav"][i+1:i+7],pulse(i,0,d)[1:7],rtol=1e-10)
    else:
        with np.load(x.OUT/"labels_scores.npz") as archive:
            y=archive["S117-SOXS-labels"]
    original=play(b,"scan","main",sig,"all",trace=True)
    np.testing.assert_allclose(original["nav"],a.load(b,"main","all")["parent"][:,0],rtol=1e-10)
    return dict(start=258,dates=np.asarray(sig.dates),labels=y,safe=original["mask"],side=sig.sign["native"])

def learner(b):
    if b=="S117":
        return z.rolling
    src=inspect.getsource(z.rolling)
    src=src.replace("(n,6)","(n,8)").replace("(n,6,5)","(n,8,5)").replace("range(6)","range(8)")
    ns=dict(vars(z))
    exec(compile(src,"<8 action columns>","exec"),ns)
    return ns["rolling"]

def prepare(b,sig,arrays):
    sample=training(b,sig)
    run=learner(b)
    for mode in ("guard","infer","native"):
        side=sig.sign[mode]
        usable=sample["safe"] & (side==sample["side"])[:,None]
        block=dict(sample,safe=usable,side=side)
        coords=z.coordinates(sig.facts[mode])
        if mode=="guard":
            coords["time"]=np.zeros_like(coords["guard"])
        else:
            coords={"guard":coords["guard"],"full":coords["guard"]}
        out,info=run(block,coords)
        cut=len(side)-313
        damaged=sample["labels"].copy()
        damaged[cut-6:]=np.nan
        before,_=run(dict(block,labels=damaged),coords,cut)
        for k,v in out.items():
            np.testing.assert_allclose(v[:cut],before[k],equal_nan=True)
            if mode=="guard" or k=="guard":
                sig.predict[b,k if mode=="guard" else mode]=v
        prefix=f"{b}_{mode}_"
        for name,v in dict(safe=usable,side=side,state=coords["guard"],stats=info,score=out["guard"]).items():
            arrays[prefix+name]=v
        print("fit",b,mode,flush=True)
    arrays[b+"_labels"]=sample["labels"]
    if b=="S117":
        with np.load(prior.OUT/"scores.npz") as old:
            np.testing.assert_allclose(sig.predict[b,"native"],old["S117-SOXS-guard"],atol=1e-9,equal_nan=True)
    return sample


def surfaces(sig,arrays):
    rows=[]
    for b in BOOKS:
        j=4 if b=="S4" else 2
        for mode in ("guard","infer","native"):
            pref=f"{b}_{mode}_"
            ok=arrays[pref+"safe"][:,j:j+2]
            labels=arrays[b+"_labels"][:,j:j+2]
            state=sig.facts[mode]
            for sign in (1,-1):
                for period,start,stop in (("early",258,len(ok)-1301),("test",len(ok)-1301,len(ok))):
                    last=-9
                    for i in range(start,stop-6):
                        if i-last<6 or not ok[i].any() or sig.sign[mode][i]!=sign:
                            continue
                        last=i
                        a0=state["A"][i]
                        z0=abs(state["Z"][i])
                        u,v=np.where(ok[i],labels[i],0.)
                        rows.append(dict(book=b,source=mode,side=sign,period=period,day=sig.dates[i],exit=sig.dates[i+6],
                            origin=i,absZ=z0,alignment=a0,plus_allowed=int(ok[i,0]),minus_allowed=int(ok[i,1]),
                            plus=u,minus=v,contrast=u-v))
    save("opportunities.csv",rows)
    grid=[]
    rng=np.random.default_rng(20261225)
    for b,mode,side,period in sorted(set((q["book"],q["source"],q["side"],q["period"]) for q in rows)):
        group=[q for q in rows if (q["book"],q["source"],q["side"],q["period"])==(b,mode,side,period)]
        for scale in (1.,.8,1.2):
            for i in range(4):
                for j in range(3):
                    matches=[q for q in group if np.searchsorted(np.array([.5,1,2])*scale,q["absZ"],side="right")==i
                             and np.searchsorted(np.array([-1.,1.])*scale,q["alignment"],side="right")==j]
                    val=np.array([q["contrast"] for q in matches])
                    yr=[q["day"][:4] for q in matches]
                    blocks=np.array([q["day"][:4]+str((int(q["day"][5:7])-1)//3) for q in matches])
                    row=dict(book=b,source=mode,side=side,period=period,scale=scale,size=i,trend=j,n=len(val),
                             both=sum(q["plus_allowed"]*q["minus_allowed"] for q in matches),years=len(set(yr)))
                    if len(val):
                        row.update(mean=val.mean(),median=np.median(val),positive=int(sum(val>0)),
                             plus=np.mean([q["plus"] for q in matches]),minus=np.mean([q["minus"] for q in matches]))
                    if len(val)>1:
                        row.update(drop=np.delete(val,np.argmax(abs(val))).mean())
                    if len(val)>=8 and len(set(blocks))>=4 and len(set(yr))>=2:
                        sums=np.array([sum(val[blocks==d]) for d in np.unique(blocks)])
                        n=np.array([sum(blocks==d) for d in np.unique(blocks)])
                        draw=rng.integers(0,len(n),size=(3999,len(n)))
                        row["lower"],row["upper"]=np.quantile(sums[draw].sum(1)/n[draw].sum(1),[.025,.975])
                    grid.append(row)
    save("surface.csv",grid)
    return len(rows)

def diagnostics(sig):
    daily=[]
    summaries={}
    m=sig.markets["SOXS"]
    for i,day in enumerate(m.days):
        if i<64:
            continue
        for mode,d in sig.facts.items():
            sign=-1 if mode=="native" else 1
            daily.append(dict(day=day,source=mode,**{k:d[k][i] for k in ("Z","T5","T21","T63","A","up_shock","down_shock","up_ratio","down_ratio","sd")},
               market_side=int(sig.sign[mode][i]),aligned_z=sign*d["Z"][i],aligned_t=sign*d["T21"][i]))
    save("factors.csv",daily)
    for name,sl in [("all",slice(1,None)),("test",slice(-1300,None))]:
        raw,inv,actual=[np.expm1(sig.facts[k]["ret"][sl]) for k in ("native","infer","guard")]
        np.testing.assert_allclose(inv,-raw/3,atol=1e-13)
        error=inv-actual
        info=dict(n=len(actual),correlation=np.corrcoef(inv,actual)[0,1],mae_bp=1e4*abs(error).mean(),
            drift_bp=1e4*error.mean(),rmse_bp=1e4*np.sqrt(np.mean(error**2)),
            sign_mismatch=int(sum(np.sign(inv)!=np.sign(actual))),max_day=np.array(m.days)[sl][np.argmax(abs(error))],
            worst_bp=1e4*max(abs(error)),inferred_growth=np.prod(1+inv),actual_growth=np.prod(1+actual))
        summaries[name]=info
    compare=[]
    for mode in ("native","infer"):
        for key in ("Z","T5","T21","T63","A","up_shock","down_shock","up_ratio","down_ratio","sd"):
            lookup=key
            sign=1
            if mode=="native":
                lookup=key.replace("up_","REV_").replace("down_","up_").replace("REV_","down_")
                if key not in ("A","sd","up_ratio","down_ratio"):
                    sign=-1
            left=sig.facts[mode][lookup][-1301:-1]*sign
            right=sig.facts["guard"][key][-1301:-1]
            compare.append(dict(source=mode,field=key,correlation=np.corrcoef(left,right)[0,1],
                mean_absolute_difference=np.mean(abs(left-right)),same_sign=int(sum(np.sign(left)==np.sign(right)))))
    save("factor_comparison.csv",compare)
    return summaries

def selection(b,paths):
    def add(old):
        values,names=old()
        for c in COSTS:
            with np.load(prior.OUT/f"S117_{c}.npz") as v:
                more=np.column_stack([v["test"][:,:,0],*[paths[other,c][k][:,0] for other in BOOKS if other!=b for k in ARMS]])
                values[c]=np.column_stack((values[c],a.daily(more)[-len(values[c]):]))
        return values,names+[z.label("S117",k) for k in z.ARMS]+[label(other,k) for other in BOOKS if other!=b for k in ARMS]
    patched=x.proxy(a,soxs_family=x.proxy(a.soxs_family,prior_matrices=lambda:add(a.soxs_family.prior_matrices)))
    run=clone(z.selection,a=patched,FAM={"S117":ARMS},label=lambda name,k:label(b,k))
    return run("S117",{("S117",c):paths[b,c] for c in COSTS})

def matrix(sig):
    records=[]
    stats={}
    tests={}
    paths={}
    for b in BOOKS:
        for c in COSTS:
            data={}
            for w in ("test","all"):
                days=r.metals.ds if w=="test" else sig.dates
                data[w+"_dates"]=np.array(days)
                frozen=a.load(b,c,w)["parent"]
                if b=="S117":
                    with np.load(prior.OUT/f"S117_{c}.npz") as z0:
                        old=z0[w][:,z.ARMS.index("guard")]
                block={}
                for k in ARMS:
                    y=play(b,k,c,sig,w,trace=True)
                    tests[f"{b}_{c}_{w}_{k}"]=ki.check_tape(b,y,days)
                    v=np.column_stack([y[j] for j in ("nav","turn","exposure","fee")])
                    block[k]=v
                    if k=="parent":
                        np.testing.assert_allclose(v,frozen,rtol=1.e-10,atol=1.e-11)
                    if b=="S117" and k=="native":
                        np.testing.assert_allclose(v,old,rtol=1.e-10,atol=1.e-11)
                    stats[b,c,w,"normal",k]=r.metrics(y,days,block["parent"][:,0])
                    if w=="test":
                        for t,row in zip(y["trace"],y["actions"],strict=True):
                            assert t["signal"]==row["day"]
                            if row["dk"]:
                                assert row["base_rule"]==row["rule"] or "boundary" not in (row["base_rule"],row["rule"])
                            records.append(dict(book=b,cost=c,arm=k,execution=t["execution"],**row,
                               price_pnl=t["price_pnl"],fee=t["fee"],borrow=t["borrow"],fund=t["fund"]))
                data[w]=np.stack(list(block.values()),axis=1)
                if w=="test":
                    paths[b,c]=block
            for mode in ("delay","maker","half"):
                for k in ("parent","native","infer","guard","time","trend","size","full"):
                    y=play(b,k,c,sig,mode=mode)
                    data[mode+"_"+k]=y["nav"]
                    stats[b,c,"test",mode,k]=r.metrics(y,r.metals.ds,data[mode+"_parent"])
            r.short.store(OUT/f"{b}_{c}.npz",**data)
            print("reconciled",b,c,flush=True)
    save("metrics.csv",[dict(book=b,arm=k,cost=c,window=w,mode=m,version=label(b,k),**stat) for (b,c,w,m,k),stat in stats.items()])
    save("ledger.csv",records)
    return paths,stats,tests

def removals(b,sig,paths):
    days=r.metals.ds
    cuts={yr:[i for i,t in enumerate(days[:-1]) if t[:4]==yr] for yr in sorted({d[:4] for d in days})}
    cuts["2026-05"]=[i for i,t in enumerate(days[:-1]) if t[:7]=="2026-05"]
    out=[]
    for c in COSTS:
        data={}
        for k in ("guard","native","infer"):
            v=paths[b,c][k][:,0]
            cases={name:(min(ix),max(ix)+1) for name,ix in cuts.items()}
            if k=="guard":
                stock=play(b,k,c,sig,trace=True)
                cases.update({day["day"]:(i,i+1) for i,day in enumerate(stock["actions"]) if day["dk"]})
            for section,(i,j) in cases.items():
                alt=play(b,k,c,sig,omit=(i,j))["nav"]
                np.testing.assert_array_equal(v[:i+1],alt[:i+1])
                data[k+"-"+section]=alt
                g=gate.engine.nav_stats(alt,days)
                out.append(dict(book=b,arm=k,cost=c,section=section,start=days[i],through=days[j],
                    without_cagr=g["cagr"],without_dd=g["drawdown"],increment_bp=1.e4*np.log(v[-1]/alt[-1])))
        r.short.store(OUT/f"{b}_{c}_veto.npz",**data)
    return out

def main():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        sig=setup()
        standard=protocol(sig)
        r.write_frozen(OUT/"protocol.json",r.clean(standard))
        print("frozen",r.parent.sha(OUT/"protocol.json"),flush=True)
        try:
            returns=diagnostics(sig)
            arrays={}
            for b in BOOKS:
                prepare(b,sig,arrays)
            r.short.store(OUT/"learn.npz",**arrays)
            n=surfaces(sig,arrays)
            paths,stats,tests=matrix(sig)
            results={}
            vetoes=[]
            for b in BOOKS:
                sel=selection(b,paths)
                check=clone(p.compare,replay=play,OUT=OUT)
                results[b]=dict(selection=sel,**{ref:check(b,paths,stats,sig,ref,sel) for ref in ("parent","native")})
                vetoes+=removals(b,sig,paths)
            save("veto.csv",vetoes)
            r.short.finish(OUT,r.clean(dict(paths=len(stats),reconstruction=returns,tests=results,
                         accounting=tests,opportunities=n,withdrawals=len(vetoes))),r.parent.sha(Path(__file__)))
            print(r.parent.verify(OUT))
        except Exception as err:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id=standard["strategy_id"],strategy_version=VERSION,
                    error=str(err)[:500],protocol_sha256=r.parent.sha(OUT/"protocol.json")))
            raise
if __name__=="__main__":
    main()
