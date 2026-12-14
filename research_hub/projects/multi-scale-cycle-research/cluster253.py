from corp252 import load,slices,profile,np,pd,Path,write
def concentration(a,k):
    dx=a.y-a[k]
    hits=a[a.y.eq(1)]
    dates=np.sort(hits.touch_id.unique())
    ids=pd.Series((np.diff(dates,prepend=-10)>5).cumsum(),index=dates)
    out=dict(n=len(a),events=len(hits),bias=dx.mean(),dates=len(ids),episodes=ids.nunique())
    for metric,idx in [("days",a.touch_id),("clusters",a.touch_id.map(ids))]:
        top=dx.groupby(idx).sum().nlargest(2)
        mask=idx.isin(top.index)
        out[metric+"_deleted"]=int(mask.sum())
        out[metric+"_after"]=dx[~mask].mean()
        out[metric+"_positive_share"]=top.sum()/dx[a.y.eq(1)].sum() if len(hits) else None
    return out
if __name__=="__main__":
    Path("r253").mkdir(exist_ok=True)
    rows=[]
    matched=[]
    for n,keys,g in load():
        for yr,ph,a in slices(g):
            for k in keys:rows.append(dict(ref=n,year=yr,phase=ph,model=k,**concentration(a,k)))
        for ph,gp in [("all",g),*g.groupby("phase")]:
            num=gp.groupby(gp.index.year).size().min()
            for yr,a in gp.groupby(gp.index.year):
                for name,z in [("head",a.iloc[:num]),("tail",a.iloc[-num:])]:
                    for k in keys:matched.append(dict(ref=n,year=yr,phase=ph,slice=name,**profile(z,k)))
    b=pd.DataFrame(rows)
    write(b,"r253/deletions.csv")
    write(pd.DataFrame(matched),"r253/matched.csv")
    print(b[(b.model.isin(["DG","PZ"]))&(b.phase=="all")].to_string(index=False))
    print(b[(b.model=="DG")&(b.year==2026)][["phase","bias","days_after","clusters_after"]])
