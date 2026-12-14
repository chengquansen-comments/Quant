from forward75 import C,HAR,pd,np,prices,panel,ridge,Path,original,crosscheck,assets,run
from signals21 import write
from score76 import predictions
def sample(k,daily):
    old=original(k)
    g=daily[daily.asset==k].set_index("day")[["high","low","close"]]
    assert old.loc["2026-10":].equals(g.loc[:"2026-10-21"])
    v=pd.concat([old,g.loc["2026-10-22":]])
    prices[k]=v.close
    r=np.log(np.log(v.high/v.low))
    base=panel(k,r)[0][["t","dd","v","down","ew"]]
    base=base.assign(today=r,mean7=r.rolling(7).mean(),mean30=r.rolling(30).mean()).dropna()
    origins=pd.date_range("2024-01-06","2026-11-28",freq="W-SAT").append(pd.DatetimeIndex(["2026-12-12"]))
    rows=[]
    for h in range(3,10):
        f=base.copy()
        t=f.index+pd.Timedelta(days=h)
        f["end"]=t
        f["y"]=r.reindex(t).values
        f["dow"]=t.dayofweek
        f["weekend"]=(t.dayofweek>=5).astype(float)
        d=pd.get_dummies(f.dow,prefix="d",dtype=float)
        f=f.join(d)
        for q,te in f.loc[origins].groupby(origins.to_period("Q")):
            tr=f[f.end<q.start_time].dropna()
            assert len(tr)>=500 and tr.end.max()<te.index.min()
            z=te[["end","y"]].copy()
            z["last_train"]=tr.end.max()
            z["weekday_mean"]=te.dow.map(tr.groupby("dow").y.mean())
            for model,cols in [("C",C),("HAR",HAR)]:
                for suffix,add in [("",[]),("_weekend",["weekend"]),("_dow",d.columns.tolist())]:
                    z[model+suffix]=ridge(tr,te,cols+add)
            rows.append(z)
    z=pd.concat(rows).sort_values("end")
    assert z.end.is_unique
    future=z[z.index=="2026-12-12"]
    assert len(future)==7 and future.y.isna().all()
    p=predictions()
    err=max(abs(row[col]-val) for _,row in future.iterrows() for col,val in p[(k,row.end.date())].items())
    assert err<1e-9
    z=z[z.index<"2026-12-12"]
    assert z.y.notna().all() and z.index.value_counts().eq(7).all()
    assert z.end.diff().dropna().dt.days.eq(1).all() and z.end.max()<pd.Timestamp("2026-12-12")
    return z,dict(asset=k,weeks=z.index.nunique(),labels=len(z),first=z.end.min().date(),last=z.end.max().date(),
        max_forward_difference=err)
def summarize(k,z):
    a=z.drop(columns=["end","last_train","y"]).sub(z.y,axis=0).pow(2).groupby(level=0).mean()
    q=a.quantile([.1,.5,.9]).T.rename(columns={.1:"q10",.5:"median",.9:"q90"})
    q["asset"]=k
    q["mse"]=a.mean()
    q["model"]=q.index
    y=a.groupby(a.index.year).sum()
    out=[]
    for k1 in ["C","HAR"]:
        x=k1+"_dow"
        for b in [k1,k1+"_weekend","weekday_mean"]:
            gain=a[b]-a[x]
            rest=a.drop(gain.nlargest(2).index)
            omit=(1-(a[x].sum()-y[x])/(a[b].sum()-y[b])).min()
            out.append(dict(asset=k,candidate=x,base=b,skill=1-a[x].sum()/a[b].sum(),
                wins=int((gain>0).sum()),n=len(a),worst=gain.idxmin().date(),min_week=gain.min(),
                omit2=1-rest[x].sum()/rest[b].sum(),min_year=omit,
                **{str(i):v for i,v in (1-y[x]/y[b]).items()}))
    return out,q
if __name__=="__main__":
    for folder in ["r77","r78"]:
        Path(folder).mkdir(exist_ok=True)
    a=crosscheck(run())
    checks=[]
    summary=[]
    quantiles=[]
    for k in assets:
        z,info=sample(k,a)
        z.to_csv(".local/r78-"+k+".csv",lineterminator="\n")
        rows,q=summarize(k,z)
        checks.append(info)
        summary+=rows
        quantiles.append(q)
    b=pd.DataFrame(summary)
    write(pd.DataFrame(checks),"r77/checks.csv")
    write(b,"r78/comparison.csv")
    write(pd.concat(quantiles),"r78/quantiles.csv")
    print(checks[0])
    print(b.query("candidate=='C_dow' and base!='weekday_mean'").to_string(index=False))
