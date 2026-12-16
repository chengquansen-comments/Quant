"""Separate the archived nowcast from the public date using actual GDPNow and real GDP updates."""
from get1386 import root,urlopen,ThreadPoolExecutor
sources={"estimates":"https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDPNOW",
 "nowcast":"https://alfred.stlouisfed.org/series/downloaddata?seid=GDPNOW",
 "gdp":"https://alfred.stlouisfed.org/series/downloaddata?seid=GDPC1",
 "list":"https://alfred.stlouisfed.org/release/downloaddates?rid=386"}
def get(k):
    p=root/k
    if p.exists():return
    try:
        with urlopen(sources[k],timeout=35) as f:b=f.read()
        print(k,len(b),b[:22],flush=True)
        if len(b)>500:p.write_bytes(b)
    except Exception as e:print(k,str(e))
if __name__=="__main__":
    with ThreadPoolExecutor(3) as pool:list(pool.map(get,sources))
