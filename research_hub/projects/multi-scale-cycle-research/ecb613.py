"""Public ECB RTD endpoint. Metadata and vintage coverage, no forecasting yet."""
from get608 import root
import urllib.request,time
import hashlib
from update import put
import pandas as pd
from pathlib import Path
base="https://data-api.ecb.europa.eu/service/data/RTD/"
series={"EA":"Q.S0.S.G_GDPM_TO_C.E","JP":"Q.JP.Y.G_GDPM_TO_C.X","US":"Q.US.Y.G_GDPM_TO_C.U","P":"Q.S0.S.G_GDPM_TO_D.X"}
def path(code):return root/("vintages"+code+".csv")
def acquire():
    for key,code in series.items():
        file=path(key)
        if file.exists():continue
        url=base+code+"?"+("startPeriod=1999-Q1&" if key=="JP" else "")+"includeHistory=true&format=csvdata"
        for attempt in range(2):
            try:
                b=urllib.request.urlopen(url,timeout=32).read(40000000)
                assert b.startswith(b"KEY,") and code.encode() in b
                file.write_bytes(b)
                f=pd.read_csv(file,low_memory=False)
                print(key,len(b),len(f),list(f)[:16],f.TIME_PERIOD.nunique(),flush=True)
                break
            except Exception as e:print(str(e)[:100],flush=True);time.sleep(.5)
if __name__=="__main__":acquire()
