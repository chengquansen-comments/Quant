from get630 import routes,root
import pandas as pd
from turn422 import out,hashlib
def main():
    rows=[]
    for file,url in routes().items():
        if not file.endswith(".dat"):continue
        p=root/file
        t=pd.read_csv(p)
        rows.append(dict(url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),records=len(t),periods=t.TIME_PERIOD.nunique(),
                       valid_from="VALID_FROM" in t,valid_to="VALID_TO" in t))
    out(pd.DataFrame(rows),"r629/access.csv")
if __name__=="__main__":main()
