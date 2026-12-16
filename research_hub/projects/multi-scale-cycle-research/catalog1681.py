"""Audit the official Euro-area publication index; published dates cannot precede the represented month-end."""
from monetary1681 import pd,root,Path,hashlib,index,schedule,out
from update import put,read
def run():
    p=Path("r1681")
    p.mkdir(exist_ok=True)
    q=root/"index.html"
    src=dict(url=index,sha256=hashlib.sha256(q.read_bytes()).hexdigest())
    if (p/"index.json").exists():assert read(p/"index.json")==src
    else:put(p/"index.json",src)
    a=schedule().sort_values("period")
    dt=pd.to_datetime(a.day)
    a["days"]=(dt-pd.PeriodIndex(a.period,freq="M").end_time.normalize()).dt.days
    a["weekend"]=dt.dt.dayofweek.ge(5)
    a["review"]=a.weekend|a.days.lt(0)
    assert a[a.review].period.tolist()==["2001-12","2002-09","2002-10"]
    out(a,p/"calendar.csv")
    b=a[a.review].copy()
    b["sha256"]=b.file.map(lambda n:hashlib.sha256((root/n).read_bytes()).hexdigest())
    out(b,p/"exceptions.csv")
if __name__=="__main__":run()
