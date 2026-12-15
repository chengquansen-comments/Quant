from notices307 import np,pd,write,Path,lock,parse,archive,local
def changes(k,d):
    ts=(d+pd.Timedelta(minutes=509)).tz_localize("America/New_York").tz_convert("UTC")
    index=ts.union(ts+pd.Timedelta(minutes=30))
    blocks=[]
    for r in pd.read_csv("r173/pages.csv").itertuples():
        if r.symbol!=k:continue
        a=parse(archive(k,r.month),r.sha)
        blocks.append(a[a.index.isin(index)])
    x=pd.concat(blocks)
    assert x.index.is_unique
    x=x[4].reindex(index)
    ref=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
    lock(ref,"r174/"+k+".json")
    ret=np.log(x.loc[ts+pd.Timedelta(minutes=30)].values/x.loc[ts].values)
    return pd.Series(ret,index=d).where(ref.rv.reindex(d).notna())
def main():
    a=pd.read_csv(".local/r324.csv",parse_dates=[0],index_col=0)
    keys=["SOXS","SOXL","SPY","BTCUSDT","ETHUSDT"]
    for k in keys[3:]:a[k]=changes(k,a.index)
    rows=[]
    counts=[]
    for part,g in [("early",a[a.early&a["sample"]]),("late",a[~a.early&a["sample"]]),("unsampled",a[~a["sample"]])]:
        for label,h in [("event",g[g.scheduled.eq(1)]),("ordinary",g[g.scheduled.eq(0)]),("missed",g[g.scheduled.eq(1)&~g.actual]),("unknown_actual",g[g.scheduled.isna()&g.actual])]:
            for size in [3,5]:
                z=h.dropna(subset=keys[:size])
                if z.empty:continue
                residual=z.SOXS+z.SOXL
                counts.append(dict(part=part,group=label,universe=size,n=len(z),eligible=len(h),
                    residual_median_bps=residual.median()*1e4,residual_abs90=residual.abs().quantile(.9)*1e4,
                    residual_max=residual.abs().max()*1e4))
                for k in keys[:size]:
                    r=z[k]
                    prod=-r*z.SOXS
                    pos=r.drop(r.abs().nlargest(2).index)
                    rows.append(dict(part=part,group=label,universe=size,symbol=k,n=len(z),positive=r.gt(0).sum(),
                        negative=r.lt(0).sum(),flat=r.eq(0).sum(),same_as_inverse=prod.gt(0).sum() if k!="SOXS" else None,
                        opposite=prod.lt(0).sum() if k!="SOXS" else None,mean_bps=r.mean()*1e4,
                        median_bps=r.median()*1e4,trim_positive=pos.gt(0).sum(),trim_bps=pos.mean()*1e4))
    return pd.DataFrame(rows),pd.DataFrame(counts)
if __name__=="__main__":
    Path("r325").mkdir(exist_ok=True)
    a,b=main()
    write(a,"r325/directions.csv")
    write(b,"r325/common.csv")
    print(a[(a.universe==5)&a.group.eq("event")].round(2).to_string(index=False))
    print(b[(b.universe==3)&b.group.eq("event")].round(2).to_string(index=False))
