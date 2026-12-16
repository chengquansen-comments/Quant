"""ECB estimated euro-area sovereign spot curves. Measurement dates fixed through 2026-12-15."""
from get1331 import pd,Path,hashlib,urlopen,ThreadPoolExecutor,time,io
root=Path(".local/curve1735")
base="https://data-api.ecb.europa.eu/service/data/YC/"
about="https://www.ecb.europa.eu/stats/financial_markets_and_interest_rates/euro_area_yield_curves/html/index.en.html"
def series(t,q):return "B.U2.EUR.4F."+q+".SV_C_YM.SR_"+str(t)+"Y"
def source(k):return base+k+"?format=csvdata&startPeriod=2004-09-06&endPeriod=2026-12-15"
def fetch(k):
    dest=root/(k+".csv" if k!="definition" else "definition.html")
    try:
        if not dest.exists():
            with urlopen(about if k=="definition" else source(k),timeout=60) as f:data=f.read(9000000)
            if k=="definition":assert b"yield curve" in data.lower()
            else:
                t=pd.read_csv(io.BytesIO(data),usecols=["KEY","TIME_PERIOD","OBS_VALUE"])
                assert t.KEY.eq("YC."+k).all() and t.TIME_PERIOD.is_unique and len(t)>4000
            dest.write_bytes(data)
            time.sleep(.9)
        print(k,dest.stat().st_size,flush=True)
    except Exception as e:print(k,str(e),flush=True)
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:list(pool.map(fetch,["definition"]+[series(t,q) for q in ["G_N_A","G_N_C"] for t in [2,10,5,1]]))
