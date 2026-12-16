"""NFCI-PREVIEW 1.0. Only an unscored reference prior to the announced release."""
from financial1275 import pd,np,Path,series,names,snapshot,out
from get1323 import limit,now,read,put,hashlib
def run():
    source=Path("r1323/registry.csv")
    reg=pd.read_csv(source)
    assert len(reg)==15 and (pd.to_datetime(reg.checked,utc=True)<limit).all()
    prev={};results=[];bench=[]
    for day,g in reg.groupby("date"):
        assert set(g.series)==set(series)
        frame=pd.concat({names[series.index(r.series)]:snapshot(r) for r in g.itertuples()},axis=1,sort=True)
        end=frame.dropna().index[-1]
        assert end==pd.Timestamp("2026-11-27" if day=="2026-12-02" else "2026-12-04")
        for k in names:
            x=frame[k].dropna()
            t,v=prev.get(k,(end,np.nan))
            old=x.at[t]
            results.append(dict(day=day,axis=k,end=end,value=x.at[end],prior_date=t,prior_vintage=v,revision=old-v,
                       update=x.at[end]-old if np.isfinite(v) else np.nan))
            prev[k]=end,x.at[end]
            if day!="2026-12-15":continue
            for weeks in [4,13]:
                later=end+pd.Timedelta(weeks=1)
                base=end-pd.Timedelta(weeks=weeks)
                rolling=later-pd.Timedelta(weeks=weeks)
                new=x.at[end]
                move=new-x.at[base]
                carry=new-x.at[rolling]
                bench.append(dict(axis=k,weeks=weeks,end=end,latest=new,previous=base,start=x.at[base],delta=move,positive=int(move>0),
                        future_week=later,earlier_week=rolling,reference=x.at[rolling],flat_delta=carry,flat_positive=int(carry>0)))
    out(pd.DataFrame(results),"r1323/checks.csv")
    out(pd.DataFrame(bench),"r1324/comparators.csv")
    file=Path("r1324/preview.json")
    info=dict(version="NFCI-PREVIEW 1.0",status="UNSCORED",expected_release_utc=limit.isoformat(),
          registry=hashlib.sha256(source.read_bytes().replace(b"\r\n",b"\n")).hexdigest(),
          estimates=hashlib.sha256(Path("r1324/comparators.csv").read_bytes().replace(b"\r\n",b"\n")).hexdigest(),
          target="NFCICREDIT[2026-12-11] > NFCICREDIT[2026-09-11] in the first newly released vintage containing both Fridays")
    if file.exists():
        frozen=read(file);t=pd.Timestamp(frozen.pop("recorded_utc"))
        assert t<limit and info==frozen
    else:
        t=now()
        assert t<limit and t>pd.to_datetime(reg.checked,utc=True).max()
        put(file,dict(**info,recorded_utc=t.isoformat()))
if __name__=="__main__":run()
