"""Record ALFRED real-time updates. Never infer a missing holiday issue from weekday patterns."""
from get1331 import pd,Path,hashlib,urlopen,re,out,ThreadPoolExecutor
from update import put
root=Path(".local/insurance1422")
codes=["ICSA","CCSA"]
def calendar(k):
    f=root/k
    url="https://alfred.stlouisfed.org/series/downloaddata?seid="+k
    if not f.exists():
        with urlopen(url,timeout=40) as h:b=h.read()
        assert b"form_selected_vintage_dates" in b
        f.write_bytes(b)
    s=f.read_text(encoding="utf8")
    raw=re.findall(r'<option value="(\d{4}-\d\d-\d\d)">',s)
    times=[t for t in raw if t<="2026-12-15"]
    assert sorted(set(times))==times and len(times)>300
    print(k,len(times),times[:3],times[-3:])
    return dict(series=k,first=times[0],last=times[-1],n=len(times),url=url,sha256=hashlib.sha256(f.read_bytes()).hexdigest()),times
def run():
    root.mkdir(exist_ok=True)
    if Path("r1422/calendar.csv").exists():raise RuntimeError("pinned calendar exists")
    with ThreadPoolExecutor(2) as pool:result=list(pool.map(calendar,codes))
    out(pd.DataFrame([u for u,v in result]),"r1422/sources.csv")
    out(pd.DataFrame([dict(series=u["series"],day=t) for u,v in result for t in v]),"r1422/calendar.csv")
if __name__=="__main__":run()
