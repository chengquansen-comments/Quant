"""Fetch two self-contained historical FRED-MD archive files from the St Louis Fed."""
from getspf426 import root,html,re
import urllib.request,io,zipfile,time
def routes():
    urls=[html.unescape(x) for x in re.findall('href="([^"]+)"',(root/"fred.html").read_text(encoding="utf8"))]
    return {u.split("?")[0].split("/")[-1]:"https://www.stlouisfed.org"+u for u in urls if "historical" in u.lower() and "fred-md" in u.lower() and ".zip" in u.lower() and "qd" not in u.lower()}
if __name__=="__main__":
    for name,url in routes().items():
        p=root/name
        if p.exists():continue
        for j in range(3):
            try:
                with urllib.request.urlopen(url if j!=1 else url.split("?")[0],timeout=45) as response:
                    b=response.read(80000000)
                z=zipfile.ZipFile(io.BytesIO(b))
                assert z.testzip() is None
                print(len(b),len(z.namelist()),z.namelist()[:3],z.namelist()[-3:],flush=True)
                p.write_bytes(b)
                break
            except Exception as e:print(e,flush=True);time.sleep(1)
