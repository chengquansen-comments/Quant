"""US-HOUSING 1.1. Separate interest rate transmission and survey horizons."""
from housing710 import readstarts,pd,np,out,rolling,metrics,valid,corr,evaluate,save,survey,sources,root,files
from dating565 import data,checks
from get711 import check,path
from expect429 import registry
def loans():
    check()
    checks()
    x=pd.read_csv(path,index_col=0,parse_dates=[0]).MORTGAGE30US
    assert x.index.is_unique and x.index.is_monotonic_increasing
    grouped=x.groupby(x.index.to_period("M"))
    rates=grouped.mean().where(grouped.count()>=3).loc[:"2026-10"]
    assert rates.index.equals(pd.period_range("1971-04","2026-10",freq="M"))
    r=pd.DataFrame(dict(mort=rates,gs=data("GS10"),ff=data("FEDFUNDS"))).reindex(rates.index)
    a=r.diff(3).round(9)
    breakmonth=pd.Period("2022-11")
    a.loc[breakmonth:breakmonth+3,"mort"]=np.nan
    a.index=a.index+1
    rows=[]
    for period,g in [("all",a),("survey",a.loc[:"2022-11"]),("applications",a.loc["2023-04":])]:
        for k in ["ff","gs"]:
            z=g.dropna()
            for sign in ["all","up","down","flat"]:
                f=z if sign=="all" else z[np.sign(z[k])==dict(up=1,down=-1,flat=0)[sign]]
                v=f.mort*f[k]
                rows.append(dict(period=period,key=k,sign=sign,n=len(f),same=(v>0).sum(),opposite=(v<0).sum(),
                          zero=(v==0).sum(),spread_median=(f.mort-f[k]).median(),
                          loan_up=(f.mort>0).sum(),loan_down=(f.mort<0).sum(),
                          corr=f[k].corr(f.mort) if f[k].nunique()>1 else None))
    out(pd.DataFrame(rows),"r711/directions.csv")
    return a
def conditions(d):
    rows=[]
    for h in [0,4,7]:
        s=d.assign(y=d.H.shift(-h)).dropna(subset=["mort","H","gs","ff","y"])
        for group,v in [("all",s),("pre",s[s.index.year<2000]),("post",s[s.index.year>=2000]),
                 ("old",s[s.index<=pd.Period("2022-11")]),("new",s[s.index>pd.Period("2022-11")]),
                 ("ex",s[(((s.index+h).year<2008)|(s.index.year>2009))&(((s.index+h).year<2020)|(s.index.year>2021))])]:
            t=v[["mort","y","gs","ff"]+(["H"] if h else [])]
            rows.append(dict(h=h,group=group,n=len(t),raw=corr(t,0),partial=corr(t,1)))
    out(pd.DataFrame(rows),"r712/conditions.csv")
def test(f,s,c,add,name,month):
    z=rolling(f[f.mature<=pd.Period("2026-11")],s,c,add,84,False)
    assert (z["last"]<z.origin).all()
    ok=True;stats={}
    for power in (2,1):
        r=metrics(z,power)
        r["zero"]=z.y.abs().pow(power).mean()
        ok &= valid(r) and max(r["Cx"],r["Sx"])<r["zero"]
        if power==2:ok &= min(r["S_gain"],r["C_gain"])>=.01
        for k in ["S","C"]:
            loss=z[k].sub(z.y).abs().pow(power)
            dif=loss-z[k+"x"].sub(z.y).abs().pow(power)
            for label,p in [("early",z.origin.dt.year<2000),("late",z.origin.dt.year>=2000),
               ("old",z.origin<=pd.Period("2022-11")),("new",z.origin>pd.Period("2022-11")),
               *[("phase"+str(j),z.origin.array.asi8%3==j) for j in range(3)]]:
                r[k+label]=dif[p].sum()/loss[p].sum()
                if label!="new" and (label!="old" or month):ok &= r[k+label]>0
        if power==2:stats.update(r)
        else:stats.update({"mae_"+k:v for k,v in r.items() if k not in ("first","final","years")})
    enough=len(z)>=120 and stats["years"]>=10
    return dict(id=name,asset="housing",n=len(z),skill=stats["C_gain"],pass_screen=bool(enough and ok),
          outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",**stats),z.assign(id=name)
def months(H):
    a=loans().join(H)
    conditions(a)
    tests=[]
    for h in [4,7]:
        f=a.assign(y=a.H.shift(-h),mature=a.index+h)
        tests.append(test(f,["H"],["H","ff","gs"],["mort"],"delay"+str(h),True))
    save(713,tests)
    raw=pd.read_excel(root/list(files)[0],index_col=0)
    raw.index=pd.PeriodIndex(raw.index.str.replace(":","-"),freq="M")
    assert len(raw.columns)==len(H)
    raw.columns=H.index
    rows=[]
    for t in H.index:
        a=raw[t].reindex([t-1,t-2,t-3,t-13,t-14,t-15])
        rows.append(100*np.log(a.iloc[:3].sum()/a.iloc[3:].sum()) if a.gt(0).all() else np.nan)
    f=pd.DataFrame(dict(H=H,annual=rows,before=H.shift(3),y=H.shift(-7),mature=H.index+7))
    save(714,[test(f,["H"],["H","annual"],["before"],"lag",False)])
def quarters(H):
    a=survey()
    a["H"]=H.reindex(a.index.asfreq("M")).values
    for k,sheet in [("g","RGDP"),("p","PGDP")]:
        z=pd.read_excel(registry()[0],sheet_name=sheet)
        z.index=pd.PeriodIndex.from_fields(year=z.YEAR,quarter=z.QUARTER,freq="Q")
        a[k+"rev2"]=a[k+"then"]-z.iloc[:,5].shift()
    for i in [715,716]:
        tests=[]
        for k in ["g","p"]:
            f=a.assign(y=a[k+"first"].shift(-2),mature=a.index+3,extra=a[k+"then"])
            s=[k+"known",k+"then"]
            if i==716:
                f["gap"]=f.extra-f[k+"next"]
                f.extra=f.gap.lt(0).astype(float).where(f.gap.notna())
                dy=f.y-f[k+"first"].shift(-1)
                f.y=dy.lt(0).astype(float).where(dy.notna())
                s=[k+"known","gap"]
            c=s+[k+"now",k+"rev2","g","p"]
            tests.append(evaluate(f,s,c,["H"],k,i-8))
        save(i,tests)
def impacts():
    rows=[];top=[]
    for i in (707,715):
        f=pd.read_csv(f"r{i}/predictions.csv")
        for k,z in f.groupby("id"):
            origin=pd.PeriodIndex(z.origin,freq="Q")
            mature=pd.PeriodIndex(z.mature,freq="Q")
            for b in ["S","C"]:
                loss=(z.y-z[b])**2
                delta=loss-(z.y-z[b+"x"])**2
                biggest=delta.abs().nlargest(2).index
                for j in biggest:top.append(dict(i=i,axis=k,b=b,origin=z.loc[j,"origin"],gain=delta.loc[j]))
                for key,p in [("all",origin.year>=1900),("early",origin.year<2000),("late",origin.year>=2000),
                       ("ex_top",~z.index.isin(biggest)),("ex",((mature.year<2008)|(origin.year>2009))&((mature.year<2020)|(origin.year>2021)))]:
                    rows.append(dict(i=i,axis=k,b=b,group=key,n=p.sum(),gain=delta[p].sum()/loss[p].sum()))
    out(pd.DataFrame(rows),"r717/period.csv")
    out(pd.DataFrame(top),"r717/influence.csv")
if __name__=="__main__":
    H=readstarts()
    months(H)
    quarters(H)
    impacts()
