"""Use only first eligible monthly-vintage rows for finished-goods and CPI labels."""
from month437 import archives,urls,Extension,monthly,pd,np,out
from revisions778 import inputs
from fx727 import frame
from get776 import root
idx=pd.period_range("2002-01","2026-11",freq="M")
def rate(s,n):
    if s.iloc[[0,n]].isna().any() or (s.iloc[[0,n]]<=0).any():return np.nan
    return 100*np.log(s.iloc[0]/s.iloc[n])
def build():
    sources=archives()
    for fn in urls():
        if "rev" not in fn:sources[pd.Period(fn[:7],freq="M")]=(Extension(),fn,"published")
    checks=pd.read_csv("r437/months.csv").set_index("vintage").sha256
    rows=[];recent=[]
    for t in idx:
        v=t-1
        if v not in sources:continue
        fields=["WPSFD49207","PPIFGS","CPIAUCSL","OILPRICEx","FEDFUNDS","AAA","BAA"]
        f,r=monthly(v,sources[v],fields)
        assert r["sha256"]==checks.at[str(v)]
        key="PPIFGS" if v<pd.Period("2016-03") else "WPSFD49207"
        if str(v) in ("2016-02","2016-03"):recent.append(f[key].dropna().rename(key))
        d=f.reindex([t-i for i in range(2,15)])
        a=d.iloc[0];b=d.iloc[3]
        rows.append(dict(t=t,edition=v,asof=t-2,producer=key,last=f[key].last_valid_index(),
             ppi=rate(d[key],1),ppi3=rate(d[key],3),cpi=rate(d.CPIAUCSL,1),cpi3=rate(d.CPIAUCSL,3),
             oil=rate(d.OILPRICEx,12),m=round(a.FEDFUNDS-b.FEDFUNDS,9),
             c=round(a.BAA-a.AAA-b.BAA+b.AAA,9)))
    joint=pd.concat(recent,axis=1).dropna().tail(24)
    assert len(joint)>=20 and joint.index.equals(pd.period_range(joint.index.min(),joint.index.max(),freq="M"))
    diff=(100*np.log(joint).diff()).dropna()
    diff["gap"]=(diff.PPIFGS-diff.WPSFD49207).abs()
    out(diff.reset_index(names="month"),"r810/overlap.csv")
    assert diff.gap.median()>.1  # design810: fail closed, use separate regimes in prices816
    first=inputs()[0]
    early=frame("r783/early.csv")
    prices=pd.concat([early,first])[["PPC","PRC"]]
    assert prices.index.equals(idx) and prices.notna().all().all()
    df=pd.DataFrame(rows).set_index("t").reindex(idx).join(prices)
    out(df.reset_index(names="t"),"r810/series.csv")
    print("overlap",len(diff),diff.gap.median(),diff.gap.max())
    for k in ["ppi","cpi","oil"]:
        print(k,df[k].count(),df.index[df[k].isna()].astype(str).tolist()[:15])
if __name__=="__main__":build()
