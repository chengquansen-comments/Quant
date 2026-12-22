"""FH-K-ATTR. Pure research adapters for the frozen SOXS Z6.117 ledger."""
from pathlib import Path
from types import SimpleNamespace
import json
import sys
import numpy as np
from tools.soxs_template import fh_k_inventory as ki
from tools.soxs_template.z6_k_rules_r2 import clone

r,a,gate=ki.r,ki.a,ki.GATE
OUT=ki.OUT.with_name("fh-k-attribution_20261222")
VERSION="1.0.0"
BOOK="S117"
COSTS=ki.COSTS
CONTROLS=["parent","dual","up_only","mix01","mix09","staged","inventory"]
NEW=["flat","trend","total","down","mirror","guard","low","high","rolling504","expanding"]
ARMS=CONTROLS+NEW
FEATURES=["trend5","trend21","total","vol63","bounce"]
save=clone(r.write_csv,ROOT=OUT)

def label(b,k):
    return f"FH-KA-{b}-{k}@{VERSION}"

def freeze():
    p=json.loads((ki.OUT/"protocol.json").read_bytes())
    checks={d.name:r.parent.verify(d) for d in (ki.OUT,r.ROOT,a.ROOT)}
    assert checks[ki.OUT.name]=="45635bbc7ea9b2d3330207a5e8ef962a21d59bab6e69d9180595efc532e31b7c"
    assert checks[r.ROOT.name]==p["data_visibility"]["parents"][r.ROOT.name]
    assert r.parent.sha(Path(ki.__file__))==p["data_visibility"]["code"]["fh_k_inventory.py"]
    protocol=dict(strategy_id="FH-K-ATTR",strategy_version=VERSION,orders_enabled=False,
        variants={BOOK:[label(BOOK,k) for k in ARMS]},baseline=r.short.dynamic,
        controls={k:ki.ID(BOOK,"guard" if k=="inventory" else k) for k in CONTROLS},
        primary="guard vs flat (incremental) and parent (absolute). Economic hurdle: both Calmar and terminal wealth vs both at both costs. No selection.",
        data_visibility=dict(type="consumed_development",hashes=checks,source=p["data_visibility"],
                code={f.name:r.parent.sha(f) for f in [Path(__file__),Path(ki.__file__),Path(r.__file__),Path(a.__file__)]}),
        capital=1,windows=dict(primary=[r.START,r.END],all=["2017-01-03",r.END],early_end="2021-10-05"),
        costs=p["costs"],execution=p["execution"],
        parameters=dict(prior="Up-side repair on SOXS price rise and settled loss only; unchanged K elsewhere. Existing L retained within hard bounds. No extra short or new pending correction. First half, full on successive L with preceding L greater than max(1e-20,1e-10*shares).",
             features=FEATURES,baseline="flat fraction 0.5 times staging; trend and total use bounded 5d fall score and total power ratio, down uses D5^2/(D5^2+D63^2), mirror opposes residual",
             guard="clip(.5 + scale*(down - prior projection),0,1); OLS using preceding 756 sessions rising days excluding t, min 63. Scale 1 (.75,1.25); rolling504 and expanding change both K and projection. Data through t-1 plus rebound at t close.",
             support="Prior non-overlap 39 early,24 primary main. Ratio >= .75,1,1.25 supported by 14,11,7 early and 15,13,11 primary. No optimized threshold.",
             events=r.metals.first.spans,gate=gate.LIMITS,matched="ex post lower exposure, tolerance .5%, secondary diagnostic only",
             diagnostics="All parent L opportunities, greedy no-overlap [t+1,t+6) by observation period. For each intervene once with 1/2 L, then parent all the way. Record close t+6 and period end log changes. Non-additive.",
             inference="Main and stress. Conditional OLS with HC3 on early, primary, pooled, net pulse bp and raw short gross. Controlled 5/21 trend, 5/63 total ratio, log 63 RMS, bounce. Year delete-one, paired quarterly bootstrap of conditional slope and walk MSE, seed 20261222, 1999 draws. Descriptive only.",
             forecasts="Expanding ridge standardized in training, penalty n/5, >=24 past nonoverlapping L labels, label maturity plus one-session embargo i+6<t. Controls vs controls+down vs historical mean. Outcomes gross and log bp at t+6.",
             modes=["normal","delay","maker"],neighbors=["low","high"],max_arms=len(ARMS)),
        scoring="All full paths and stresses. Test both wealth and Calmar vs flat and parent. Require errors lower than controls and mean at both costs. Recovered family PBO/DSR diagnostic only. Frozen once, no tuning, no live promotion.")
    r.write_frozen(OUT/"protocol.json",r.clean(protocol))

def state(price):
    diff=np.diff(np.log(price),prepend=np.log(price[0]))
    n=len(price)
    x=np.zeros((n,5))
    y=np.zeros(n)
    for i in range(64,n):
        v=diff[i-63:i]
        rms=max(1.e-12,np.sqrt(np.mean(v*v)))
        def share(z):
            s,t=np.mean(z[-5:]**2),np.mean(z**2)
            return s/(s+t) if s+t>0 else .5
        x[i]=[v[-w:].sum()/rms/np.sqrt(w) for w in (5,21)]+[share(v),np.log(rms),diff[i]/rms]
        y[i]=share(np.minimum(v,0.))
    scores={}
    for name,length in (("guard",756),("rolling504",504),("expanding",n)):
        z=np.zeros(n)
        for i in range(258,n):
            ids=np.arange(max(64,i-length),i)
            tr=ids[diff[ids]>0]
            if len(tr)>=63:
                coeff=np.linalg.lstsq(np.column_stack([np.ones(len(tr)),x[tr]]),y[tr],rcond=None)[0]
                z[i]=y[i]-np.r_[1.,x[i]]@coeff
        scores[name]=z
    return x,y,scores

def prepare():
    books=r.sources()
    m=books["SOXS"]
    assert (r.ROOT/"signals.npz").is_file()
    old=r.compute_signals(books),ki.states(books)
    x,y,z=state(m.price)
    for n in (640,1240,2021):
        tx,ty,tz=state(m.price[:n])
        for q,v in [(tx,x),(ty,y)]+[(tz[k],z[k]) for k in z]:
            np.testing.assert_allclose(q,v[:n],rtol=1.e-11,atol=1.e-12)
    return old,m,x,y,z

def simulate(b,k,c,sig,w="test",*,mode="normal",level=1.,trace=False,omit=None,against="parent",pulse=None):
    old,m,x,y,z=sig
    if k in CONTROLS:
        return ki.replay(b,"guard" if k=="inventory" else k,c,old,w,mode=mode,level=level,trace=trace)
    start=m.days.index(r.START) if w=="test" else 0
    speed=k if k in ("expanding","rolling504") else "guard"
    coeff=old[0]["SOXS"]
    override={"SOXS":{"up_only":coeff["up_only" if speed=="guard" else speed]}}
    ix=-1
    details=[]
    last=False
    # Only bit 1 of the old action mask is enabled. The unaltered controller still
    # computes both bounded orders, original pending state, accounting and costs.
    def retain(q,t,u):
        nonlocal ix,last
        ix+=1
        i=start+ix
        L,A,C=ki.split(q,t,u)
        alpha={"low":.75,"high":1.25,"mirror":-1}.get(k,1.)
        f=np.clip(.5+alpha*z[speed][i],0.,1.)
        if k=="flat":
            f=.5
        elif k=="down":
            f=y[i]
        elif k=="total":
            f=x[i,2]
        elif k=="trend":
            f=.5-.5*np.tanh(x[i,0])
        if omit and omit[0]<=ix<omit[1]:
            f=.5 if against=="flat" else 0.
        stage=1. if last else .5
        # Conservative micro-quantity tolerance in shares only for consecutive confirmation.
        last=L>max(1.e-20,q*1.e-10)
        g=f*stage if pulse is None else (.5 if ix==pulse else 0.)
        if trace:
            details.append((f,stage,g))
        assert 0<=g<=1 and t+g*L<=max(t,q)+1.e-13*max(1,q)
        return g*L,A,C
    engine=clone(ki.soxs,split=retain)
    path=engine("mix01",c,w,override,old[1],mode=mode,level=level,trace=trace)
    assert ix==len(path["nav"])-2
    if trace:
        for q,(f,stage,g) in zip(path["trace"],details,strict=True):
            q.update(g=g,stage_factor=stage,gate=f)
    return path

def events(sig,c,w,baseline):
    old,m,x,y,z=sig
    start=m.days.index(r.START) if w=="test" else 0
    bound=len(m.days) if w=="test" else m.days.index(r.START)
    last=-100
    out=[]
    for ix,q in enumerate(baseline["trace"]):
        i=start+ix
        if i<258 or i+6>=bound or i<last+5 or q["L"]<=1.e-10:
            continue
        last=i
        pulse=simulate(BOOK,"flat",c,sig,w,pulse=ix)
        np.testing.assert_array_equal(pulse["nav"][:ix+1],baseline["nav"][:ix+1])
        bp=1.e4*np.log(pulse["nav"]/baseline["nav"])
        def move(s):
            return float(s["exposure"][ix+1])
        out.append(dict(period="early" if w=="all" else "primary",cost=c,signal=m.days[i],origin=i,
            enter=m.days[i+1],exit=m.days[i+6],end=m.days[bound-1],
            gross=1-m.opening[i+6]/m.opening[i+1],pulse6=bp[ix+6],terminal=bp[bound-1-start],
            L=q["L"],position=q["exposure"],k0=q["k0"],proposal=q["proposal"],
            exposure_change=move(pulse)-move(baseline),down=y[i],residual=z["guard"][i],**dict(zip(FEATURES,x[i]))))
    return out

def ridge(x,y,t):
    mean=x.mean(0)
    dev=x.std(0)
    dev[dev<1.e-10]=1.
    v=(x-mean)/dev
    return float(y.mean()+((t-mean)/dev)@np.linalg.solve(v.T@v+np.eye(v.shape[1])*len(x)/5,v.T@(y-y.mean())))

def predict(rows):
    x=np.array([[q[k] for k in FEATURES+["down"]] for q in rows])
    time=np.array([q["origin"] for q in rows])
    for i,q in enumerate(rows):
        tr=np.flatnonzero(time+6<time[i])
        if q["period"]!="primary" or len(tr)<24:
            continue
        q.update(train=len(tr),last_label=rows[tr[-1]]["exit"])
        assert q["last_label"]<q["signal"]
        for key in ["gross","pulse6"]:
            y=np.array([v[key] for v in rows])[tr]
            q[key+"_mean"]=y.mean()
            for j,name in ((5,"control"),(6,"aug")):
                q[key+"_"+name]=ridge(x[tr,:j],y,x[i,:j])

def inference(rows):
    x=np.array([[1.]+[q[k] for k in FEATURES+["down"]] for q in rows])
    y=np.array([[q["gross"],q["pulse6"]] for q in rows])
    t=np.array([q["signal"] for q in rows])
    yrs=np.array([s[:4] for s in t])
    blocks=np.array([s[:4]+str((int(s[5:7])-1)//3) for s in t])
    low=x[:,-1]<.5
    coef=np.linalg.lstsq(x,y,rcond=None)[0]
    inv=np.linalg.pinv(x)
    leverage=(x*inv.T).sum(1)
    robust=np.sqrt(np.square((y-x@coef)/(1-leverage[:,None])*inv[-1,:,None]).sum(0))
    slopes={}
    for year in np.unique(yrs):
        keep=yrs!=year
        slopes[year]=np.linalg.lstsq(x[keep],y[keep],rcond=None)[0][-1]
    proj=x[:,:-1]@np.linalg.lstsq(x[:,:-1],x[:,-1],rcond=None)[0]
    partial=1-np.var(x[:,-1]-proj)/np.var(x[:,-1])
    draw=np.random.default_rng(20261222)
    groups=[np.flatnonzero(blocks==k) for k in np.unique(blocks)]
    boot=[]
    errors=[]
    preds={}
    for j,key in enumerate(["gross","pulse6"]):
        if not all(key+"_aug" in q for q in rows):
            continue
        err=np.array([[q[key+"_"+k]-q[key] for k in ("mean","control","aug")] for q in rows])
        preds[key]=dict(mse=(err**2).mean(0),mae=np.abs(err).mean(0))
        errors.append(err[:,1]**2-err[:,2]**2)
    deltas=np.column_stack(errors) if errors else None
    for _ in range(1999):
        idc=np.concatenate([groups[i] for i in draw.integers(0,len(groups),len(groups))])
        if np.linalg.matrix_rank(x[idc])==x.shape[1]:
            extra=[] if deltas is None else deltas[idc].mean(0)
            boot.append([*np.linalg.lstsq(x[idc],y[idc],rcond=None)[0][-1],*extra])
    def stats(ids):
        return dict(n=int(sum(ids)),avg=y[ids].mean(0),positive=(y[ids]>0).sum(0),
                    without_best=np.sort(y[ids],axis=0)[:-1].mean(0),terminal_bp=np.mean([q["terminal"] for q,k in zip(rows,ids) if k]))
    return dict(weak=stats(low),strong=stats(~low),slope=coef[-1],hc3=robust,drop_year=slopes,blocks=len(groups),
                boot_n=len(boot),interval=np.quantile(boot,[.025,.975],axis=0),pred=preds,down_r2=partial,
                corr=np.corrcoef(np.column_stack([x[:,1:],y]).T))


def selection(paths):
    def prior():
        old,names=a.soxs_family.prior_matrices()
        cols={}
        for c in COSTS:
            with np.load(ki.OUT/f"S117_{c}.npz") as z:
                cols[c]=np.column_stack((old[c],a.daily(z["test"][:,:,0])[-len(old[c]):]))
        return cols,names+[ki.ID(BOOK,k) for k in ki.FAM[BOOK]]
    family=SimpleNamespace(prev=a.soxs_family.prev,prior_matrices=prior)
    return clone(ki.selection,a=SimpleNamespace(**(vars(a)|dict(soxs_family=family))),
                 FAM={BOOK:ARMS},ID=label)(BOOK,paths)

def compare(paths,scores,sig,sel,ref):
    def replay(b,k,c,signals,**kw):
        return simulate(b,ref if k=="parent" else k,c,signals,against=ref,**kw)
    local={(b,c):dict(p,parent=p[ref]) for (b,c),p in paths.items()}
    stats={key:scores[(*key[:-1],ref)] if key[-1]=="parent" else s for key,s in scores.items()}
    def store(path,**data):
        r.short.store(path.with_name(path.name.replace(BOOK,ref)),**data)
    proxy=SimpleNamespace(metals=r.metals,short=SimpleNamespace(store=store))
    check=clone(ki.audit,OUT=OUT,r=proxy,selection=lambda b,p:sel,shapley=lambda p:None,replay=replay)
    return check(BOOK,local,stats,sig)

def main():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print("verified",r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        sig=prepare()
        freeze()
        print("frozen",r.parent.sha(OUT/"protocol.json"),flush=True)
        if "--freeze-only" in sys.argv:
            return
        try:
            scores,paths,tests,stats={},{},{},{}
            logs,all_rows=[],[]
            for c in COSTS:
                data={}
                rows=[]
                for w in ("all","test"):
                    days=sig[1].days if w=="all" else r.metals.ds
                    data[w+"_dates"]=np.array(days)
                    previous=np.load(ki.OUT/f"S117_{c}.npz")[w]
                    normal={}
                    for k in ARMS:
                        y=simulate(BOOK,k,c,sig,w,trace=True)
                        val=np.column_stack([y[f] for f in ("nav","turn","exposure","fee")])
                        assert np.isfinite(val).all() and val[:,0].min()>0
                        if k in CONTROLS:
                            j=ki.FAM[BOOK].index("guard" if k=="inventory" else k)
                            np.testing.assert_allclose(previous[:,j,:],val,rtol=1.e-10,atol=1.e-11)
                        normal[k]=val
                        tests[f"{w}/{c}/{k}"]=ki.check_tape(BOOK,y,days)
                        scores[BOOK,c,w,"normal",k]=r.metrics(y,days,normal["parent"][:,0])
                        if k=="parent":
                            rows.extend(events(sig,c,w,y))
                        if w=="test" and k in ("parent","guard","flat","down","mirror"):
                            for q in y["trace"]:
                                logs.append(dict(cost=c,arm=k,signal=q["signal"],day=q["execution"],price=q["price_pnl"],
                                    fee=q["fee"],borrow=q["borrow"],fund=q["fund"],k0=q["k0"],proposal=q["proposal"],
                                    desired=q["a0"],alternative=q["a1"],position=q["exposure"],chosen=q["actual"],
                                    fraction=q["g"],stage=q.get("stage_factor"),gate=q.get("gate")))
                    data[w]=np.stack(list(normal.values()),axis=1)
                    if w=="test":
                        paths[BOOK,c]=normal
                    print(c,w,"events to date",len(rows),flush=True)
                predict(rows)
                all_rows.extend(rows)
                for w in ("early","primary","pooled"):
                    stats[c+"/"+w]=inference([q for q in rows if w=="pooled" or q["period"]==w])
                for mode in ("maker","delay"):
                    for k in ARMS:
                        y=simulate(BOOK,k,c,sig,mode=mode)
                        data[mode+"_"+k]=y["nav"]
                        scores[BOOK,c,"test",mode,k]=r.metrics(y,days,data[mode+"_parent"])
                r.short.store(OUT/f"{c}.npz",**data)
            save("events.csv",all_rows)
            save("ledger.csv",logs)
            save("metrics.csv",[dict(book=b,arm=k,version=label(b,k),cost=c,window=w,mode=m,**s)
                      for (b,c,w,m,k),s in scores.items()])
            sel=selection(paths)
            checks={k:compare(paths,scores,sig,sel,k) for k in ("parent","flat")}
            for v in checks.values():
                v.pop("selection")
            results=dict(n=len(scores),tests=tests,selection=sel,checks=checks,inference=stats)
            r.short.finish(OUT,r.clean(results),code=r.parent.sha(Path(__file__)))
            print("verified",r.parent.verify(OUT))
        except Exception as exc:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id="FH-K-ATTR",strategy_version=VERSION,
                       protocol_sha256=r.parent.sha(OUT/"protocol.json"),error=str(exc)[:400]))
            raise

if __name__=="__main__":
    main()
