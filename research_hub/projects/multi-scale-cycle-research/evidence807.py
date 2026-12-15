"""Chinese official reproductions. Only pair first identifiable reports with documented earlier PMI images."""
from mirror804 import listing,root,folder,hashlib,re
from turn422 import out,pd,np,Path
from nbs791 import clean
import json
def parse(k,u):
    t=k[:7]
    stamp=pd.Period(t,freq="M")
    s=(folder/(k+".html")).read_text(encoding="utf8")
    title=re.search('<title>(.*?)</title>',s)[1]
    assert title.startswith(f"{stamp.year}年{stamp.month}月")
    source,date=re.search(r"<span>([^<]*)</span>\s*(20[0-9-]{8})</p>",s).groups()
    assert "统计局" in source
    url_date=pd.Timestamp(u.split("/")[-4]+u.split("/")[-3])
    published=pd.Timestamp(date)
    known=max(url_date,published)+pd.Timedelta(days=3)
    docs=re.findall(r'www.gov.cn/shuju/(\d{4}-\d\d/\d\d)/',s)
    r=dict(key=k,month=t,kind=k[-3:],url=u,source=source,title=title,posted=published,url_date=url_date,known=known,
       attachment=docs[0] if docs else None,sha256=hashlib.sha256((folder/(k+".html")).read_bytes()).hexdigest())
    if k.endswith("PPI"):
        assert "工业生产者出厂价格" in title
        text=clean(s)
        start=text.index("全国工业生产者出厂价格")
        sub=text[start:start+50].split("工业生产者购进价格")[0]
        m=re.search(r"环比(上涨|下降|持平)(\d+(?:\.\d+)?)?",sub)
        assert m
        r["change"]=0. if m[1]=="持平" else (-1 if m[1]=="下降" else 1)*float(m[2])
    return r
def run():
    links=listing()
    ledger=pd.DataFrame([parse(k,u) for k,u in sorted(links.items())])
    assert len(ledger)==92 and ledger.key.is_unique
    out(ledger,"r804/documents.csv")
    prices=pd.read_csv("prints805.csv")
    assert set(prices.month)==set(ledger[ledger.kind=="PMI"].month)
    readings=[]
    for r in prices.itertuples():
        k=r.month+"-PMI"
        page=(folder/(k+".html")).read_text(encoding="utf8")
        ln=re.findall('<img src="(https://app.www.gov.cn/govdata/gov/[^"]*picture_[^"]+)"',page)[r.index]
        p,=list(folder.glob(f"{k}.{r.index}.*"))
        assert "中国采购经理指数运行情况" in page
        readings.append(dict(month=r.month,inputs=r.inputs,factory=r.factory,link=ln,file=p.name,
                    sha256=hashlib.sha256(p.read_bytes()).hexdigest(),source="visual_current_row"))
    out(pd.DataFrame(readings),"r805/observed.csv")
    originals={}
    for a in pd.read_csv("sources806.csv").itertuples():
        p=root/"web"/(a.url.split("/")[-1]+".json")
        d=json.loads(p.read_bytes())
        assert d["url"]==a.url
        t=pd.Period(a.month,freq="M")
        assert d["title"].startswith(f"{t.year}年{t.month}月")
        values=next(x for x in d["tables"] if "工业生产者出厂价格" in x).split("|")
        originals[a.month]=(pd.Timestamp(d["date"]).normalize(),float(values[1].strip()),a.url,hashlib.sha256(p.read_bytes()).hexdigest())
    main=pd.read_csv("r790/clock.csv")
    facts=pd.read_csv("r791/facts.csv")
    compare=[]
    for r in ledger.itertuples():
        z=main[(main.kind==r.kind)&(main.month==r.month)]
        if not len(z):continue
        old=z.iloc[0]
        item=facts.loc[z.index[0]]
        if r.kind=="PMI":
            s=prices[prices.month==r.month].iloc[0]
            assert (s.factory,s.inputs)==(item.factory,item.inputs)
        if r.kind=="PPI":assert abs(r.change-item.mom)<1.e-9
        compare.append(dict(k=r.key,printed=old.posted,mirror=r.posted,original_gate=old.known,alternate_gate=r.known,
                 verified_fields={"PMI":2,"CPI":0,"PPI":1}[r.kind]))
    out(pd.DataFrame(compare),"r806/common.csv")
    for j,row in main[(main.kind=="PPI")&(main.month<"2023-01")].iterrows():
        originals[row.month]=(pd.Timestamp(row.posted),facts.at[j,"mom"],row.url,row.sha256)
    pairs=[]
    for a in prices.itertuples():
        t=a.month
        published=ledger.loc[ledger.key==t+"-PMI","known"].iloc[0]
        copy=ledger[ledger.key==t+"-PPI"]
        q=copy.iloc[0] if len(copy) else None
        if t in originals:
            stamp,y,link,sha=originals[t]
            if q is not None:assert abs(q.change-y)<1e-9,(t,q.change,y)
            status="documented" if stamp>published else "late"
        elif q is not None:
            status="copy_only";stamp=None;y=q.change;link=q.url;sha=q.sha256
        else:
            status="unverified";stamp=y=link=sha=None
        pairs.append(dict(t=t,known=published,announced=stamp,mirror_day=q.posted if q is not None else None,
            status=status,link=link,sha256=sha,days=(stamp-published).days if stamp is not None else None,
            y=y,input=a.inputs,output=a.factory,input_hit=(np.sign(a.inputs-50)==np.sign(y)) if y is not None else None,
            output_hit=(np.sign(a.factory-50)==np.sign(y)) if y is not None else None))
    v=pd.DataFrame(pairs)
    out(v,"r807/clock.csv")
    for k in ["input_hit","output_hit"]:v[k]=v[k].astype("Int64")
    out(v.groupby("status").agg(n=("t","size"),earliest=("t","min"),last=("t","max"),matched=("y","count"),
        input_hits=("input_hit","sum"),output_hits=("output_hit","sum"),median_days=("days","median")).reset_index(),"r807/summary.csv")
if __name__=="__main__":run()
