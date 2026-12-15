"""Philadelphia Fed SPF official quarterly archives and RTDSM first releases."""
from pathlib import Path
import urllib.request,html,io,re,zipfile,time
root=Path(".local/spf426")
root.mkdir(exist_ok=True)
def get(link,path):
    if path.exists():return path.read_bytes()
    for i in range(3):
        try:
            url=link.split("?")[0] if i==1 else link
            b=urllib.request.urlopen(url,timeout=28).read()
            if path.suffix==".xlsx":assert zipfile.ZipFile(io.BytesIO(b)).testzip() is None
            else:assert b'href=' in b
            path.write_bytes(b)
            return b
        except Exception as e:print(path,type(e).__name__,flush=True);time.sleep(.7)
if __name__=="__main__":
    host="https://www.philadelphiafed.org"
    for k in ["real-time-data-research/median-forecasts","real-time-data-research/p","rgdp","pgdp"]:
        name=k.split("/")[-1]
        b=get(host+"/surveys-and-data/"+k,root/(name+".html"))
        if not b:continue
        urls=[html.unescape(x) for x in re.findall('href="([^"]+xlsx[^"]*)"',b.decode())]
        print(name,[x.split("?")[0].split("/")[-1] for x in urls][:18],flush=True)
        for x in urls:
            file=x.split("?")[0].split("/")[-1]
            if not re.search("median_growth|mediangrowth|p_first_second_third",file,re.I):continue
            get(host+x if x.startswith("/") else x,root/file)
