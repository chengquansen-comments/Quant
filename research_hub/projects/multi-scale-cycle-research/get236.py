from pathlib import Path
import urllib.request
url="https://www.cboe.com/us/options/market_statistics/historical_data/download/class/?reportType=volume&volumeType=sum&volumeAggType=daily&symbolType=underlying&symbol={}&startDate=2016-10-13&endDate=2026-10-14&exchanges=CBOE&exchanges=BATS&exchanges=C2&exchanges=EDGX"
if __name__=="__main__":
    for k in ["SOXX","QQQ"]:
        p=Path(".local/"+k+"236.csv")
        if not p.exists():
            with urllib.request.urlopen(url.format(k),timeout=90) as r:
                b=r.read()
            assert b.startswith(b"Trade Date,Underlying,Product Type,Exchange,Volume")
            p.write_bytes(b)
        print(k,p.stat().st_size,flush=True)
