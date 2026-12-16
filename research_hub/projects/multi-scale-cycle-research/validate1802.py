"""EA-FLASH-INNOVATION 1.1. Compare independent paths, including the market-only plus raw change."""
from pricing1801 import pd,np,out,cache,nonoverlap
from resolution1746 import Fraction,convolve
from update import put
groups=["asset","version","delay"]
ids=groups+["month"]
dates=["day","origin","end","n_train"]
nums=["expected","error","raw","truth","U","hold","S","C","Sx","Cx","price","raw_change","equivalent"]
pairs=[("Sx","S"),("Cx","C"),("Cx","U"),("Cx","hold"),("Cx","price"),("Cx","raw_change"),("raw_change","price"),("raw_change","hold"),("raw_change","U")]
def mass(f):
    a=pd.read_csv("r1802/"+f+".csv",dtype=str)
    records=[]
    for key,g in a.groupby(groups):
        for m,b in pairs:
            years=[]
            for _,v in g.groupby(g.day.str[:4]):
                years.append((sum((Fraction(y)-Fraction(k))**2-(Fraction(y)-Fraction(q))**2 for y,k,q in zip(v.truth,v[b],v[m])),len(v)))
            assert len(years)==7
            mu=sum(d for d,n in years)/len(g)
            co=[d-2*mu*n for d,n in years]
            for block in [1,2]:
                hit,den,near=convolve(co,block)
                records.append(dict(zip(groups,key),model=m,ref=b,n=len(g),block=block,hit=hit,total=den,p=hit/den,adjusted=min(1.,11880*hit/den)))
    return pd.DataFrame(records)
def run():
    x=pd.read_csv(cache/"forecasts.csv.gz").query("asset in ['SOXX','SOXX_SPY'] & h==63 & measure=='change'").copy()
    for k in ["origin","end","first","mature"]:x[k]=pd.to_datetime(x[k],format="mixed",utc=True)
    main=x[ids+dates+nums].copy()
    for k in ["origin","end"]:main[k]=main[k].dt.strftime("%Y-%m-%d")
    out(main,"r1802/main.csv")
    d=mass("main");out(d,"r1802/tests.csv")
    checks=[];reports=[]
    for asset,v in x.groupby("asset"):
        for (version,delay),g in v.groupby(["version","delay"]):
            sep=nonoverlap(g.assign(origin=g["first"],end=g.mature+pd.Timedelta(seconds=1)))
            i,j=np.where(g.mature.values[:,None]<g["first"].values[None,:])
            for m,b in pairs:
                row=dict(asset=asset,version=version,delay=delay,model=m,ref=b,n=len(g),independent=sep.sum())
                for p,k in [(1,"mae"),(2,"mse")]:
                    loss=(g[b]-g.truth).abs()**p;delta=loss-(g[m]-g.truth).abs()**p
                    a=delta.to_numpy();idx=np.argmax(a[i]+a[j])
                    keep=~np.isin(np.arange(len(g)),[i[idx],j[idx]])
                    row[k]=delta.sum()/loss.sum()
                    row[k+"_sep"]=delta[sep].sum()/loss[sep].sum()
                    row[k+"_trim"]=delta[keep].sum()/loss[keep].sum()
                checks.append(row)
                if version=="late" and delay==0 and b=="C":primary=row
        count=int(d[d.asset==asset].adjusted.le(.05).sum())
        assert count<72
        reports.append(dict(asset=asset,n=primary["n"],skill=float(primary["mse"]),passed=count,status="REJECTED"))
    out(pd.DataFrame(checks),"r1802/controls.csv")
    put("r1802/results.json",dict(n=len(x),tests=len(d),groups=reports))
    print(len(x),len(d),reports,d.p.min())
def match():
    a,b=[pd.read_csv("r1802/"+f+".csv").set_index(ids).sort_index() for f in ["main","independent"]]
    assert a.index.is_unique and a.index.equals(b.index) and a[dates].eq(b[dates]).all().all()
    assert a[nums].notna().all().all() and b[nums].notna().all().all()
    gap=(a[nums]-b[nums]).abs().max()
    assert gap.max()<1e-8,gap
    tests=mass("independent")
    out(tests,"r1802/second_path.csv")
    original=pd.read_csv("r1802/tests.csv")
    assert original["hit"].tolist()==tests["hit"].tolist()
    put("r1802/pairs.json",dict(main=dict(n=len(a),maxdiff=gap.to_dict()),tests=dict(n=len(tests),max_hit_difference=0)))
    print(gap.max())
if __name__=="__main__":run();match()
