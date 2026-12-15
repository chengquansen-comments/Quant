"""Bounded official BIS CSV archives for macro financial-cycle diagnostics."""
import urllib.request,zipfile,io,time
from pathlib import Path
root=Path(".local/bis622")
root.mkdir(exist_ok=True)
names=["WS_CREDIT_GAP","WS_DSR","WS_CBPOL","WS_LONG_CPI"]
def url(code):return "https://data.bis.org/static/bulk/"+code+"_csv_col.zip"
def fetch(code):
    path=root/(code+".zip")
    if path.exists():return
    for j in range(2):
        try:
            with urllib.request.urlopen(url(code),timeout=32) as reply:
                raw=reply.read(30000000)
            z=zipfile.ZipFile(io.BytesIO(raw))
            assert z.testzip() is None
            print(code,len(raw),z.namelist()[:3],flush=True)
            path.write_bytes(raw);return
        except Exception as e:
            print(code,str(e)[:80],flush=True)
            if getattr(e,"code",None) in (403,404,429):return
            time.sleep(1)
if __name__=="__main__":
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as pool:list(pool.map(fetch,names))
