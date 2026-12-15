from get622 import root,urllib,time
import json
url="https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/namq_10_gdp?lang=en&freq=Q&unit=CLV_PCH_SM&s_adj=SCA&na_item=B1GQ"
path=root/"eugdp.json"
if __name__=="__main__" and not path.exists():
    for attempt in range(2):
        try:
            b=urllib.request.urlopen(url,timeout=32).read(6000000)
            g=json.loads(b)
            print(g["size"],g["updated"],g["id"],g["dimension"]["unit"]["category"]["label"])
            assert len(g["value"])>1000
            path.write_bytes(b)
            break
        except Exception as e:
            print(str(e)[:120],flush=True);time.sleep(1)
