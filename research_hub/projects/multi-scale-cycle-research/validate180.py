from hazard179 import forecast,events,fit,paired,pd,np,Path,write,bars
from update import put
import subprocess
freeze="3e620667228c521c2e25f4e528199a8801958417"
for name in ("freeze180.md","design178.md","hazard179.py","morning101.py","screen.py","validate30.py"):
    assert subprocess.check_output(["git","show",freeze+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
def labels():
    f=events()
    w,training=forecast(f,"2023","2027")
    old=pd.read_csv(".local/r102.csv",index_col="day",parse_dates=["day"])
    assert w.index.equals(old.index) and w.y5.equals(old.y)
    assert np.allclose(w.Sdirect5,old.DG,rtol=0,atol=1e-10) and np.allclose(w.Cdirect5,old.BG,rtol=0,atol=1e-10)
    z=w[[c for c in w if c.endswith("1")]].rename(columns=lambda x:x[:-1]).copy()
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        z.loc[g.index,"gap"]=fit(tr[["g"]].values,tr["first"].eq(1).values.astype(float),f.loc[g.index,["g"]].values)
    z["open_hit"]=old.open_hit
    assert z[z.open_hit].y.eq(1).all()
    z.to_csv(".local/r180.csv",lineterminator="\n")
    write(training,"r180/training.csv")
    return z
def examine(z):
    a=z.drop(columns=["y","open_hit"]).sub(z.y,axis=0).pow(2)
    years=a.groupby(a.index.year).sum()
    d=bars()
    jumps=np.diff(d.index.get_indexer(z.index[z.y.eq(1)]))
    early=int(pd.read_csv(".local/r179.csv").y1.sum())
    episodes=int(1+(jumps>5).sum())
    out=dict(n=len(z),events=int(z.y.sum()),discovery=early,episodes=episodes,open=int(z.open_hit.sum()),
        brier=a.mean().to_dict(),tests={},freeze=freeze)
    fail=[]
    for k in ["S","C"]:
        x=k+"hazard"
        b=k+"direct"
        def gain(t):
            return 1-t[x]/t[b]
        p=paired(a[b],a[x])
        for length in ("28","84"):
            p[length]["adjusted"]=min(1,20*p[length]["p"])
        annual=gain(years)
        omit=gain(years.rsub(a.sum(),axis=1)).min()
        r=dict(skill=gain(a.sum()),annual=annual.to_dict(),min_year=omit,bootstrap=p,
            at_open=gain(a[z.open_hit].sum()),other=gain(a[~z.open_hit].sum()))
        for key,ok in dict(minimum=r["skill"]>=.01,years=(annual>0).sum()>=3,omit=omit>0,omit2=p["omit2"]>0,
            p28=p["28"]["adjusted"]<=.05,p84=p["84"]["adjusted"]<=.05).items():
            if not ok:
                fail.append(k+"."+key)
        for other in [k+"pava",k+"range","U","gap"]:
            if a[x].mean()>=a[other].mean():
                fail.append(k+".vs."+other)
        out["tests"][k]=r
    out.update(failed=fail,status="BLOCKED" if early<30 or out["events"]<30 or episodes<20 else ("REJECTED" if fail else "HISTORICAL_MODEL_ONLY"))
    return out
if __name__=="__main__":
    Path("r180").mkdir(exist_ok=True)
    a=examine(labels())
    put("r180/results.json",a)
    print(a)
