"""Post-announcement effects of pre-release CPI model updates with independent baselines."""
from reprice1293 import assemble,pd,np,out
from effects959 import indices,variables,nonoverlap
keys=["asset","measure","h"]
def describe():
    a=assemble()
    rows=[]
    for (k,h),x in a[(a.status=="ok")&(a["mode"]=="base")].groupby(["asset","h"]):
        v=x[["prior21","commodity","reaction","y","newsP","newsK","deltaP","deltaK","rms"]].rank()
        for label in ["deltaP","newsP","newsK"]:
            r=v.corr()[label]
            rows.append(dict(asset=k,h=h,field=label,n=len(v),**r.drop([label]).to_dict()))
    out(pd.DataFrame(rows),"r1296/ordering.csv")
def joint(g,hset):
    keep=set.intersection(*(set(g[g.h==h].period) for h in hset))
    for h,a in g[g.h.isin(hset)&g.period.isin(keep)].groupby("h"):
        assert len(a)==len(keep)
        loss=(a[variables].sub(a.truth,axis=0))**2
        avg=loss.mean()
        info=dict(h=h,n=len(a),independent=nonoverlap(a).sum(),**avg.to_dict())
        for b in ["S","C"]:
            info[b+"_gain"]=1-avg[b+"x"]/avg[b]
        yield info
def run():
    describe()
    rows=[];compare=[]
    for energy,folder in [(False,1293),(True,1297)]:
        a=pd.read_csv(f"r{folder}/paths.csv.gz")
        for k in ["origin","end","mature","last"]:a[k]=pd.to_datetime(a[k],format="mixed",utc=True)
        assert (a.origin>a["last"]).all() and (a.end<a.mature).all()
        base=a[a["mode"]=="base"]
        delay={i:v for i,v in a[a["mode"]=="delay"].groupby(keys)}
        for name,g in base.groupby(keys):
            assert g.origin.is_monotonic_increasing and g.period.is_unique
            rows.append(dict(zip(keys,name),energy=energy,**indices(g,delay[name])))
        for (k,target),g in base.groupby(keys[:2]):
            for horizon,choices in [("main",[1,5,21,63,126,252]),("calendar",[1,7,30,90,180,365])]:
                if horizon=="calendar" and not k.endswith("_spot"):continue
                for result in joint(g,choices[1:] if target=="risk" else choices):
                    compare.append(dict(asset=k,measure=target,energy=energy,horizon=horizon,**result))
    s=pd.DataFrame(rows)
    c=pd.DataFrame(compare)
    out(s,"r1294/metrics.csv")
    out(c,"r1295/common.csv")
    result=[]
    for (asset,measure,h),v in s.groupby(keys):
        on=c[(c.asset==asset)&(c.measure==measure)&(c.h==h)]
        q=v[~v.energy].iloc[0];p=v[v.energy].iloc[0]
        assert len(v)==2 and len(on)>=2
        enough=v.outcome.ne("BLOCKED").all()
        passed=v.pass_screen.all() and (on[["S_gain","C_gain"]]>0).all().all()
        result.append(dict(id=f"CPI-UPDATE-{asset}-{measure}-{h}",asset=asset,measure=measure,h=h,n=q.n,
                independent=q.independent,skill=q.C_gain,simple=q.S_gain,with_DBC=p.C_gain,common=on[~on.energy].C_gain.min(),
                shared=on.n.min(),shared_independent=on.independent.min(),pass_screen=passed,
                outcome="BLOCKED" if not enough else "EXPLORATORY" if passed else "REJECTED"))
    d=pd.DataFrame(result)
    out(d,"r1297/scores.csv")
    print(d.groupby(["measure","outcome"]).size())
    print(s[s.pass_screen][keys+["energy","n","C_gain"]].to_string(index=False))
if __name__=="__main__":run()
