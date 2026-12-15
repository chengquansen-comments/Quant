"""CN-NBS-HISTORY 1.0. Use the month's own table. Never attribute a recalled row to the original date."""
from get790 import root,extract,Path,csv,re,hashlib
from turn422 import out,pd,np
import html
from datetime import datetime,timedelta
cut=pd.Timestamp("2026-12-16")
def clean(s):
    s=re.sub(r"(?is)<(script|style)\b.*?</\1>|<!--.*?-->","",s)
    return re.sub(r"\s+","",html.unescape(re.sub("<[^>]*>","",s))).replace("％","%").replace("−","-")
def tables(s):
    result=[]
    for a in re.findall(r"(?is)<table\b.*?</table>",s):
        table=[[clean(item) for item in re.findall(r"(?is)<t[dh]\b.*?>(.*?)</t[dh]>",row)]
               for row in re.findall(r"(?is)<tr\b.*?</tr>",a)]
        if table and table not in result:result.append(table)
    return result
def numeric(t):
    v=t.replace("%","")
    if not re.fullmatch(r"-?\d+(?:\.\d+)?",v):raise ValueError(v)
    return float(v)
def parse(row,source=None):
    name=row["name"]
    k=row["kind"]
    s=(root/name).read_text(encoding="utf8") if source is None else source
    title=clean(re.search("<title>(.*?)</title>",s,re.S)[1]).split("-国家统计局")[0]
    year,mo=re.match(r"^(\d+)年(?:1[—-])?(\d+)月",row["title"]).groups()
    month=pd.Period(year+"-"+mo.zfill(2))
    joint=bool(k=="IP" and re.match(r"\d+年1[—-]2月",title))
    stamps=set(re.findall(r"\d{4}/\d{2}/\d{2}\s+\d\d:\d\d",s))
    posted=pd.Timestamp(row["posted"])
    path=pd.Timestamp(datetime.strptime(name[1:9],"%Y%m%d"))
    stamp=max(pd.Timestamp(t) for t in stamps)
    end=month.end_time.normalize()
    known=max(posted,path,stamp).normalize()+timedelta(days=3)
    usable=(end-timedelta(days=7) if k=="PMI" else end)<=max(posted,stamp)<=end+timedelta(days=45)
    item=dict(kind=k,month=month,joint=joint,link=row["url"],file=name,page=row["page"],
       sha256=hashlib.sha256(s.encode("utf8")).hexdigest(),posted=row["posted"],body=stamp,
       page_date=path,known=known,dates=len(stamps),same_title=title==clean(row["title"]),
       timely=bool(usable and known<=end+timedelta(days=48) and known<=cut))
    fields={}
    body=clean(s)
    t=tables(s)
    if k=="PMI":
        for table in t[:2]:
            data=table[-1]
            observed=re.fullmatch(r"(\d+)年(\d+)月",data[0])
            assert observed and int(observed[2])==month.month and int(observed[1])==month.year,data
            if len(data)==7:
                assert "新订单" in str(table[:4])
                fields.update(dict(zip(["pmi","production","orders","stock","employment","time"],map(numeric,data[1:]))))
            elif len(data)==9:
                assert "出厂价格" in str(table[:4]) and "产成品" in str(table[:4])
                fields.update(dict(zip(["exports","imports","purchases","inputs","factory","finished","backlog","expect"],map(numeric,data[1:]))))
        assert len(fields)==14 and all(0<v<100 for v in fields.values())
        for key,label in [("orders","新订单"),("production","生产")]:
            m=re.search(label+r"指数为(\d+\.\d+)%",body)
            fields[key+"_check"]=bool(m and numeric(m[1])==fields[key])
    elif k in ["PPI","CPI"]:
        label="居民消费价格" if k=="CPI" else "工业生产者出厂价格"
        first=next(a for a in t[0] if a and label in a[0] and len(a)>=3)
        header="".join(t[0][0])
        assert header.find("环比")>=0 and header.find("环比")<header.find("同比"),header
        fields=dict(mom=numeric(first[1]),yoy=numeric(first[2]))
        pattern=label+r"(?:指数)?(?:（CPI）)?同比(?:上涨|下降|持平)"
        pos=re.search(pattern,body)
        fields["text_check"]=bool(pos and close(body[pos.start():pos.start()+50],"同比",fields["yoy"]))
        if not fields["text_check"]:
            fields["text_check"]=close(body,"出厂价格(?:和购进价格)?同比(?:均|由上月下降0.9%转为)?",fields["yoy"])
    else:
        first=next(a for a in t[0] if a and "规模以上工业增加值" in a[0] and len(a)>=3)
        fields["yoy"]=numeric(first[2])
        fields["text_check"]=close(body,"同比(?:实际)?",fields["yoy"])
        if not joint:
            a=next(a for a in t if "环比" in str(a[:2]) and "月份" in str(a[:2]))
            assert a[-1][-2]==str(month.month)+"月",a[-1]
            fields["mom"]=numeric(a[-1][-1])
            fields["direct"]=close(body,"比上月",fields["mom"])
    return item,fields
def close(s,what,v):
    return bool(re.search(what+r"(?:上涨|增长)"+re.escape(str(v))+r"0*%",s) if v>0 else
      re.search(what+r"(?:下降|降低)"+re.escape(str(-v))+r"0*%",s) if v<0 else re.search(what+r"(?:持平|增长0\.0+%)",s))
def records():
    return [dict(zip(["name","url","posted","title","kind"],r),page=p.name)
       for p in sorted(root.glob("index*.html")) for r in extract(p.read_text(encoding="utf8"))]
