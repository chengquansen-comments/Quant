"""Public credit and national account denominator series. Preserve raw outside git."""
from get622 import root,fetch,urllib
from eugdp622 import url
import json
def routes():
    result={}
    for key,code in [("WS_DSR","Q.US.P"),("WS_CREDIT_GAP","Q.US.P.A.C")]:
        result[key+"_history.dat"]=f"https://stats.bis.org/api/v1/data/{key}/{code}?includeHistory=true&format=csv"
    for adj in ("NSA","SCA"):
        result["nominal_"+adj+".json"]=url.replace("CLV_PCH_SM","CP_MNAC").replace("SCA",adj)
    return result
if __name__=="__main__":
    fetch("WS_TC")
    for name,u in routes().items():
        file=root/name
        if file.exists():continue
        b=urllib.request.urlopen(u,timeout=36).read(6000000)
        if name.endswith(".json"):assert len(json.loads(b)["value"])>1000
        else:assert b"TIME_PERIOD" in b[:400]
        file.write_bytes(b)
