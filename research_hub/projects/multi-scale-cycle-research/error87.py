from shape85 import prepare,pd,np,Path,write
def remove(g):
    dates=pd.date_range(g.index[0],g.index[-1])
    if len(g)<56:
        return {}
    loss=g[["B","shape"]].sub(g.y,axis=0).pow(2)
    diff=loss["shape"]-loss.B
    s=diff.reindex(dates,fill_value=0).rolling(28).sum().iloc[27:]
    valid=diff.reindex(dates).rolling(28,min_periods=1).count().iloc[27:]>0
    s=s.where(valid,-np.inf)
    candidates=s.cummax().shift(28)+s
    if not np.isfinite(candidates.max()):
        return {}
    last=candidates.idxmax()
    first=s[:last-pd.Timedelta(days=28)].idxmax()
    keep=np.ones(len(loss),dtype=bool)
    for t in [first,last]:
        keep&=~((loss.index<=t)&(loss.index>t-pd.Timedelta(days=28)))
    u=loss[keep]
    if u.empty:
        return {}
    return dict(end1=first.date(),end2=last.date(),removed=int((~keep).sum()),omit_skill=1-u["shape"].sum()/u.B.sum())
def breakdown(k):
    z=pd.read_csv(".local/r86-"+k+".csv",index_col="day",parse_dates=["day"])
    f,cut,_=prepare(k)
    z["scaled"]=cut/f.ew
    rows=[]
    for year,t in [("all",z),*z.groupby(z.index.year)]:
        for stress,g in t.groupby("stress"):
            e=g[["B","shape"]].sub(g.y,axis=0)
            loss=e.pow(2).mean()
            bias=e.mean().pow(2)
            dispersion=e.var(ddof=0)
            assert np.allclose(bias+dispersion,loss)
            rows.append(dict(asset=k,year=year,high=stress,n=len(g),events=int(g.y.sum()),rate=g.y.mean(),
                B=g.B.mean(),shape=g["shape"].mean(),price_threshold=cut,median_scaled=g.scaled.median(),
                skill=1-loss["shape"]/loss.B,excess=loss["shape"]-loss.B,
                bias_diff=bias["shape"]-bias.B,centered_diff=dispersion["shape"]-dispersion.B,
                **(remove(g) if stress else {})))
    return rows
Path("r87").mkdir(exist_ok=True)
a=pd.DataFrame(breakdown("SMH")+breakdown("BTCUSDT"))
write(a,"r87/error.csv")
print(a[(a.year=="all")|((a.asset=="BTCUSDT")&a.high)].to_string(index=False))
