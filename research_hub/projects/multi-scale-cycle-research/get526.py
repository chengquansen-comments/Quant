"""Bounded public monthly AAA/BAA history for retrospective falsification."""
from pathlib import Path
import urllib.request,time
def url(k):return "https://fred.stlouisfed.org/graph/fredgraph.csv?id="+k
def cache(k):return Path(".local",k+"526.csv")
if __name__=="__main__":
    for k in ["AAA","BAA"]:
        if cache(k).exists():continue
        for i in range(3):
            try:
                b=urllib.request.urlopen(url(k),timeout=27).read()
                assert b.startswith(("observation_date,"+k).encode())
                cache(k).write_bytes(b)
                print(k,len(b),b[:46],b[-44:],flush=True)
                break
            except Exception as e:print(k,e);time.sleep(1)
