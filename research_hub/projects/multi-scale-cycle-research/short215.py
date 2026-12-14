from finra214 import pd,Path,write,data
from signals21 import prices,np
def align():
    g=data()
    valid=g.filter(like="_valid").all(axis=1)
    same=g.filter(like="_facilities").nunique(axis=1)==1
    g=g[valid&same]
    us=prices["SOXS"].index
    f=pd.DataFrame(index=us)
    f["pair"]=g.SOXS_ratio-g.SOXL_ratio
    f["market"]=g.SOXX_ratio-g.SPY_ratio
    f["source"]=us
    z=pd.read_csv(".local/r102.csv",index_col="day",parse_dates=["day","end"])
    z=z.join(f.shift(3)).dropna(subset=["pair","market"])
    assert (us.get_indexer(z.index)-us.get_indexer(z.source)==3).all()
    print(len(g),len(z),z.index[0],z.index[-1])
    z["phase"]=(us.get_indexer(z.index)-us.get_loc(z.index[0]))%5
    return z
def calc(z):
    out=[]
    support=[]
    for group,g in [("all",z),*z.groupby(z.index.year),*[("phase"+str(i),v) for i,v in z.groupby("phase")]]:
        if str(group).startswith("phase"):
            assert (g.index[1:]>g.end.values[:-1]).all()
        for key in ["pair","market"]:
            x=g[key]
            support.append(dict(period=group,field=key,n=len(g),positive=x.gt(0).sum(),negative=x.lt(0).sum(),
                positive_events=int(g.y[x>0].sum()),negative_events=int(g.y[x<0].sum())))
            for b in ["DG","BG"]:
                r=g.y-g[b]
                sub=((r-r.mean())*(x-x.mean())).abs().nlargest(2).index
                out.append(dict(period=group,field=key,model=b,n=len(g),events=int(g.y.sum()),
                    corr=x.corr(r),cov=x.cov(r),trim=x.drop(sub).cov(r.drop(sub))))
    a=pd.DataFrame(out)
    write(pd.DataFrame(support),"r215/support.csv")
    write(a,"r215/residuals.csv")
    print(a[a.field.eq("pair")&a.model.eq("DG")].to_string(index=False))
if __name__=="__main__":
    Path("r215").mkdir(exist_ok=True)
    z=align()
    calc(z)
