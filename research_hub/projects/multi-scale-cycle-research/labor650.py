"""US-LABOR. Same-edition measurement, full future windows and broadening controls."""
from month437 import archives,urls,Extension,monthly,Path,np,pd,out,hashlib
from turn422 import rolling,metrics,valid
from dating565 import checks,data
from long436 import assets
from opportunity525 import market
groups=["CES1021000001","USCONS","MANEMP","USWTRADE","USTRADE","USFIRE","USGOVT"]
fields=groups+["PAYEMS","UNRATE","AWHMAN","CLAIMSx","INDPRO","CPIAUCSL","GS10","TB3MS","FEDFUNDS","AAA","BAA"]
def prepare():
    pages=archives()
    for name in urls():
        if "rev" not in name:pages[pd.Period(name[:7],"M")]=(Extension(),name,"published")
    sha=pd.read_csv("r437/months.csv").set_index("vintage").sha256
    rows=[]
    for v,meta in sorted(pages.items()):
        f,r=monthly(v,meta,fields)
        assert r["sha256"]==sha.loc[str(v)]
        w=f.reindex(index=[v-j for j in range(1,7)],columns=fields)
        now=w.iloc[0];past=w.iloc[3]
        def growth(k):
            return 100*np.log(now[k]/past[k]) if min(now[k],past[k])>0 else np.nan
        raw=w[groups].iloc[0]-w[groups].iloc[3]
        direction=(1-np.sign(raw))/2
        claims=growth("CLAIMSx")
        assert not np.isfinite(claims) or abs(claims)<700
        rows.append(dict(t=v+1,mode=r["mode"],broad=direction.mean(skipna=False),
            private=direction.drop("USGOVT").mean(skipna=False),prior_claims=past.CLAIMSx,level_claims=now.CLAIMSx,
            housing=growth("USCONS"),jobs=growth("PAYEMS"),industrial=growth("INDPRO"),infl=growth("CPIAUCSL"),
            hours=now.AWHMAN-past.AWHMAN,claims=claims,m=now.FEDFUNDS-past.FEDFUNDS,
            c=now.BAA-now.AAA-past.BAA+past.AAA,slope=now.GS10-now.TB3MS,
            unemployment=w.UNRATE.iloc[:3].mean(skipna=False)-w.UNRATE.iloc[3:].mean(skipna=False),
            **direction.to_dict()))
    a=pd.DataFrame(rows).set_index("t").reindex(pd.period_range("1999-09","2026-11",freq="M"))
    summary=[]
    for label,g in [("all",a),("historical",a[a["mode"]=="historical"]),("published",a[a["mode"]=="published"])]:
        for k in groups+["broad","private"]:
            summary.append(dict(sample=label,field=k,n=g[k].count(),missing=g[k].isna().sum(),
                majority=g[k].gt(.5).sum(),zero=g[k].eq(0).sum(),full=g[k].eq(1).sum()))
    out(pd.DataFrame(summary),"r644/support.csv")
    return a
def assess(a,s,c,target,tag,h=5):
    a=a.assign(y=target,mature=a.index+h)
    z=rolling(a[a.mature<=pd.Period("2026-11")],s,c,["broad"],84,False)
    assert (z["last"]<z.origin).all()
    stats={};eligible=len(z)>=120 and z.origin.dt.year.nunique()>=10
    ok=True
    for power in [2,1]:
        r=metrics(z,power)
        loss=z[["S","C","Sx","Cx"]].sub(z.y,axis=0).abs().pow(power)
        r["zero"]=z.y.abs().pow(power).mean()
        ok=ok and valid(r) and max(r["Sx"],r["Cx"])<r["zero"]
        for name in ["S","C"]:
            delta=loss[name]-loss[name+"x"]
            m=delta.rolling(12).sum().values
            _,i,j=max((m[i]+m[j],i,j) for i in range(11,len(m)-12) for j in range(i+12,len(m)))
            keep=np.ones(len(z),dtype=bool)
            keep[i-11:i+1]=False;keep[j-11:j+1]=False
            for key,obs in [("blocks",keep),("published",z.origin>=pd.Period("2015-02")),
                   *[("phase"+str(v),z.origin.array.asi8%3==v) for v in range(3)]]:
                r[name+key]=delta[obs].sum()/loss.loc[obs,name].sum()
                ok=ok and r[name+key]>0
        if power==2:stats.update(r)
        else:stats.update({"mae_"+k:v for k,v in r.items() if k not in ("first","final","years")})
    result=dict(id=tag,asset=tag,n=len(z),skill=stats["C_gain"],pass_screen=bool(eligible and ok),
                outcome="BLOCKED" if not eligible else "EXPLORATORY" if ok else "REJECTED",**stats)
    return result,z.assign(id=tag)
def stocks(a):
    r=assets()
    daily=market().market_rms.shift(3)
    # Log RMS over four completed quarters of daily changes.
    from get498 import p,zipfile,io
    with zipfile.ZipFile(p) as z:lines=z.read(z.namelist()[0]).decode("latin1").splitlines()
    x=pd.read_csv(io.StringIO("\n".join(lines[4:-2])),index_col=0)
    x.index=pd.to_datetime(x.index.astype(str),format="%Y%m%d")
    d=np.log1p((x["Mkt-RF"]+x.RF)/100)
    aggregate=d.pow(2).groupby(d.index.to_period("M")).agg(["sum","count"]).rolling(12).sum()
    a["market_ret"]=r.market.rolling(12).sum().shift()
    a["market_vol"]=(.5*np.log(aggregate["sum"]/aggregate["count"])).shift()
    for i,labels in [(648,["market","Chips","Banks","Oil","Gold","Util"]),(649,["daily_vol"])]:
        rows=[];forecasts=[]
        for k in labels:
            v=np.log(daily/100) if i==649 else r[k].rolling(3).sum()
            f=a.assign(prior=v.shift())
            summary,z=assess(f,["prior"],["prior","market_ret","market_vol","m","c"],v.shift(-3),k)
            rows.append(summary);forecasts.append(z)
        save(i,rows,forecasts)
def save(i,rows,panels):
    result=pd.DataFrame(rows)
    out(result,f"r{i}/scores.csv")
    out(pd.concat(panels,ignore_index=True),f".local/labor{i}.csv")
    print(i,result[["id","n","S_gain","C_gain","Cblocks","C_ex","outcome"]].round(4).to_string(index=False),flush=True)
def main():
    checks()
    f=prepare()
    sahm=data("SAHMREALTIME")
    f["sahm"]=sahm.shift(1)
    for i,k in [(645,"unemployment"),(646,"jobs"),(647,"sahm")]:
        y=f[k].shift(-5) if i!=647 else (f.sahm.shift(-4)-f.sahm).where(f.sahm.rolling(5).count().shift(-4)==5)
        r,z=assess(f,[k],[k,"industrial","infl","m","c","slope","hours","claims"],y,k,4 if i==647 else 5)
        save(i,[r],[z])
    stocks(f)
    results=[]
    for name,g in [("all",f),("early",f[f["mode"]=="historical"]),("later",f[f["mode"]=="published"])]:
        x=g.dropna(subset=["broad","jobs"])
        results.append(dict(sample=name,n=len(x),corr_jobs=x.broad.corr(x.jobs),rank_jobs=x.broad.rank().corr(x.jobs.rank()),
                  corr_private=x.broad.corr(x.private),opposite=((x.broad-.5)*(x.private-.5)<0).sum(),
                  mean_difference=(x.broad-x.private).abs().mean(),claims_units_low=x.level_claims.min(),
                  claims_units_high=x.level_claims.max()))
    out(pd.DataFrame(results),"r650/overlap.csv")
if __name__=="__main__":main()
