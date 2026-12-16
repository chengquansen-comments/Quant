"""ASYNC-CYCLE-INFORMATION 1.0. Test each actual update against all other same-day changes."""
from effects959 import pd,np,out,indices,variables,nonoverlap
from panel1129 import axes
def groups(v,k):
    w=v.copy() if k=="all" else v[v["seen"+k]>=12].copy()
    w["S"]=w["S"+k];w["C"]=w["C"+k]
    w["period"]=w.date
    f=w if k=="all" else w[w["flag"+k]==1].copy()
    f["side"]=0 if k=="all" else np.sign(f["diff"+k])
    return w,f
def run():
    d=pd.read_csv(".local/async1131.csv")
    for k in ["origin","mature","end","last"]:d[k]=pd.to_datetime(d[k],utc=True,format="mixed")
    keys=["asset","measure","h","clock"]
    scores=[];splits=[];all_dates=[]
    for k,g in d.groupby(keys):
        base=g[g["mode"]=="base"].sort_values("origin")
        delay=g[g["mode"]=="delay"].sort_values("origin")
        for axis in ["all"]+axes:
            allx,v=groups(base,axis)
            _,w=groups(delay,axis)
            if len(v)<2:continue
            info=dict(zip(keys,k),axis=axis)
            v["separate"]=nonoverlap(v)
            assert v.origin.is_unique and v.date.is_unique
            r=indices(v,w)
            if axis=="all":
                enough=r["n"]>=60 and r["years"]>=8 and r["independent"]>=20
                ok=True
                mae=v[variables].sub(v.truth,axis=0).abs().mean()
                for b in ["S","C"]:
                    ok &= (r[b+"_gain"]>=.01 and mae[b+"x"]<min(mae[b],mae.U,mae.hold) and
                       r[b+"x"]<min(r["U"],r["hold"]) and all(r[b+"_"+f]>0 for f in ["drop","year","separate","clean","delay"]))
                r.update(pass_screen=bool(ok and enough),outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED")
            scores.append(dict(**info,**r))
            for tag,b in [("union",allx),("sole",v[~v.simultaneous]),("joint",v[v.simultaneous])]:
                if b.empty:continue
                e=b[variables].sub(b.truth,axis=0).pow(2).mean()
                splits.append(dict(**info,scope=tag,n=len(b),S_gain=1-e.Sx/e.S,C_gain=1-e.Cx/e.C,**e.to_dict()))
            if k[1]=="return":
                m=v.more.dropna()
                all_dates.append(dict(**info,n=len(v),tracked=len(m),none=sum(m==0),at_least_one=sum(m>0),median=m.median()))
    s=pd.DataFrame(scores)
    assert s[["C_gain","S_gain"]+variables].notna().all().all()
    out(s,"r1132/metrics.csv")
    out(pd.DataFrame(splits),"r1133/contributions.csv")
    out(pd.DataFrame(all_dates),"r1134/subsequent.csv")
    results=[]
    for (asset,axis,h,target),v in s.groupby(["asset","axis","h","measure"]):
        support=len(v)==2 and not v.outcome.eq("BLOCKED").any()
        ok=support and v.pass_screen.all()
        results.append(dict(id=f"ASYNC-{asset}-{axis}-{h}-{target}",asset=asset,axis=axis,h=h,target=target,n=v.n.min(),independent=v.independent.min(),
                   clocks=len(v),passes=v.pass_screen.sum(),skill=v.C_gain.min(),best=v.C_gain.max(),S_min=v.S_gain.min(),
                   outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED",pass_screen=bool(ok)))
    z=pd.DataFrame(results)
    out(z,"r1133/scores.csv")
    print(len(s),z.groupby(["axis","outcome"]).size())
    print(z[z.pass_screen].to_string(index=False))
    print(s[s.pass_screen][keys+["axis","n","C_gain","S_gain"]].head(20).to_string(index=False))
if __name__=="__main__":run()
