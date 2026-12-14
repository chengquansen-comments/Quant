from joint265 import frozen,predict,Path,pd,np,write
from extend194 import archive,parse,storage
def events(k):
    src=pd.read_csv("r173/pages.csv")
    extra=pd.read_csv("r194/page_hashes.csv")
    a=[]
    for row in src[(src.symbol==k)&(src.month>="2024-01")].itertuples():
        a.append(parse(archive(k,row.month),row.sha))
    for r in extra[extra.asset.eq(k)&extra.status.eq("OK")].itertuples():
        a.append(parse(storage/f"{k}-1m-{r.period}.zip",r.sha))
    idx=pd.date_range("2024-01-01","2026-12-12")
    t=pd.concat(a)
    t=t[~t.index.duplicated(keep=False)].reindex(pd.date_range(idx[0],periods=len(idx)*1440,freq="min",tz="UTC"))
    ix=t[1].values.reshape(-1,1440)
    cl=t[4].values.reshape(-1,1440)
    ok=np.isfinite(ix+cl).all(axis=1)&(np.minimum(ix,cl)>0).all(axis=1)
    r=np.diff(np.log(np.c_[ix[:,0],cl[:,4::5]]),axis=1)
    r[~ok]=np.nan
    return idx,r
def extend():
    ix,x=events("BTCUSDT")
    j,y=events("ETHUSDT")
    assert ix.equals(j)
    old=frozen()
    t=old.reindex(ix)
    valid=np.isfinite(x+y).all(axis=1)&(t.z.notna()|(ix>old.index.max()))
    x,y=x[valid],y[valid]
    def both(a,b):
        vb=(a*a).sum(axis=1)
        ve=(b*b).sum(axis=1)
        z=np.arctanh((a*b).sum(axis=1)/np.sqrt(vb*ve))
        q=.5*np.log(((a-b)**2).sum(axis=1))
        return pd.DataFrame(dict(z=z,q=q,btc=.5*np.log(vb),eth=.5*np.log(ve)),index=ix[valid])
    base=both(x,y)
    cols=list(base.columns)
    h=base.loc[:old.index.max()]
    assert h.index.equals(t.dropna().index)
    assert (h-old.loc[h.index,cols]).abs().max().max()<1e-12
    f=pd.concat([old[cols],base[base.index>old.index.max()]])
    assert f.index.equals(pd.date_range(f.index.min(),"2026-12-12"))
    coarse=lambda u:u.reshape(len(u),96,3).sum(axis=2)
    mask=np.ones(x.shape)
    mask[np.arange(len(x)),np.abs(x*y).argmax(axis=1)]=0
    return f,dict(coarse=both(coarse(x),coarse(y)),trim=both(x*mask,y*mask))
def scoring(k,z,lag):
    cols=["S","C","Sweekend","Cweekend","Sfull","Cfull","U","latest","priorweek"]
    p=Path(".local")/("r267-"+k+("-lag" if lag else "")+".csv")
    old=pd.read_csv(p,index_col=0,parse_dates=[0])
    assert old.index.equals(z[z.end<="2026-10-21"].index)
    assert abs(z.loc[old.index,cols+["y"]]-old[cols+["y"]]).max().max()<1e-12
    a=z[z.end>"2026-10-21"]
    assert len(a)==52
    return a
def assess(k,z,mode,lag):
    rows=[]
    for m in ("S","C"):
        for tag in ("full","weekend"):
            u=(z[m]-z.y).abs()
            v=(z[m+tag]-z.y).abs()
            d=u*u-v*v
            i=np.convolve(d,np.ones(7),"valid").argmax()
            keep=np.ones(len(u),dtype=bool)
            keep[i:i+7]=False
            rows.append(dict(target=k,model=m,version=tag,sample=mode,lag=lag,n=len(z),MSE=(u*u).mean(),extended=(v*v).mean(),
                gain=1-(v*v).mean()/(u*u).mean(),MAE=1-v.mean()/u.mean(),omit7=1-(v[keep]**2).sum()/(u[keep]**2).sum()))
    return rows
if __name__=="__main__":
    Path("r268").mkdir(exist_ok=True)
    f,variants=extend()
    rows=[]
    stress=[]
    for k in ["z","q"]:
        for lag in [0,1]:
            z=predict(f,k,lag,"2024","2027")
            a=scoring(k,z,lag)
            a.to_csv(f".local/r268-{k}-{lag}.csv",index_label="day")
            rows+=assess(k,a,"recent",lag)
            if lag:continue
            for mode,w in variants.items():
                for name,g in [("recent",a),("old",z[z.end<="2026-10-21"])]:
                    value=w.loc[g.end,k].to_numpy()
                    stress+=assess(k,g.assign(y=value),name+"-"+mode,lag)
    write(pd.DataFrame(stress),"r268/measurement.csv")
    b=pd.DataFrame(rows)
    write(b,"r268/stress.csv")
    print(b[b.model=="C"].to_string(index=False))
