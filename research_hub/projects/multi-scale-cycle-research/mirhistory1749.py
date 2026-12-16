"""Retrieve official MIR vintage records from links explicitly given by ECB in the most recent release."""
from mir1748 import root,re,Path,urlopen,hashlib,time,ThreadPoolExecutor
from xml.etree import ElementTree as ET
axes=["firm","home","firm_term","firm_night","house_term","house_night"]
def urls():
    raw=(root/"2026-10.html").read_text(encoding="utf8")
    keys=re.findall(r'href="https://data.ecb.europa.eu/data/datasets/MIR/MIR\.([A-Z0-9\.]+)"',raw)[:6]
    assert len(set(keys))==6
    return {n:"https://data-api.ecb.europa.eu/service/data/MIR/"+k+"?includeHistory=true&startPeriod=2003-01&endPeriod=2026-10" for n,k in zip(axes,keys)}
def get(item):
    n,url=item;p=root/(n+".xml")
    try:
        if not p.exists():
            with urlopen(url,timeout=65) as f:b=f.read(16000000)
            assert ET.fromstring(b).findall(".//{*}Obs")
            p.write_bytes(b);time.sleep(1.3)
        doc=ET.parse(p)
        print(n,len(doc.findall(".//{*}DataSet")),len(doc.findall(".//{*}Obs")),flush=True)
    except Exception as e:print(n,str(e),flush=True)
if __name__=="__main__":
    with ThreadPoolExecutor(2) as pool:list(pool.map(get,urls().items()))
