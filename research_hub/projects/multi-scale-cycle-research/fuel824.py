"""US-RETAIL-FUEL 1.0. Same-vintage weekly price averages, initial CPI, common information set."""
from get823 import pd,periods,file,url,sha256,root
from turn422 import np,Path,out
from get485 import root as cpi_root
from update import read
from fx727 import frame
from month437 import data
def month_prices():
    ticket=Path("r823/registry.csv")
    if ticket.exists():
        original=pd.read_csv(ticket).set_index("month").initial.to_dict()
    else:
        receipt=pd.read_csv(root/"receipt.csv")
        assert len(receipt)==len(periods) and receipt.month.is_unique
        original=receipt.set_index("month").response.to_dict()
    rows=[];w={};x=pd.Series(np.nan,index=periods)
    for t in periods:
        p=file(t);status=str(original[str(t)])
        r=dict(month=t,url=url(t),initial="ok" if len(status)==64 else status,sha256=None,valid=False,
                reason="missing")
        if p.exists():
            r["sha256"]=sha256(p.read_bytes()).hexdigest()
            a=pd.read_csv(p,index_col=0,parse_dates=[0])
            assert list(a)==["GASREGW_"+t.end_time.strftime("%Y%m%d")]
            f=a.iloc[:,0].dropna()
            assert f.index.is_unique and f.index.is_monotonic_increasing
            assert not (f.index>t.end_time).any() and f.gt(0).all()
            assert (f.index.weekday==0).all()
            w[t]=f
            period=f.index.to_period("M")
            now=f[period==t]
            last=f[period==t-1]
            r.update(start=f.index.min(),end=f.index.max(),current=len(now),previous=len(last),full=len(f),
                missing_last=len(pd.date_range(t.start_time,t.end_time,freq="W-MON"))-len(now),old_revised=None)
            if t-1 in w:
                old=w[t-1];old=old[old.index.to_period("M")==t-1]
                r["old_revised"]=len(last)-len(old)
                common=f.index.intersection(w[t-1].index)
                r["common"]=len(common)
                r["changed"]=(f[common]!=w[t-1][common]).sum()
            if str(t) in ["2018-05","2018-06"]:r["reason"]="sample_reset"
            elif min(len(now),len(last))<3:r["reason"]="sparse"
            else:
                x[t]=100*np.log(now.mean()/last.mean())
                r.update(reason="ok",valid=True)
        rows.append(r)
    reg=pd.DataFrame(rows)
    if ticket.exists():
        prev=pd.read_csv(ticket)
        assert prev.sha256.fillna("").tolist()==reg.sha256.fillna("").tolist()
    out(reg,ticket)
    out(reg.groupby("reason").size().rename("months").reset_index(),"r823/counts.csv")
    return x
def first_prices():
    meta=read("r485/inputs.json")
    df=pd.DataFrame(index=periods)
    checks=[]
    for tag,k in [("pcpi","headline"),("pcpix","core")]:
        item=meta[tag]
        path=cpi_root/item["source"];book=cpi_root/item["first_file"]
        assert sha256(path.read_bytes()).hexdigest()==item["sha256"] and sha256(book.read_bytes()).hexdigest()==item["first_sha"]
        x=pd.read_excel(path,index_col=0)
        editions=pd.period_range("1998-11","2026-11",freq="M")
        assert list(x)==[f"{tag.upper()}{t.year%100:02d}M{t.month}" for t in editions]
        x.index=pd.PeriodIndex(x.index.str.replace(":","-"),freq="M")
        x.columns=editions
        a=pd.read_excel(book,sheet_name="DATA",skiprows=4)
        a.index=pd.PeriodIndex(a.Date.str.replace(":","-"),freq="M")
        for t in periods:
            s=x[t].reindex([t-i for i in range(1,5)])
            change=100*np.log(s.iloc[0]/s.iloc[1])
            annual=a.First.get(t-1,np.nan)
            difference=100*np.expm1(12*change/100)-annual
            if np.isfinite(annual):
                assert np.isfinite(change) and abs(difference)<.000051,(tag,t,difference)
                df.at[t,k+"_label"]=100/12*np.log1p(annual/100)
            df.at[t,k]=change
            df.at[t,k+"3"]=100*np.log(s.iloc[0]/s.iloc[3])/3 if s.notna().all() else np.nan
            checks.append(dict(k=k,edition=t,observation=t-1,first_available=pd.notna(annual),
                           first_monthly=df.at[t,k+"_label"] if np.isfinite(annual) else None,
                           from_levels=change,annual_gap=difference))
    out(pd.DataFrame(checks),"r824/first.csv")
    return df
def base():
    x=first_prices()
    x["oil"]=data().oil
    x=x.join(frame("r810/series.csv")[["PPC","PRC"]])
    x["sine"]=np.sin(2*np.pi*x.index.month/12)
    x["cosine"]=np.cos(2*np.pi*x.index.month/12)
    return x
if __name__=="__main__":
    x=base()
    x["gas"]=month_prices()
    out(x.reset_index(names="t"),"r824/inputs.csv")
    print(x.count())
