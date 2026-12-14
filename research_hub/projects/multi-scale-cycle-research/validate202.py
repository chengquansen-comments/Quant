from timing201 import create,predict,pd,np,Path,C,paired
from update import put
import subprocess
freeze="d15db1adcc3057d7ef6ece7416a80834e2b7b632"
for file in ("freeze202.md","design200.md","design173.md","minute173.py","timing201.py","calendar28.py",
             "r173/pages.csv","r174/BTCUSDT.json","r174/ETHUSDT.json","validate30.py"):
    assert subprocess.check_output(["git","show",freeze+":./"+file]).replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
def delayed(f):
    g=f.copy()
    cols=C+["a","b","c","first","last","range"]
    assert f.index.equals(pd.date_range(f.index.min(),f.index.max()))
    g[cols]=f[cols].shift()
    g=g[f[cols].notna().all(axis=1)]
    return g
def loss(z):
    return z.drop(columns=["end","y","weekend","n_train","last_train_end"]).sub(z.y,axis=0).pow(2)
def check(k):
    f,_=create(k)
    z=predict(f,"2024","2027")
    u=predict(delayed(f),"2024","2027")
    assert z.end.max()<=pd.Timestamp("2026-10-21") and z.index.is_unique
    z.to_csv(".local/r202-"+k+".csv",lineterminator="\n")
    u.to_csv(".local/lag202-"+k+".csv",lineterminator="\n")
    a=loss(z)
    lag=loss(u)
    periods=a.groupby(a.index.year).sum()
    types=a.groupby(z.weekend).sum()
    out=dict(freeze=freeze,n=len(z),late_n=len(u),weekend=int(z.weekend.sum()),mse=a.mean().to_dict(),tests={},
             first=str(z.index[0].date()),last=str(z.index[-1].date()))
    fail=[]
    for b in ("C","HAR"):
        x=b+"all"
        def gain(t):
            return 1-t[x]/t[b]
        p=paired(a[b],a[x])
        for h in ("28","84"):
            p[h]["adjusted"]=min(1,16*p[h]["p"])
        q=dict(skill=gain(a.mean()),lag=gain(lag.mean()),years=gain(periods).to_dict(),
              omit=gain(periods.rsub(a.sum(),axis=1)).min(),weekday=gain(types)[0.],weekend=gain(types)[1.],bootstrap=p)
        for key,ok in dict(minimum=q["skill"]>=.01,years=min(q["years"].values())>0,
                alternative=out["mse"][x]<min(out["mse"][m] for m in [b+"early",b+"late","today"]),
                omit=q["omit"]>0,omit2=p["omit2"]>0,groups=min(q["weekday"],q["weekend"])>=-.01,
                p28=p["28"]["adjusted"]<=.05,p84=p["84"]["adjusted"]<=.05).items():
            if not ok:
                fail.append(b+"."+key)
        out["tests"][b]=q
        print(k,len(z),b,q["skill"],q["lag"],q["years"],p["28"]["adjusted"],p["84"]["adjusted"])
    out.update(failed=fail,status="BLOCKED" if len(a)<800 or z.weekend.value_counts().min()<150 or len(periods)<3 else
               ("REJECTED" if fail else "HISTORICAL_PREDICTIVE"))
    print(fail)
    return out
if __name__=="__main__":
    Path("r202").mkdir(exist_ok=True)
    put("r202/results.json",{k:check(k) for k in ("BTCUSDT","ETHUSDT")})
