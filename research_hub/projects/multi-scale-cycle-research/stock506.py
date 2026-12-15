"""US-STOCK-BOND 1.0, Treasury price direction proxy not realised bond returns."""
from get498 import p,zipfile,io
from turn422 import out,Path,hashlib,json,np,pd,metrics,valid,rolling
from dispersion449 import panel
from cycle416 import load
from md432 import build
from update import put
def observations():
    files=[p,Path(".local/DGS10186.csv"),Path(".local/DGS2186.csv")]
    digests={s.name:hashlib.sha256(s.read_bytes()).hexdigest() for s in files}
    reg=Path("r498/inputs.json");reg.parent.mkdir(exist_ok=True)
    if reg.exists():assert json.loads(reg.read_bytes())==digests
    else:put(reg,digests)
    z=zipfile.ZipFile(p)
    lines=z.read(z.namelist()[0]).decode("latin1").splitlines()
    assert lines[4].startswith(",Mkt-RF") and lines[-1].startswith("Copyright")
    x=pd.read_csv(io.StringIO("\n".join(lines[4:-2])),index_col=0)
    x.index=pd.to_datetime(x.index.astype(str),format="%Y%m%d")
    assert x.index.is_unique and x.index.is_monotonic_increasing
    e=(x["Mkt-RF"]+x.RF)/100
    assert e.notna().all() and e.abs().max()<.5
    equities=np.log1p(e).cumsum()
    series={};records=[]
    for k in ["DGS10","DGS2"]:
        y=pd.read_csv(".local/"+k+"186.csv",index_col=0,parse_dates=[0])[k].dropna()
        assert y.index.is_unique and y.index.is_monotonic_increasing
        v=pd.concat([equities.rename("equity"),(-y).rename("bond")],axis=1,join="inner")
        changes=v.diff()
        changes["days"]=v.index.to_series().diff().dt.days
        changes["start"]=v.index.to_series().shift()
        good=changes[changes.days.between(1,7)].copy()
        rows=[]
        for q,g in good.groupby(good.index.to_period("Q")):
            if len(g)<45 or q>pd.Period("2026Q3"):continue
            c=g.equity.corr(g.bond)
            assert abs(c)<1 and g.index[-1]<=q.end_time
            rows.append(dict(q=q,n=len(g),first=g.index.min().date(),last=g.index.max().date(),
                corr=c,z=np.arctanh(c),stock=np.log(np.sqrt(g.equity.pow(2).mean())),
                rate=np.log(np.sqrt(g.bond.pow(2).mean())),ret=g.equity.sum()))
        a=pd.DataFrame(rows).set_index("q")
        a=a.reindex(pd.period_range(a.index.min(),a.index.max(),freq="Q"))
        d=np.sign(a.z)
        flip=(d*d.shift()<0)
        records.append(dict(series=k,first=a.index[0],last=a.index[-1],n=len(a),missing=a.z.isna().sum(),
                 shortest=a.n.min(),longest=a.n.max(),excluded=int(changes.days.gt(7).sum()),
                 positive=d.gt(0).sum(),negative=d.lt(0).sum(),switches=flip.sum(),confirmed=(flip&d.eq(d.shift(-1))).sum()))
        series[k]=a
    out(pd.DataFrame(records),"r498/support.csv")
    return series
def inputs():
    f=panel().join(build()[["slope","m","c"]])
    g,p=load()
    cov=[]
    for q in f.index:
        r=[np.diff(np.log(v.loc[q-13:q-1,q].to_numpy())) for v in (g,p)]
        assert all(len(u)==12 for u in r)
        cov.append(np.corrcoef(*r)[0,1])
    f["co"]=cov
    return f
def join(f,market):
    a=f.copy()
    a["prior"]=market.z.shift()
    a["average"]=market.z.shift().rolling(4).mean()
    for col in ("stock","rate","ret"):a[col]=market[col].shift()
    a["future"]=market.z.shift(-1)
    a["mature"]=a.index+2
    return a[a.mature<=pd.Period("2026Q3")]
def descriptive(d,k):
    a=d.dropna(subset=["future","g","p"])
    rows=[]
    for label,g in [("all",a),("before2000",a[a.index.year<2000]),("since2000",a[a.index.year>=2000]),
                ("since2020",a[a.index.year>=2020]),("ex2020",a[((a.index+2).year<2020)|(a.index.year>2021)])]:
        for (i,j),x in g.groupby([np.sign(g.g),np.sign(g.p)]):
            rows.append(dict(series=k,sample=label,g=i,p=j,n=len(x),positive=x.future.gt(0).sum(),
                       rate=x.future.gt(0).mean(),mean_z=x.future.mean(),median_corr=np.tanh(x.future.median())))
    return rows
def assess(i,k,d):
    s=["prior"]
    c=s+["average","stock","rate","ret"]
    kind=(i-500)%3
    if kind==0:extra=["g","p","g_recent","p_recent","co"]
    if kind==1:extra=["gnext","pnext","Mean","pwidth"]
    if kind==2:
        extra=["m","c"]
        s+=["g","p","slope"]
        c+=["g","p","slope"]
    binary=i>=503
    a=d.copy()
    a["y"]=a.future.gt(0).astype(float).where(a.future.notna()) if binary else a.future
    z=rolling(a,s,c,extra,24 if kind==2 else 40,binary)
    assert z["last"].lt(z.origin).all() and z.mature.le(pd.Period("2026Q3")).all()
    z["hold"]=a.prior.loc[z.origin].values
    if binary:z["hold"]=z.hold.gt(0).astype(float)
    z["const"]=.5 if binary else 0.
    info={};ok=True;parts=[]
    for power in ([2] if binary else [2,1]):
        r=metrics(z,power)
        ok=ok and valid(r)
        for col in ["hold","const"]:
            r[col]=float((z[col]-z.y).abs().pow(power).mean())
            ok=ok and max(r["Sx"],r["Cx"])<r[col]
        if power==1:info.update({"mae_"+key:v for key,v in r.items() if key not in ("first","final","years")})
        else:info.update(r)
        split=[z[z.origin.dt.year<2000],z[z.origin.dt.year>=2000]]
        for label,b in zip(["before","after"],split):
            if len(b):
                loss=b[["S","C","Sx","Cx"]].sub(b.y,axis=0).abs().pow(power).mean()
                u,v=1-loss.Sx/loss.S,1-loss.Cx/loss.C
                parts.append(dict(series=k,power=power,era=label,n=len(b),simple=u,complex=v))
                if min(map(len,split))>=20:ok=ok and min(u,v)>0
    support=len(z)>=80 and info["years"]>=20
    if binary:
        positive=pd.PeriodIndex(z[z.y==1].origin)
        info.update(positive=len(positive),runs=len(positive.difference(positive+1)))
        support=support and min(len(positive),len(z)-len(positive))>=30 and info["runs"]>=5
    return dict(id=k,asset=k,n=len(z),skill=info["C_gain"],pass_screen=bool(ok and support),
         outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED",**info),parts,z.assign(series=k)
def proxy_check(markets):
    from assets425 import data
    prices=data()
    checks=[]
    for k,v in markets.items():
        for ticker in ["TLT","IEF"]:
            # Compare on exactly the same pairs of common observation dates.
            bars=pd.concat([prices["SPY"].rename("SPY"),prices[ticker].rename("ETF")],axis=1)
            rates=pd.read_csv(".local/"+k+"186.csv",index_col=0,parse_dates=[0])[k].dropna()
            joint=bars.join((-rates).rename("bond"),how="inner").dropna()
            r=joint.diff().where(joint.index.to_series().diff().dt.days.between(1,7),axis=0).dropna()
            for q,g in r.groupby(r.index.to_period("Q")):
                if len(g)<45 or q not in v.index or q<pd.Period("2017Q1"):continue
                p=g.SPY.corr(g.ETF)
                proxy=g.SPY.corr(g.bond)
                checks.append(dict(series=k,etf=ticker,q=q,n=len(g),corr=p,proxy=proxy,
                  opposite=p*proxy<0,original_proxy=v.at[q,"corr"],original_mismatch=p*v.at[q,"corr"]<0))
    out(pd.DataFrame(checks),"r506/overlap.csv")
if __name__=="__main__":
    markets=observations()
    f=inputs()
    joined={k:join(f,v) for k,v in markets.items()}
    out(pd.DataFrame(sum([descriptive(g,k) for k,g in joined.items()],[])),"r499/conditional.csv")
    for i in range(500,506):
        rows=[];part=[];pred=[]
        for k,g in joined.items():
            r,h,z=assess(i,k,g)
            rows.append(r);part+=h;pred.append(z)
        t=pd.DataFrame(rows)
        out(t,f"r{i}/scores.csv")
        out(pd.DataFrame(part),f"r{i}/periods.csv")
        out(pd.concat(pred,ignore_index=True),f".local/sb{i}.csv")
        print(i,t[["id","n","S_gain","C_gain","C_year","C_trim","outcome"]].round(4).to_string(index=False),flush=True)
    proxy_check(markets)
