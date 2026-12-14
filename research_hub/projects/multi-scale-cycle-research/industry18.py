"""R18. Only dating and support, no outcome-based choice of cutoffs."""
from screen import pd, np, prices, series, day
from source18 import connect
d=connect("observations")
g=d.sql("""select observation_time, published_at,value,visibility from observations
where series='HH2027__SIA_WSTS_WORLD_3MMA' and quality='PASS' order by published_at,observation_time""").df()
g["m"]=pd.to_datetime(g.observation_time,unit="ms").dt.to_period("M")
a=pd.read_csv("r18/sia.csv",parse_dates=["release"])
a["m"]=pd.PeriodIndex(a.month,freq="M")
rows=[(r.m,r.release,r.yoy_pct,"index") for r in a.itertuples()]
for t,u in g.groupby("published_at"):
    x=u.set_index("m").value
    m=x.index.max()
    assert len(x)==3 and m-12 in x.index and m-1 in x.index
    rows.append((m,pd.Timestamp(t,unit="ms").normalize(),100*(x[m]/x[m-12]-1),u.visibility.iloc[0]))
ip=series("HH2027__IPG3344S")
ip["m"]=ip.dt.dt.to_period("M")
ip["known"]=pd.to_datetime(ip.vintage_start)+day
sessions=prices["SOXX"].index
out=[]
for m,t,s,src in sorted(rows):
    assert t>m.end_time
    k=max(t+day,ip[ip.m==m].known.min())
    v=ip[ip.known<=k].sort_values("known").drop_duplicates("m",keep="last").set_index("m")
    w=[m-i for i in [0,1,2,12,13,14]]
    z=v.loc[w].value.to_numpy()
    growth=100*(z[:3].sum()/z[3:].sum()-1)
    f=sessions[sessions>=k]
    out.append(dict(month=str(m),source_date=t.date(),source=src,ip_last=v.loc[w].known.max().date(),
        eligible=str(f[2].date()) if len(f)>2 else "",gap_pp=s-growth,stale=(k-m.end_time).days>90))
b=pd.DataFrame(out)
assert b.month.is_unique
b.to_csv("r18/pairs.csv",index=False,float_format="%.6f",lineterminator="\n")
z=b[(b.eligible!="")&~b.stale].copy()
z["year"]=z.month.str[:4]
z["block"]=(pd.PeriodIndex(z.month,freq="M").asi8//3)
print(len(b),len(z),z.block.nunique(),z.stale.sum(),b[b.stale].month.tolist())
print(pd.crosstab(z.year,z.gap_pp>0))
print(z.groupby("block").gap_pp.mean().gt(0).value_counts())
