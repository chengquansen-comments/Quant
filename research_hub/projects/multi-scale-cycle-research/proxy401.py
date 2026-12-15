from outside395 import assemble,limit
from vintage396 import vintages,Path,pd,np,write,touch
from screen import prices
from extend393 import extract
from update import read
def summarize(a):
    rows=[]
    for name,g in [("all",a),*a.groupby("phase")]:
        for key in ["closing","proxy_close","proxy_low","replica"]:
            if key not in g:continue
            v=g[key]
            e=g.actual.gt(0)
            m=e&v.eq(0)
            rows.append(dict(phase=name,mode=key,n=len(g),events=e.sum(),dates=g.hit.nunique(),
                opens=(g.at_open&e).sum(),first_day=g.actual.eq(1).sum(),hits=v.gt(0).sum(),
                missed=m.sum(),missed_dates=g.hit[m].nunique(),false=(~e&v.gt(0)).sum(),disagree=(e&v.gt(0)&v.ne(g.actual)).sum()))
    return pd.DataFrame(rows)
def first(m):
    return np.where(m.any(axis=1),m.argmax(axis=1)+1,0)
def rolling(s):
    return np.lib.stride_tricks.sliding_window_view(np.asarray(s),5)
def frames():
    a,_,_=extract()
    d=vintages()[-1][1]["SOXX"]
    old=prices["SOXX"]
    c=pd.concat([old,d.close[d.index>limit]*3])
    assert c.index.equals(a.index)
    y=touch(a,.05)
    y["actual"]=y["first"]
    y["phase"]=np.arange(len(y))%5
    y["hit"]=a.index[np.arange(len(y))+y.actual.values]
    y["hit"]=y.hit.where(y.actual.gt(0))
    alt=a.assign(high=a.close)
    y["closing"]=touch(alt,.05)["first"]
    y["proxy_close"]=first(rolling(c.iloc[1:])<=.95*c.values[:-5,None])
    oldy=y.loc[:"2026-10-14"].copy()
    report=read("r06/labels.json")[1]
    assert oldy.actual.gt(0).sum()==report["events"]
    assert (oldy.actual.gt(0)&oldy.proxy_close.eq(0)).sum()==report["missed"]
    z=y.loc["2026-10-15":].copy()
    assert len(z)==37
    padded=d.loc[z.index[0]:]
    p=padded.close
    z["proxy_low"]=first(rolling(padded.low.iloc[1:])<=.95*p.values[:-5,None])
    cal=rolling(p.index.to_series().diff().dt.days.iloc[1:])
    ret=rolling((1-3*p.pct_change()).iloc[1:])
    assert ret.min()>0
    cum=np.column_stack([np.ones(len(z)),ret.cumprod(axis=1)[:,:-1]])
    peak=cum*rolling((1-3*(padded.low/p.shift()-1)).iloc[1:])
    cost=np.cumsum(.05*cal*cum/365,axis=1)
    risk=peak*1.00036+cost-1
    z["replica"]=first(risk>=.15)
    real_prices=a.loc[z.index[0]:]
    c=real_prices.close
    real=rolling(real_prices.high.iloc[1:])*1.00036+np.cumsum(.05*cal*rolling(c.iloc[:-1])/365,axis=1)
    price_risk=real/c.values[:-5,None]-1
    assert np.array_equal(first(price_risk>=.15),z.actual)
    z["max_diff"]=np.max(abs(price_risk-risk),axis=1)
    z["peak_diff"]=risk.max(1)-price_risk.max(1)
    z["kind"]=np.select([z.actual.eq(0),z.actual.eq(1)&z.at_open,z.actual.eq(1),z.at_open],["none","first_open","first_intraday","later_open"],default="later_intraday")
    return oldy,z
def contributions(z):
    f=assemble().loc[z.index]
    rows=[]
    tests=[]
    for m in ["Down","B"]:
        d=f.y-f[m]
        points=np.sort(z.hit.dropna().unique())
        ix=prices["SOXX"].index
        ix=extract()[0].index
        ids=ix.get_indexer(points)
        groups=pd.Series(np.cumsum(np.diff(ids,prepend=-10)>5),index=points)
        order=d.groupby(z.hit.map(groups)).sum().nlargest(2).index
        keep=np.ones(len(z),bool)
        origin=ix.get_indexer(z.index)
        for j in order:
            x=ids[groups==j]
            keep&=~((origin+1<=x.max())&(origin+5>=x.min()))
        for k,sub in [("all",z),("unique",z[z.hit.isna()|~z.hit.duplicated()]),("drop_clusters",z[keep])]:
            mask=sub.index
            tests.append(dict(model=m,scope=k,n=len(mask),rate=f.y[mask].mean(),pred=f.loc[mask,m].mean(),bias=d[mask].mean(),
                brier=d[mask].pow(2).mean()))
        for key,g in z.groupby("kind"):
            rows.append(dict(model=m,stage=key,n=len(g),dates=g.hit.nunique(),rate=f.y[g.index].mean(),pred=f.loc[g.index,m].mean(),
                error_sum=d[g.index].sum(),brier_share=d[g.index].pow(2).sum()/d.pow(2).sum()))
    return pd.DataFrame(rows),pd.DataFrame(tests)
if __name__=="__main__":
    for n in (399,400,401):Path(f"r{n}").mkdir(exist_ok=True)
    old,z=frames()
    a=summarize(z)
    write(summarize(old),"r399/old.csv")
    write(a[a["mode"].isin(["closing","proxy_close"])],"r399/recent.csv")
    write(a[a["mode"].isin(["proxy_low","replica"])],"r400/comparison.csv")
    write(z[["actual","at_open","hit","kind","closing","proxy_close","proxy_low","replica","peak_diff","max_diff"]].reset_index(),"r400/paths.csv")
    b,t=contributions(z)
    write(b,"r401/sources.csv")
    write(t,"r401/pressure.csv")
    print(a[a.phase.eq("all")].to_string(index=False))
    print(b[b.model.eq("B")].round(4).to_string(index=False))
    print(t.round(4).to_string(index=False))
    print(z.max_diff.max(),z.max_diff.idxmax())
