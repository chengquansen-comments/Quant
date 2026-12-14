from opening29 import bars,touch,pd,np,Path,write
def score(p,y):
    a=pd.DataFrame(dict(p=p,y=y)).groupby("p",sort=True).y.agg(["sum","size"])
    if y.nunique()!=2:
        return np.nan,np.nan
    pos=a["sum"]
    neg=a["size"]-pos
    auc=(pos*(neg.cumsum()-.5*neg)).sum()/(pos.sum()*neg.sum())
    ranked=a.iloc[::-1]
    ap=((ranked["sum"].cumsum()/ranked["size"].cumsum())*ranked["sum"]).sum()/pos.sum()
    return auc,ap
def one(n,d,first):
    z=pd.read_csv(f".local/r{n}.csv",parse_dates=["day"],index_col="day")
    if n==102:
        z["origin"]=d.index[d.index.get_indexer(z.index)-1]
        labels=["Down","DG","B","BG","gap"]
    else:
        z.origin=pd.to_datetime(z.origin)
        labels=["S","SG","C","CG","P","PZ"]
    t=first.loc[z.origin,"first"].values
    assert np.array_equal(t>0,z.y.values)
    day=pd.Series(d.index[d.index.get_indexer(z.origin)+t],index=z.index).where(z.y==1)
    keep=~day.duplicated()|z.y.eq(0)
    slices=[("all",z),("one_per_hit",z.loc[keep]),*z.groupby(z.index.year)]
    if n==102:
        slices.append(("no_open_hit",z[~z.open_hit]))
    rows=[]
    for kind,g in slices:
        for name in labels:
            auc,ap=score(g[name],g.y)
            rows.append(dict(round=n,period=kind,model=name,n=len(g),events=int(g.y.sum()),rate=g.y.mean(),
                auc=auc,average_precision=ap,lift=ap/g.y.mean()))
    return rows
if __name__=="__main__":
    d=bars()
    first=touch(d,.05)
    a=pd.DataFrame(one(102,d,first)+one(126,d,first))
    Path("r181").mkdir(exist_ok=True)
    write(a,"r181/discrimination.csv")
    print(a[(a.period=="all")|((a.period=="one_per_hit")&a.model.isin(["DG","Down","SG","PZ"]))].to_string(index=False))
