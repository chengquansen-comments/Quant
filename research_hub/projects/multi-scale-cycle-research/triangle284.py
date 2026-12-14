from get284 import files,pd,Path
from screen import prices,hashlib,np
from signals21 import write,lock
def aligned():
    days=pd.date_range("2020-01-01","2023-12-31")
    index=pd.date_range(days[0],periods=len(days)*288,freq="5min")
    meta=[]
    quality=[]
    close={}
    opening={}
    zero={}
    counts={}
    for key in ["BTCUSDT","ETHUSDT","ETHBTC"]:
        chunks=[]
        for k,m,p in files():
            if k!=key:continue
            sha,n=Path(str(p)+".CHECKSUM").read_text().split()
            assert n==p.name and hashlib.sha256(p.read_bytes()).hexdigest()==sha
            t=pd.read_csv(p,header=None,usecols=[0,1,2,3,4,5,6,7,8])
            invalid=t[6].sub(t[0]).ne(299999)
            t.index=pd.to_datetime(t[0],unit="ms")
            invalid|=t.index!=t.index.floor("5min")
            assert t.index.to_period("M").isin([pd.Period(m)]).all()
            assert t[1].between(t[3],t[2]).all() and t[4].between(t[3],t[2]).all() and t[3].gt(0).all()
            assert t[5].ge(0).all() and t[8].ge(0).all()
            meta.append(dict(asset=k,month=m,sha=sha,n=len(t),duplicate=t.index.duplicated().sum(),irregular=invalid.sum()))
            chunks.append(t[~t.index.normalize().isin(t.index[invalid].normalize())])
        a=pd.concat(chunks)
        a=a[~a.index.duplicated(keep=False)].reindex(index)
        v=a[4].values.reshape(-1,288)
        good=np.isfinite(v).all(1)
        match=np.isclose(v[:,-1],prices[key].reindex(days),rtol=0,atol=1e-8) if key!="ETHBTC" else np.ones(len(v),dtype=bool)
        active=a[7].gt(0)&a[5].gt(0)&a[8].gt(0)
        z=(~active).values.reshape(-1,288)
        valid=good&match
        for year in range(2020,2024):
            h=days.year==year
            quality.append(dict(asset=key,year=year,n=h.sum(),incomplete=(h&~good).sum(),
                close_unmatched=(h&good&~match).sum() if key!="ETHBTC" else None,
                eligible=(h&valid).sum(),days_inactive=(h&valid&z.any(1)).sum(),bins=z[h&valid].sum()))
        close[key]=np.log(v)
        close[key][~valid]=np.nan
        opening[key]=np.log(a[1].values.reshape(-1,288)[:,0])
        zero[key]=z
        counts[key]=np.log1p(a[8].values.reshape(-1,288).sum(1))
    b,e,r="BTCUSDT","ETHUSDT","ETHBTC"
    synthetic=close[e]-close[b]
    relative=np.diff(np.c_[opening[e]-opening[b],synthetic],axis=1)
    x=np.abs(close[r]-synthetic)*1e4
    live=~(zero[b]|zero[e]|zero[r])
    good=np.isfinite(x).all(axis=1)&live.any(1)
    def median(v):return np.log1p(np.median(v))
    a=pd.DataFrame(dict(direct=counts[r],inactive=np.log1p(zero[r].sum(1)),
        legs=(counts[e]+counts[b])*.5,qspot=.5*np.log((relative**2).sum(1)),
        gap=[median(u) for u in x],traded=[median(u[v]) if v.any() else np.nan for u,v in zip(x,live)]),index=days)
    return a.where(pd.Series(good,index=days),axis=0),pd.DataFrame(meta),pd.DataFrame(quality)
def frozen():
    a=pd.read_csv(".local/triangle284.csv",index_col=0,parse_dates=[0])
    lock(a,"r284/input.json")
    return a
if __name__=="__main__":
    for k in (284,285):Path(f"r{k}").mkdir(exist_ok=True)
    a,m,b=aligned()
    a.to_csv(".local/triangle284.csv",index_label="day")
    a=frozen().dropna()
    write(m,"r284/files.csv")
    write(b,"r284/quality.csv")
    rows=[]
    for yr,g in a.groupby(a.index.year):
        rows.append(dict(year=yr,n=len(g),median_bps=np.expm1(g.gap.median()),zero_days=g.inactive.gt(0).sum(),
            top=g.gap.idxmax().date(),abs_gap=np.expm1(g.gap).max(),
            filtered_abs_delta=(np.expm1(g.gap)-np.expm1(g.traded)).abs().mean(),
            **{"corr_"+k:g.gap.corr(g[k]) for k in ["direct","inactive","legs","qspot"] if g[k].nunique()>1}))
    out=pd.DataFrame(rows)
    write(out,"r285/attributes.csv")
    print(b.to_string(index=False),out.to_string(index=False),sep="\n")
