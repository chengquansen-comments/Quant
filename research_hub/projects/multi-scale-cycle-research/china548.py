"""CN-CLOCK v1.0. Archived sources, no network, Shanghai clock."""
from source18 import connect
from turn422 import out,pd,np,Path,json,hashlib
import html,gzip,base64,re
from functools import lru_cache
base=Path("H:/Quant/data/local/data_center")
names={"CN_TSF_RELEASE_YTD":"tsf","CN_TSF_RELEASE_GOV_BONDS_YTD":"gov","CHINA_PPI_MOM":"ppi",
    "CHINA_PPI_YOY":"yoy","CN_PMI_NEW_ORDERS":"order","CN_PMI_NEW_EXPORT_ORDERS":"export"}
@lru_cache(None)
def content(path):
    raw=gzip.decompress((base/path).read_bytes())
    z=json.loads(raw)
    payload=z["payload"]
    if isinstance(payload,dict):
        b=base64.b64decode(payload["bytes_base64"])
        assert hashlib.sha256(b).hexdigest()==payload["sha256"]
        t=b.decode("utf8",errors="strict")
    else:
        t=payload
    url=z["request"]["source_url"]
    created=re.findall(r'(?i)name\s*=\s*"createDate"\s*content="([^"]+)"',t)
    reported=re.findall(r'(?i)id="shijian">\s*([0-9-]{10}\s+\d\d:\d\d:\d\d)',t)
    times=[pd.Timestamp(v) for v in created+reported]
    body=re.sub(r"\s+","",html.unescape(re.sub("<[^>]*>","",t)))
    return url,body,max(times) if times else pd.NaT,hashlib.sha256(raw).hexdigest()
def fetch():
    d=connect("observations")
    t=d.execute("""select series,observation_time,published_at,value,visibility,unit,raw_ref from observations
        where quality='PASS' and series in (select unnest(?)) order by observation_time,published_at,raw_ref,series""",
        [["HH2027__"+k for k in names]]).df()
    t["item"]=t.series.str.removeprefix("HH2027__").map(names)
    t["month"]=pd.to_datetime(t.observation_time,unit="ms").dt.to_period("M")
    t["date"]=pd.to_datetime(t.published_at,unit="ms",utc=True).dt.tz_convert("Asia/Shanghai").dt.tz_localize(None)
    t["source_timing"]=t.visibility.isin(["SOURCE_EXACT","SOURCE_DATE_ONLY_CONSERVATIVE"])&t.date.notna()
    audit=[]
    for path,g in t[t.source_timing].groupby("raw_ref"):
        url,_,newer,sha=content(path)
        assert g.date.nunique()==1
        pub=g.date.iloc[0]
        last=max(pub,newer) if not pd.isna(newer) else pub
        audit.append(dict(raw_ref=path,url=url,published=pub,source_time=newer,sha256=sha,clock=last,
                    known=last.normalize()+pd.Timedelta(days=3)))
    reg=pd.DataFrame(audit).sort_values(["clock","url"])
    path=Path("r543/registry.csv")
    if path.exists():assert pd.read_csv(path).sha256.tolist()==reg.sha256.tolist()
    out(reg.drop(columns="raw_ref"),path)
    t=t.merge(reg[["raw_ref","clock","known","sha256"]],how="left",on="raw_ref")
    end=t.month.dt.end_time.dt.normalize()
    l=(t.clock.dt.normalize()-end).dt.days
    lo=np.where(t.item.isin(["order","export"]),-7,0)
    t["usable"]=t.source_timing&l.ge(lo)&l.le(45)
    rows=[]
    for k,g in t.groupby("item"):
        rows.append(dict(item=k,n=len(g),months=g.month.nunique(),original_time=g.source_timing.sum(),timely=g.usable.sum(),
                timely_months=g[g.usable].month.nunique(),earliest=g[g.usable].month.min(),latest=g[g.usable].month.max()))
    out(pd.DataFrame(rows),"r543/coverage.csv")
    return t
def amount(value,unit):
    return float(value)*(10000 if unit=="万亿元" else 1)
def parse_credit(doc,month):
    _,s,_,_=content(doc)
    total=re.search(r"社会融资规模增量(?:累计)?为([\d.]+)(万亿元|亿元)，比上年(?:同期)?(多|少)([\d.]+)(万亿元|亿元)",s)
    gov=re.search(r"政府债券净融资(?:为)?([\d.]+)(万亿元|亿元)，同比(多|少)([\d.]+)(万亿元|亿元)",s)
    money=re.search(r"(\d+)月末，广义货币[（(]M2[）)]余额([\d.]+)万亿元[，,]同比增长([\d.]+)%",s)
    if not total or not gov:raise ValueError((month,s[s.find("政府债券净融资"):][:55],s[s.find("社会融资规模增量为"):][:65]))
    def result(m):
        v,u,sign,x,y=m.groups()
        return amount(v,u),amount(x,y)*(1 if sign=="多" else -1)
    tsf,tc=result(total)
    g,gc=result(gov)
    out=dict(tsf=tsf,gov=g,total_yoy=tc,gov_yoy=gc,residual_yoy=tc-gc,residual=tsf-g)
    if money:
        assert int(money[1])==month.month
        assert str(month.year)+"年" in s
        out.update(m2=float(money[2]),m2_yoy=float(money[3]))
    return out
def credit(t):
    x=t[t.usable&t.item.isin(["tsf","gov"])]
    rows=[]
    for (month,name),g in x.groupby(["month","raw_ref"]):
        if not {"tsf","gov"}.issubset(set(g.item)):continue
        d=parse_credit(name,month)
        for key in ["tsf","gov"]:
            value=g.loc[g.item==key,"value"]
            assert value.nunique()==1 and abs(value.iloc[0]-d[key])<1e-6
        rows.append(dict(month=month,known=g.known.max(),source=g.sha256.iloc[0],**d))
    c=pd.DataFrame(rows).sort_values(["known","source"]).drop_duplicates("month").set_index("month")
    c=c.reindex(pd.period_range(c.index.min(),c.index.max(),freq="M"))
    c.index.name="month"
    c["m2_change"]=c.m2_yoy.diff().round(8)
    out(c.dropna(subset=["m2"])[["known","m2","m2_yoy","m2_change","source"]].reset_index(),"r544/money.csv")
    for key in ["tsf","gov","residual"]:
        c[key+"_month"]=c[key].diff().where(c.index.month!=1,c[key])
        c[key+"_first_yoy"]=c[key].diff(12)
    out(c.dropna(subset=["known"]).reset_index(),"r545/credit.csv")
    return c
def remaining(t):
    info=[];frames=[]
    for k in ["order","export","ppi","yoy"]:
        x=t[(t.item==k)&t.source_timing].sort_values(["known","raw_ref"])
        first=x.drop_duplicates("month").set_index("month")
        good=x[x.usable].drop_duplicates("month").set_index("month")
        late=x.drop_duplicates("month",keep="last").set_index("month")
        delta=good.value-late.value.reindex(good.index)
        info.append(dict(item=k,months=len(first),valid=len(good),late_only=len(first)-len(good),changed=delta.abs().gt(1e-8).sum(),
            max_gap=delta.abs().max(),min_lag_days=(good.known.dt.normalize()-good.index.end_time.normalize()).dt.days.min()))
        frames.append(good[["value","known"]].rename(columns={"value":k,"known":k+"_known"}))
    out(pd.DataFrame(info),"r546/backfill.csv")
    return pd.concat(frames,axis=1).sort_index()
def alignment(c,b):
    e=b.join(c[["known","m2_change","residual_yoy"]],how="outer").sort_index()
    e["growth"]=e.order-50
    e=e.rename(columns={"order_known":"growth_known","residual_yoy":"credit","m2_change":"money","ppi":"price","ppi_known":"price_known"})
    e["money_known"]=e["credit_known"]=e.known
    labels=["growth","price","money","credit"]
    j=e[labels].dropna()
    out(j.rename_axis("month").reset_index(),"r547/economic.csv")
    rows=[]
    for m in pd.period_range(e.index.min(),"2026-11",freq="M"):
        r=dict(clock=m)
        for k in labels:
            x=e[(e[k+"_known"]<=m.end_time)&e[k].notna()]
            if not len(x):continue
            t=x.index[-1]
            if (m-t).n>2:continue
            r[k]=float(x.at[t,k])
            r[k+"_month"]=t
            r[k+"_known"]=x.at[t,k+"_known"]
        rows.append(r)
    q=pd.DataFrame(rows).set_index("clock").dropna(subset=labels)
    out(q.reset_index(),"r547/available.csv")
    support=[]
    for k in ["growth","price"]:
        y=e[k].reindex(q.index+1)
        y.index=q.index
        support.append(dict(target=k,n=y.count(),pos=y.gt(0).sum(),neg=y.lt(0).sum(),zero=y.eq(0).sum(),
                   years=y.dropna().index.year.nunique(),outcome="BLOCKED"))
    out(pd.DataFrame(support),"r548/coverage.csv")
if __name__=="__main__":
    t=fetch()
    c=credit(t)
    b=remaining(t)
    alignment(c,b)
