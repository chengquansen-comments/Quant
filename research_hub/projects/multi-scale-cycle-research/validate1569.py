"""ECB-SPF-POLICY 1.1. Cluster by economic target year, not publication year."""
from validate1534 import pd,np,out,test
from update import put
from forecast1568 import nonoverlap
refs=["hold","U","S","C","momentum","median"]
ids=["period","h","measure"]
exact=["origin","end","trained"]
nums=["y","agg"]+refs
def run():
    v=pd.read_csv("r1565/paths.csv",parse_dates=["origin","end"]).query("h>0 & trained>=24 & instrument=='MRO'").copy()
    from rates1563 import zipfile,root,files
    with zipfile.ZipFile(root/files[1]) as f:
        t=pd.read_csv(f.open("6_Assumptions.csv"))
    a=t[(t.fct_topic=="ASSU_ECBPIR")&t.forecaster_id.str.isnumeric()&t.target_period_type.str.startswith("Q_QUARTER")]
    med=a.groupby(["ref_round","target_period"]).value.median()
    v["raw_median"]=v["median"]
    v["median"]=med.reindex(pd.MultiIndex.from_frame(v[["period","target"]])).to_numpy()
    assert v["median"].notna().all() and (v["median"]-v.raw_median).abs().max()<=.0000051
    v["year"]=v.end.dt.year
    v["momentum"]=v.hold+v.short
    out(v[ids+exact+nums],"r1569/main.csv")
    controls=[];tests=[];results=[];precision=[]
    for h,a in v.groupby("h"):
        valid=True;robust=True;passed=0
        for k,z in a.groupby("measure"):
            actual=(z.y-z.hold).round(9)
            enough=min(actual.gt(0).sum(),actual.lt(0).sum())>=12 and nonoverlap(z).sum()>=20 and z.origin.dt.year.nunique()>=10 and len(z)>=60
            valid &= enough
            i,j=np.where(z.end.values[:,None]<z.origin.values[None,:])
            for b in refs:
                entry=dict(h=h,measure=k,ref=b,n=len(z))
                for p in (1,2):
                    loss=(z[b]-z.y).abs()**p
                    delta=loss-(z["agg"]-z.y).abs()**p
                    vec=delta.to_numpy()
                    idx=np.argmax(vec[i]+vec[j])
                    def gain(mask):return delta[mask].sum()/loss[mask].sum()
                    main=gain(z.year.notna())
                    worst=min(gain(nonoverlap(z)),gain(~np.isin(np.arange(len(z)),[i[idx],j[idx]])),
                        min(gain(z.year!=t) for t in z.year.unique()),min(gain((z.year<t)|(z.origin.dt.year>t+1)) for t in (2008,2022)))
                    robust &= main>0 and (p==1 or main>=.01) and worst>0
                    name="mae" if p==1 else "mse"
                    entry[name]=main;entry[name+"_worst"]=worst
                controls.append(entry)
                for block in (1,2):
                    prob=test(z,delta,block)
                    if b=="median":
                        alt=test(z,(z.raw_median-z.y)**2-(z["agg"]-z.y)**2,block)
                        precision.append(dict(h=h,measure=k,block=block,full=alt,five_places=prob))
                    adj=min(1.,prob*144)
                    passed+=int(adj<=.05)
                    tests.append(dict(h=h,measure=k,ref=b,block=block,n=len(z),p=prob,adjusted=adj))
                if k=="avg" and b=="hold":skill=main;n=len(z)
        results.append(dict(h=int(h),skill=float(skill),n=n,robust=bool(robust),passed=passed,status="BLOCKED" if not valid else
            "HISTORICAL_LIMITED" if passed==24 and robust else "REJECTED"))
    out(pd.DataFrame(precision),"r1569/precision.csv")
    out(pd.DataFrame(controls),"r1569/controls.csv")
    out(pd.DataFrame(tests),"r1569/tests.csv")
    put("r1569/results.json",dict(n=len(v),tests=len(tests),groups=results))
    print(results)
def match():
    checks={}
    for f,g,i,e,n in [("main","independent",ids,exact,nums),("tests","independent_tests",["h","measure","ref","block"],["n"],["p"])]:
        def fetch(k):return pd.read_csv("r1569/"+k+".csv").set_index(i).sort_index()
        a=fetch(f);b=fetch(g)
        assert a.index.equals(b.index) and a.index.is_unique
        assert a[e].eq(b[e]).all().all()
        gap=(a[n]-b[n]).abs().max()
        print(gap)
        assert gap.drop("median",errors="ignore").max()<1e-8 and gap.get("median",0)<.0000051
        checks[f]=dict(n=len(a),maxdiff=gap.to_dict())
    put("r1569/pairs.json",checks)
if __name__=="__main__":run();match()
