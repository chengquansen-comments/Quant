"""Federal Reserve Bank of Atlanta GDPNow original spreadsheet retrieval. Never run workbook macros."""
from pathlib import Path
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile
from io import BytesIO
import hashlib,json
root=Path(".local/atl1386")
base="https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/gdpnow/"
files=["GDPTrackingModelDataAndForecasts.xlsx","GDPNowcastDataReleaseDates.xlsx"]
def obtain(name):
    dest=root/name
    if dest.exists():return
    with urlopen(base+name,timeout=120) as f:
        body=f.read(100000000)
    with ZipFile(BytesIO(body)) as z:
        assert "xl/workbook.xml" in z.namelist()
        assert z.testzip() is None
    lock=Path("r1386/sources.json")
    if lock.exists():assert json.loads(lock.read_bytes())[name]["sha256"]==hashlib.sha256(body).hexdigest()
    dest.write_bytes(body)
    print(name,len(body),flush=True)
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:list(pool.map(obtain,files))
