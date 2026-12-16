"""Forensic sample: unusual ALFRED dates and the Department of Labor's contemporaneous evidence."""
from claims1422 import root,urlopen,hashlib,pd,Path,out,ThreadPoolExecutor
urls={d:"https://www.dol.gov/newsroom/releases/eta/eta"+d.replace("-","") for d in ["2014-07-17","2017-02-23","2017-03-23","2018-01-11","2018-03-22","2018-11-21"]}
urls["2025-11-20"]="https://www.dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20251509.pdf"
def fetch(d):
    p=root/("dol-"+d+".pdf")
    try:
        if p.exists():return
        with urlopen(urls[d],timeout=30) as f:b=f.read(5000000)
        print(d,len(b),b[:10],flush=True)
        if b.startswith(b"%PDF"):p.write_bytes(b)
        elif b"<html" in b.lower():(root/("dol-"+d+".html")).write_bytes(b)
    except Exception as e:print(d,str(e),flush=True)
if __name__=="__main__":
    with ThreadPoolExecutor(2) as pool:list(pool.map(fetch,urls))
