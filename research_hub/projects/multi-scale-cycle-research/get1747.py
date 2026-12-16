"""ECB revision-history requests with preserved XML validity times, if provided."""
from get1735 import root,series,base,urlopen,hashlib,time,ThreadPoolExecutor,Path
from xml.etree import ElementTree as ET
folder=Path(".local/eavintage1747")
def request(key,begin="2004-09-06",end="2026-12-15"):
    return base+key+"?includeHistory=true&startPeriod="+begin+"&endPeriod="+end
def fetch(k):
    key,start,end=k
    name=folder/(key+"-"+start+"-"+end+".xml")
    try:
        if not name.exists():
            with urlopen(request(key,start,end),timeout=65) as f:b=f.read(32000000)
            x=ET.fromstring(b)
            assert x.findall(".//{*}Obs")
            name.write_bytes(b)
            time.sleep(1)
        print(name.name,name.stat().st_size,flush=True)
    except Exception as e:print(key,str(e),flush=True)
if __name__=="__main__":
    folder.mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:list(pool.map(fetch,[(series(2,"G_N_A"),"2004-09-06","2004-09-30"),
                (series(2,"G_N_A"),"2025-12-01","2025-12-31"),(series(2,"G_N_A"),"2004-09-06","2026-12-15")]))
