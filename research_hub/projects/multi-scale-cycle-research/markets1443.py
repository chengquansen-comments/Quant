"""CLAIMS-ASSET-HORIZONS 1.0. Combined checks exclude unsupported or concentrated gains."""
from markets1437 import root,pd,np,out,Path
from assess1405 import measure,common,keys
def overlap():
    r=pd.read_csv("r1436/releases.csv").query("span=='current'").dropna(subset=["previous"]).copy()
    d=pd.read_csv("r1073/states.csv").query("credit==2 & valid")
    a=pd.read_csv("r1387/nowcasts.csv").query("eligible")
    for k in "IPMCG":
        x=a.day if k=="G" else d[d.axis.eq(k)].day
        r[k]=r.day.isin(x).where(r.day.between(x.min(),x.max()))
    r["any"]=r[list("IPMCG")].any(axis=1).where(r[list("IPMCG")].notna().all(axis=1))
    out(r[["day","quarter","I","P","M","C","G","any"]],"r1442/overlap.csv")
    z=pd.read_csv("r1437/clocks.csv").query("retained & status=='ok'")
    q=pd.read_csv("r1436/releases.csv").merge(z,on="day")
    rows=[]
    for (k,t),g in q.groupby(["asset","span"]):
        corr=g[["initial","continuing","reaction"]].rank().corr()
        rows.append(dict(asset=k,span=t,n=len(g),initial=corr.initial.reaction,
            continuing=corr.continuing.reaction,shared=corr.initial.continuing))
    out(pd.DataFrame(rows),"r1442/reaction.csv")
def run():
    rows=[];matched=[]
    for span in ["current","common"]:
        for sample in ["all","clean","regular"]:
            x=pd.read_csv(root/(span+"-"+sample+".csv.gz"))
            for k in ["origin","mature","last","end"]:x[k]=pd.to_datetime(x[k],utc=True,format="mixed")
            assert (x["last"]<x.origin).all()
            if sample=="all":matched.extend(dict(span=span,**u) for u in common(x))
            for name,v in x.groupby(keys):
                rows.append(dict(zip(keys,name),span=span,**measure(v,sample=="all")))
    d=pd.DataFrame(rows);q=pd.DataFrame(matched)
    out(d,"r1440/metrics.csv")
    out(q,"r1441/shared.csv")
    overlap()
    items=[]
    for (k,m,h),g in d.groupby(["asset","measure","h"]):
        a=g[g["sample"]=="all"]
        c=q[(q.asset==k)&(q.measure==m)&(q.h==h)]
        assert len(a)==len(c)==8 and len(g)==16
        v=a[(a.clock=="slow")&a.delay.eq(0)&(a.span=="current")].iloc[0]
        ok=g.pass_screen.all() and (c[["S_gain","C_gain"]]>0).all().all()
        enough=a.support.all()
        items.append(dict(id=f"CLAIMS-ASSET-{k}-{m}-{h}",asset=k,measure=m,h=h,n=v.n,independent=v.independent,skill=v.C_gain,
               simple=v.S_gain,original=a.pass_screen.sum(),diagnostics=g[g["sample"]!="all"].good.sum(),common_min=c.C_gain.min(),
               worst_quarter=v.C_quarter,pass_screen=ok and enough,outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED"))
    s=pd.DataFrame(items)
    assert len(s)==121
    out(s,"r1443/scores.csv")
    print(s.outcome.value_counts(),s.original.sum())
if __name__=="__main__":run()
