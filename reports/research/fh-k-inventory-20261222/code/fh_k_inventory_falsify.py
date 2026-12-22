"""Post-hoc falsification, fixed identities only; no added trading rule or parameter."""
from tools.soxs_template.fh_k_inventory_read import PUBLIC,save
from tools.soxs_template.fh_k_inventory import OUT,r,states,replay,COSTS
import numpy as np
import json

def main():
    r.parent.verify(OUT)
    books=r.sources()
    sig=r.compute_signals(books),states(books)
    m=books["SOXS"]
    returns=np.diff(np.log(m.price))
    boundary=m.days.index(r.START)
    details=[]
    summary={}
    for c in COSTS:
        for w in ("all","test"):
            path=replay("S117","parent",c,sig,w,trace=True)
            with np.load(OUT/f"S117_{c}.npz") as pathfile:
                np.testing.assert_allclose(path["nav"],pathfile[w][:,0,0])
            start,end=(258,boundary) if w=="all" else (boundary,len(m.days))
            for subset in ("retention","cover","other_cover","rise"):
                last=-100
                group=[]
                for q in path["trace"]:
                    t=m.days.index(q["signal"])
                    if t<start or t+6>=end or m.price[t]<=m.price[t-1]:
                        continue
                    cover=q["pnl"]<0 and q["exposure"]-q["a0"]>1.e-10
                    selected=q["L"]>1.e-10
                    if not {"retention":selected,"cover":cover,"other_cover":cover and not selected,"rise":True}[subset]:
                        continue
                    if t<last+5:
                        continue
                    last=t
                    def power(n,sign):
                        return np.mean(np.maximum(returns[t-1-n:t-1]*sign,0.)**2)
                    def slope(sign):
                        long=power(63,sign)
                        return power(5,sign)/long if long else 1.
                    row=dict(period="early" if w=="all" else "primary",cost=c,subset=subset,signal=m.days[t],
                             entry=m.days[t+1],exit=m.days[t+6],up=slope(1),down=slope(-1),
                             gross=float(1-m.opening[t+6]/m.opening[t+1]))
                    group.append(row)
                    details.append(row)
                def stat(sample):
                    delta=np.array([z["gross"] for z in sample])
                    return dict(n=len(delta),positive=int(sum(delta>0)),mean=float(delta.mean()),
                                median=float(np.median(delta)),drop_best=float(np.sort(delta)[:-1].mean()) if len(delta)>1 else None) if len(delta) else {"n":0}
                by={}
                for side in ("down","up"):
                    for flag in (0,1):
                        by[side+str(flag)]=stat([z for z in group if (z[side]>=1)==flag])
                gaps={}
                for yr in sorted(set(z["signal"][:4] for z in group)):
                    samples=[[z["gross"] for z in group if z["signal"][:4]!=yr and (z["down"]>=1)==flag] for flag in (0,1)]
                    if all(samples):
                        gaps[yr]=float(np.mean(samples[1])-np.mean(samples[0]))
                summary[f"{w}/{c}/{subset}"]=dict(by=by,without_year=gaps)
                print(w,c,subset,[(by[f"down{f}"]["n"],round(by[f"down{f}"].get("mean",0)*100,2)) for f in (0,1)])
                if subset=="retention" and w=="test":
                    p=[z for z in r.short.read(PUBLIC/"conditional.csv") if z["cost"]==c and z["nonoverlap"]=="1"]
                    assert [z["signal"] for z in p]==[z["signal"] for z in group]
    save("placebo.csv",details)
    r.write_frozen(PUBLIC/"placebo.json",summary)

if __name__=="__main__":
    main()
