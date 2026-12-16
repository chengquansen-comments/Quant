"""Discover official quarter links, retain dated fingerprints, no reconstruction from filename alone."""
from get1485 import root,pd,urls,out,hashlib,Path,urlopen,time,ThreadPoolExecutor
from update import read,put
import re
from urllib.parse import urljoin
def catalog():
    p=Path("r1485/sources.json")
    info={k:dict(url=v,sha256=hashlib.sha256((root/k).read_bytes()).hexdigest()) for k,v in urls.items()}
    if p.exists():assert read(p)==info
    else:
        p.parent.mkdir(exist_ok=True)
        put(p,info)
    html=(root/"history.html").read_text(encoding="utf8")
    found=re.findall(r'<dt isoDate="([^"]+)".*?<dd>.*?<div class="title"><a href="([^"]+)"[^>]*>(.*?)</a>',html,re.S)
    rows=[]
    for day,path,title in found:
        m=re.search(r'blss?urvey(\d{4}q[1-4])',path)
        if not m:continue
        e=pd.Period(m[1],freq="Q");t=pd.Timestamp(day)
        kind="pdf" if ".pdf" in path else "html"
        rows.append(dict(period=e+1,economic=e,listed=day,wrong_quarter=t.to_period("Q")!=e+1,
               day_one=t.day==1,kind=kind,url=urljoin(urls["history.html"],path),file=f"{e}.{kind}"))
    d=pd.DataFrame(rows).sort_values("period")
    assert d.period.tolist()==list(pd.period_range("2003Q2","2026Q4",freq="Q"))
    out(d,"r1485/reports.csv")
    panels=[]
    for name in urls:
        if not name.endswith(".csv"):continue
        x=pd.read_csv(root/name)
        assert x.KEY.nunique()==1 and x.KEY.iloc[0]=="BLS."+urls[name].split("/BLS/")[1].split("?")[0]
        assert x.TIME_PERIOD.is_unique and x.OBS_VALUE.notna().all()
        x.index=pd.PeriodIndex(x.TIME_PERIOD.str.replace("-",""),freq="Q")
        panels.append(x.OBS_VALUE.rename(name[:-4]))
    f=pd.concat(panels,axis=1)
    assert f.index.equals(pd.period_range("2003Q1","2026Q4",freq="Q")) and f.abs().max().max()<=100
    a=d.merge(f,left_on="period",right_index=True,how="left",validate="one_to_one")
    a["supply_outlook"]=a.supplyF3-a.supplyB3
    a["demand_outlook"]=a.demandF3-a.demandB3
    out(a[["period","economic","listed","supply_outlook","demand_outlook"]],"r1485/contrast.csv")
    return d,f
def fetch(row,retry=True):
    p=root/row["file"]
    try:
        if not p.exists():
            with urlopen(row["url"],timeout=55) as response:b=response.read(12000000)
            if row["kind"]=="pdf":assert b.startswith(b"%PDF")
            else:assert b"bank lending survey" in b.lower() and b"<html" in b.lower()
            p.write_bytes(b);time.sleep(.8)
        b=p.read_bytes()
        return dict(row,status="ok",sha256=hashlib.sha256(b).hexdigest(),size=len(b))
    except Exception as e:
        code=str(getattr(e,"code",type(e).__name__))
        if code in ["403","429","451"]:raise
        if retry and code in ['URLError','TimeoutError','502','503','504']:
            time.sleep(2);return fetch(row,False)
        return dict(row,status=code,sha256="",size=0)
def run():
    lock=Path("r1486/registry.csv")
    if lock.exists():
        for r in pd.read_csv(lock).to_dict("records"):
            if r["status"]=="ok":assert fetch(r)["sha256"]==r["sha256"]
        return
    d,_=catalog()
    print(d.groupby(["kind","day_one","wrong_quarter"]).size(),flush=True)
    tasks=d.iloc[::-1].to_dict("records");rows=[]
    with ThreadPoolExecutor(3) as pool:
        for j in range(0,len(tasks),9):
            rows.extend(pool.map(fetch,tasks[j:j+9]))
            a=pd.DataFrame(rows)
            out(a,root/"steps.csv")
            print(len(a),a.status.value_counts().to_dict(),flush=True)
            if a.tail(9).status.ne("ok").all():raise ValueError("inspect sustained failures")
    for i,row in enumerate(rows):
        if row["status"]!="ok":rows[i]=fetch(tasks[i])
    out(pd.DataFrame(rows).sort_values("period"),lock)
if __name__=="__main__":run()
