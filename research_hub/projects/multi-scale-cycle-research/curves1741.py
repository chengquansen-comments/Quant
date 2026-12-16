"""EA-YIELD-CLOCK 1.0. Reconcile gain versus controls and disjoint measurement windows."""
from yield1738 import groups,np,pd,out,Path,cache
from predict956 import nonoverlap
def examine(g):
    a=g.sort_values("publication").reset_index(drop=True)
    sep=nonoverlap(a.assign(origin=a.publication,end=a.mature+pd.Timedelta(days=1)))
    fields=["news"]+(["current_change_M1"] if a.source.iloc[0]=="Q" else [])
    least=min(min(a[f].gt(0).sum(),a[f].lt(0).sum()) for f in fields)
    year=a.publication.dt.year.to_numpy();mature=a.mature.dt.year.to_numpy()
    ok=len(a)>=80 and sep.sum()>=20 and len(set(year))>=10 and least>=12
    info=dict(n=len(a),shared=a.shared.sum(),independent=sep.sum(),years=len(set(year)),least=least,support=ok)
    i,j=np.where(a.mature.values[:,None]<a.publication.values[None,:])
    labels=["S","C","Sx","Cx","U","hold"]
    errors=np.abs(a[labels].to_numpy()-a.truth.to_numpy()[:,None])
    for p,name in [(2,"mse"),(1,"mae")]:
        loss=errors**p
        means=loss.mean(axis=0)
        info.update({name+"_"+k:v for k,v in zip(labels,means)})
        for col in [0,1]:
            diff=loss[:,col]-loss[:,col+2]
            def gain(mask):
                den=loss[mask,col].sum()
                return diff[mask].sum()/den if den>1.e-12 else np.nan
            pick=np.argmax(diff[i]+diff[j])
            result=dict(full=gain(year>0),trim=gain(~np.isin(np.arange(len(a)),[i[pick],j[pick]])),sep=gain(sep),
                 single=min(gain((year>y)|(mature<y)) for y in range(year.min(),mature.max()+1)),
                 shared=gain(a.shared.to_numpy()),covid=gain((year>2021)|(mature<2020)),energy=gain((year>2023)|(mature<2022)))
            ok &= means[col+2]<min(means[4:]) and (p==1 or result["full"]>=.01) and all(v>0 for v in result.values())
            info.update({name+"_"+labels[col]+"_"+k:v for k,v in result.items()})
    return dict(**info,pass_screen=bool(ok))
def run():
    for n in range(1739,1742):Path("r"+str(n)).mkdir(exist_ok=True)
    z=pd.read_csv(cache/"predictions.csv.gz",parse_dates=["publication","origin","mature","end"])
    fields=groups+["measure"]
    d=pd.DataFrame([dict(zip(fields,key),**examine(g)) for key,g in z.groupby(fields)])
    out(d,"r1739/models.csv")
    a=d.query("wait==3 & delay==0").copy()
    a["simple_hold"]=1-a.mse_Sx/a.mse_hold
    a["complex_hold"]=1-a.mse_Cx/a.mse_hold
    a["complex_mean"]=1-a.mse_Cx/a.mse_U
    out(a[["source","curve","h","measure","n","shared","independent","least","mse_C_full","mse_C_shared",
            "mse_S_full","mae_C_full","mae_S_full","simple_hold","complex_hold","complex_mean"]],"r1740/terms.csv")
    rows=[]
    for (s,k,h,t),g in d[d.measure!="segment"].groupby(["source","curve","h","measure"]):
        assert len(g)==4
        r=g.query("wait==3 & delay==0").iloc[0]
        rows.append(dict(id=f"EA-YC-{s}-{k}-{h}-{t}",source=s,asset=k,h=h,measure=t,n=r.n,independent=r.independent,
            skill=r.mse_C_full,simple=r.mse_S_full,passed=g.pass_screen.sum(),pass_screen=g.pass_screen.all(),
            outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if g.pass_screen.all() else "REJECTED"))
    q=pd.DataFrame(rows)
    out(q,"r1741/scores.csv")
    print(q.groupby(["source","outcome"]).size(),q.passed.sum())
    primary=a[(a.measure!="segment")&a.support&a.mse_C_full.ge(.01)&a.mse_S_full.ge(.01)&a.mae_C_full.gt(0)&a.mae_S_full.gt(0)]
    print(primary[["source","curve","h","measure","mse_C_full","mse_S_full","complex_hold","complex_mean"]].round(4).head(12).to_string(index=False))
if __name__=="__main__":run()
