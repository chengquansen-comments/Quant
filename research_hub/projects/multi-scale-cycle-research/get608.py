from pathlib import Path
from urllib.parse import urljoin
import urllib.request,html,re,time,zipfile,io
root=Path(".local/uk608")
root.mkdir(exist_ok=True)
url="https://www.ons.gov.uk/economy/grossdomesticproductgdp/datasets/realtimedatabaseforukgdpabmi"
def fetch(u,path):
    if path.exists():return path.read_bytes()
    for t in range(3):
        try:
            b=urllib.request.urlopen(u,timeout=26).read(12000000)
            if path.suffix==".xlsx":assert zipfile.ZipFile(io.BytesIO(b)).testzip() is None
            if path.suffix==".html":assert b"ABMI" in b
            path.write_bytes(b)
            return b
        except Exception as e:
            print(str(e)[:100],flush=True)
            if getattr(e,"code",0) in (403,404,429):break
            time.sleep(1)
def routes():
    page=fetch(url,root/"index.html")
    if not page:return []
    return [urljoin(url,html.unescape(x)) for x in re.findall('href="([^"]+[.]xlsx[^"]*)"',page.decode())]
if __name__=="__main__":
    print(routes()[:4])
