"""FH-K-ZT. Offline normalized-shock and trend study, immutable parent response labels."""
import inspect
import json
import sys
from pathlib import Path
import numpy as np
from tools.soxs_template import fh_k_executable as x, fh_k_executable_audit as prev
r,p,ki,gate,clone=x.r,x.p,x.ki,x.gate,x.clone
OUT=x.OUT.with_name("fh-k-standardized_20261225")
VERSION="1.0.0"
COSTS=x.COSTS
BOOKS=x.BOOKS
ARMS=["parent","simple","prior","time","size","trend","guard","same","opposite","multi","full",
      "low","high","rolling504","expanding","rise","fall"]
FAM={b:ARMS for b in BOOKS}
save=clone(r.write_csv,ROOT=OUT)
SEED=20261225
DRAWS=3999

def label(b,k):
    return f"FH-KZT-{b}-{k}@{VERSION}"

def protocol():
    checks={t.name:r.parent.verify(t) for t in (x.OUT,prev.OUT,p.OUT,x.probe.OUT,p.prev.OUT,p.f.OUT,ki.OUT,r.ROOT)}
    assert checks[x.OUT.name]=="10de13b827b85b425bdf18615d0dd81d42bf83424473f8bdaca967c4d2c1fffd"
    assert checks[prev.OUT.name]=="8a4fe74ae854d080b4247abb8e259c9dfb764298b6f1f654b301f99c85beead6"
    spec=json.loads((x.OUT/"protocol.json").read_bytes())
    for name,h in checks.items():
        if name in spec["data_visibility"]["parents"]:
            assert h==spec["data_visibility"]["parents"][name]
    files=[Path(__file__)]+[Path(q.__file__) for q in (x,p,r,ki,gate,r.short.model,r.metals.model)]
    return dict(strategy_id="FH-K-ZT",strategy_version=VERSION,orders_enabled=False,
        variants={b:[label(b,k) for k in ARMS] for b in BOOKS},**{k:spec[k] for k in ("windows","costs","capital","baseline","execution")},
        data_visibility=dict(mode="consumed_development",parents=checks,code={f.name:r.parent.sha(f) for f in files}),
        controls="parent unchanged, simple FH-KE simple, prior FH-KE guard, time FH-KE time, size or trend only",
        hypothesis="Within each ETF side, an equal standardized return may produce different marginal account responses when it opposes or reinforces prior drift. Falsify with no interaction, outlier dependence, or no after-cost increment.",
        parameters=dict(steps=x.STEPS,events=r.metals.first.spans,limits=gate.LIMITS,seed=SEED,draws=DRAWS,
          features="Z=current log return/prior 63 sample sd. T=prior n log mean/RMS. A=sign(current) sqrt(21) T21. Kernel Z coordinate asinh(abs(Z)), A/2. same and opposite use prior directional semideviation(21) as scale for Z. multi adds sqrt(n) Tn/2 at 5,63. full adds both directional shocks and both 5/63 RMS ratios transformed asinh. Zero prior sd refuses; no current bar in scale/trend.",
          support="Price precheck earliest six-day disjoint primary origins: SOXS up/down 178/188, |Z|>=2 13/18 (1/7 with at least one safe half action). GLD 191/185, 14/13 extreme. SLV 188/186, 15/7 extreme and few usable opportunities. No trading cutoffs based on cells.",
          surface="Price continuation sign(r)*(O[t+6]/O[t+1]-1) bp. Account opportunity: at least one safe +/-0.5 on parent, vetoed side replaced by no change. Contrast log bp plus minus negative, six closes. Separate earliest disjoint origins per target, symbol, sign and period. Main-cost mother state from frozen long ledger. Price also GLD/SLV ratio. Bins |Z| [0,.5,1,2,inf], A [-inf,-1,1,inf], sensitivity scaled by .8 and 1.2. No information transfer from analysis to decisions.",
          inference="Early and primary split before 2021-10-06; labels end within own period. Quarter block percentile intervals for cell means if >=8 observations and 4 quarters; require 2 years too. Primary interaction OLS y~1+asinh(absZ)+A+asinh(absZ)*A; wild cluster sign flip null score p by calendar quarter with 3999 draws, >=24 observations and 8 quarters, Holm across all 14 planned interactions including missing tests; descriptive consumed history. Leave-year, omit largest absolute outcome.",
          learning=spec["parameters"]["learning"],action=spec["parameters"]["action"],
          comparison="Change only similarity features. Same six-action utility, execution eligibility, cost, stage and chronology. Width one; low/high lambda .75/1.25. Controls time, prior, parent. No ratio trades. No selection from cells.",
          stress="Extra one-session delay, 50% pro-rata fill on both buys and sells leaving legacy exposure invested, maker proxy short / capital-funded book. Main and stress. All in lab. One finite family. Full path gates, best event removal vs parent and time, no higher-risk promotion."),
        scoring="Primary guard must improve after costs vs parent and time at both costs without lower CAGR or higher drawdown. Also compare size only, trend only and prior. Report every failure, no independent sample.")

def factors(m):
    ret=np.diff(np.log(m.price),prepend=np.log(m.price[0]))
    out={key:np.zeros(len(ret)) for key in ("sd","Z","T5","T21","T63","A","up_shock","down_shock","up_ratio","down_ratio","ir21")}
    for t in range(64,len(ret)):
        v=ret[t-63:t]
        sd=v.std(ddof=1)
        if sd<=0:
            raise ValueError("zero prior sigma")
        out["sd"][t]=sd
        out["Z"][t]=ret[t]/sd
        for n in (5,21,63):
            y=v[-n:]
            out[f"T{n}"][t]=y.sum()/(np.linalg.norm(y)*np.sqrt(n)) if y@y else 0.
        out["A"][t]=np.sign(ret[t])*np.sqrt(21)*out["T21"][t]
        out["ir21"][t]=v[-21:].sum()/(np.sqrt(21)*v[-21:].std(ddof=1))
        for name,a in (("up",np.maximum(v,0)),("down",np.minimum(v,0))):
            def rms(w):
                return np.sqrt(np.mean(w*w))
            if min(rms(a[-21:]),rms(a))<=0:
                raise ValueError("directional scale unavailable")
            out[name+"_shock"][t]=ret[t]/rms(a[-21:])
            out[name+"_ratio"][t]=rms(a[-5:])/rms(a)
    ir=out["ir21"]
    np.testing.assert_allclose(out["T21"],ir/np.sqrt(20+ir**2),atol=1.e-12)
    return dict(ret=ret,**out)

def coordinates(d):
    signed=np.sign(d["ret"])
    z=np.arcsinh(abs(d["Z"]))
    a=d["A"]/2.
    up,down=[np.arcsinh(abs(d[k+"_shock"])) for k in ("up","down")]
    same=np.where(signed>0,up,down)
    other=np.where(signed>0,down,up)
    v=np.column_stack([z,a])
    multi=np.column_stack([v]+[signed*np.sqrt(n)*d[f"T{n}"]/2 for n in (5,63)])
    return dict(guard=v,size=z[:,None],trend=a[:,None],same=np.column_stack((same,a)),
            opposite=np.column_stack((other,a)),multi=multi,
            full=np.column_stack([multi,same,other,np.arcsinh(d["up_ratio"]),np.arcsinh(d["down_ratio"])]))

def origin_panel(sig,facts,samples):
    rows=[]
    for s,m in sig.markets.items():
        b="S117" if s=="SOXS" else "G"
        start=m.days.index(r.START)
        d=facts[s]
        for period,left,end in (("early",258,start),("primary",start,len(m.days))):
            for target in (["price"] if s=="RATIO" else ["price","account"]):
                for side in (1,-1):
                    t0=-6
                    for t in range(left,end-6):
                        if side*d["ret"][t]<=0 or t<t0+6:
                            continue
                        more={}
                        if target=="account":
                            sample=samples[b,s]
                            allow=sample["safe"][t,2:4].astype(bool)
                            if not allow.any():
                                continue
                            y=np.where(allow,sample["labels"][t,2:4],0.)
                            more=dict(plus_ok=int(allow[0]),minus_ok=int(allow[1]),plus=y[0],minus=y[1])
                            value=y[0]-y[1]
                        else:
                            value=1.e4*side*(m.opening[t+6]/m.opening[t+1]-1)
                        t0=t
                        rows.append(dict(symbol=s,target=target,period=period,day=m.days[t],end=m.days[t+6],
                              ix=t,side=side,value=value,**{k:v[t] for k,v in d.items() if k!="ret"},**more))
    return rows

def analyze(rows):
    rng=np.random.default_rng(SEED)
    surfaces=[]
    tests=[]
    for key in sorted(set((z["symbol"],z["target"],z["period"],z["side"]) for z in rows)):
        subset=[z for z in rows if (z["symbol"],z["target"],z["period"],z["side"])==key]
        s,target,period,sign=key
        base=dict(symbol=s,target=target,period=period,side=sign)
        col=lambda name:np.array([q[name] for q in subset])
        y=col("value")
        a=col("A")
        z=abs(col("Z"))
        years=np.array([t[:4] for t in col("day")])
        quarter=np.array([t[:4]+str((int(t[5:7])-1)//3) for t in col("day")])
        for scale in (1.,.8,1.2):
            ix=np.searchsorted(np.array([.5,1,2])*scale,z,side="right")
            iy=np.searchsorted(np.array([-1.,1.])*scale,a,side="right")
            for i in range(4):
                for j in range(3):
                    keep=(ix==i)&(iy==j)
                    v=y[keep]
                    block=quarter[keep]
                    blocks=list(np.unique(block))
                    counts=np.array([sum(block==b) for b in blocks])
                    ny=len(set(years[keep]))
                    item=dict(**base,scale=scale,size=i,trend=j,n=len(v),quarters=len(blocks),years=ny)
                    if len(v):
                        item.update(mean=v.mean(),median=np.median(v),positive=int(sum(v>0)))
                        if len(v)>1:
                            item.update(omit=np.delete(v,np.argmax(abs(v))).mean())
                        if target=="account":
                            item.update(plus=col("plus")[keep].mean(),minus=col("minus")[keep].mean(),
                                 both=int(sum(col("plus_ok")[keep]*col("minus_ok")[keep])))
                        if len(v)>=8 and len(blocks)>=4 and ny>=2:
                            sums=np.array([v[block==b].sum() for b in blocks])
                            draw=rng.integers(len(blocks),size=(DRAWS,len(blocks)))
                            lo,hi=np.quantile(sums[draw].sum(1)/counts[draw].sum(1),[.025,.975])
                            item.update(lo=lo,hi=hi)
                    surfaces.append(item)
        if period!="primary":
            continue
        h=np.arcsinh(z)
        X=np.column_stack((np.ones(len(y)),h,a,h*a))
        blocks=np.unique(quarter)
        test=dict(**base,n=len(y),quarters=len(blocks),status="insufficient")
        if len(y)>=24 and len(blocks)>=8 and np.linalg.matrix_rank(X)==4:
            coef=np.linalg.lstsq(X,y,rcond=None)[0]
            residual=lambda vec:vec-X[:,:3]@np.linalg.lstsq(X[:,:3],vec,rcond=None)[0]
            score=residual(h*a)*residual(y)
            contributions=np.array([score[quarter==b].sum() for b in blocks])
            draws=rng.choice([-1.,1.],size=(DRAWS,len(blocks)))@contributions
            prob=(1+sum(abs(draws)>=abs(score.sum())-1.e-13))/(DRAWS+1)
            def slope(mask):
                return np.linalg.lstsq(X[mask],y[mask],rcond=None)[0][3]
            leave=[slope(years!=yr) for yr in np.unique(years)]
            test.update(status="diagnostic",beta=coef[3],p=prob,drop_min=min(leave),drop_max=max(leave),
                        omit=slope(np.arange(len(y))!=np.argmax(abs(y))))
        tests.append(test)
    assert len(tests)==14
    maximum=0.
    for i,test in enumerate(sorted(tests,key=lambda v:v.get("p",1))):
        if "p" in test:
            maximum=max(maximum,min(1.,(len(tests)-i)*test["p"]))
            test["holm"]=maximum
    return surfaces,tests


def rolling(sample,features,stop=None):
    n=stop or len(sample["dates"])
    keys=list(features)
    values=np.stack([np.pad(mat,((0,0),(0,features["full"].shape[1]-mat.shape[1]))) for mat in features.values()],axis=1)
    out={k:np.full((n,6),np.nan) for k in keys+["low","high","rolling504","expanding"]}
    first=int(sample["start"])
    side=sample["side"]
    years=np.array([int(s[:4]) for s in sample["dates"]])
    y=sample["labels"]
    states=np.full((n,6,5),np.nan)
    for t in range(first+7,n):
        if not side[t]:
            continue
        allids=np.flatnonzero(side[first:t-6]==side[t])+first
        if len(allids)<8:
            continue
        gap=values[allids]-values[t]
        raw=np.exp2((allids[:,None]+7-t)/252)*np.exp(-.5*np.einsum("ijk,ijk->ij",gap,gap))
        weights=np.zeros((t,len(keys)))
        weights[allids]=raw
        for j in range(6):
            ids=allids[sample["safe"][allids,j]!=0]
            for name,width in (("guard",756),("rolling504",504),("expanding",0)):
                keep=[]
                for i in ids[ids.searchsorted(t-6-width) if width else 0:]:
                    if not keep or i>=keep[-1]+6:
                        keep.append(i)
                if len(keep)<8 or years[keep[0]]==years[keep[-1]]:
                    continue
                assert keep[-1]+6<t
                obs=y[keep,j]
                assert np.isfinite(obs).all()
                w=weights[keep,:] if name=="guard" else weights[keep,:1]
                w=w/w.sum(axis=0)
                h=(w*w).sum(0)
                mu=obs@w
                se=np.sqrt((w*(obs[:,None]-mu)**2).sum(0)*h/(1-h))
                m=obs.argmax()
                omit=(mu-w[m]*obs[m])/(1-w[m])
                for l,dest in enumerate(keys if name=="guard" else [name]):
                    if h[l]>1/8:
                        continue
                    dests=[(dest,1.)]
                    if dest=="guard":
                        dests.extend([("low",.75),("high",1.25)])
                        states[t,j]=[mu[l],se[l],omit[l],1/h[l],keep[-1]+6]
                    for k,scale in dests:
                        val=mu[l]-scale*se[l]
                        out[k][t,j]=val if omit[l]>0 else min(0.,val)
    return out,states

def fit(sig,facts,samples):
    arrays={}
    for (b,s),sample in samples.items():
        off=int(sample["offset"])
        features={k:v[off:] for k,v in coordinates(facts[s]).items()}
        out,states=rolling(sample,features)
        end=len(sample["dates"])-311
        mutilated=sample["labels"].copy()
        mutilated[end-6:]=np.nan
        check,_=rolling(dict(sample,labels=mutilated),features,end)
        for k,v in out.items():
            np.testing.assert_allclose(v[:end],check[k],equal_nan=True)
        for k,v in (out|{"time":sample["time"],"prior":sample["guard"]}).items():
            sig.predict[b,s,k]=np.vstack((np.full((off,6),np.nan),v))
        for k in ("side","dates","labels","safe","start","offset"):
            arrays[f"{b}-{s}-{k}"]=sample[k]
        for k,v in (out|{"stats":states,"joint":features["guard"]}).items():
            arrays[f"{b}-{s}-{k}"]=v
        print("fit",b,s,flush=True)
    r.short.store(OUT/"scores.npz",**arrays)

def partial_engine():
    # Same simulation engine. Reduce filled quantities only, never change nominal targets.
    def change(func):
        source=inspect.getsource(func)
        if func is p.ind.ex.model.run:
            key="        after=q+amount"
            assert source.count(key)==1
            return source.replace(key,"        amount*=.5\n"+key)
        assert func is r.metals.model.blend
        key="        amount=sum"
        assert source.count(key)==1
        return source.replace(key,"        units=[.5*(a0+a1) for a0,a1 in zip(u,units)]\n"+key)
    patched=x.proxy(inspect,getsource=change)
    short=x.proxy(r.short,ledger=clone(p.ind.build,inspect=patched)())
    metal=clone(x.metal_functions.__wrapped__,inspect=patched)
    return clone(x.play,r=x.proxy(r,short=short),metal_functions=metal)

def selection(b,paths):
    def augment(original):
        values,keys=original()
        for c in COSTS:
            with np.load(x.OUT/f"{b}_{c}.npz") as archive:
                add=a.daily(archive["test"][:,:,0])
                values[c]=np.column_stack((values[c],add[-len(values[c]):]))
        return values,keys+[x.label(b,k) for k in x.ARMS]
    patched=x.proxy(a,archive_cash=lambda:augment(a.archive_cash),archive_book=lambda:augment(a.archive_book),
            soxs_family=x.proxy(a.soxs_family,prior_matrices=lambda:augment(a.soxs_family.prior_matrices)))
    return clone(x.selection,a=patched,FAM=FAM,label=label)(b,paths)

def matrix(sig):
    halves=partial_engine()
    paths,metrics,audit={}, {}, {}
    tape=[]
    for b in BOOKS:
        for c in COSTS:
            data={}
            for w in (["test"] if b=="G_book" else ["test","all"]):
                days=x.index_for(b,w,sig)
                data[w+"_dates"]=np.array(days)
                block={}
                with np.load(x.OUT/f"{b}_{c}.npz") as old:
                    original=old[w]
                for k in ARMS:
                    trace=w=="test" and k in ("time","size","trend","guard","same","opposite","multi","full","rise","fall")
                    y=x.play(b,k,c,sig,w,trace=trace)
                    block[k]=np.column_stack([y[j] for j in ("nav","turn","exposure","fee")])
                    if k in ("parent","simple","prior","time"):
                        col=x.ARMS.index("guard" if k=="prior" else k)
                        np.testing.assert_allclose(block[k],original[:,col],rtol=1.e-10,atol=1.e-11)
                    metrics[b,c,w,"normal",k]=r.metrics(y,days,block["parent"][:,0])
                    if trace:
                        audit[f"{b}/{c}/{k}"]=ki.check_tape(b,y,days)
                        for t,d in zip(y["trace"],y["decisions"],strict=True):
                            if b=="S117":
                                d.update(fill_effect=d["target_effect"],net=t["price_pnl"]-t["fee"]-t["borrow"]+t["fund"])
                            else:
                                d.update(net=t["metal"]+t["core"])
                            assert d["day"]==t["signal"]
                            if d["dk"]:
                                assert abs(d["target_effect"])>1.e-10
                            tape.append(dict(book=b,cost=c,arm=k,execution=t.get("execution",t.get("day")),**d))
                data[w]=np.stack(list(block.values()),axis=1)
                if w=="test":
                    paths[b,c]=block
            for mode in ["delay","half"]+(["maker"] if b=="S117" else ["funded"] if b=="G_book" else []):
                for k in ("parent","time","prior","size","guard","full","rise","fall"):
                    if mode=="half":
                        y=halves(b,"scan" if k=="parent" else k,c,sig)
                    else:
                        y=x.play(b,k,c,sig,mode=mode)
                    data[mode+"_"+k]=y["nav"]
                    metrics[b,c,"test",mode,k]=r.metrics(y,r.metals.ds,data[mode+"_parent"])
            r.short.store(OUT/f"{b}_{c}.npz",**data)
            print("replayed",b,c,flush=True)
    save("metrics.csv",[dict(book=b,cost=c,window=w,mode=m,arm=k,version=label(b,k),**q)
                for (b,c,w,m,k),q in metrics.items()])
    save("decisions.csv",tape)
    return paths,metrics,audit

def samples_for(sig):
    samples={}
    with np.load(x.OUT/"labels_scores.npz") as z:
        for b in BOOKS:
            for s in x.symbols(b):
                d={k:z[f"{b}-{s}-{k}"] for k in ("side","dates","labels","safe","start","offset","guard","time")}
                assert list(d["dates"])==sig.markets[s].days[int(d["offset"]):]
                samples[b,s]=d
    return samples

def run():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        sig=x.load()
        desc=protocol()
        samples=samples_for(sig)
        facts={s:factors(m) for s,m in sig.markets.items()}
        for s,m in sig.markets.items():
            n=len(m.days)-311
            for k,v in factors(m.prefix(n)).items():
                np.testing.assert_array_equal(v,facts[s][k][:n])
        partial_engine()
        if "--preflight" in sys.argv:
            print("anchors validated")
            return
        r.write_frozen(OUT/"protocol.json",r.clean(desc))
        print("frozen",r.parent.sha(OUT/"protocol.json"),flush=True)
        try:
            origins=origin_panel(sig,facts,samples)
            surfaces,tests=analyze(origins)
            save("origins.csv",origins)
            save("surface.csv",surfaces)
            save("interactions.csv",tests)
            save("factors.csv",[dict(symbol=s,day=m.days[t],**{k:v[t] for k,v in facts[s].items() if k!="ret"})
                for s,m in sig.markets.items() for t in range(64,len(m.days))])
            fit(sig,facts,samples)
            paths,metrics,audit=matrix(sig)
            comparisons={}
            check=clone(p.compare,OUT=OUT,replay=x.play)
            for b in BOOKS:
                sel=selection(b,paths)
                comparisons[b]=dict(selection=sel,**{ref:check(b,paths,metrics,sig,ref,sel) for ref in ("parent","time")})
            r.short.finish(OUT,r.clean(dict(n=len(metrics),reconciliation=audit,tests=comparisons,
                    origins=len(origins),interactions=tests)),r.parent.sha(Path(__file__)))
            print(r.parent.verify(OUT))
        except Exception as err:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id=desc["strategy_id"],strategy_version=VERSION,
                    protocol_sha256=r.parent.sha(OUT/"protocol.json"),error=str(err)[:500]))
            raise

if __name__=="__main__":
    run()
