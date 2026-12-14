from stress31 import sample,folds,ridge,C,pd,np,Path,write
from signals21 import cboe,lock,prices
from screen import walk,panel
from direct import direct

def calendar(k):
    f=sample(k)
    cols=["d_"+str(j) for j in range(7)]
    rows=[]
    for q,(tr,g) in enumerate(folds(f)):
        z=g[["y"]].copy()
        z["C"]=ridge(tr,g,C)
        z["full"]=ridge(tr,g,C+cols)
        for j in range(7):
            def code(x):
                return x.assign(w=((x.dow+j)%7>=5).astype(float))
            z[str(j)]=ridge(code(tr),code(g),C+["w"])
            v=ridge(tr,g,C+cols[j:]+cols[:j])
            assert np.allclose(v,z.full,rtol=0,atol=1e-10)
        rows.append(z)
    z=pd.concat(rows)
    a=z.drop(columns="y").sub(z.y,axis=0).pow(2)
    b=a.groupby(a.index.to_period("Q")).sum()
    orig=pd.read_csv(".local/r30-"+k+".csv")
    assert np.allclose(z["0"],orig.X,rtol=0,atol=1e-10)
    r=[]
    for key in ["full"]+[str(j) for j in range(7)]:
        g=1-b[key]/b.C
        r.append(dict(asset=k,offset=key,skill=1-a[key].sum()/a.C.sum(),positive=int(g.gt(0).sum()),
                      **{str(i):v for i,v in g.items()}))
    return r

def specific():
    v=cboe()
    lock(v,"r21/input.json")
    ix=v.index
    origin=ix.to_series().shift(2)
    a=v[v.VXSMH.notna()&origin.ge("2025-11-03")].copy()
    a["source_day"]=origin.reindex(a.index)
    y,_=direct()
    df,_=panel("inverse",y.fillna(0)*0)
    df["y"]=y
    z=walk(df,"2025","2027").join(a,how="inner")
    z["common"]=np.log(z.VXN)
    z["relative"]=np.log(z.VXSMH/z.VXN)
    z.to_csv(".local/r48.csv",lineterminator="\n")
    summary=dict(file_overlap=int(v.VXSMH.count()+2),aligned=int(v.VXSMH.count()),eligible=len(a),
        n=len(z),events=int(z.y.sum()),first_source=a.source_day.iloc[0].date(),first=z.index[0].date(),
        last=z.index[-1].date(),log_corr=np.log(z.VXSMH).corr(z.common))
    write(pd.DataFrame([summary]),"r47/coverage.csv")
    print(summary)
    results=[]
    for j in range(5):
        g=z.iloc[j::5]
        assert (g.index[1:]>=g.end.iloc[:-1].to_numpy()).all()
        for model in ["B","Down"]:
            for field in ["relative","common"]:
                e=g.y-g[model]
                x=g[field]
                remove=((x-x.mean())*(e-e.mean())).abs().nlargest(2).index
                results.append(dict(phase=j,model=model,input=field,n=len(g),events=int(g.y.sum()),cov=e.cov(x),
                    corr=e.corr(x),omit2=e.drop(remove).cov(x.drop(remove))))
    out=pd.DataFrame(results)
    write(out,"r48/phases.csv")
    print(out.groupby("input").agg(positive=("cov",lambda s:(s>0).sum()),post=("omit2",lambda s:(s>0).sum()),
        min_events=("events","min"),max_events=("events","max")))
if __name__=="__main__":
    for d in ("r46","r47","r48"):
        Path(d).mkdir(exist_ok=True)
    a=pd.DataFrame(calendar("BTCUSDT")+calendar("ETHUSDT"))
    write(a,"r46/shifts.csv")
    print(a.iloc[:,:4].to_string(index=False))
    specific()
