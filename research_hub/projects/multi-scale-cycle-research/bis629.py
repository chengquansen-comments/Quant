"""Retrospective cross-economy diagnostics. Never use revised BIS series as release snapshots."""
from get622 import names,root,url
from eugdp622 import path,url as growth_url
from turn422 import pd,np,out,Path,json,hashlib
import re
from update import put
dates=pd.period_range("1999Q1","2026Q2",freq="Q")
euro=set("BE DE ES FR IT NL PT AT IE FI LU".split())
def zone(k):return "XM" if k in euro else k
def growth():
    z=json.loads(path.read_bytes())
    assert z["id"]==["freq","unit","s_adj","na_item","geo","time"]
    assert z["size"][:4]==[1]*4
    assert z["dimension"]["unit"]["category"]["index"]=={"CLV_PCH_SM":0}
    assert "SCA" in z["dimension"]["s_adj"]["category"]["index"]
    values=[]
    for code,i in z["dimension"]["geo"]["category"]["index"].items():
        for t,j in z["dimension"]["time"]["category"]["index"].items():
            key=str(i*z["size"][-1]+j)
            if key not in z["value"]:continue
            values.append(dict(code=code if code!="EL" else "GR",q=pd.Period(t.replace("-","")),value=z["value"][key],
                 flag=z.get("status",{}).get(key,"")))
    b=pd.DataFrame(values)
    y=b.pivot(index="q",columns="code",values="value")
    return y.reindex(dates),z["updated"],b
def bis(k):
    monthly=k in names[2:]
    pat=r"^\d{4}-\d\d$" if monthly else r"^\d{4}-Q\d$"
    tags=["FREQ","BORROWERS_CTY","REF_AREA","DSR_BORROWERS","CG_DTYPE","UNIT_MEASURE"]
    a=pd.read_csv(root/(k+".zip"),usecols=lambda c:c in tags or re.fullmatch(pat,c)!=None)
    a=a[a.FREQ.eq("M" if monthly else "Q")].copy()
    if k=="WS_LONG_CPI":a=a[a.UNIT_MEASURE==771]
    if monthly:a=a.rename(columns={"REF_AREA":"BORROWERS_CTY"})
    ids=[c for c in a if c not in tags]
    def get(f):
        b=f.set_index("BORROWERS_CTY")[ids].T
        assert b.columns.is_unique and b.shape[1]>0
        if monthly:
            b.index=pd.PeriodIndex(b.index,freq="M")
            b=b.reindex(dates.asfreq("M"))
            b.index=dates
        else:
            b.index=pd.PeriodIndex(b.index.str.replace("-",""),freq="Q")
            b=b.reindex(dates)
        return b.apply(pd.to_numeric,errors="raise")
    if not monthly:
        field="DSR_BORROWERS" if k=="WS_DSR" else "CG_DTYPE"
        return {key:get(v) for key,v in a.groupby(field)}
    return get(a)
def assemble():
    credit,service,rates,cpi=[bis(k) for k in names]
    gdp,stamp,flags=growth()
    sources={k:dict(url=url(k),sha256=hashlib.sha256((root/(k+".zip")).read_bytes()).hexdigest()) for k in names}
    sources["GDP"]=dict(url=growth_url,as_of=stamp,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    registry=Path("r622/inputs.json")
    if registry.exists():assert json.loads(registry.read_bytes())==sources
    else:
        registry.parent.mkdir(exist_ok=True)
        put(registry,sources)
    rows=[];panels={}
    for k in sorted(set(credit["C"])&set(service["P"])&set(gdp)&set(cpi)):
        if zone(k) not in rates:continue
        a=pd.DataFrame(dict(output=gdp[k],price=cpi[k],policy=rates[zone(k)],burden=service["P"][k],
            credit=credit["A"][k],trend=credit["B"][k],gap=credit["C"][k]))
        complete=a.notna().all(axis=1)
        gap=(a.credit-a.trend-a.gap).abs().max()
        e=flags[(flags.code==k)&flags.q.isin(dates)]
        accepted=complete.sum()>=80
        rows.append(dict(country=k,policy=zone(k),n=complete.sum(),first=a[complete].index.min(),last=a[complete].index.max(),
             flags=e.flag.ne("").sum(),max_gap_mismatch=gap,included=accepted))
        assert pd.isna(gap) or gap<=.16
        if not accepted:continue
        a.loc[~complete,:]=np.nan
        for key,col in [("H","household"),("N","corporate")]:
            a[col]=service[key][k].where(complete) if k in service[key] else np.nan
        panels[k]=a
    out(pd.DataFrame(rows),"r622/coverage.csv")
    assert len(panels)>5
    return panels
def centered(panels):
    # Each currency block contributes one within-block median to the common component.
    combined=pd.concat(panels,names=["country","q"]).reset_index()
    combined["zone"]=combined.country.map(zone)
    med=combined.drop(columns="country").groupby(["q","zone"]).median().groupby(level=0).median()
    return {k:f-med for k,f in panels.items()}
def derive(a):
    b=a.copy()
    for k in ["policy","burden","credit","gap","household","corporate"]:
        b[k+"_year"]=a[k].diff(4)
    return b
def ranks(a):
    raw=a.rank().to_numpy(float,copy=True)
    raw-=raw.mean(axis=0)
    def value(x):
        den=np.linalg.norm(x[:,0])*np.linalg.norm(x[:,1])
        return float(x[:,0]@x[:,1]/den) if den>1e-9 else None
    x=raw[:,:2];u=raw[:,2:]
    return value(x),value(x-u@np.linalg.lstsq(u,x,rcond=None)[0])
def pairs(panels,source,target,h,lag=0):
    rows=[]
    for k,x in panels.items():
        a=derive(x)
        if target=="output":
            y=a.output.shift(-h)
            controls=["output","price","policy_year"]
        else:
            y=a[target].shift(-h)-a[target]
            controls=[target+"_year","output","price"]
        v=pd.DataFrame({"x":a[source].shift(lag),"y":y})
        for col in controls:v[col]=a[col].shift(lag)
        b=v.dropna()
        crisis=((b.index-lag-4).year<=2009)&((b.index+h).year>=2008)|((b.index-lag-4).year<=2021)&((b.index+h).year>=2020)
        for label,g in [("all",b),("excluded",b[~crisis])]:
            if len(g)<24:continue
            rho,partial=ranks(g)
            rows.append(dict(country=k,zone=zone(k),sample=label,source=source,target=target,h=h,delay=lag,
                         n=len(g),rank=rho,partial=partial))
    return rows
def summarize(a):
    values=[]
    for keys,g in a.groupby(["source","target","h","delay","sample"]):
        s=g.partial.dropna()
        currency=g.groupby("zone").partial.median().dropna()
        values.append(dict(zip(["source","target","h","delay","sample"],keys),countries=len(s),zones=len(currency),
                         positive=int((s>0).sum()),median=s.median(),zone_median=currency.median(),zone_positive=(currency>0).sum(),
                         p25=s.quantile(.25),p75=s.quantile(.75)))
    return pd.DataFrame(values)
def main():
    x=assemble()
    rows=[]
    for k,f in x.items():
        g=derive(f)
        for a,b in [("credit_year","burden_year"),("policy_year","burden_year"),("gap","burden_year")]:
            t=g[[a,b]].dropna()
            signs=t[a]*t[b]
            rows.append(dict(country=k,left=a,right=b,n=len(t),same=signs.gt(0).sum(),opposite=signs.lt(0).sum(),
                           zero=signs.eq(0).sum(),rank=t[a].rank().corr(t[b].rank())))
    out(pd.DataFrame(rows),"r623/states.csv")
    a=[("policy_year","burden",h,0) for h in [1,4,8]]
    b=[(s,"output",h,0) for s in ["gap","burden_year"] for h in [4,8]]
    c=[(s,t,4,2) for s,t in [("policy_year","burden"),("gap","output"),("burden_year","output")]]
    d=[("policy_year",k,4,0) for k in ["household","corporate"]]
    for i,combos in [(624,a),(625,b),(626,c),(627,d),(628,a+b+c)]:
        datasets=centered(x) if i==628 else x
        v=pd.DataFrame(sum([pairs(datasets,*case) for case in combos],[]))
        out(v,f"r{i}/countries.csv")
        z=summarize(v)
        out(z,f"r{i}/summary.csv")
        print(i,z[z["sample"]=="all"][["source","target","h","delay","countries","zones","positive","zone_median"]].round(3).to_string(index=False))
if __name__=="__main__":main()
