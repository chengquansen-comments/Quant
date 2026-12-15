from notices307 import pd,np,read,Path,lock,prices,write,events,assets,archive,parse,local,source
from calendar28 import ridge
from validate295 import assess
from dealer260 import awards
from clock355 import calendar
from policy35 import schedule
import openpyxl,hashlib
def times():
    c=calendar()
    tentative=schedule()+pd.Timedelta(days=21)
    pre=tentative[(tentative>="2020")&(tentative<=c.index[-1])]
    p=Path(".local/USMPD289.xlsx")
    assert hashlib.sha256(p.read_bytes()).hexdigest()==read("r289/input.json")["sha256"]
    data=list(openpyxl.load_workbook(p,read_only=True,data_only=True)["Minutes"].values)
    m=pd.DataFrame(data[1:],columns=data[0]).set_index("Date").loc["2020":c.index[-1]]
    assert m.date_time.dt.normalize().eq(m.index).all()
    loc=m.index.get_indexer(pre,method="nearest",tolerance=pd.Timedelta(days=4))
    assert min(loc)>=0 and len(pre)==len(m)==len(set(loc))
    a=pd.DataFrame(dict(tentative=pre,market_day=pre.isin(c.index),archive=m.date_time.iloc[loc].values))
    check=["2020-01-03","2020-11-25","2023-11-21","2024-11-26","2026-10-07"]
    actual=pd.to_datetime(check)
    delta=a.tentative!=a.archive.dt.normalize()
    assert delta.sum()==len(check)
    a["verified_exception"]=pd.NaT
    a["link"]=""
    a.loc[delta,"verified_exception"]=actual.values
    a.loc[delta,"link"]=["https://www.federalreserve.gov/newsevents/pressreleases/monetary"+t.strftime("%Y%m%d")+"a.htm" for t in actual]
    c["minutes"]=c.index.isin(pre).astype(float)
    return a,c
def targets(k,d):
    if k=="SOXS":
        v,info=source()
        assert info["manifest"]==read("r66/checks.json")["manifest"]
        x=v.set_index(["day","slot"]).reindex(pd.MultiIndex.from_product([d,range(26)]))[["o","h","l","c"]].values.reshape(-1,26,4)
        step=1
    else:
        ref=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
        lock(ref,"r174/"+k+".json")
        t=(d+pd.Timedelta(minutes=570)).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None)
        idx=pd.DatetimeIndex((t.values[:,None]+np.arange(390)*np.timedelta64(1,"m")).flatten()).tz_localize("UTC")
        chunks=[]
        for r in pd.read_csv("r173/pages.csv").itertuples():
            if r.symbol!=k:continue
            frame=parse(archive(k,r.month),r.sha)
            chunks.append(frame[frame.index.isin(idx)])
        a=pd.concat(chunks)
        x=a[~a.index.duplicated(keep=False)].reindex(idx).values.reshape(-1,390,4)
        x[ref.rv.reindex(d).isna().values]=np.nan
        step=15
    ok=np.isfinite(x).all(axis=(1,2))&(x>0).all(axis=(1,2))
    out=pd.DataFrame(index=d)
    for name,i,j in [("report",17,19),("whole",0,26)]:
        v=x[:,step*i:step*j]
        span=np.log(v[:,:,1].max(1)/v[:,:,2].min(1))
        out[name]=np.log(np.where(ok&(span>0),span,np.nan))
    return out
def run(cal,prices,key,usefed=True,begin="2020",stop="2025"):
    a=cal[["fed","early","scheduled","auction","minutes"]].rename(columns={"scheduled":"bls","minutes":"scheduled"})
    a["quarter"]=(a.index.month%3==0).astype(float)
    a["y"]=prices[key]
    controls=["early","bls","quarter","auction"]+(["fed"] if usefed else [])
    for name,v in [("dow",a.index.dayofweek),("slot",np.minimum((a.index.day-1)//7,3))]:
        b=pd.get_dummies(v,prefix=name,dtype=float)
        b.index=a.index
        a=a.join(b)
        controls+=list(b.columns)
    for k in [key,"whole"]:
        for j,m in [(1,1),(5,4),(21,15)]:a[k+str(j)]=prices[k].shift().rolling(j,min_periods=m).mean()
    a=a[a.index<stop].dropna()
    rows=[]
    for q,g in a[a.index>=begin].groupby(lambda t:t.to_period("Q")):
        tr=a[a.index<q.start_time]
        if len(tr)<500:continue
        z=g[["y","scheduled"]].copy()
        z["U"]=tr.y.mean()
        z["W"]=tr.groupby(tr.index.dayofweek).y.mean().reindex(g.index.dayofweek).values
        z["A"]=g.scheduled.map(tr.groupby("scheduled").y.mean())
        for m,keys in [("S",[key]),("C",[key,"whole"])]:
            cols=[k+str(n) for k in keys for n in (1,5,21)]+controls
            cols=[name for name in cols if tr[name].nunique()>1]
            z[m]=ridge(tr,g,cols)
            z[m+"x"]=ridge(tr,g,cols+["scheduled"])
        rows.append(z)
    return pd.concat(rows)

if __name__=="__main__":
    for n in [376,377]:Path(f"r{n}").mkdir(exist_ok=True)
    a,c=times()
    write(a,"r376/times.csv")
    print(len(a),a.market_day.sum(),a.archive.dt.hour.value_counts())
    rows=[]
    for k in assets:
        x=targets(k,c.index)
        x.to_csv(f".local/time377-{k}.csv",index_label="day")
        for control in [True,False]:
            z=run(c,x,"report",control)
            r=assess(z)
            ok=not [v for v in r["failure"] if v.split("-")[-1] not in ["28","84","3","6"]]
            enough=r["meetings"]>=30 and z.index.year.nunique()>=3
            row=dict(asset=k,id=k,control=control,n=len(z),events=r["meetings"],skill=r["tests"]["C_28"]["skill"],**r["loss"],
                pass_screen=ok and enough,outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED")
            for m in ["S","C"]:
                t=r["tests"][m+"_28"]
                row.update({m+"_gain":t["skill"],m+"_mae":t["mae"],m+"_event":r["tests"][m+"_3"]["skill"],
                    m+"_ordinary":t["ordinary"],m+"_omit":t["omit"],m+"_drop":t["drop"],m+"_trim":t["trim"]})
            rows.append(row)
            if control:z.to_csv(f".local/r377-{k}.csv",index_label="day")
    b=pd.DataFrame(rows)
    write(b[b.control],"r377/scores.csv")
    write(b[~b.control],"r377/uncontrolled.csv")
    print(b[["asset","control","n","events","S_gain","C_gain","C_mae","C_event","C_drop","outcome"]].round(5).to_string(index=False))
