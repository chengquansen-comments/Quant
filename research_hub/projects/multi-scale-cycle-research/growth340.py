from signals21 import pd,np,Path,write,prices
from calendar28 import ridge
from volume236 import separate
def decompose(a):
    rows=[]
    for name,g in [("all",a),("drop_nonfin",a.drop(a.nonfin.abs().nlargest(2).index)),("ex_2020",a[~a.quarter.str.startswith("2020")])]:
        x,y,n=g.asset,g.finance+g.nonfin,g.nonfin
        v=g.shock.cov(g.finance)
        terms=[x.cov(y),-x.cov(n),-y.cov(n),n.var()]
        assert abs(sum(terms)-v)<1e-12
        rows.append(dict(sample=name,metric="finance",n=len(g),total=v,asset=terms[0],asset_nonfin=terms[1],
            finance_nonfin=terms[2],nonfin=terms[3],nonfin_share=terms[3]/v,raw_corr=x.corr(y),relative_corr=g.shock.corr(g.finance)))
        for key in ["short","supply","demand"]:
            b=g.dropna(subset=[key])
            v=b.shock.cov(b[key])
            u=b.asset.cov(b[key])
            w=-b.nonfin.cov(b[key])
            assert abs(u+w-v)<1e-12
            rows.append(dict(sample=name,metric=key,n=len(b),total=v,asset=u,nonfin=w,raw_corr=b.asset.corr(b[key]),relative_corr=b.shock.corr(b[key])))
        q=g.groupby(g.quarter.str[-1])[["asset","nonfin","shock"]].mean()
        b=q.loc["1"]-q.loc["4"]
        assert abs(b.asset-b.nonfin-b.shock)<1e-12
        rows.append(dict(sample=name,metric="Q1_minus_Q4",n=len(g),total=b.shock,asset=b.asset,nonfin=-b.nonfin,nonfin_share=-b.nonfin/b.shock))
    return pd.DataFrame(rows)
def observations(a):
    c=prices["SOXX"]
    d=a[a.cutoff>=c.index[0]].copy()
    loc=c.index.searchsorted(d.cutoff,side="right")+2
    d=d.loc[loc<len(c)].copy()
    d.index=c.index[loc[loc<len(c)]]
    assert d.index.is_unique and (d.index>d.cutoff).all()
    r=np.log(c)
    d["trend"]=r.diff(63)
    d["vol"]=r.diff().rolling(63).std()
    d["fin"]=d.finance+d.nonfin
    d["y"]=(r-r.rolling(63).min().shift(-63)).clip(lower=0)
    d["end"]=r.index.to_series().shift(-63)
    d["ready"]=d[["trend","vol","fin","asset","nonfin","short","y"]].notna().all(axis=1)
    return d
def predict(d):
    a=d[d.ready].copy()
    price=["trend","vol"]
    s=price+["short"]
    c=s+["fin","nonfin"]
    specs={"U":[],"price":price,"S":s,"Sraw":s+["asset"],"Srel":s+["shock"],
        "C":c,"Craw":c+["asset"],"Crel":c+["shock"]}
    rows=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<16:continue
        z=g[["y","end"]].copy()
        z["n_train"]=len(tr)
        z["last"]=tr.end.max()
        for name,cols in specs.items():z[name]=np.maximum(0,ridge(tr,g,cols)) if cols else tr.y.mean()
        rows.append(z)
    return pd.concat(rows),list(specs)
def summary(g,cols):
    z=[]
    for metric,power in [("MSE",2),("MAE",1)]:
        a=g[cols].sub(g.y,axis=0).abs().pow(power)
        for base in ("C","S"):
            for k in ["raw","rel"]:
                name=base+k
                def gain(b):return 1-b[name].sum()/b[base].sum()
                omit={year:gain(a[a.index.year!=year]) for year in a.index.year.unique()}
                trim=gain(a.drop((a[base]-a[name]).nlargest(2).index))
                z.append(dict(metric=metric,test=name,n=len(a),separated=len(separate(g)),max_train=g.n_train.max(),
                    base=a[base].mean(),extended=a[name].mean(),price=a.price.mean(),U=a.U.mean(),
                    skill=gain(a),drop=trim,min_omit=min(omit.values()),without_2020=omit.get(2020),without_2022=omit.get(2022)))
    return pd.DataFrame(z)
if __name__=="__main__":
    for n in [338,339,340]:Path(f"r{n}").mkdir(exist_ok=True)
    f=pd.read_csv(".local/r334.csv",parse_dates=["cutoff"])
    a=f[f.status=="matched"].copy()
    x=decompose(a)
    write(x,"r338/decomposition.csv")
    d=observations(a)
    write(d[["quarter","cutoff","end","ready"]].rename_axis("origin").reset_index(),"r339/clock.csv")
    g,cols=predict(d)
    g.to_csv(".local/r340.csv",index_label="day")
    z=summary(g,cols)
    write(z,"r340/diagnostic.csv")
    print(x[x["sample"]=="all"].round(5).to_string(index=False))
    print(z.round(4).to_string(index=False))
