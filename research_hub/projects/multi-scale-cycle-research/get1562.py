"""Download public ECB rates once. Preserve the existing survey and calendaring snapshots."""
from get1522 import Path,urlopen,hashlib
root=Path(".local/spf1562")
links={"history.html":"https://www.ecb.europa.eu/stats/policy_and_exchange_rates/key_ecb_interest_rates/html/index.en.html",
"mro.csv":"https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.MRR_RT.LEV?format=csvdata&startPeriod=2000-01-01&endPeriod=2026-09-30"}
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    for k,url in links.items():
        dst=root/k
        try:
            if not dst.exists():
                with urlopen(url,timeout=25) as f:data=f.read(7000000)
                assert len(data)>8000
                dst.write_bytes(data)
            print(k,dst.stat().st_size,hashlib.sha256(dst.read_bytes()).hexdigest())
        except Exception as e:print(str(e))
