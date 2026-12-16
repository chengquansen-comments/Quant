"""Official ECB pages and survey series. Cache public inputs separately from derived research."""
from get1331 import pd,Path,urlopen,ThreadPoolExecutor,hashlib,time,out
root=Path(".local/eur1485")
home="https://www.ecb.europa.eu/stats/ecb_surveys/bank_lending_survey/html/index.en.html"
endpoint="https://data-api.ecb.europa.eu/service/data/BLS/"
urls={"reports.html":home,"history.html":home.replace("index.en","all-releases.en"),"guide.pdf":"https://www.ecb.europa.eu/stats/pdf/bls_user_guide_202604.en.pdf"}
for k,item in [("supply","ST.S"),("demand","ZZ.D")]:
    for timing in ["B3","F3"]:
        code=f"Q.U2.ALL.O.E.Z.{timing}.{item}.WFNET"
        urls[k+timing+".csv"]=endpoint+code+"?format=csvdata"
def fetch(name):
    dest=root/name
    if dest.exists():return
    try:
        with urlopen(urls[name],timeout=40) as response:data=response.read(10000000)
        if name.endswith("csv"):assert b"OBS_VALUE" in data and b"TIME_PERIOD" in data
        if name.endswith("pdf"):assert data.startswith(b"%PDF")
        if name.endswith("html"):assert b"bank lending survey" in data.lower()
        print(name,len(data),flush=True);dest.write_bytes(data);time.sleep(.6)
    except Exception as e:print(name,str(e),flush=True)
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:list(pool.map(fetch,urls))
