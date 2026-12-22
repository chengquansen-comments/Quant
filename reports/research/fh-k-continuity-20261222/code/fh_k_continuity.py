"""Offline SOXS queue study. Only post-plan pending shares can change."""
from pathlib import Path
from types import SimpleNamespace
import math
import json
import sys
import numpy as np
from tools.soxs_template import fh_k_attribution as f, fh_k_queue_audit_r1 as q0

r,ki,a,gate,clone=f.r,f.ki,f.a,f.gate,f.clone
OUT=f.OUT.with_name("fh-k-continuity_20261222")
VERSION="1.0.0"
COSTS=gate.COSTS
BOOK="S117"
ARMS=["parent","keep","half","guard","low","high","inside","inward","rise","fall",
      "upper","lower","up_only","up_smooth","dual","dual_smooth"]
COMPARE=["parent","guard","keep","inside"]
EPS=(.01,.10)
save=clone(r.write_csv,ROOT=OUT)

def label(b,k):
    return f"FH-KC-{b}-{k}@{VERSION}"

def protocol():
    old=json.loads((f.OUT/"protocol.json").read_bytes())
    links={p.name:r.parent.verify(p) for p in [f.OUT,q0.OUT,ki.OUT,r.ROOT,a.ROOT]}
    assert links[f.OUT.name]=="e4a97220211862780846724f90f7b6f4f7a8856836c7125959283ccd78f9b027"
    assert links[q0.OUT.name]=="364cf4f12ee0eeed128e92f57ca846925f40f28f7e4df764a7d01204973f9d9f"
    assert links[ki.OUT.name]=="45635bbc7ea9b2d3330207a5e8ef962a21d59bab6e69d9180595efc532e31b7c"
    assert links[r.ROOT.name]==old["data_visibility"]["source"]["parents"][r.ROOT.name]
    assert r.parent.sha(r.ROOT/"signals.npz")==old["data_visibility"]["source"]["signals"]
    code=[Path(s) for s in (__file__,r.__file__,ki.__file__,f.__file__,a.__file__,r.short.model.__file__,gate.__file__)]
    return dict(strategy_id="FH-K-CONTINUITY",strategy_version=VERSION,orders_enabled=False,
        variants={BOOK:[label(BOOK,k) for k in ARMS]},baseline=r.short.dynamic,
        data_visibility=dict(type="consumed_development",evidence=links,code={p.name:r.parent.sha(p) for p in code}),
        **{k:old[k] for k in ("capital","costs","execution","windows")},
        parameters=dict(support="parent main 538 nonzero resets in 52 clusters at >5d; 267 strictly inside (0,.05) overshoot. Stress 521 / 50, near 253. 2021..26.",
            prior="Frozen Z6.117. Recompute no K coefficients. Only up_only, dual and their smooth counterparts use earlier FH-DUAL-K@1.0.1 signals.",
            rules="Hard resets unchanged. Override pending after fixing order. Signed breach d=max(raw-upper,lower-raw) in 3x equity units. guard multiplies free queue by clip(1-d/.05,0,1), low/high widths .0375/.0625. inside uses clip(-d/.05,0,1). keep preserves free queue, half halves on breach; inward keeps if pointing into interval else hard. rise/fall by ETF close; upper/lower by edge. Other days original.",
            primary="guard vs parent. No sign/scale selection. Both-cost wealth, Calmar and DD no worse; turnover <=20, gate limits, delay and exposure diagnostic. Require paired stress pooled p95 and worst absolute 6-close log spread reduced at both K sizes and costs to claim stability.",
            gate=gate.LIMITS,events=r.metals.first.spans,neighbors=["low","high"],
            tests="Full primary, full long restart, additional one-session delay and maker proxy. Recompute hard instead of guard on each of 13 blocks preserving state. SOXS costs unchanged. PBO/DSR recovered family; no fitting, no independent forward.",
            sensitivity=COMPARE,shocks=EPS,
            origins="Each primary calendar block intersected with remaining >=6 sessions and P&L sign. Select parent minimum absolute distance to the clipping surface divided by abs(P&L/equity), excluding resets/zero inventory. Same dates across rules. Diagnostic using observed path, not a trade signal.",
            probes="Inject K plus/minus eps at one decision only. Compare odd-pair signed differences in 3x actual exposure and log wealth at 1,6,21 and end, truncating 21 at end. Also calculate same-state one-step changes in queue and target at all primary dates for both sizes. No impulse optimization.",
            challenge="Replay all previous cost/event opportunities (124, both periods). Once retain half of contemporaneous L if available, then normal controller. Six-session outcome and period end. Keep inactive opportunities.",
            budget="one frozen family, all 16 x 2 x 4 paths, 26 omissions, <=832 +/- runs, 496 half-L cases. No retuning."),
        scoring="Engineering and financial evidence separate; these consumed windows cannot authorize promotion.")

def clip(x):
    return min(1.,max(0.,x))

def fraction(arm,d,residual,edge,direction):
    hard=float(d<=1.e-12)
    if arm in ("parent","up_only","dual"):
        return hard
    if arm=="keep":
        return 1.
    if arm=="half":
        return .5+.5*hard
    if arm=="inside":
        return clip(-d/.05)
    if arm=="inward":
        return 1. if residual*edge<0 else hard
    if arm in ("rise","fall","lower","upper"):
        if not {"rise":direction>0,"fall":direction<0,"lower":edge<0,"upper":edge>0}[arm]:
            return hard
    width={"low":.0375,"high":.0625}.get(arm,.05)
    return clip(1-d/width)

def simulate(b,k,c,sig,w="test",*,mode="normal",level=1.,trace=False,omit=None,pulse=None,shock=None):
    old,market=sig
    n=len(r.short.pack(c,w,"S")[0])
    offset=len(market.days)-n
    a0="up_only" if k.startswith("up_") else "dual" if k.startswith("dual") else "parent"
    data={"SOXS":{"signal":old["SOXS"][a0]}}
    audit=[]
    call=0
    def plan(cfg,state,x,q,pnl,p,e,K,force):
        nonlocal call
        i=call//2 if trace else call
        shadow=trace and call%2==0
        call+=1
        if shadow:
            return r.short.model.plan(cfg,state,x,q,pnl,p,e,K,force)
        if shock and i==shock[0]:
            K+=shock[1]
        prev=state["pending"]
        qty,why,delta=r.short.model.plan(cfg,state,x,q,pnl,p,e,K,force)
        unit=3*p/e
        j=offset+i
        direction=int(np.sign(market.price[j]-market.price[j-1])) if i else 0
        w0,spy=x[:2]
        lo=max(0.,w0-.2)
        hi=min(max(0.,5.1-3*spy),w0+(.0 if x[8] else .2))
        ordinary=why in ("k","hold","boundary")
        entered=q*p>e*1.e-12
        policy="parent" if omit and omit[0]<=i<omit[1] else k
        balance=(prev+delta)*unit if entered else 0.
        rem=max(-.05,min(.05,balance))
        raw=q*unit+balance-rem
        signed=max(lo-raw,raw-hi)
        edge=1 if raw-hi>=lo-raw else -1
        if ordinary:
            assert abs(qty*unit-min(max(raw,lo),hi))<1.e-9
            # Exact historical rounding and clipping decision for hard comparators.
            retain=fraction(policy,signed,rem,edge,direction)
            if policy in ("parent","up_only","dual"):
                retain=float(why!="boundary")
            elif retain==1. and why!="boundary":
                pass
            else:
                state["pending"]=rem*retain/unit
        else:
            assert state["pending"]==0
            retain=0.
        L=0.
        if pulse==i and pnl<0 and direction>0:
            proposal=K+float(old["SOXS"]["up_only"][j])
            u=r.short.model.plan(cfg,dict(pending=prev),x,q,pnl,p,e,proposal,force)[0]
            L=max(0.,min(q,u)-qty)
            qty+=.5*L
        if trace:
            audit.append(dict(signal=market.days[j],ordinary=int(ordinary),held=int(entered),direction=direction,
                position=q*unit,prior=prev*unit,pnl_ratio=pnl/e,K_used=K,lo=lo,hi=hi,raw=raw,free=rem,
                distance=signed,edge=edge,factor=retain,pending=state["pending"]*unit,goal=qty*unit,L=L*unit,
                clipped=int(why=="boundary"),action=why))
        return qty,why,delta
    proxy=SimpleNamespace(**(vars(r.short)|dict(model=SimpleNamespace(plan=plan))))
    y=clone(r.soxs,short=proxy)(b,"signal",c,w,data,mode=mode,level=level,trace=trace)
    assert call==(n-1)*(2 if trace else 1)
    y["extra"]=audit
    return y

def local(row,k,eps):
    if not row["ordinary"] or not row["held"]:
        return 0.,0.
    def at(h):
        b=row["prior"]+(4.-row["K_used"]-h)*row["pnl_ratio"]
        R=max(-.05,min(.05,b))
        H=row["position"]+b-R
        lo,hi=row["lo"],row["hi"]
        d=max(lo-H,H-hi)
        return min(max(H,lo),hi),R*fraction(k,d,R,1 if H-hi>=lo-H else -1,row["direction"])
    left,right=at(-eps),at(eps)
    return abs(right[0]-left[0]),abs(right[1]-left[1])

def support_check(sig):
    # Limit at a hard crossing, normalized unit price f/e=1.
    for edge in (1,-1):
        for eps in (1.e-4,1.e-7,1.e-10):
            for k in ("guard","inside","keep"):
                jump=abs(fraction(k,eps,.05,edge,1)-fraction(k,-eps,.05,edge,1))*.05
                assert jump<=eps*1.001
            assert fraction("parent",eps,.05,edge,1)==0.
    for c in COSTS:
        with np.load(f.OUT/f"{c}.npz") as z:
            for w in ("test","all"):
                for k in ("parent","up_only","dual"):
                    x=simulate(BOOK,k,c,sig,w,trace=True)
                    original=z[w][:,f.ARMS.index(k),:]
                    np.testing.assert_allclose(original,np.column_stack([x[j] for j in ("nav","turn","exposure","fee")]),rtol=1.e-10,atol=1.e-11)

def inputs():
    markets=r.sources()
    assert (r.ROOT/"signals.npz").is_file()
    return r.compute_signals(markets),markets["SOXS"]

def selection(paths):
    def prior():
        old,names=a.soxs_family.prior_matrices()
        cols={}
        for c in COSTS:
            with np.load(ki.OUT/f"S117_{c}.npz") as u,np.load(f.OUT/f"{c}.npz") as v:
                n=len(old[c])
                cols[c]=np.column_stack((old[c],a.daily(u["test"][:,:,0])[-n:],a.daily(v["test"][:,:,0])[-n:]))
        return cols,names+[ki.ID(BOOK,k) for k in ki.FAM[BOOK]]+[f.label(BOOK,k) for k in f.ARMS]
    family=SimpleNamespace(prev=a.soxs_family.prev,prior_matrices=prior)
    return clone(ki.selection,a=SimpleNamespace(**(vars(a)|dict(soxs_family=family))),
                 FAM={BOOK:ARMS},ID=label)(BOOK,paths)

def evaluate(paths,scores,sig):
    # Keep common tests. No extra fit windows are applicable to a fixed queue operator.
    d=r.metals.ds
    sel=selection(paths)
    def score(k,c,m="normal"):
        return scores[k,c,"test",m]
    def win(k,c,m="normal"):
        return score(k,c,m)["calmar"]>score("parent",c,m)["calmar"]+1.e-10
    result={}
    best=set()
    for c in COSTS:
        p=paths[BOOK,c]
        nav,base=[p[k][:,0] for k in ("guard","parent")]
        delta=np.log(nav/base)
        events={d[i]:float(delta[j]-delta[i]) if abs(delta[j]-delta[i])>1.e-11 else 0. for i,j in r.metals.first.spans}
        con=gate.concentration(events)
        if con["best"]:
            best.add(con["best"])
        def proxy(b,key,cost,s,**kw):
            return simulate(b,"guard" if key=="dual" else key,cost,s,**kw)
        match=clone(a.match,run=SimpleNamespace(replay=proxy,metals=r.metals))
        matched=match(BOOK,c,sig,{"parent":p["parent"],"dual":p["guard"]})
        matched["guard"]=matched.pop("dual")
        omissions={}
        curves={}
        for i,j in r.metals.first.spans:
            z=simulate(BOOK,"guard",c,sig,omit=(i,j))["nav"]
            curves[d[i]]=z
            stat=gate.engine.nav_stats(z,d)
            omissions[d[i]]=dict(calmar=stat["calmar"],relative=z[-1]/base[-1]-1.)
        r.short.store(OUT/f"{c}_omit.npz",**curves)
        g,h=score("guard",c),score("parent",c)
        result[c]=dict(events=events,concentration=con,matched=matched,omissions=omissions,
             limits=g["cagr"]>=h["cagr"] and g["drawdown"]<=h["drawdown"] and g["annual_turnover"]<=20,
             windows={f"{w}-{z}":gate.windows(d,nav,base,w,z=="tail") for w in (126,252) for z in ("head","tail")})
    same=None
    if all(result[c]["matched"][k]["error"]<=.005 for c in COSTS for k in ("parent","guard")):
        same=all(z["matched"]["guard"]["calmar"]>z["matched"]["parent"]["calmar"]+1.e-10 for z in result.values())
    om={c:{day:result[c]["omissions"][day]["calmar"]>score("parent",c)["calmar"]+1.e-10 and
                result[c]["omissions"][day]["relative"]>1.e-10 for day in best} for c in COSTS}
    verdict=gate.decide({c:result[c]["windows"] for c in COSTS},sel["recoverable"]["dsr"],
        max(max(x["pbo"].values()) for x in sel.values()),[all(win(k,c) for c in COSTS) for k in ("low","high")],same,
        all(win("guard",c,"delay") for c in COSTS),all(win("guard",c) for c in COSTS),complete=False,
        independent_events={c:result[c]["events"] for c in COSTS},omissions=om,
        walk_forward=None,forward=None,original_limits=all(result[c]["limits"] for c in COSTS))
    return dict(by_cost=result,selection=sel,verdict=verdict)

def matrix(sig):
    scores={}
    tests={}
    paths={}
    ledger=[]
    native={}
    for c in COSTS:
        panels={}
        for w in ("test","all"):
            days=r.metals.ds if w=="test" else sig[1].days
            panels[w+"_dates"]=np.asarray(days)
            block={}
            for k in ARMS:
                y=simulate(BOOK,k,c,sig,w,trace=True)
                tests[f"{c}/{w}/{k}"]=ki.check_tape(BOOK,y,days)
                z=np.column_stack([y[j] for j in ("nav","turn","exposure","fee")])
                block[k]=z
                scores[k,c,w,"normal"]=r.metrics(y,days,block["parent"][:,0])
                if k in COMPARE:
                    native[c,w,k]=y
                    if w=="test":
                        for t,q in zip(y["trace"],y["extra"],strict=True):
                            assert t["signal"]==q["signal"]
                            fields={field:t[field] for field in ("execution","price_pnl","fee","borrow","fund")}
                            ledger.append(dict(arm=k,cost=c,**fields,**q))
            panels[w]=np.stack(list(block.values()),axis=1)
            if w=="test":
                paths[BOOK,c]=block
        for mode in ("delay","maker"):
            for k in ARMS:
                y=simulate(BOOK,k,c,sig,mode=mode)
                panels[mode+"_"+k]=y["nav"]
                scores[k,c,"test",mode]=r.metrics(y,r.metals.ds,panels[mode+"_parent"])
        r.short.store(OUT/f"{c}.npz",**panels)
        print("paths",c,flush=True)
    save("metrics.csv",[dict(arm=k,version=label(BOOK,k),cost=c,window=w,mode=m,**v) for (k,c,w,m),v in scores.items()])
    save("ledger.csv",ledger)
    return paths,scores,tests,native

def probes(sig,native):
    prior=r.short.read(f.OUT/"events.csv")
    assert len(prior)==124
    local_rows=[]
    pairs=[]
    pulses=[]
    for c in COSTS:
        base=native[c,"test","parent"]["extra"]
        origins=[]
        for first,end in r.metals.first.spans:
            for side in (-1,1):
                eligible=[i for i in range(first,min(end,len(base)-5)) if base[i]["ordinary"] and base[i]["held"] and base[i]["pnl_ratio"]*side>0]
                if eligible:
                    i=min(eligible,key=lambda t:abs(base[t]["distance"]/base[t]["pnl_ratio"]))
                    origins.append((i,side))
        for k in COMPARE:
            y=native[c,"test",k]
            for eps in EPS:
                for row in y["extra"]:
                    target,queue=local(row,k,eps)
                    local_rows.append(dict(cost=c,arm=k,signal=row["signal"],size=eps,goal_span=target,queue_span=queue))
                for i,side in origins:
                    plus,minus=[simulate(BOOK,k,c,sig,shock=(i,s*eps)) for s in (1,-1)]
                    for z in (plus,minus):
                        np.testing.assert_array_equal(z["nav"][:i+1],y["nav"][:i+1])
                    wealth=1.e4*np.log(plus["nav"]/minus["nav"])
                    exposure=1.e4*(plus["exposure"]-minus["exposure"])
                    last=min(len(wealth)-1,i+21)
                    pairs.append(dict(cost=c,arm=k,signal=base[i]["signal"],side=side,size=eps,
                         age21=last-i,exp1=exposure[i+1],exp6=exposure[i+6],peak6=max(abs(exposure[i+1:i+7])),
                         bp1=wealth[i+1],bp6=wealth[i+6],bp21=wealth[last],end=wealth[-1]))
            for row in prior:
                if row["cost"]!=c:
                    continue
                w="test" if row["period"]=="primary" else "all"
                b=native[c,w,k]
                offset=len(sig[1].days)-len(b["nav"])
                i=int(row["origin"])-offset
                z=simulate(BOOK,k,c,sig,w,trace=True,pulse=i)
                np.testing.assert_array_equal(z["nav"][:i+1],b["nav"][:i+1])
                diff=1.e4*np.log(z["nav"]/b["nav"])
                end=-1 if w=="test" else sig[1].days.index(r.START)-1
                if k=="parent":
                    np.testing.assert_allclose([diff[i+6],diff[end]],[float(row["pulse6"]),float(row["terminal"])],atol=1.e-8)
                changes=[j-i+1 for j in range(i,i+6) if b["extra"][j]["clipped"]!=z["extra"][j]["clipped"]]
                pulses.append(dict(cost=c,arm=k,period=row["period"],signal=row["signal"],
                    L=z["extra"][i]["L"],cross=changes[0] if changes else 0,bp6=diff[i+6],end=diff[end]))
            print("probed",c,k,len(origins),flush=True)
    save("single_K.csv",pairs)
    save("local_K.csv",local_rows)
    save("old_pulses.csv",pulses)
    def summary(rows,key):
        y=np.abs([v[key] for v in rows])
        return dict(n=len(y),avg=y.mean(),p95=np.quantile(y,.95),worst=y.max(),where=rows[int(np.argmax(y))]["signal"])
    result={}
    stable=True
    for c in COSTS:
        for e in EPS:
            for k in COMPARE:
                def subset(src):
                    return [q for q in src if (q["cost"],q["size"],q["arm"])==(c,e,k)]
                result[f"{c}/{e}/{k}"]=dict(local=summary(subset(local_rows),"queue_span"),
                    matched={key:summary(subset(pairs),key) for key in ("peak6","bp6","bp21","end")})
            g,b=[result[f"{c}/{e}/{k}"]["matched"]["bp6"] for k in ("guard","parent")]
            stable=stable and all(g[j]<b[j] for j in ("p95","worst"))
    return dict(stable=stable,summary=result,paired=len(pairs),local=len(local_rows),old=len(pulses))

def run():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        sig=inputs()
        p=protocol()
        support_check(sig)
        r.write_frozen(OUT/"protocol.json",r.clean(p))
        print("frozen",r.parent.sha(OUT/"protocol.json"),flush=True)
        if "--freeze-only" in sys.argv:
            return
        try:
            paths,scores,tests,native=matrix(sig)
            audit=evaluate(paths,scores,sig)
            print(audit["verdict"],flush=True)
            stress=probes(sig,native)
            r.short.finish(OUT,r.clean(dict(paths=len(scores),reconciliation=tests,tests=audit,sensitivity=stress)),r.parent.sha(Path(__file__)))
            print(r.parent.verify(OUT))
        except Exception as exc:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id=p["strategy_id"],strategy_version=VERSION,error=str(exc)[:500]))
            raise
if __name__=="__main__":
    run()
