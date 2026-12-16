"""Two official presentation orders of the ECB SPF microdata and the accompanying documentation."""
from get1485 import pd,Path,urlopen,hashlib,time,ThreadPoolExecutor,out
import zipfile,io
root=Path(".local/spf1522")
site="https://www.ecb.europa.eu/stats/ecb_surveys/survey_of_professional_forecasters/html/"
files=["SPF_individual_forecasts_by_round.zip","SPF_microdata_by_variable.zip","SPF_dataset_description.pdf"]
urls={n:"https://www.ecb.europa.eu/stats/prices/indic/forecast/shared/files/"+n for n in files}
urls["index.html"]=site+"all_data.en.html"
urls["main.html"]=site+"index.en.html"
def fetch(k):
    dest=root/k
    if dest.exists():return
    try:
        with urlopen(urls[k],timeout=80) as f:b=f.read(80000000)
        if k.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(b)) as z:assert z.testzip() is None
        if k.endswith(".pdf"):assert b.startswith(b"%PDF")
        if k.endswith(".html"):assert b"professional forecasters" in b.lower()
        dest.write_bytes(b)
        print(k,len(b),flush=True)
    except Exception as e:print(k,repr(e))
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:list(pool.map(fetch,urls))
