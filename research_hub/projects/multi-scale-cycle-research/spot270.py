from get270 import files,Path,pd,hashlib
from extend56 import crosscheck,run,original,write,np
from stress268 import assess
from update import put
def extract():
    extra=crosscheck(run())
    summary=[]
    vec={}
    quality=[]
    for k in ("BTCUSDT","ETHUSDT"):
        d=extra[extra.asset==k].set_index("day").close
        v=original(k).close
        c=pd.concat([v,d[d.index>v.index[-1]]])
        assert c.index.is_unique
        tables=[]
        for asset,m,p in files():
            if asset!=k:continue
            sha,name=Path(str(p)+".CHECKSUM").read_text().split()
            assert name==p.name and hashlib.sha256(p.read_bytes()).hexdigest()==sha
            t=pd.read_csv(p,header=None,usecols=[0,1,4,6])
            unit="us" if m>="2025-01" else "ms"
            assert (t[6]-t[0]).eq((300000000 if unit=="us" else 300000)-1).all()
            t.index=pd.to_datetime(t[0],unit=unit)
            assert t.index.strftime("%Y-%m" if len(m)==7 else "%Y-%m-%d").tolist()==[m]*len(t)
            assert (t.index==t.index.floor("5min")).all()
            summary.append(dict(asset=k,period=m,n=len(t),sha=sha))
            tables.append(t)
        a=pd.concat(tables)
        days=pd.date_range("2024-01-01","2026-12-12")
        a=a[~a.index.duplicated(keep=False)].reindex(pd.date_range(days[0],periods=len(days)*288,freq="5min"))
        op=a[1].values.reshape(-1,288)
        cl=a[4].values.reshape(-1,288)
        good=(op>0).all(1)&(cl>0).all(1)&np.isfinite(op+cl).all(1)
        match=np.isclose(cl[:,-1],c.loc[days],atol=1e-8,rtol=0)
        v=np.diff(np.log(np.c_[op[:,0],cl]),axis=1)
        v[~(good&match)]=np.nan
        quality.append(dict(asset=k,days=len(days),incomplete=int((~good).sum()),mismatch=int((good&~match).sum()),retained=int((good&match).sum())))
        vec[k]=v
    w=pd.DataFrame(summary)
    if Path("r270/files.csv").exists():assert w.equals(pd.read_csv("r270/files.csv"))
    write(w,"r270/files.csv")
    write(pd.DataFrame(quality),"r270/quality.csv")
    x,y=vec.values()
    dot=lambda a,b:(a*b).sum(axis=1)
    return pd.DataFrame(dict(z=np.arctanh(dot(x,y)/np.sqrt(dot(x,x)*dot(y,y))),q=.5*np.log(dot(x-y,x-y))),index=days)
def scored(k,mode):
    p=f".local/r267-{k}.csv" if mode=="old" else f".local/r268-{k}-0.csv"
    return pd.read_csv(p,index_col=0,parse_dates=[0,"end"])
if __name__=="__main__":
    Path("r270").mkdir(exist_ok=True)
    f=extract()
    rows=[]
    for k in ("z","q"):
        for period in ("old","recent"):
            z=scored(k,period)
            s=f.loc[z.end,k].values
            ok=np.isfinite(s)
            for name,g in [("mark",z[ok]),("spot",z.assign(y=s)[ok])]:
                rows+=assess(k,g,period+"-"+name,0)
    b=pd.DataFrame(rows)
    write(b,"r270/targets.csv")
    print(b[(b.version=="full")&(b.model=="C")].to_string(index=False))
