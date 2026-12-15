"""Industry and market timing, US 3344. Do not use late releases to fill target-era estimates."""
from screen import series,pd,np,hashlib,Path,json
from turn422 import rolling,metrics,valid,out
from get485 import root
from long436 import assets
from assets425 import data as prices
from month437 import data
def inventory():
    x=series("HH2027__IPG3344S")
    x["obs"]=x.dt.dt.to_period("M")
    x["stamp"]=pd.to_datetime(x.vintage_start)
    x["safe"]=x.stamp+pd.Timedelta(days=2)
    assert (x.safe>=pd.to_datetime(x.published_at,unit="ms")).all()
    assert x.groupby(["obs","stamp"]).value.nunique().max()==1
    x=x.drop_duplicates(["obs","stamp"]).sort_values(["stamp","obs"])
    f=root/"iptMvMd.xlsx"
    assert hashlib.sha256(f.read_bytes()).hexdigest()==json.loads(Path("r485/inputs.json").read_bytes())["ipt"]["sha256"]
    official=pd.read_excel(f,index_col=0)
    official.index=pd.PeriodIndex(official.index.str.replace(":","-"),freq="M")
    dates=pd.period_range("1962-11","2026-11",freq="M")
    assert list(official)==[f"IPT{q.year%100:02d}M{q.month}" for q in dates]
    official.columns=dates
    calendar=pd.period_range(x.stamp.min().to_period("M"),x.stamp.max().to_period("M"),freq="M")
    signals={};rows=[]
    for q in calendar:
        g=x[x.safe<=q.end_time].drop_duplicates("obs",keep="last").set_index("obs").sort_index()
        if g.empty:continue
        assert g.safe.max()<=q.end_time and g.index.max()<=q
        signals[q]=g.value
        rows.append(dict(edition=q,latest=g.index.max(),last_version=g.stamp.max().date(),
                  last_safe=g.safe.max().date(),timely=(q-1 in g.index),months=len(g)))
    out(pd.DataFrame(rows),"r671/sources.csv")
    def at(q,end):
        if q not in signals:return np.nan,np.nan
        t=pd.period_range(end-3,end,freq="M")
        def change(z):
            h=z.reindex(t)
            return 100*np.log(h.iloc[-1]/h.iloc[0]) if h.gt(0).all() else np.nan
        return change(signals[q]),change(official[q])
    observations=[];revisions=[]
    for q in calendar:
        sector,industry=at(q,q-1)
        prev,ind=at(q,q-4)
        prior,_=at(q-1,q-2)
        new,_=at(q,q-2)
        observations.append(dict(q=q,sector=sector,industrial=industry,relative=sector-industry,revision=new-prior,
                        past_sector=prev,past_relative=prev-ind))
        for h in [1,12]:
            later,laterind=at(q+h,q-1)
            if np.isfinite([sector,industry,later,laterind]).all():
                revisions.append(dict(q=q,h=h,revision=later-sector,sign=int(sector*later<0),
                                 relative_flip=int((sector-industry)*(later-laterind)<0)))
    out(pd.DataFrame(revisions),"r672/revisions.csv")
    a=pd.DataFrame(observations).set_index("q")
    a=a.join(data()[["infl","m","c"]])
    a["future_sector"]=a.sector.shift(-4)
    a["future_relative"]=a.relative.shift(-4)
    r=assets()
    a["chip"]=r.Chips.rolling(3).sum().shift(1)
    a["mk"]=r.market.rolling(3).sum().shift(1)
    a["year"]=r.Chips.rolling(12).sum().shift(1)
    a["market_yr"]=r.market.rolling(12).sum().shift(1)
    a["future_chip"]=r.Chips.rolling(3).sum().shift(-3)
    return a
def etf(a):
    x=prices()["SOXX_SPY"]
    groups=x.index.to_series().groupby(x.index.to_period("M"))
    start={q:d.iloc[2] for q,d in groups if len(d)>=3}
    end={q:d.iloc[-1] for q,d in groups}
    items=[]
    for t in a.index:
        if t-13 not in end or t+4 not in start:continue
        u,m,v,s,e=end[t-13],end[t-4],end[t-1],start[t+1],start[t+4]
        if x.loc[u:e].isna().any():continue
        assert v<t.end_time<s<e
        items.append(dict(q=t,spread=x[v]-x[m],annual=x[v]-x[u],risk=np.log(np.sqrt(x.loc[m:v].diff().pow(2).mean())),
                          future_spread=x[e]-x[s],start=s.date(),end=e.date()))
    return a.join(pd.DataFrame(items).set_index("q"))
def fit(a,k,i):
    f=a.copy()
    if i==673:
        s=[k];c=s+["past_"+k,"infl","m","c"]
        extra=["chip","mk"]
    elif i==674:
        s=["chip"];c=s+["year","market_yr","m","c"]
        extra=["relative","revision"]
    else:
        s=["spread"];c=s+["annual","risk","market_yr","m","c"]
        extra=["relative","revision"]
    f["mature"]=f.index+(4 if i==673 else 5)
    f["y"]=f["future_"+k]
    z=rolling(f[f.mature<=pd.Period("2026-11")],s,c,extra,48,False)
    z["hold"]=a.loc[z.origin,s[0]].values
    z["revision"]=a.revision.loc[z.origin].values
    z["industrial"]=a.industrial.loc[z.origin].values
    assert (z["last"]<z.origin).all()
    summary={};parts=[];ok=True
    for p in [2,1]:
        stat=metrics(z,p)
        loss=z[["S","Sx","C","Cx","hold"]].sub(z.y,axis=0).abs().pow(p)
        stat["hold"]=loss.hold.mean()
        stat["zero"]=abs(z.y).pow(p).mean()
        ok=ok and valid(stat) and max(stat["Sx"],stat["Cx"])<min(stat["hold"],stat["zero"])
        for tag,mask in [(f"phase{j}",z.origin.array.asi8%3==j) for j in range(3)]+[
                 ("production_up",z.industrial.gt(0)),("production_down",z.industrial.lt(0)),
                 ("ex_largest_revisions",~z.index.isin(z.revision.abs().nlargest(3).index))]:
            l=loss[mask].sum()
            gs,gc=1-l.Sx/l.S,1-l.Cx/l.C
            if tag.startswith("phase"):ok=ok and min(gs,gc)>0
            parts.append(dict(block=i,asset=k,power=p,tag=tag,n=mask.sum(),vs_S=gs,vs_C=gc))
        if p==2:summary.update(stat)
        else:summary.update({"mae_"+name:v for name,v in stat.items() if name not in ("first","final","years")})
    keep=[]
    for t in z.origin:
        if not keep or t>=keep[-1]+3:keep.append(t)
    eligible=len(z)>=72 and len(keep)>=30 and summary["years"]>=8
    r=dict(id=k,asset=k,n=len(z),skill=summary["C_gain"],pass_screen=bool(eligible and ok),separated=len(keep),
          outcome="BLOCKED" if not eligible else "EXPLORATORY" if ok else "REJECTED",**summary)
    return r,parts,z.assign(label=k)
def main():
    f=etf(inventory())
    phases=[];groups=[]
    for i,keys in [(673,["sector","relative"]),(674,["chip"]),(675,["spread"])]:
        rows=[]
        for k in keys:
            r,p,a=fit(f,k,i)
            phases+=p;rows.append(r);groups.append(a)
        z=pd.DataFrame(rows)
        out(z,f"r{i}/scores.csv")
        print(i,z[["id","n","separated","S_gain","C_gain","C_trim","outcome"]].to_string(index=False))
    out(pd.DataFrame(phases),"r676/subsets.csv")
    table=pd.concat(groups,ignore_index=True)
    out(table,".local/industry677.csv")
    out(table.groupby("origin").agg(targets=("label","size"),labels=("label",lambda x:" ".join(x))).reset_index(),"r677/origins.csv")
if __name__=="__main__":main()
