"""Archive period and time boundaries are different dimensions."""
from bank1748 import catalog,Path,pd,root,out,site,hashlib
from update import put,read
def run():
    p=Path("r1748");p.mkdir(exist_ok=True)
    x=catalog().sort_values("period")
    d=dict(url=site,sha256=hashlib.sha256((root/"index.html").read_bytes()).hexdigest())
    if (p/"source.json").exists():assert read(p/"source.json")==d
    else:put(p/"source.json",d)
    q=pd.PeriodIndex(x.period,freq="M")
    x.day=pd.to_datetime(x.day)
    x["lag"]=(x.day-q.end_time.normalize()).dt.days
    x["months"]=pd.PeriodIndex(x.day,freq="M").asi8-q.asi8
    assert x.day.is_monotonic_increasing and x.months.isin([1,2]).all()
    out(x,p/"archive.csv")
    print(x.months.value_counts())
if __name__=="__main__":run()
