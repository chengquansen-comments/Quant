"""Stock and bond conditions, forecast visibility and actual change in direction."""
from stock506 import observations,inputs,p,zipfile,io,pd,np,Path,out,rolling,metrics,valid,hashlib
from source18 import connect
def changes(k):
    with zipfile.ZipFile(p) as z:lines=z.read(z.namelist()[0]).decode("latin1").splitlines()
    x=pd.read_csv(io.StringIO("\n".join(lines[4:-2])),index_col=0)
    x.index=pd.to_datetime(x.index.astype(str),format="%Y%m%d")
    r=np.log1p((x["Mkt-RF"]+x.RF)/100).cumsum()
    rates=pd.read_csv(".local/"+k+"186.csv",index_col=0,parse_dates=[0])[k].dropna()
    t=pd.concat([r.rename("stock"),(-rates).rename("bond")],join="inner",axis=1)
    a=t.diff().dropna()
    a=a[a.index.to_series().diff().dt.days.fillna(1)<=7]
    early=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        if q>pd.Period("2026Q3"):continue
        g=g[g.index<=q.end_time-pd.Timedelta(days=10)]
        if len(g)<35:continue
        early.append(dict(q=q,n=len(g),first=g.index.min().date(),last=g.index.max().date(),prior=np.arctanh(g.stock.corr(g.bond)),
             ret=g.stock.sum(),stock=np.log(np.sqrt((g.stock**2).mean())),rate=np.log(np.sqrt((g.bond**2).mean()))))
    return pd.DataFrame(early).set_index("q")
def breakdown(markets):
    change=[];variance=[]
    for i in [503,504,505]:
        data=pd.read_csv(f".local/sb{i}.csv")
        for key,market in markets.items():
            z=data[data.series==key].copy()
            z.index=pd.PeriodIndex(z.origin,freq="Q")
            each=np.sign(market.z)
            assert (z.hold.values==(each.loc[z.index-1].values>0)).all()
            assert (z.y.values==(each.loc[z.index+1].values>0)).all()
            hidden=each.loc[z.index].values!=each.loc[z.index-1].values
            flip=z.hold!=z.y
            persist=each.loc[z.index+2].values==each.loc[z.index+1].values
            label=np.select([hidden&flip,hidden&~flip,~hidden&flip&persist,~hidden&flip&~persist],
                    ["already_changed","returned","new_persistent","new_short"],default="stable")
            for b in ["S","C"]:
                err=z[b]-z.y
                ext=z[b+"x"]-z.y
                d=err**2-ext**2
                assert abs(d.sum()-sum(d[label==t].sum() for t in set(label)))<1e-10
                for t in ["all","stable","already_changed","returned","new_persistent","new_short"]:
                    mask=label==t if t!="all" else np.ones(len(label),bool)
                    change.append(dict(block=i,key=key,base=b,group=t,n=mask.sum(),sum_gain=d[mask].sum(),
                      reference=(err[mask]**2).sum(),mean_gain=d[mask].mean()))
                y=z.index.year
                def result(mask):
                    v=err[mask];w=ext[mask]
                    return dict(n=len(v),gain=d[mask].sum()/(v**2).sum(),bias=v.mean()**2-w.mean()**2,
                         variance=v.var(ddof=0)-w.var(ddof=0),mse_change=d[mask].mean())
                start=max(range(y.min(),y.max()-2),key=lambda j:d[(y>=j)&(y<=j+3)].sum())
                for name,mask in [("all",y>=0),("pre2000",y<2000),("2000_19",(y>=2000)&(y<2020)),("since2020",y>=2020),
                           ("drop4",(y<start)|(y>start+3))]:
                    if mask.any():
                        r=result(mask)
                        assert abs(r["bias"]+r["variance"]-r["mse_change"])<1e-10
                        variance.append(dict(block=i,key=key,base=b,sample=name,best4=start,**r))
    out(pd.DataFrame(change),"r507/gain.csv")
    out(pd.DataFrame(variance),"r508/terms.csv")
def forecast(i,k,a):
    s=["side","prior"]
    c=s+["average","stock","rate","ret"]
    if i==509:extra=["g","p","g_recent","p_recent","co"]
    if i==510:extra=["gnext","pnext","Mean","pwidth"]
    if i==511:
        s+=["g","p","slope"]
        c+=["g","p","slope"]
        extra=["m","c"]
    z=rolling(a,s,c,extra,24 if i==511 else 40,True)
    assert (z["last"]<z.origin).all() and (z.mature<=pd.Period("2026Q3")).all()
    r=metrics(z)
    pos=pd.PeriodIndex(z.loc[z.y==1,"origin"])
    r.update(events=len(pos),runs=len(pos.difference(pos+1)))
    support=len(z)>=80 and r["years"]>=20 and min(len(pos),len(z)-len(pos))>=30 and r["runs"]>=5
    ok=valid(r) and max(r["Sx"],r["Cx"])<min(.25,z.y.mean())
    groups=[z[z.origin.dt.year<2000],z[z.origin.dt.year>=2000]]
    if min(map(len,groups))>=20:
        for side,g in zip(["early","late"],groups):
            for name in "SC":
                v=1-((g[name+"x"]-g.y)**2).sum()/((g[name]-g.y)**2).sum()
                r[side+"_"+name]=v
                ok=ok and v>0
    z["wrong_start"]=a.loc[z.origin,"wrong_start"].values
    buckets=[]
    for select in [True,False]:
        g=z[z.wrong_start==select]
        e=g[["S","C","Sx","Cx"]].sub(g.y,axis=0)**2
        buckets.append(dict(axis=k,block=i,wrong_start=select,n=len(g),events=g.y.sum(),
           S=(e.S-e.Sx).sum(),C=(e.C-e.Cx).sum()))
    return dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=bool(support and ok),
               outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED",**r),buckets,z.assign(axis=k)
def check_versions():
    reg=pd.read_csv("r188/vintages.csv")
    original={}
    for k in ["DGS2","DGS10"]:
        original[k]=pd.read_csv(".local/"+k+"186.csv",index_col=0,parse_dates=[0])[k].dropna()
    rows=[]
    def record(k,q,series):
        last=q.end_time-pd.Timedelta(days=10)
        base=original[k]
        b=base[(base.index>=q.start_time)&(base.index<=last)]
        f=series.reindex(b.index)
        error=(b-f).abs().dropna()
        rows.append(dict(k=k,q=q,n=len(b),verified=len(error),different=error.gt(1e-9).sum(),max_bp=100*error.max()))
    for r in reg[(reg.series=="DGS2")&(reg.status=="OK")].itertuples():
        path=Path(f".local/survey188/{r.quarter}-DGS2.csv")
        assert hashlib.sha256(path.read_bytes()).hexdigest()==r.sha256
        record("DGS2",pd.Period(r.quarter),pd.read_csv(path,index_col=0,parse_dates=[0]).iloc[:,0])
    db=connect("observations")
    a=db.sql("""select observation_time,vintage_start,published_at,value from observations where quality='PASS' and
       source='honghao2027_alfred' and series='HH2027__DGS10' order by observation_time,vintage_start""").df()
    a.index=pd.to_datetime(a.observation_time,unit="ms")
    a["known"]=pd.concat([pd.to_datetime(a.vintage_start)+pd.Timedelta(days=1),
                           pd.to_datetime(a.published_at,unit="ms")],axis=1).max(axis=1)
    for q in pd.period_range("2005Q3","2026Q3",freq="Q"):
        z=a[a.known<q.end_time]
        record("DGS10",q,z[~z.index.duplicated(keep="last")].value)
    out(pd.DataFrame(rows),"r513/vintages.csv")
if __name__=="__main__":
    markets=observations()
    breakdown(markets)
    f=inputs()
    full={};checks=[];clock=[]
    for k,market in markets.items():
        x=f.join(changes(k))
        x["average"]=x.prior.rolling(4).mean()
        x["side"]=np.sign(x.prior)
        x["wrong_start"]=np.sign(market.z.reindex(x.index))!=x.side
        one=market.z.shift(-1).reindex(x.index)
        two=market.z.shift(-2).reindex(x.index)
        x["y"]=((x.side*one<0)&(x.side*two<0)).astype(float).where(one.notna()&two.notna()&x.side.notna())
        x["mature"]=x.index+3
        full[k]=x[x.mature<=pd.Period("2026Q3")]
        clock.append(x.dropna(subset=["prior"])[["n","first","last","wrong_start"]].assign(axis=k).reset_index())
    for i in [509,510,511]:
        rows=[];panels=[]
        for k,a in full.items():
            r,t,z=forecast(i,k,a)
            rows.append(r);checks+=t;panels.append(z)
        h=pd.DataFrame(rows)
        print(i,h[["id","n","events","S_gain","C_gain","outcome"]].to_string(index=False))
        out(h,f"r{i}/scores.csv")
        out(pd.concat(panels,ignore_index=True),f".local/sb{i}.csv")
    out(pd.concat(clock,ignore_index=True),"r512/timing.csv")
    out(pd.DataFrame(checks),"r512/error.csv")
    check_versions()
