"""Eurostat's public Euro-indicator calendar, using the calendar page's published filter settings."""
from get1630 import *
from urllib.parse import urlencode
def link(y):
    params=dict(theme=0,category=0,keywords="",isEuroindicator="true",authorInclude="",authorExclude="",
          start=f"{y}-01-01T00:00:00+01:00",end=f"{y+1}-01-01T00:00:00+01:00",timeZone="Europe/Luxembourg")
    return "https://ec.europa.eu/eurostat/o/calendars/eventsJson?"+urlencode(params)
def get(y):
    f=root/f"events{y}.json"
    try:
        if not f.exists():
            with urlopen(link(y),timeout=48) as h:b=h.read(8000000)
            assert isinstance(json.loads(b),list)
            f.write_bytes(b)
        a=json.loads(f.read_bytes())
        print(y,len(a),flush=True)
    except Exception as e:print(y,str(e),flush=True)
if __name__=="__main__":
    with ThreadPoolExecutor(2) as pool:list(pool.map(get,[2018,2020,2023,2024,2025,2026]))
