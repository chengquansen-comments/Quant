from get278 import files,pd
from spot270 import Path,hashlib,np,write,scored,assess,extract
from get270 import files as old_files
def path(items):
    log=[]
    tables=[]
    for k,m,p in items:
        sha,name=Path(str(p)+".CHECKSUM").read_text().split()
        assert p.name==name and hashlib.sha256(p.read_bytes()).hexdigest()==sha
        t=pd.read_csv(p,header=None,usecols=[0,1,2,3,4,5,6,8])
        us=m>="2025-01"
        assert t[6].sub(t[0]).eq((300000000 if us else 300000)-1).all()
        t.index=pd.to_datetime(t[0],unit="us" if us else "ms")
        assert t.index.is_unique and t.index.equals(t.index.floor("5min"))
        assert t.index.strftime("%Y-%m" if len(m)==7 else "%Y-%m-%d").tolist()==[m]*len(t)
        assert t[1].between(t[3],t[2]).all() and t[4].between(t[3],t[2]).all()
        tables.append(t)
        log.append(dict(asset=k,period=m,sha=sha,n=len(t)))
    d=pd.concat(tables)
    days=pd.date_range("2024-01-01","2026-12-12")
    a=d.reindex(pd.date_range(days[0],periods=len(days)*288,freq="5min"))
    cl=a[4].values.reshape(-1,288)
    op=a[1].values.reshape(-1,288)
    inactive=(a[8].le(0)|a[5].le(0)).values.reshape(-1,288).sum(axis=1)
    ok=(op>0).all(1)&(cl>0).all(1)&np.isfinite(op+cl).all(1)
    ret=np.diff(np.log(np.c_[op[:,0],cl]),axis=1)
    v=(ret*ret).sum(axis=1)
    q=.5*np.log(np.where(ok&(v>0),v,np.nan))
    return pd.DataFrame(dict(q=q,close=cl[:,-1],inactive=inactive),index=days),pd.DataFrame(log)
if __name__=="__main__":
    Path("r278").mkdir(exist_ok=True)
    t,meta=path(files())
    if Path("r278/files.csv").exists():assert meta.equals(pd.read_csv("r278/files.csv"))
    write(meta,"r278/files.csv")
    x=extract()
    b,e=[path(r for r in old_files() if r[0]==sym)[0] for sym in ("BTCUSDT","ETHUSDT")]
    t["basis"]=np.log(t.close*b.close/e.close)*1e4
    t["synth"]=x.q
    t["live"]=t.inactive.add(b.inactive).add(e.inactive).eq(0)
    rows=[]
    quality=[]
    for period in ["old","recent"]:
        v=scored("q",period)
        f=t.loc[v.end].dropna()
        quality.append(dict(period=period,n=len(f),zero_segments=f.inactive.sum(),active=f.live.sum(),
            median_abs_bps=f.basis.abs().median(),largest_abs_bps=f.basis.abs().max(),worst=f.basis.abs().idxmax().date(),
            corr=f.q.corr(f.synth),mean_gap=(f.q-f.synth).mean()))
        for key,g in [("all",f),("active",f[f.live])]:
            z=v[v.end.isin(g.index)]
            assert z.end.tolist()==g.index.tolist()
            for name,y in [("mark",z.y),("direct",g.q.values),("synthetic",g.synth.values)]:
                if len(z)>=7:rows+=assess("q",z.assign(y=y),period+"-"+key+"-"+name,0)
    out=pd.DataFrame(rows)
    write(out,"r278/target.csv")
    write(pd.DataFrame(quality),"r278/quality.csv")
    print(pd.DataFrame(quality).to_string(index=False))
    print(out[(out.model=="C")&out.version.eq("full")][["sample","n","gain","MAE","omit7"]].to_string(index=False))
