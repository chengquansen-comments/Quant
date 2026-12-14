from signals21 import pd,np,prices,Path,write,hashlib
from oi39 import cache
from get232 import dest
cols=["sum_toptrader_long_short_ratio","count_toptrader_long_short_ratio","count_long_short_ratio"]
def one(sym,root):
    rows=[]
    for x in pd.read_csv("r39/files.csv").itertuples():
        f=root/(x.day+".zip")
        out=dict(symbol=sym,day=x.day,n=0,slot=0,valid=False)
        rows.append(out)
        if not f.exists(): continue
        sha=hashlib.sha256(f.read_bytes()).hexdigest()
        if root==cache: assert x.sha==sha
        b=pd.read_csv(f,compression="zip")
        assert b.symbol.eq(sym).all()
        t=pd.to_datetime(b.create_time)
        sel=t.eq(pd.Timestamp(x.day+" 23:55"))
        v=b[cols].where((b[cols]>0)&np.isfinite(b[cols]))
        out.update(sha=sha,n=len(b),slot=sel.sum(),duplicates=t.duplicated().sum(),
            wrong=t.dt.normalize().ne(pd.Timestamp(x.day)).sum(),bad=v.isna().any(axis=1).sum(),
            constant=v.nunique().le(1).sum())
        if sel.sum()!=1 or out["wrong"] or out["constant"] or v[sel].isna().any(axis=None): continue
        p,a,g=np.log(v[sel].iloc[0])
        out.update(p=p,a=a,g=g,valid=True)
    b=pd.DataFrame(rows)
    q=b.reindex(columns=["p","a","g"])
    q.index=pd.to_datetime(b.day)+pd.Timedelta(days=2)
    assert q.index.dayofweek.tolist()==[4]*252 and q.index.is_unique
    q["w"]=q.p-q.a
    q["h"]=q.a-q.g
    return b.drop(columns=["p","a","g"],errors="ignore"),q
def pair(save=False):
    u,b=one("BTCUSDT",cache)
    v,e=one("ETHUSDT",dest)
    m=pd.concat([u,v],ignore_index=True)
    if save: write(m,"r232/files.csv")
    else: assert pd.read_csv("r232/files.csv").sha.fillna("").equals(m.sha.fillna(""))
    r=prices["BTCUSDT"]/prices["ETHUSDT"]
    q=b-e
    q["ret"]=np.log(r).diff(7).shift(-7).reindex(q.index)
    q["end"]=q.index+pd.Timedelta(days=7)
    return b,e,q
if __name__=="__main__":
    Path("r232").mkdir(exist_ok=True)
    b,e,q=pair(True)
    rows=[]
    for label,x in [("BTC",b),("ETH",e),("diff",q)]:
        for y,g in x.groupby(x.index.year):
            w=g.w.dropna()
            rows.append(dict(asset=label,year=y,n=len(g),valid=len(w),positive=w.gt(0).sum(),equal=w.eq(0).sum(),
                repeat=w.eq(w.shift()).sum(),median=w.median(),low=w.min(),high=w.max()))
    a=pd.DataFrame(rows)
    write(a,"r232/dispersion.csv")
    print(a.to_string(index=False))
    q=q.dropna()
    t=q.assign(year=q.index.year,side=np.sign(q.w),btc=q.ret.gt(0)).groupby(["year","side"]).btc.agg(["size","sum"])
    write(t.reset_index(),"r232/support.csv")
    print(t,t.groupby(level=1).sum())
