from now367 import pd,np,Path,write
from update import put
def permute(z,k):
    n=19999
    rng=np.random.default_rng(20261215)
    a=z.core_release.to_numpy()
    b=z[k].to_numpy()
    ref=np.corrcoef(a,b)[0,1]
    av=a-a.mean()
    bv=b-b.mean()
    value=np.zeros(n)
    for year in sorted(z.index.year.unique()):
        m=z.index.year==year
        ix=rng.random((n,m.sum())).argsort(axis=1)
        value+=av[m][ix]@bv[m]
    value/=np.linalg.norm(av)*np.linalg.norm(bv)
    hit=(value>=ref).sum() if k=="news" else (value<=ref).sum()
    p=(1+hit)/(n+1)
    return dict(raw=float(p),adjusted=float(min(1,24*p)),correlation=ref)
def main():
    z=pd.read_csv(".local/r372.csv",index_col=0,parse_dates=[0])
    assert z.index.is_unique and z.index.is_monotonic_increasing and len(z)==48
    keys=["news","after","preopen","regular"]
    assert z[keys+["core_release"]].notna().all(axis=None)
    z.to_csv(".local/r373.csv",index_label="day")
    rows=[]
    for name,d in [("all",z),("early",z.loc[:"2024"]),("late",z.loc["2025":])]:
        for field in ["core_release","core_exact","core_both"]:
            for k in keys:
                a=d[field]
                b=d[k]
                omit=a.abs().nlargest(2).index
                rows.append(dict(period=name,precision=field,window=k,n=len(a),same=(a*b).gt(0).sum(),
                    opposite=(a*b).lt(0).sum(),correlation=a.corr(b),drop=a.drop(omit).corr(b.drop(omit))))
    b=pd.DataFrame(rows)
    write(b,"r373/stages.csv")
    r={k:permute(z,k) for k in ("news","regular")}
    put("r373/results.json",dict(freeze="0f062f1d536069eb8bb25fd7cac166091f02f79a",status="DESCRIPTIVE_ONLY",n=len(z),tests=r))
    print(b[(b.period=="all")&(b.precision=="core_release")].to_string(index=False))
    print(r)
if __name__=="__main__":
    Path("r373").mkdir(exist_ok=True)
    main()
