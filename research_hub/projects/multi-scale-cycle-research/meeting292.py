from policy289 import tables,event,sign,prices,pd,np,Path,read,write
from sip67 import prepare,source
from minute173 import archive,local,lock
from extend194 import parse
import hashlib
def markets(dates):
    a,_,_,_,quality,meta=prepare()
    assert meta["manifest"]==read("r66/checks.json")["manifest"]
    days=quality[quality.full].index.intersection(dates).sort_values()
    t=source()[0]
    t=t[t.day.isin(days)]
    idx=days.repeat(26)
    assert t.day.tolist()==list(idx) and np.array_equal(t.slot,np.tile(np.arange(26),len(days)))
    frame={"SOXS":t[["o","h","l","c"]].values.reshape(-1,26,4)}
    stamp=(days+pd.Timedelta(minutes=570)).tz_localize("America/New_York").tz_convert("UTC")
    ticks=(stamp.tz_localize(None).values[:,None]+np.arange(390)*np.timedelta64(1,"m")).flatten()
    monthly=pd.read_csv("r173/pages.csv")
    for k in ("BTCUSDT","ETHUSDT"):
        ref=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
        lock(ref,"r174/"+k+".json")
        rows=[]
        for r in monthly[monthly.symbol.eq(k)&monthly.month.isin(days.strftime("%Y-%m"))].itertuples():
            u=parse(archive(k,r.month),r.sha)
            rows.append(u[u.index.normalize().tz_localize(None).isin(days)])
        u=pd.concat(rows)
        u=u[~u.index.duplicated(keep=False)].reindex(pd.DatetimeIndex(ticks).tz_localize("UTC"))
        x=u.values.reshape(len(days),26,15,4)
        valid=ref.rv.reindex(days).notna().values
        x[~valid]=np.nan
        frame[k]=np.stack([x[:,:,0,0],x[:,:,:,1].max(2),x[:,:,:,2].min(2),x[:,:,-1,3]],axis=2)
    data={}
    for k,x in frame.items():
        ok=np.isfinite(x).all(axis=(1,2))&(x>0).all(axis=(1,2))
        for i in np.flatnonzero(ok):
            y=x[i]
            assert (y[:,1]>=np.maximum(y[:,0],y[:,3])).all() and (y[:,2]<=np.minimum(y[:,0],y[:,3])).all()
            row={}
            for label,l,r in [("statement",17,19),("press",19,24),("whole",17,24)]:
                row[label+"_ret"]=np.log(y[r-1,3]/y[l,0])
                row[label+"_range"]=np.log(y[l:r,1].max()/y[l:r,2].min())
            if k=="SOXS":
                j=a.index.get_loc(days[i])
                prev=a.close.iloc[j-1]
                hit=y[:,1]*1.00036/prev+(days[i]-a.index[j-1]).days*.05/365>=1.15
                row["first"]="none" if not hit.any() else np.select(
                    [hit.argmax()<17,hit.argmax()<19,hit.argmax()<24],["before","statement","press"],default="after").item()
            data[k,days[i]]=row
    return data
def match():
    a,b,c=tables()
    f=event(a,b,c).loc["2020":]
    g=f[f.Unscheduled.eq(0)&f.PC.eq(1)&f.gap.eq(0)&f.date_time.dt.hour.eq(14)&f.date_time.dt.minute.eq(0)]
    controls=lambda t:[t+pd.Timedelta(days=i) for i in (-7,0,7)]
    dates=pd.DatetimeIndex(sorted(set(d for t in g.index for d in controls(t))))
    data=markets(dates)
    coins=["SOXS","BTCUSDT","ETHUSDT"]
    logs=[]
    for t in g.index:
        days=controls(t)
        complete=all((k,d) in data for d in days for k in coins)
        conflict=days[0] in f.index or days[-1] in f.index
        valid=all((k,t) in data for k in coins)
        logs.append(dict(day=t,valid=valid,matched=complete and not conflict,other_meeting=conflict,
            missing="|".join(k+"_"+str(d.date()) for d in days for k in coins if (k,d) not in data)))
    x=pd.DataFrame(logs).set_index("day")
    out=[]
    for k in coins:
        for t in x[x.valid].index:
            z=dict(day=t,asset=k,matched=x.at[t,"matched"],**data[k,t])
            if z["matched"]:
                l,_,r=controls(t)
                for key in data[k,t]:
                    if key=="first":continue
                    if key.endswith("ret"):
                        z[key+"_contrast"]=abs(data[k,t][key])-.5*(abs(data[k,l][key])+abs(data[k,r][key]))
                    else:z[key+"_contrast"]=data[k,t][key]-.5*(data[k,l][key]+data[k,r][key])
            out.append(z)
    return x,pd.DataFrame(out),g
if __name__=="__main__":
    Path("r292").mkdir(exist_ok=True)
    x,a,g=match()
    write(x.reset_index(),"r292/matches.csv")
    a.to_csv(".local/r292.csv",index=False)
    print(x.groupby(["valid","matched"]).size())
    print(x[~x.matched].head(6).to_string())
