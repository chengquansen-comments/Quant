"""Chicago Fed real-time activity index. Archive in local research cache."""
from pathlib import Path
import urllib.request,json,hashlib,io,time,zipfile
from concurrent.futures import ThreadPoolExecutor
root=Path(".local/chi1230")
provider="https://data.chicagofed.org/cfed-drm-chicago/CFNAI"
def get(pair):
    url,p=pair
    if not p.exists():
        for i in range(2):
            try:
                with urllib.request.urlopen(url,timeout=35) as r:data=r.read(30000000)
                if p.suffix==".xlsx":assert zipfile.ZipFile(io.BytesIO(data)).testzip() is None
                elif p.suffix==".raw":assert "data" in json.loads(data)
                else:assert len(data)>500
                p.write_bytes(data)
                break
            except Exception as e:print(p,e,flush=True);time.sleep(1)
    if p.exists():return p.name,p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest()
def links():
    return {v.split("/")[-1]:v for k,v in json.loads((root/"current.raw").read_bytes())["data"].items()
              if "Realtime" in k or k=="cfnaiDataSeriesCsvCsv"}
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    print(get((provider,root/"current.raw")))
    with ThreadPoolExecutor(2) as pool:
        for f in pool.map(get,[(v,root/k) for k,v in links().items()]):print(f,flush=True)
