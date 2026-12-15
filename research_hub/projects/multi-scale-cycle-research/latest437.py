"""Retrieve available regular FRED-MD releases. No replacement with revised August."""
from mdget430 import root,html,re
import urllib.request,time
def urls():
    matches=re.findall('href="([^"]+/2026-[^"]+md.csv[^"]*)"',(root/"fred.html").read_text(encoding="utf8"))
    return {m.split("/")[-1].split("?")[0]:("https://www.stlouisfed.org" if m.startswith("/") else "")+html.unescape(m) for m in matches}
if __name__=="__main__":
    print(list(urls()),flush=True)
    for file,url in urls().items():
        if "rev" in file:continue
        p=root/file
        if p.exists():continue
        for j in range(2):
            try:
                b=urllib.request.urlopen(url,timeout=17).read()
                assert b"sasdate" in b[:24]
                p.write_bytes(b)
                print(file,len(b),flush=True)
                break
            except Exception as e:print(file,str(e)[:60],flush=True);time.sleep(.5)
