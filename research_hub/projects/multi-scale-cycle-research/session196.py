from extend194 import pd,np,Path,assets,storage,download,grid,write

def spot(k):
    a=pd.read_csv(f".local/r30-{k}.csv",index_col=0,parse_dates=[0])
    b=pd.read_csv(f".local/r56-{k}.csv",index_col=0,parse_dates=[0])
    x=pd.concat([a.y,b.y]).apply(np.exp)
    x.index+=pd.Timedelta(days=1)
    return x

def evaluate(k):
    z,mark=grid(k)
    d=z.index
    daily=spot(k)
    date=pd.Timestamp("2026-11-14")
    checks=[]
    summary=[]
    declines=[]
    shock=[]
    special=pd.read_csv("r49/dates.csv",parse_dates=["day"]).day
    for period,times in [("base",daily.loc[:"2026-10-21"]),("late",daily.loc["2026-10-22":])]:
        days=times.index.intersection(d)
        checks.append(dict(asset=k,period=period,expected=len(times),valid=len(days),corr=mark.loc[days].corr(times.loc[days]),
            median_diff=(times.loc[days]-mark.loc[days]).abs().median()))
        ix=pd.DatetimeIndex(np.repeat(days.values,288))+pd.to_timedelta(np.tile(np.arange(288)*5,len(days)),unit="min")
        ny=ix.tz_localize("UTC").tz_convert("America/New_York")
        mins=ny.hour*60+ny.minute
        flag=np.array((mins>=570)&(mins<960)).reshape(-1,288)
        assert (flag.sum(axis=1)==78).all()
        a=z.loc[days].values
        f=pd.DataFrame(dict(inside=(a*flag).sum(axis=1),outside=(a*~flag).sum(axis=1),rv2=a.sum(axis=1)),index=days)
        assert np.allclose(f.inside+f.outside,f.rv2)
        f["part"]=np.where(days.dayofweek>=5,"weekend",np.where(days.isin(special),"holiday","ordinary"))
        for omit in (False,True):
            s={}
            for key,g in f.groupby("part"):
                if omit:
                    g=g.drop(g.rv2.idxmax())
                if not len(g):
                    continue
                summary.append(dict(asset=k,period=period,omit_one=omit,group=key,n=len(g),
                    daily_mean=g.rv2.mean(),inside_mean=g.inside.mean(),outside_mean=g.outside.mean(),
                    inside_per5=g.inside.mean()/78,outside_per5=g.outside.mean()/210,
                    share=g.inside.sum()/g.rv2.sum(),median_share=(g.inside/g.rv2).median()))
                s[key]=g
            diff=s["ordinary"].rv2.mean()-s["weekend"].rv2.mean()
            diff_us=s["ordinary"].inside.mean()-s["weekend"].inside.mean()
            declines.append(dict(asset=k,period=period,omit_one=omit,weekday_minus_weekend=diff,
                contribution_inside=diff_us,contribution_outside=diff-diff_us,
                fraction_inside=diff_us/diff if abs(diff)>1e-12 else np.nan))
        if date in days:
            v=z.loc[date]
            w=f[f.part=="weekend"].rv2
            h=v.rolling(12).sum()
            j=int(h.idxmax())-11
            shock.append(dict(asset=k,date=str(date.date()),n_weekend=len(w),rank=int((w>v.sum()).sum()+1),
                multiple_median=v.sum()/w.median(),mark_log_range=mark[date],spot_log_range=times[date],
                largest_5=v.max()/v.sum(),largest_15=v.rolling(3).sum().max()/v.sum(),largest_60=h.max()/v.sum(),
                top_hour_start_utc=f"{j//12:02}:{j%12*5:02}",rest=1-h.max()/v.sum(),
                share_inside=f.loc[date,"inside"]/v.sum()))
    return checks,summary,declines,shock
if __name__=="__main__":
    for folder in ("r194","r195","r196"):
        Path(folder).mkdir(exist_ok=True)
    p=Path("r194/page_hashes.csv")
    if not p.exists():
        if not (storage/"download.csv").exists():
            download()
        p.write_bytes((storage/"download.csv").read_bytes())
    out=[[],[],[],[]]
    for k in assets:
        for target,records in zip(out,evaluate(k)):
            target.extend(records)
    for name,rows in zip(["r194/checks.csv","r195/session.csv","r195/difference.csv","r196/shock.csv"],out):
        write(pd.DataFrame(rows),name)
        if len(rows)<15:
            print(pd.DataFrame(rows).to_string(index=False))
