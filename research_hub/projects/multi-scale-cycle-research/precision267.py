from stress268 import pd,np,archive,parse,storage,Path
from update import put
from decimal import Decimal,localcontext
def samples(k,days):
    x=pd.read_csv("r173/pages.csv")
    frames=[parse(archive(k,r.month),r.sha) for r in x[(x.symbol==k)&(x.month>="2024-01")].itertuples()]
    a=pd.concat(frames)
    a.index=a.index.tz_localize(None)
    times=(days.values[:,None]+np.arange(4,1440,5)*np.timedelta64(1,"m")).flatten()
    v=np.column_stack([a.loc[days,1].values,a.loc[times,4].values.reshape(len(days),288)])
    assert (v>0).all()
    return v
def exact(x,y):
    with localcontext() as ctx:
        ctx.prec=50
        def diffs(v):
            x=[Decimal(str(r)).ln() for r in v]
            return [b-a for a,b in zip(x,x[1:])]
        a,b=diffs(x),diffs(y)
        dot=lambda q,r:sum(m*n for m,n in zip(q,r))
        c=dot(a,b)/(dot(a,a)*dot(b,b)).sqrt()
        return float(((1+c)/(1-c)).ln()/2),float(sum((m-n)**2 for m,n in zip(a,b)).ln()/2)
def run():
    frames={}
    for key in ("z","q","z-lag","q-lag"):
        frames[key]=pd.concat([pd.read_csv(f".local/{p}267-{key}.csv",index_col=0,parse_dates=[0]).y for p in ["r","review"]],axis=1,keys=["main","peer"])
        assert frames[key].notna().all(axis=None)
    dates=frames["z"].index.union(frames["z-lag"].index)
    prices=[samples(k,dates+pd.Timedelta(days=1)) for k in ["BTCUSDT","ETHUSDT"]]
    x,y=[np.log1p((p[:,1:]-p[:,:-1])/p[:,:-1]) for p in prices]
    dot=lambda x,y:(x*y).sum(axis=1)
    ref=pd.DataFrame(dict(z=np.arctanh(dot(x,y)/np.sqrt(dot(x,x)*dot(y,y))),q=.5*np.log(dot(x-y,x-y))),index=dates)
    rows={}
    for key,g in frames.items():
        gap=(g.main-g.peer).abs()
        date=gap.idxmax()
        i=dates.get_loc(date)
        value=exact(*[v[i] for v in prices])["zq".index(key[0])]
        third=ref.loc[g.index,key[0]]
        stats=dict(n=len(g),largest=float(gap.max()),worst=str(date.date()),vs_log1p=float(g.sub(third,axis=0).abs().max().max()),
              decimal_worst=max(abs(g.loc[date]-value)),log1p_worst=abs(third.loc[date]-value))
        assert max(stats["largest"],stats["vs_log1p"],stats["decimal_worst"])<1e-12 and stats["log1p_worst"]<1e-13
        rows[key]=stats
    put("r267/precision.json",rows)
    print(rows)
if __name__=="__main__":run()
