"""One-shot public Chicago Fed NFCl reference check. Pre-release receipts cannot be backdated."""
from cal1804 import root,urls,hashlib,read,put,pd,Path,now,times,time,urlopen
from concurrent.futures import ThreadPoolExecutor
import json,re
items={"series":"nfciDataSeriesCsvCsv","text":"nfciHeadlineAndBlurbHtml","revisions":"nfciRevisionsTableCsvCsv",
 "context":"manifestJson","parts":"nfciChartSeriesCsvCsv"}
def endpoints():
    s=(root/"chicago.html").read_text(encoding="utf8")
    url=re.search('<fedrelease-provider name="NFCI" endpoint="([^"]+)"',s)[1]
    assert url=="https://data.chicagofed.org/cfed-drm-chicago/NFCI"
    u=json.loads((root/"nfci-base").read_bytes())["data"]
    return {k:u[v] for k,v in items.items()}
def get(key):
    p=root/(key+".pre")
    if p.exists():return
    assert now()<times["credit"]
    u=endpoints()[key]
    assert u.startswith("https://api.data.chicagofed.org/NFCI/")
    try:
        with urlopen(u,timeout=50) as f:b=f.read(12500000)
        stamp=now()
        assert 30<len(b)<12500000 and stamp<times["credit"]
        p.write_bytes(b);(root/(key+".utc")).write_text(stamp.isoformat())
        print(key,len(b),flush=True)
        time.sleep(1)
    except Exception as e:print(key,str(e))
if __name__=="__main__":
    with ThreadPoolExecutor(2) as pool:list(pool.map(get,items))
