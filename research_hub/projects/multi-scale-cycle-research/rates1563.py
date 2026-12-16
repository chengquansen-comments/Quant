"""ECB SPF policy rate assumptions; one policy instrument per survey, including crossing targets."""
from ecb1523 import csv,io,re,files,pd,Path,out,read,put,np,zipfile,root
from get1562 import links,hashlib,root as location
from get1217 import path
def assumptions():
    for k in files[:2]:assert hashlib.sha256((root/k).read_bytes()).hexdigest()==read("r1522/sources.json")[k]["sha256"]
    a,b=[zipfile.ZipFile(root/k) for k in files[:2]]
    t=pd.read_csv(b.open("6_Assumptions.csv"))
    t=t[t.fct_topic.eq("ASSU_ECBPIR") & t.target_period_type.str.startswith("Q_QUARTER")].copy()
    t["h"]=t.target_period_type.str[10].astype(int)
    t.rename(columns=dict(forecaster_id="id",ref_round="period",target_period="target"),inplace=True)
    assert (pd.PeriodIndex(t.period,freq="Q")+t.h.to_numpy()==pd.PeriodIndex(t.target,freq="Q")).all()
    keys=["period","target","h"]
    group=t[t.id=="AGG"][keys+["value"]].rename(columns={"value":"agg"})
    d=t[t.id.str.isnumeric()].copy()
    d["id"]=d.id.astype(int)
    rows=[]
    for q in sorted(d.period.unique()):
        parts=csv.reader(io.StringIO(a.read(q+".csv").decode("latin1").split("ASSUMPTIONS")[-1]))
        next(parts)
        index=[v.strip() for v in next(parts)].index("IR")
        for r in parts:
            if len(r)>index and re.fullmatch(r"\d{4}Q[1-4]",r[0]) and r[index].strip():
                rows.append([q,r[0],int(r[1]),float(r[index])])
    fields=["period","target","id"]
    d=d.merge(pd.DataFrame(rows,columns=fields+["other"]),on=fields,how="outer",validate="one_to_one")
    d["gap"]=(d.value-d.other).abs()
    missing=d[d.gap.isna()]
    assert len(missing)==1667 and missing.value.isna().all()
    assert (pd.PeriodIndex(missing.period,freq="Q")+4==pd.PeriodIndex(missing.target,freq="Q")).all()
    d=d[d.h.notna()].copy()
    d["h"]=d.h.astype(int)
    assert d.gap.notna().all() and d.gap.max()<=.000005001,(len(d),d.gap.isna().sum(),d.gap.max())
    u=d.groupby(keys).agg(n=("id","size"),gap=("gap","max"),mean=("other","mean"),median=("other","median")).reset_index()
    z=group.merge(u,on=keys,validate="one_to_one")
    assert len(z)==len(group)==len(u)==400
    z["instrument"]=np.where(z.period<"2024Q4","MRO","DFR")
    z["offset"]=z["mean"]-z["agg"]
    print(len(d),z.n.min(),z.gap.max(),z.offset.abs().max(),z.offset.abs().gt(.000005001).sum())
    out(z,"r1562/views.csv")
    return z
def official():
    source={k:dict(url=url,sha256=hashlib.sha256((location/k).read_bytes()).hexdigest()) for k,url in links.items()}
    f=Path("r1563/sources.json")
    if f.exists():assert read(f)==source
    else:put(f,source)
    s=(location/"history.html").read_text(encoding="utf8").replace("−","-").replace("&nbsp;","")
    rows=[]
    for raw in re.findall("(?s)<tr[^>]*>(.+?)</tr>",s)[2:]:
        r=re.sub('<[^>]*>',' ',raw).split()
        if len(r[0])==4:year=int(r.pop(0))
        if year<2001:break
        day=pd.to_datetime(str(year)+" "+r[1][:3]+" "+r[0],format="%Y %b %d")
        rows.append([day,float(r[-4]),next((float(k) for k in r[-3:-1] if k!="-"),np.nan)])
    a=pd.DataFrame(rows,columns=["effective","DFR","MRO"]).sort_values("effective").set_index("effective").ffill()
    b=pd.read_csv(location/"mro.csv",parse_dates=["TIME_PERIOD"]).set_index("TIME_PERIOD").OBS_VALUE
    d=a.reindex(pd.date_range(a.index.min(),b.index.max()),method="ffill")
    assert d.MRO.eq(b.reindex(d.index)).all()
    x=pd.read_csv("r1217/map.csv",parse_dates=["effective","decision"]).set_index("effective")
    assert np.allclose(d.DFR.reindex(x.loc["2001":].index),x.loc["2001":].level)
    calendar=pd.read_excel(path,"Press Release Window").date.map(lambda v:pd.to_datetime(v,format="%d/%m/%Y") if isinstance(v,str) else pd.Timestamp(v))
    changes=[]
    for k in a:
        for day,delta in a[k].diff().dropna().items():
            if abs(delta)<1e-8:continue
            if day in x.index:date=x.loc[day,"decision"]
            elif day==pd.Timestamp("2008-10-15"):date=pd.Timestamp("2008-10-08")
            else:
                options=calendar[calendar.between(day-pd.Timedelta(days=7),day)]
                assert len(options)==1,(day,options)
                date=options.iloc[0]
            changes.append([k,date,day,a.loc[day,k],delta])
    c=pd.DataFrame(changes,columns=["instrument","decision","effective","level","delta"])
    out(c,"r1563/changes.csv")
    print(c.groupby("instrument").decision.nunique(),d.shape)
    return d,c
if __name__=="__main__":
    for n in (1562,1563):Path("r"+str(n)).mkdir(exist_ok=True)
    assumptions()
    official()
