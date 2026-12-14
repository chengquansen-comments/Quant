"""Separate forecast fitting days from evaluation opportunities."""
from signals21 import connect, lock, frame, evaluate, metrics, prices, pd, np, Path, json, hashlib, write
from screen import series,day
us=prices["SOXX"].index
prices["SECTOR"]=prices["SOXX"]/prices["QQQ"]

def release():
    a=pd.read_csv("r18/pairs.csv",parse_dates=["eligible","source_date","ip_last"])
    ip=series("HH2027__IPG3344S")
    ip["m"]=ip.dt.dt.to_period("M")
    ip["known"]=pd.to_datetime(ip.vintage_start)+day
    rows=[]
    for r in a.dropna().itertuples():
        if r.stale:
            continue
        m=pd.Period(r.month,"M")
        v=ip[ip.known<=max(r.source_date+day,r.ip_last)].sort_values("known").drop_duplicates("m",keep="last").set_index("m")
        p=v.loc[[m-i for i in [0,1,2,12,13,14]]].value.values
        rows.append([r.eligible,r.gap_pp,100*(p[:3].sum()/p[3:].sum()-1)])
    b=pd.DataFrame(rows,columns=["when","gap","output"]).set_index("when")
    assert b.index.is_unique and b.index.is_monotonic_increasing
    z=b.reindex(us,method="ffill",tolerance=40*day)
    return z,b.index

def crypto():
    d=connect("bars")
    a=d.sql("""select session,symbol,quote_volume from bars where source='binance' and market='spot'
      and symbol like '%USDT' and symbol not in ('BTCUSDT','ETHUSDT') and adjustment='raw'
      and interval='1d' and quality='PASS' and quote_volume>0 order by session,symbol""").df()
    a["session"]=pd.to_datetime(a.session)
    v=a.pivot(index="session",columns="symbol",values="quote_volume").reindex(prices["BTCUSDT"].index)
    med=v.shift().rolling(28).median()
    ok=v.notna()&med.notna()
    n=ok.sum(axis=1)
    x=(v>med).where(ok).mean(axis=1).astype(float)
    c=np.log(v.where(ok).sum(axis=1,min_count=1)/med.where(ok).sum(axis=1,min_count=1))
    f=pd.DataFrame(dict(n=n,x=x.where(n>=20),c=c.where(n>=20))).shift()
    lock(f,"r25/input.json")
    print("pairs",v.shape[1],"ended before 2026",int((v.loc["2026":].count()==0).sum()))
    write(f.groupby(f.index.year).agg(pairs_min=("n","min"),pairs_median=("n","median"),
        pairs_max=("n","max"),breadth_min=("x","min"),breadth_max=("x","max"),days=("x","count")).reset_index(),"r25/coverage.csv")
    p=Path(".local/basket.csv")
    assert hashlib.sha256(p.read_bytes()).hexdigest()==json.loads(Path("basket.json").read_bytes())["panel_sha"]
    q=pd.read_csv(p,index_col="day",parse_dates=["day"])
    prices["RATIOUSDT"]=q.btc/q.basket
    prices["Z2ALTUSDT"]=q.basket
    return f

def inventory():
    d=connect("observations","bars")
    a=d.sql("""select split_part(series,'_',4) as ticker,observation_time,vintage_start,value,published_at
       from observations where series like 'HH2027__SEC_%_INVENTORY' and quality='PASS'
       and unit='USD' and split_part(instrument_id,'|',2)='InventoryNet' order by vintage_start,observation_time""").df()
    a["end"]=pd.to_datetime(a.observation_time,unit="ms")
    a["filing"]=pd.to_datetime(a.vintage_start.str[:10])
    a["known"]=pd.concat([a.filing,pd.to_datetime(a.published_at,unit="ms").dt.normalize()],axis=1).max(axis=1)
    assert a.ticker.nunique()==7 and a.value.gt(0).all()
    assert a.groupby(["ticker","end","known"]).value.nunique().max()==1
    rows=[]
    for name,g in a.sort_values(["known","vintage_start"]).groupby("ticker"):
        for r in g.drop_duplicates("end").itertuples():
            if not 0<(r.filing-r.end).days<=90:
                continue
            earlier=g[(g.known<=r.known)&((r.end-g.end).dt.days.between(350,380))]
            sessions=us[us>r.known]
            if earlier.empty or len(sessions)<3:
                continue
            if earlier.end.nunique()!=1:
                # Conflicting MU prior fiscal endpoints, no value selection.
                assert name=="MU" and str(r.end.date())=="2019-08-29"
                continue
            prev=earlier.iloc[-1]
            rows.append((name,sessions[2],r.end,r.known,prev.known,np.log(r.value/prev.value)))
    data=pd.DataFrame(rows,columns=["ticker","eligible","period","published","prior_source","growth"])
    assert (data.eligible>data.published).all() and (data.published>=data.prior_source).all()
    w=data.pivot(index="eligible",columns="ticker",values="growth").reindex(us)
    ages=pd.DataFrame({k:(us.to_series()-us.to_series().where(v.notna()).ffill()).dt.days for k,v in w.items()})
    w=w.ffill().where(ages<=120)
    b=d.sql("""select symbol,session,close from bars where source='alpaca' and adjustment='split'
        and symbol in ('ON','MU','AVGO','NVDA','TXN','AMD','ADI') and quality='PASS' and interval='1d'
        order by symbol,session""").df()
    b["session"]=pd.to_datetime(b.session)
    assert b.groupby(["symbol","session"]).close.nunique().max()==1
    trend=np.log(b.drop_duplicates().pivot(index="session",columns="symbol",values="close").reindex(us)).diff(63)
    assert trend.columns.equals(w.columns)
    z=pd.DataFrame(dict(n=w.count(axis=1),growth=w.median(axis=1),trend=trend.where(w.notna()).mean(axis=1)))
    z=z.where((z.n>=4)&(trend.where(w.notna()).count(axis=1)==z.n))
    lock(z,"r26/input.json")
    write(data.groupby("ticker").agg(reports=("period","size"),first=("eligible","min"),last=("eligible","max")).reset_index(),"r26/coverage.csv")
    return z

def score(folder,cases):
    rows=[]
    years=[]
    for asset,x,control,period,stop in cases:
        df,h=frame(asset,x,control)
        g=evaluate(df,"2016",stop)
        if isinstance(period,pd.Index):
            z=g[g.index.isin(period)]
        elif period=="quarter":
            z=g.groupby(g.index.to_period("Q")).head(1)
        else:
            z=g
        assert len(z)>0 and z.end.max()<pd.Timestamp(stop)
        z.to_csv(f".local/{folder}-{asset}.csv",lineterminator="\n")
        info,yr=metrics(z)
        loss=z[["B","X"]].sub(z.y,axis=0).pow(2)
        rest=loss.rolling("28D").sum().rsub(loss.sum(),axis=1)
        info["omit28"]=(1-rest.X/rest.B).min()
        for key in ["fast","control"]:
            info[key]=((z.y-z[key])**2).mean()
        best=min(info[k] for k in ["U","T","TD","TDV","Down","EWMA","B","fast","control"])
        limit=pd.Timestamp.min
        event=[]
        for t,r in z.iterrows():
            if t>=limit:
                event.append(r.y)
                limit=r.end
        assert len(event)==info["separated"]
        info["separated_events"]=int(sum(event))
        enough=len(event)>=100 and sum(event)>=30
        good=info["pass_screen"] and info["X"]<best and info["omit28"]>0 and (asset!="RATIOUSDT" or info["X"]<.25)
        info.update(pass_screen=bool(enough and good),outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"))
        rows.append(dict(id=asset,asset=asset,h=h,**info))
        years.append(yr.rename(asset))
    a=pd.DataFrame(rows)
    print(a[["asset","n","events","separated_events","skill","min_leave_year_out","omit28","outcome"]].to_string(index=False))
    write(a,folder+"/scores.csv")
    write(pd.DataFrame(years).rename_axis("id").reset_index(),folder+"/annual.csv")

if __name__=="__main__":
    for folder in ["r24","r25","r26"]:
        Path(folder).mkdir(exist_ok=True)
    z,ix=release()
    score("r24",[("SECTOR",z.gap,z.output,ix,"2024")])
    f=crypto()
    score("r25",[(k,f.x,f.c,None,end) for k,end in [("BTCUSDT","2024"),("ETHUSDT","2024"),
        ("Z2ALTUSDT","2025-09-05"),("RATIOUSDT","2025-09-05")]])
    z=inventory()
    score("r26",[(k,z.growth,z.trend,"quarter","2024") for k in ["SECTOR","SOXS"]])
