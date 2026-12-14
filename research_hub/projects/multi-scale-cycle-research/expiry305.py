from validate295 import schedule,assess,assets,pd,np,Path,read,prices,HALF,source,parse,archive,local,lock,write,ridge
def calendar():
    d=pd.date_range("2020-01-01","2026-12-31",freq="B")
    table=pd.read_csv("r49/dates.csv",parse_dates=["day","published"])
    assert (table.day>table.published).all()
    h=pd.DatetimeIndex(table.day)
    ix=d.difference(h)
    a=d[(d.dayofweek==4)&(d.day>=15)&(d.day<=21)]
    assert len(a)==84
    skipped=a.intersection(h)
    prior=ix[ix.searchsorted(skipped)-1]
    actual=prices["SOXX"].loc["2020":].index
    assert a.difference(skipped).intersection(actual).equals(a[(a<=actual.max())&~a.isin(skipped)])
    base=actual.difference(HALF)
    eom=ix.to_series().groupby(ix.to_period("M")).last()
    b=pd.DataFrame(index=base)
    b["scheduled"]=base.isin(a).astype(float)
    b["exclude"]=base.isin(prior)
    b["monthend"]=base.isin(eom).astype(float)
    b["fed"]=base.isin(schedule()).astype(float)
    b["quarter_end"]=base.month.isin([3,6,9,12]).astype(float)
    c=pd.DataFrame(dict(third=a,holiday=a.isin(skipped),original_session=a.isin(actual)))
    c["excluded_prior"]=[ix[ix.searchsorted(t)-1] if t in skipped else pd.NaT for t in a]
    return b,c
def history(k,d):
    if k=="SOXS":
        v,info=source()
        assert info["manifest"]==read("r66/checks.json")["manifest"]
        x=v.set_index(["day","slot"]).reindex(pd.MultiIndex.from_product([d,range(26)]))[["o","h","l","c"]].values.reshape(len(d),26,4)
        n=4
    else:
        ref=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
        lock(ref,"r174/"+k+".json")
        chunks=[]
        for r in pd.read_csv("r173/pages.csv").itertuples():
            if r.symbol!=k:continue
            v=parse(archive(k,r.month),r.sha).tz_convert("America/New_York").tz_localize(None)
            chunks.append(v.between_time("09:30","15:59"))
        v=pd.concat(chunks)
        ix=(d+pd.Timedelta(minutes=570)).values[:,None]+np.arange(390)*np.timedelta64(1,"m")
        x=v[~v.index.duplicated(keep=False)].reindex(pd.DatetimeIndex(ix.flatten())).values.reshape(len(d),390,4)
        x[ref.rv.reindex(d).isna().values]=np.nan
        n=60
    ok=np.isfinite(x).all(axis=(1,2))&(x>0).all(axis=(1,2))
    def value(t):
        a=np.log(t[:,:,1].max(1)/t[:,:,2].min(1))
        return np.log(np.where(ok&(a>0),a,np.nan))
    return pd.DataFrame(dict(y=value(x[:,-n:]),whole=value(x)),index=d)
def predict(c,k):
    x=history(k,c.index)
    a=c.join(x)
    controls=["fed","monthend","quarter_end"]
    for key,u in [("dow",c.index.dayofweek),("position",np.minimum((c.index.day-1)//7,3))]:
        z=pd.get_dummies(u,prefix=key,dtype=float)
        z.index=c.index
        a=a.join(z)
        controls+=list(z.columns)
    for v in ["y","whole"]:
        for n,h in [(1,1),(5,4),(21,15)]:a[v+str(n)]=a[v].shift().rolling(n,min_periods=h).mean()
    a=a[~a.exclude&(a.index<"2025")].dropna()
    rows=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.index<q.start_time]
        if len(tr)<500:continue
        z=g[["y","scheduled"]].copy()
        z["U"]=tr.y.mean()
        z["A"]=g.scheduled.map(tr.groupby("scheduled").y.mean())
        z["W"]=tr.groupby(tr.index.dayofweek).y.mean().reindex(g.index.dayofweek).values
        for m,keys in [("S",["y"]),("C",["y","whole"])]:
            cols=[v+str(n) for v in keys for n in [1,5,21]]+controls
            z[m]=ridge(tr,g,cols)
            z[m+"x"]=ridge(tr,g,cols+["scheduled"])
        rows.append(z)
    return pd.concat(rows)
if __name__=="__main__":
    for n in [304,305]:Path(f"r{n}").mkdir(exist_ok=True)
    c,dates=calendar()
    write(dates,"r304/schedule.csv")
    rows=[]
    support=[]
    for k in assets:
        z=predict(c,k)
        z.to_csv(f".local/r305-{k}.csv",index_label="day")
        for yr,a in z.groupby(z.index.year):
            support.append(dict(asset=k,year=yr,days=len(a),fridays=(a.index.dayofweek==4).sum(),
                ordinary_expiry=int(a.scheduled[a.index.month%3!=0].sum()),quarterly=int(a.scheduled[a.index.month%3==0].sum())))
        r=assess(z)
        row=dict(id=k,asset=k,n=len(z),events=r["meetings"],**r["loss"])
        good=row["Cx"]<min(row[m] for m in ["U","A","W","S","C"])
        for m in ["S","C"]:
            u=r["tests"][m+"_28"]
            e=r["tests"][m+"_3"]
            a=z[z.scheduled.eq(0)&(z.index.dayofweek==4)]
            fri=1-(a[m+"x"]-a.y).pow(2).mean()/(a[m]-a.y).pow(2).mean()
            good=good and u["skill"]>=.01 and min(fri,u["ordinary"])>=-.01 and min(u["mae"],e["skill"],u["trim"],u["drop"],u["omit"])>0
            good=good and np.mean([v>0 for v in u["annual"].values()])>.5
            row.update({m+"_gain":u["skill"],m+"_event":e["skill"],m+"_omit":u["omit"],m+"_drop":u["drop"],
                m+"_regular":u["ordinary"],m+"_friday":fri,m+"_mae":u["mae"],m+"_trim":u["trim"]})
            row.update({m+year:v for year,v in u["annual"].items()})
        enough=r["meetings"]>=30 and z.index.year.nunique()>=3
        row.update(skill=row["C_gain"],pass_screen=bool(good and enough),outcome="BLOCKED" if not enough else "EXPLORATORY" if good else "REJECTED")
        rows.append(row)
    write(pd.DataFrame(support),"r304/support.csv")
    b=pd.DataFrame(rows)
    write(b,"r305/scores.csv")
    print(b[["asset","n","events","S_gain","C_gain","C_event","C_friday","C_drop","outcome"]].to_string(index=False))
    print(dates[dates.holiday])
