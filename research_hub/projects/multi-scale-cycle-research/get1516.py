"""ECB press notice coverage. URL dates are retrieval keys only. Verify both visible and metadata dates."""
from report1486 import root,Path,pd,out,urlopen,time,hashlib,ThreadPoolExecutor,re
from datetime import datetime
def check(path,q):
    s=path.read_text(encoding="utf8")
    item=re.search(r'<h1[^>]*class="ecb-pressContentTitle"[^>]*>(.*?)</h1>',s,re.S)
    assert item and "bank lending survey" in item[1].lower()
    time_tag=re.search(r'<meta property="article:published_time"\s+content="([^"]+)"',s)
    date=re.search(r'<div class="ecb-pressContentPubDate">\s*(.*?)\s*</div>',s,re.S)
    content=" ".join(re.sub(r"<[^>]*>"," ",date[1]).split())
    day=pd.Timestamp(time_tag[1][:10])
    parsed=pd.Timestamp(datetime.strptime(content,"%d %B %Y"))
    assert day==parsed and day.to_period("Q")==pd.Period(q)
    block=re.search(r'<div class="embargo">\s*(.*?)\s*</div>',s,re.S)
    if block:
        values=re.findall(r"\d{1,2} [A-Za-z]+ 20\d{2}",block[1])
        assert all(pd.Timestamp(datetime.strptime(v,"%d %B %Y"))==day for v in values)
    assert day.strftime("%B %Y").lower() in item[1].lower() or (day-pd.Timedelta(days=12)).strftime("%B %Y").lower() in item[1].lower()
    return dict(day=day.date(),title_match=True,body_match=True,embargo=bool(block),sha256=hashlib.sha256(path.read_bytes()).hexdigest())
def fetch(row):
    t,url=row
    path=root/url.rsplit("/",1)[1]
    if not path.exists():
        for j in range(2):
            try:
                with urlopen(url,timeout=40) as f:b=f.read(2000000)
                path.write_bytes(b);time.sleep(.65);break
            except Exception as e:
                if getattr(e,"code",0) in [403,429,451]:raise
                if j==1:return dict(period=t,url=url,state=str(getattr(e,"code",type(e).__name__)))
                time.sleep(.8)
    try:return dict(period=t,url=url,state="ok",**check(path,t))
    except Exception as e:return dict(period=t,url=url,state=type(e).__name__)
def run():
    plan=pd.read_csv("notices1516.csv")
    target=Path("r1516/notices.csv")
    if target.exists():
        plan=pd.read_csv(target).query("state=='ok'")[["period","url"]]
    with ThreadPoolExecutor(3) as pool:
        d=pd.DataFrame(pool.map(fetch,zip(plan.period,plan.url)))
    if target.exists():
        a=pd.read_csv(target).query("state=='ok'");assert d.sha256.tolist()==a.sha256.tolist()
    elif d.state.eq("ok").all():out(d,target)
    else:out(d,root/"recheck.csv")
    print(d.state.value_counts())
if __name__=="__main__":run()
