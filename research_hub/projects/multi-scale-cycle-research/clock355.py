from notices307 import pd,np,read,Path,lock,prices,write,events,assets,archive,parse,local,source
from calendar28 import ridge
from validate295 import assess
from dealer260 import awards
def calendar():
    t=awards()
    t=t[(t.auction_date>="2020")&(t.announcemt_date<t.auction_date)]
    assert t.closing_time_comp.isin(["01:00 PM","11:30 AM"]).all()
    cal=events()
    cal["early"]=cal.index.isin(t[t.closing_time_comp.eq("11:30 AM")].auction_date).astype(float)
    cal["auction"]=cal.index.isin(t[t.closing_time_comp.eq("01:00 PM")].auction_date).astype(float)
    assert t.auction_date[~t.auction_date.isin(cal.index)].isin(prices["SOXX"].index).all()
    lag=(t.auction_date-t.announcemt_date).dt.days
    print("notice",lag.min(),lag.max(),"n",len(t),t.auction_date.nunique())
    return cal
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
    for name,i,j in [("afternoon",13,15),("control",9,11),("whole",0,26)]:
        v=x[:,step*i:step*j]
        span=np.log(v[:,:,1].max(1)/v[:,:,2].min(1))
        out[name]=np.log(np.where(ok&(span>0),span,np.nan))
    return out
def run(cal,prices,key):
    a=cal[["fed","early","scheduled","auction"]].rename(columns={"scheduled":"bls","auction":"scheduled"})
    a["quarter"]=(a.index.month%3==0).astype(float)
    a["y"]=prices[key]
    controls=["fed","early","bls","quarter"]
    for name,v in [("dow",a.index.dayofweek),("slot",np.minimum((a.index.day-1)//7,3))]:
        b=pd.get_dummies(v,prefix=name,dtype=float)
        b.index=a.index
        a=a.join(b)
        controls+=list(b.columns)
    for k in [key,"whole"]:
        for j,m in [(1,1),(5,4),(21,15)]:a[k+str(j)]=prices[k].shift().rolling(j,min_periods=m).mean()
    a=a[a.index<"2025"].dropna()
    rows=[]
    for q,g in a.groupby(a.index.to_period("Q")):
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
    for n in [353,354,355]:Path(f"r{n}").mkdir(exist_ok=True)
    a=calendar()
    counts=[]
    for (yr,weekday),g in a.groupby([a.index.year,a.index.dayofweek]):
        counts.append(dict(year=yr,weekday=weekday+1,n=len(g),events=g.auction.sum(),both=(g.auction*g.early).sum(),
            morning=g.early.sum(),fed=(g.auction*g.fed).sum(),bls=(g.auction*g.scheduled).sum(),unknown=g.auction[g.scheduled.isna()].sum()))
    write(pd.DataFrame(counts),"r353/coverage.csv")
    records={354:[],355:[]}
    for k in assets:
        h=targets(k,a.index)
        for n,key in [(354,"afternoon"),(355,"control")]:
            z=run(a,h,key)
            z.to_csv(f".local/r{n}-{k}.csv",index_label="day")
            s=assess(z)
            fails=[f for f in s["failure"] if f.split("-")[-1] not in ["28","84","3","6"]]
            support=s["meetings"]>=30 and z.index.year.nunique()>=3
            row=dict(id=k,asset=k,n=len(z),events=s["meetings"],skill=s["tests"]["C_28"]["skill"],**s["loss"],
                pass_screen=bool(support and not fails),outcome="BLOCKED" if not support else "REJECTED" if fails else "EXPLORATORY")
            for m in ["S","C"]:
                t=s["tests"][m+"_28"]
                row.update({m+"_gain":t["skill"],m+"_event":s["tests"][m+"_3"]["skill"],m+"_omit":t["omit"],
                    m+"_trim":t["trim"],m+"_drop":t["drop"],m+"_ordinary":t["ordinary"],m+"_mae":t["mae"]})
            records[n].append(row)
    for n,rows in records.items():
        b=pd.DataFrame(rows)
        write(b,f"r{n}/scores.csv")
        print(n,b[["asset","n","events","S_gain","C_gain","C_omit","C_drop","C_event","outcome"]].round(5).to_string(index=False))
