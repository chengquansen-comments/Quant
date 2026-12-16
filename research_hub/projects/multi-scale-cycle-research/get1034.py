"""Download the Philadelphia Fed payroll vintage files, not later substitutes."""
from getspf426 import get,root,re,html,urllib,time
import hashlib
u="https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/employ"
def links():
    a=(root/"employ.html").read_text(encoding="utf8")
    return {x.split("?")[0].split("/")[-1]:"https://www.philadelphiafed.org"+html.unescape(x) for x in re.findall('href="([^"]+xls[^"]*)"',a) if x.startswith('/-/')}
if __name__=="__main__":
    get(u,root/"employ.html")
    for f,address in links().items():
        dest=root/f
        if f.endswith(".xlsx"):get(address,dest)
        elif not dest.exists():
            for url in [address,address.split("?")[0]]:
                try:
                    raw=urllib.request.urlopen(url,timeout=28).read()
                    assert raw.startswith(bytes.fromhex("D0CF11E0"))
                    dest.write_bytes(raw);break
                except Exception as e:print(e,flush=True)
        print(f,hashlib.sha256(dest.read_bytes()).hexdigest() if dest.exists() else "missing",flush=True)
