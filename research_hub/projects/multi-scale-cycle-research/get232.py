from oi39 import csv,io,hashlib,zipfile,urllib,ThreadPoolExecutor,Path
dest=Path(".local/eth232")
def get(day):
    f=dest/(day+".zip")
    try:
        if not f.exists():
            url="https://data.binance.vision/data/futures/um/daily/metrics/ETHUSDT/ETHUSDT-metrics-"+day+".zip"
            with urllib.request.urlopen(url,timeout=14) as r:
                b=r.read(1024*1024)
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                assert len(z.infolist())==1 and z.infolist()[0].file_size<1000000 and z.testzip() is None
            f.write_bytes(b)
        return True
    except Exception as e:
        print(day,str(e)[:60],flush=True)
        return False
if __name__=="__main__":
    dest.mkdir(exist_ok=True)
    dates=[r["day"] for r in csv.DictReader(Path("r39/files.csv").read_text().splitlines())]
    with ThreadPoolExecutor(max_workers=3) as pool:
        ok=list(pool.map(get,dates))
    print(sum(ok),len(dates))
