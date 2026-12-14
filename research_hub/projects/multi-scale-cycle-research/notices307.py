from validate295 import pd,np,Path,prices,HALF,source,parse,archive,local,lock,write,schedule,assets,read
from sip67 import ROOT
import hashlib,json
def notices():
    x=pd.read_csv("r306/notices.csv",parse_dates=["target"])
    actual=pd.read_csv("r156/releases.csv",parse_dates=["day"])
    t=actual[actual.day>="2019-12-01"].merge(x,left_on="url",right_on="source",validate="1:1")
    assert len(t)==164 and t.verified.all()
    assert t.type.eq("Consumer Price Index").equals(t.name.eq("cpi"))
    t=t.sort_values("day")
    t["actual"]=t.groupby("name").day.shift(-1)
    v=t.dropna(subset=["target"])
    assert len(v)==163 and v.zone.isin(["ET","EST","EDT"]).all() and (v.day<v.target).all()
    assert v.month_notice.str.lower().equals((v.target.dt.to_period("M")-1).dt.to_timestamp().dt.month_name().str.lower())
    assert v["line"].notna().all()
    check=v.dropna(subset=["year_explicit"])
    assert check.year_explicit.eq((check.target.dt.to_period("M")-1).dt.year).all()
    return t
def events():
    n=notices()
    ix=prices["SOXX"].loc["2020":].index.difference(HALF)
    f=pd.DataFrame(index=ix)
    for name in ["cpi","jobs"]:
        b=n[n.name==name].set_index("day").target
        # Position by last available notice, even if that notice has no date.
        idx=b.index.searchsorted(ix,side="left")-1
        assert min(idx)>=0
        y=pd.Series(b.iloc[idx].values,index=ix)
        f[name]=y.eq(ix).astype(float).where(y.ge(ix))
    f["scheduled"]=f[["cpi","jobs"]].max(axis=1,skipna=False)
    f["fed"]=f.index.isin(schedule()).astype(float)
    return f
def prices308(k,ix):
    if k=="SOXS":
        v,info=source()
        assert info["manifest"]==read("r66/checks.json")["manifest"]
        whole=v.set_index(["day","slot"]).reindex(pd.MultiIndex.from_product([ix,range(26)]))[["o","h","l","c"]].values.reshape(len(ix),26,4)
        m=read(ROOT/"manifest.json")
        rows=[]
        for item in m["pages"]:
            b=(ROOT/item["path"]).read_bytes()
            assert hashlib.sha256(b).hexdigest()==item["sha256"]
            rows.extend(json.loads(b)["bars"]["SOXS"])
        a=pd.DataFrame(rows).drop_duplicates()
        ts=pd.to_datetime(a.t,utc=True).dt.tz_convert("America/New_York")
        assert ts.is_unique
        a.index=pd.MultiIndex.from_arrays([ts.dt.tz_localize(None).dt.normalize(),60*ts.dt.hour+ts.dt.minute])
        a=a.reindex(pd.MultiIndex.from_product([ix,[495,510]]))
        a.loc[~a.n.gt(0),["o","h","l","c"]]=np.nan
        pre=a[["o","h","l","c"]].values.reshape(len(ix),2,4)
    else:
        ref=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
        lock(ref,"r174/"+k+".json")
        pieces=[]
        for r in pd.read_csv("r173/pages.csv").itertuples():
            if r.symbol!=k:continue
            b=parse(archive(k,r.month),r.sha).tz_convert("America/New_York").tz_localize(None)
            pieces.append(b.between_time("08:15","15:59"))
        a=pd.concat(pieces)
        t=ix.values[:,None]+np.arange(495,960)*np.timedelta64(1,"m")
        x=a[~a.index.duplicated(keep=False)].reindex(pd.DatetimeIndex(t.flatten())).values.reshape(len(ix),465,4)
        x[ref.rv.reindex(ix).isna().values]=np.nan
        pre,whole=x[:,:30],x[:,75:]
    def value(u):
        ok=np.isfinite(u).all(axis=(1,2))&(u>0).all(axis=(1,2))
        z=np.log(u[:,:,1].max(1)/u[:,:,2].min(1))
        return np.log(np.where(ok&(z>0),z,np.nan))
    return pd.DataFrame(dict(y=value(pre),whole=value(whole)),index=ix)
if __name__=="__main__":
    t=notices()
    write(t[t.target.ne(t.actual)][["name","day","period","target","actual","url"]],"r306/discrepancies.csv")
    e=events()
    rows=[]
    for k in assets:
        x=prices308(k,e.index)
        x.to_csv(f".local/r307-{k}.csv",index_label="day")
        x=pd.read_csv(f".local/r307-{k}.csv",parse_dates=[0],index_col=0)
        lock(x,f"r307/{k}.json")
        for year,g in e.join(x).groupby(e.index.year):
            rows.append(dict(asset=k,year=year,n=len(g),unknown=g.scheduled.isna().sum(),pre_valid=g.y.count(),
                events=g.scheduled.sum(),valid_events=g.scheduled[g.y.notna()].sum(),whole_valid=g.whole.count()))
    b=pd.DataFrame(rows)
    write(b,"r307/coverage.csv")
    print(b.groupby("asset").sum())
