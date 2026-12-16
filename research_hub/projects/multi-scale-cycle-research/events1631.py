"""Read the public Euro-indicator archive feed linked by Eurostat."""
from get1631 import *
import re,html
site="https://ec.europa.eu/eurostat/news/euro-indicators"
def page(i,size=100):
    s=(root/"archive.html").read_text(encoding="utf8")
    url=next(u for u in re.findall('href="([^"]+)"',s) if 'resource_id=atom' in u)
    link=html.unescape(url).split("&p_auth")[0]
    return link.replace("pageNumber=1&",f"pageNumber={i}&").replace("pageSize=11&",f"pageSize={size}&")
def readpage(i):
    dst=root/f"feed{i}.xml"
    try:
        if not dst.exists():
            with urlopen(page(i),timeout=45) as f:data=f.read(7000000)
            if b"<feed" not in data:print(i,data[:60]);return
            dst.write_bytes(data)
            time.sleep(.6)
        data=dst.read_bytes()
        print(i,len(data),data.count(b"<entry"),flush=True)
    except Exception as e:print(i,e,flush=True)
if __name__=="__main__":
    fetch(("archive.html",site))
    for i in range(1,17):
        readpage(i)
        if not (root/f"feed{i}.xml").exists():break
