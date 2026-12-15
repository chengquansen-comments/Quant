"""Public nominal and inflation-indexed research curves, immutable local copies."""
from pathlib import Path
from urllib.request import urlopen
import time
links={"nominal":"https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv",
       "tips":"https://www.federalreserve.gov/data/yield-curve-tables/feds200805.csv"}
def path(k):return Path(f".local/{k}492.csv")
if __name__=="__main__":
    for k,u in links.items():
        if path(k).exists():continue
        for j in range(3):
            try:
                with urlopen(u,timeout=36) as response:b=response.read(60000000)
                assert b.count(b"\n")>1000 and b"Date," in b[:10000]
                path(k).write_bytes(b)
                print(k,len(b),b[:100],b.splitlines()[-1][:75],flush=True)
                break
            except Exception as e:print(k,str(e)[:120],flush=True);time.sleep(.8)
