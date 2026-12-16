"""Public Beige Book landing pages, historical catalogue, methodology and research."""
from get1273 import pd,Path,urlopen,hashlib,time
from urllib.error import HTTPError
root=Path(".local/beige1805")
site="https://www.federalreserve.gov/monetarypolicy/"
links={"archive":site+"beige-book-archive.htm","now":site+"publications/beige-book-default.htm",
       "faq":site+"beige-book-faqs.htm","paper":"https://www.federalreserve.gov/econres/feds/files/2026004pap.pdf",
       "minneapolis":"https://www.minneapolisfed.org/region-and-community/regional-economic-indicators/beige-book-archive"}
def fetch(k,url):
    dest=root/k
    if dest.is_file():return hashlib.sha256(dest.read_bytes()).hexdigest()
    try:
        with urlopen(url,timeout=35) as r:data=r.read(18000000)
        if not (b"beige" in data.lower() or data.startswith(b"%PDF")):return "not verified"
        dest.write_bytes(data)
        time.sleep(.9)
        return hashlib.sha256(data).hexdigest()
    except HTTPError as e:return str(e.code)
    except Exception as e:return repr(e)
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    for k,url in links.items():print(k,fetch(k,url),flush=True)
