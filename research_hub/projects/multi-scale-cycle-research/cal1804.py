"""Archive the scheduled release calendars only. Do not fetch outcomes or schedule tasks."""
from get1273 import pd,Path,urlopen,hashlib,time
from update import read,put
urls={"chicago":"https://www.chicagofed.org/research/data/nfci/current-data",
      "fed":"https://www.federalreserve.gov/releases/g17/",
      "federal_calendar":"https://www.federalreserve.gov/newsevents/2026-december.htm"}
root=Path(".local/dates1804")
def now():return pd.Timestamp.now(tz="UTC")
release={"credit":"2026-12-16 08:30","production":"2026-12-16 09:15"}
times={k:pd.Timestamp(t,tz="America/New_York") for k,t in release.items()}
def store_calendar():
    root.mkdir(exist_ok=True)
    for name,u in urls.items():
        p=root/(name+".html")
        if p.exists():continue
        if now()>=min(times.values()):raise RuntimeError("Use archived calendars only after the earlier release")
        try:
            with urlopen(u,timeout=45) as f:b=f.read(5000000)
            assert len(b)>5000
            stamp=now()
            assert stamp<min(times.values())
            p.write_bytes(b)
            (root/(name+".utc")).write_text(stamp.isoformat())
            print(name,len(b),flush=True)
            time.sleep(.7)
        except Exception as e:print(name,repr(e),flush=True)
if __name__=="__main__":store_calendar()
