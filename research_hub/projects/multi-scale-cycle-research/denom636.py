"""BIS accounting decomposition. No predictor can consume a revised cross-sectional panel."""
from bis629 import assemble,dates,zone,pd,np,root,json,hashlib,out,Path,put,re
from get630 import routes
from get622 import url
def nominal(kind):
    x=json.loads((root/f"nominal_{kind}.json").read_bytes())
    assert x["dimension"]["unit"]["category"]["index"]=={"CP_MNAC":0}
    assert kind in x["dimension"]["s_adj"]["category"]["index"]
    cols=x["dimension"]["geo"]["category"]["index"]
    time=x["dimension"]["time"]["category"]["index"]
    v=pd.DataFrame({k:[x["value"].get(str(i*len(time)+time[t]),np.nan) for t in time] for k,i in cols.items()},
        index=pd.PeriodIndex([t.replace("-","") for t in time],freq="Q"))
    assert v.index.is_monotonic_increasing
    return v.rolling(4).sum().reindex(dates)/1000
def total():
    a=pd.read_csv(root/"WS_TC.zip",dtype={"UNIT_TYPE":str})
    valid=(a.TC_BORROWERS=="P")&(a.TC_LENDERS=="A")&(a.VALUATION=="M")&(a.TC_ADJUST=="A")
    d=a.loc[valid]
    time=[k for k in a if re.fullmatch(r"\d{4}-Q[1-4]",k)]
    def return_panel(kind):
        x=d[d.UNIT_TYPE==kind].set_index("BORROWERS_CTY")
        assert x.index.is_unique
        z=x[time].T
        z.index=pd.PeriodIndex(z.index.str.replace("-",""),freq="Q")
        return z.reindex(dates)
    return return_panel("XDC"),return_panel("770"),d[d.UNIT_TYPE=="XDC"].set_index("BORROWERS_CTY")
def panel():
    countries=assemble()
    files={k:u for k,u in routes().items() if k.endswith(".json")}
    files["WS_TC.zip"]=url("WS_TC")
    registry={k:dict(url=u,sha256=hashlib.sha256((root/k).read_bytes()).hexdigest()) for k,u in files.items()}
    p=Path("r630/sources.json")
    if p.exists():assert json.loads(p.read_bytes())==registry
    else:
        p.parent.mkdir(exist_ok=True)
        put(p,registry)
    gdp=nominal("NSA")
    sa=nominal("SCA")
    debt,ratio,meta=total()
    entries=[];comparison=[]
    for k,a in countries.items():
        assert meta.loc[k,"UNIT_MULT"]==9
        a["debt"]=debt[k].where(a.credit.notna())
        a["reported"]=ratio[k].where(a.credit.notna())
        gap=(a.reported-a.credit).abs()
        entries.append(dict(country=k,n=gap.count(),currency=meta.at[k,"UNIT_MEASURE"],above=(gap>.06).sum(),max_gap=gap.max()))
        a["implied"]=100*a.debt/a.credit
        a["official"]=gdp[k]
        for name,s in [("NSA",gdp[k]),("SCA",sa[k])]:
            r=(s/a.implied-1).dropna()
            if r.empty:continue
            comparison.append(dict(country=k,official=name,n=len(r),first=r.index.min(),last=r.index.max(),
               median_pct=100*r.median(),median_abs_pct=100*abs(r).median(),n_above=(abs(r)>.01).sum(),
               max_abs_pct=100*abs(r).max(),peak=abs(r).idxmax()))
        for key in ["debt","credit","implied","official"]:
            a["delta_"+key]=100*np.log(a[key]/a[key].shift(4))
        a["delta_rate"]=a.policy.diff(4)
        assert (a.delta_credit-a.delta_debt+a.delta_implied).abs().max()<1e-8
    out(pd.DataFrame(entries),"r630/join.csv")
    out(pd.DataFrame(comparison),"r631/denominator.csv")
    return countries
def attribution(x):
    rows=[];effects=[];tot=[]
    for k,a in x.items():
        df=a.dropna(subset=["delta_credit","delta_debt","delta_implied"])
        up=df.delta_credit>0
        negative=df.delta_debt<0
        shrink=df.delta_implied<0
        rows.append(dict(country=k,n=len(df),ratio_up=up.sum(),credit_falls=(up&negative).sum(),
                         gdp_falls=(up&shrink).sum(),oppose=(df.delta_credit*df.delta_debt<0).sum()))
        for label in ["implied","official"]:
            for lag in [0,2]:
                v=a[["delta_debt","delta_"+label,"output","price","delta_rate"]].shift(lag)
                v["future"]=a.output.shift(-4)
                v=v.dropna()
                crisis=((v.index-4-lag).year<=2009)&((v.index+4).year>=2008)|((v.index-4-lag).year<=2021)&((v.index+4).year>=2020)
                for sample,g in [("all",v),("exclude",v[~crisis])]:
                    if len(g)<24:continue
                    controls=np.column_stack([np.ones(len(g)),g[["output","price","delta_rate"]].values])
                    var=g[["delta_debt","delta_"+label,"future"]].values
                    residual=var-controls@np.linalg.lstsq(controls,var,rcond=None)[0]
                    n,d,y=residual.T
                    denom=np.std(n-d)*np.std(y)
                    if denom<1e-10:continue
                    numerator=n@y/len(g)/denom
                    denominator=-d@y/len(g)/denom
                    r=np.corrcoef(n-d,y)[0,1]
                    assert abs(numerator+denominator-r)<1e-10
                    effects.append(dict(country=k,zone=zone(k),price=label,delay=lag,sample=sample,n=len(g),
                              overall=r,debt=numerator,denominator=denominator))
    out(pd.DataFrame(rows),"r632/counter.csv")
    a=pd.DataFrame(effects)
    out(a,"r633/parts.csv")
    for (name,h,sample),g in a.groupby(["price","delay","sample"]):
        avg=g.groupby("zone")[["overall","debt","denominator"]].mean()
        s=avg.mean()
        assert abs(s.overall-s.debt-s.denominator)<1e-10
        tot.append(dict(price=name,delay=h,sample=sample,countries=len(g),zones=len(avg),
                 negative=int(g.overall.lt(0).sum()),**s.to_dict()))
    out(pd.DataFrame(tot),"r634/zone.csv")
def pressure(x):
    records=[]
    for k,a in x.items():
        for label,mask in [("income_falls",a.delta_implied.lt(0)),("income_grows",a.delta_implied.ge(0)),
                  ("debt_falls",a.delta_debt.lt(0))]:
            flag=a.delta_credit.gt(0)&mask
            signal=flag&~flag.shift(fill_value=False)&a.delta_credit.shift().notna()
            change=a.burden.shift(-4)-a.burden
            ids=change[signal].dropna().index
            keep=[]
            for q in ids:
                if not keep or q>=keep[-1]+4:keep.append(q)
            v=change.loc[keep]
            records.append(dict(country=k,state=label,n=len(ids),nonoverlap=len(keep),positive=v.gt(0).sum(),
                    median=v.median(),mean=v.mean()))
    out(pd.DataFrame(records),"r635/episodes.csv")
    rows=[]
    for area in ["XM","independent"]:
        use={k:a for k,a in x.items() if (zone(k)=="XM")== (area=="XM")}
        for key in ["policy","delta_rate","burden","delta_credit","delta_debt","delta_implied"]:
            matrix=pd.concat({k:a[key] for k,a in use.items()},axis=1)
            spread=matrix.std(axis=1,ddof=0).dropna()
            rows.append(dict(group=area,key=key,n=len(spread),countries=len(use),median_std=spread.median(),
                             max_std=spread.max()))
    out(pd.DataFrame(rows),"r636/same_policy.csv")
if __name__=="__main__":
    x=panel()
    attribution(x)
    pressure(x)
