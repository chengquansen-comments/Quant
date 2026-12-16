"""Probe Eurostat's first-publication data, not a backcast of historical flash estimates."""
from get1331 import pd,Path,urlopen,time,hashlib,ThreadPoolExecutor
import json
root=Path(".local/hicp1630")
base="https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
urls={n+".json":base+n+"?lang=en&geo=EA" for n in ["prc_hicp_fpd","prc_hicp_fp","prc_hicp_midx"]}
urls.update({"facts.html":"https://ec.europa.eu/eurostat/cache/metadata/en/prc_hicp_esms.htm",
             "schedule.html":"https://ec.europa.eu/eurostat/web/hicp/information-data",
             "releases.html":"https://ec.europa.eu/eurostat/web/products-euro-indicators",
             "calendar.html":"https://ec.europa.eu/eurostat/web/main/news/euro-indicators/release-calendar"})
def fetch(item):
    k,u=item
    f=root/k
    try:
        if not f.exists():
            with urlopen(u,timeout=36) as r:data=r.read(25000000)
            if k.endswith(".json"):assert "dimension" in json.loads(data)
            else:assert len(data)>5000
            f.write_bytes(data)
        print(k,f.stat().st_size,flush=True)
    except Exception as e:print(k,str(e),flush=True)
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:list(pool.map(fetch,urls.items()))
