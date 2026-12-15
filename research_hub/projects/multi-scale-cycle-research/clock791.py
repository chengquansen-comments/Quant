"""NBS disclosure dates, first prints and provenance including extracted text where raw HTML unavailable."""
from nbs791 import *
import json
def archived():
    from china548 import connect,base
    import gzip,json,base64
    d=connect('observations')
    paths=d.execute("""select distinct raw_ref from observations where series in ('HH2027__CHINA_PPI_MOM','HH2027__CN_PMI_NEW_ORDERS') order by raw_ref""").fetchall()
    cache={}
    for path, in paths:
        z=json.loads(gzip.decompress((base/path).read_bytes()))
        payload=z["payload"]
        if isinstance(payload,dict):
            b=base64.b64decode(payload["bytes_base64"])
            assert hashlib.sha256(b).hexdigest()==payload["sha256"]
        else:b=payload.encode("utf8")
        url=z["request"]["source_url"]
        if url.startswith("https://www.stats.gov.cn/") and b"<title>" in b:
            cache[url]=b
    return cache
def web(row,p):
    raw=json.loads(p.read_bytes())
    assert row["url"]==raw["url"] and clean(raw["title"])==clean(row["title"])
    title=row["title"];k=row["kind"]
    m=re.match(r"^(\d+)年(?:1[—-])?(\d+)月",title)
    year,mo=m.groups()
    month=pd.Period(year+"-"+mo.zfill(2))
    joint=bool(k=="IP" and re.match(r"\d+年1[—-]2月",title))
    day=pd.Timestamp(raw["date"])
    assert day.normalize()==pd.Timestamp(row["posted"])
    data=[[clean(v) for v in line.split("|")] for line in raw["tables"]]
    text=clean(" ".join(raw["body"]))
    fields={};evidence="article"
    if k=="PMI":
        d=[a for a in data if a[0]==year+"年"+mo+"月"]
        x=d[0];y=d[1]
        assert len(x)==7 and (len(y)==9 or (len(y)==8 and month==pd.Period("2022-12")))
        fields.update(dict(zip(["pmi","production","orders","stock","employment","time"],map(numeric,x[1:]))))
        fields.update(dict(zip(["exports","imports","purchases","inputs","factory","finished","backlog","expect"],map(numeric,y[1:]))))
        assert all(0<v<100 for v in fields.values())
        for field,label in [("orders","新订单"),("production","生产")]:
            z=re.search(label+r"指数为(\d+\.\d+)%",text)
            fields[field+"_check"]=bool(z and numeric(z[1])==fields[field])
        evidence="table"
    elif k in ["PPI","CPI"]:
        label="居民消费价格" if k=="CPI" else "工业生产者出厂价格"
        tab=next((a for a in data if label in a[0] and len(a)>=3),None)
        if tab:
            fields["mom"]=numeric(tab[1]);fields["yoy"]=numeric(tab[2]);evidence="table"
        else:
            for field,kind in [("mom","环比"),("yoy","同比")]:
                clause=next((t for t in raw["body"] if "全国"+label in t and kind in t),None)
                assert clause
                clause=clean(clause).split("全国"+label,1)[1].split("。")[0].split("工业生产者购进价格")[0]
                match=re.search(kind+r"(?:均|继续)?(上涨|下降|持平)(\d+(?:\.\d+)?)?",clause)
                assert match
                fields[field]=0. if match[1]=="持平" else float(match[2])*(-1 if match[1]=="下降" else 1)
        fields["text_check"]=close(text,label+r"(?:和购进价格)?同比(?:均|由上月下降0.9%转为)?",fields["yoy"])
    else:
        tab=next((a for a in data if "规模以上工业增加值" in a[0] and len(a)>=3),None)
        value=re.search(r"规模以上工业增加值同比(?:实际)?(增长|下降)(\d+(?:\.\d+)?)%",text)
        if title.startswith(year+"年1—"+mo+"月") and not joint:
            value=re.search("。"+mo+r"月份，规模以上工业增加值同比(?:实际)?(增长|下降)(\d+(?:\.\d+)?)%",text)
        assert value
        fields["yoy"]=float(value[2])*(-1 if value[1]=="下降" else 1)
        fields["text_check"]=bool(tab and abs(numeric(tab[2])-fields["yoy"])<1e-7)
        if tab:evidence="table"
        if not joint:
            match=re.search(r"规模以上工业增加值比上月(增长|下降|持平)(\d+(?:\.\d+)?)?",text)
            assert match
            fields["mom"]=0. if match[1]=="持平" else float(match[2])*(-1 if match[1]=="下降" else 1)
            fields["direct"]=True
    return day,month,joint,fields,evidence
def alternate_url(r):
    if r["name"]=="t20231130_1945018.html":
        return "https://www.stats.gov.cn/xxgk/sjfb/zxfb2020/202311/t20231130_1945022.html"
    return None
def resolve(d,cache):
    p=root/d["name"]
    w=root/"web"/(d["name"]+".json")
    source=p.read_bytes() if p.exists() else b""
    mode="html"
    if b"<title>" not in source and d["url"] in cache:source=cache[d["url"]];mode="archived_html"
    if b"<title>" in source:
        a,f=parse(d,source.decode("utf8"))
        assert a["same_title"] and a["dates"]==1
        body,t,joint=a["body"],a["month"],a["joint"]
        evidence="table"
    else:
        body,t,joint,f,evidence=web(d,w)
        mode="web_extract" if alternate_url(d) is None else "alternate_date_only"
        if mode=="alternate_date_only":assert json.loads(w.read_bytes())["evidence"]==alternate_url(d)
        source=w.read_bytes()
    return body,t,joint,f,mode,evidence,hashlib.sha256(source).hexdigest()
def run():
    cache=archived()
    docs=records()
    assert len(docs)==len(set(r["name"] for r in docs))==234
    rows=[];facts=[]
    for r in docs:
        body,t,joint,f,mode,evidence,sha=resolve(r,cache)
        posted=pd.Timestamp(r["posted"])
        page=pd.Timestamp(datetime.strptime(r["name"][1:9],"%Y%m%d"))
        assert posted==body.normalize()
        effective=max(page,posted,body.normalize())
        eligible=effective+pd.Timedelta(days=3)
        end=t.end_time.normalize()
        late=(effective-end).days
        timely=(-7 if r["kind"]=="PMI" else 0)<=late<=45 and eligible<=cut
        meta=dict(kind=r["kind"],month=t,joint=joint,url=r["url"],page=r["page"],document=alternate_url(r) or r["url"],mode=mode,sha256=sha,
                posted=r["posted"],stamp=body,path_date=page,known=eligible,delay=late,timely=timely,fields=evidence)
        rows.append(meta)
        facts.append(dict(month=t,kind=r["kind"],joint=joint,known=eligible,timely=timely,**f))
    z=pd.DataFrame(rows).sort_values(["kind","month"])
    assert not z.duplicated(["month","kind"]).any()
    if Path("r790/clock.csv").exists():
        frozen=pd.read_csv("r790/clock.csv")
        assert z.sha256.tolist()==frozen.sha256.tolist() and z.url.tolist()==frozen.url.tolist()
    out(z,"r790/clock.csv")
    out(pd.DataFrame(facts).sort_values(["kind","month"]),"r791/facts.csv")
    out(pd.DataFrame([dict(name=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(root.glob("index*.html"))]),"r790/pages.csv")
if __name__=="__main__":run()
