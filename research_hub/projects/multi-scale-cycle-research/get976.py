"""Fetch the daily value-weighted industry archive. The raw archive stays local."""
from get498 import root,urllib,zipfile,io,time
from hashlib import sha256
industry=root/"industries976.zip"
url="https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_daily_CSV.zip"
if __name__=="__main__":
    if not industry.exists():
        for j in range(3):
            try:
                raw=urllib.request.urlopen(url,timeout=45).read()
                z=zipfile.ZipFile(io.BytesIO(raw))
                assert z.testzip() is None and len(z.namelist())==1
                industry.write_bytes(raw)
                break
            except Exception as e:
                print(e,flush=True)
                time.sleep(1+j)
    print(sha256(industry.read_bytes()).hexdigest())
    with zipfile.ZipFile(industry) as z:
        print(z.read(z.namelist()[0])[:1150])
