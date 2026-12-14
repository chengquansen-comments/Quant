"""R160. Independent, fixed R30 forecasts scored on Bitstamp USD next-day ranges."""
from pathlib import Path
from datetime import date
from hashlib import sha256
import json, csv, subprocess
import numpy as np
from review30 import DAY,FIRST,LAST,compare

LOCK = "6fdfdbfa6bbc3376728378ba60da09d46d644d42"


def check_frozen():
    for name in ("freeze160.md","review30.py","r30/independent.json","r95/sources.csv",
                 "r95/btcusd.json","r95/ethusd.json","venue95.py","validate30.py"):
        blob = subprocess.check_output(["git","show",LOCK+":./"+name])
        assert blob.replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")


def bitstamp(pair):
    hashes = {}
    bars = {}
    overlap = 0
    for end in (1580255999,1665791999,1751327999,1792627199):
        p = Path(".local",pair+"95"+("" if end==1751327999 else "-"+str(end))+".json")
        raw = p.read_bytes()
        hashes[p.name] = sha256(raw).hexdigest()
        data = json.loads(raw)["data"]
        assert data["pair"].lower().replace("/","")==pair
        seen = set()
        for bar in data["ohlc"]:
            ts = int(bar["timestamp"])
            assert ts%86400==0 and ts+86399<=end and ts not in seen
            seen.add(ts)
            d = date(1970,1,1)+DAY*(ts//86400)
            values = tuple(float(bar[k]) for k in ("open","close","volume","low","high"))
            o,c,v,l,h = values
            assert v>0 and h>=o>=l>0 and h>=c>=l
            if d in bars:
                assert values==bars[d]
                overlap+=1
            bars[d] = values
    # The historical R95 control digest is for normalized close, volume, low and high.
    # The original binary chunks do not have individual hashes in the frozen source.
    digest = sha256(b"timestamp,close,volume,low,high\n")
    for d,(_,c,v,l,h) in sorted(bars.items()):
        digest.update(f"{d},{c},{v},{l},{h}\n".encode())
    expected = json.loads(Path("r95",pair+".json").read_bytes())
    assert digest.hexdigest()==expected["sha256"]
    assert overlap==542 and len(bars)==(max(bars)-min(bars)).days+1
    assert max(bars)==LAST+DAY
    return bars,dict(chunks=hashes,overlap=overlap,days=len(bars),sha256=digest.hexdigest())


def replay(key):
    ref = json.loads(Path("r30/independent.json").read_bytes())[key]
    assert ref["status"]=="HISTORICAL_PREDICTIVE"
    assert all(max(effects.values())<0 for effects in ref["shifts"].values())
    p = Path(".local","review30-"+key+".csv")
    with p.open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    dates = [date.fromisoformat(r["day"]) for r in rows]
    assert dates==[FIRST+i*DAY for i in range(1024)] and dates[-1]==LAST
    weekend = np.array([(d+DAY).weekday()>=5 for d in dates])
    assert np.array_equal(weekend,[int(float(r["weekend"])) for r in rows])
    years = np.array([d.year for d in dates])
    y0 = np.array([float(r["y"]) for r in rows])
    preds = {k:np.array([float(r[k]) for r in rows]) for k in ref["mse"]}
    for k,v in preds.items():
        assert abs(np.mean((v-y0)**2)-ref["mse"][k])<1e-14
    bars,audit = bitstamp(key[:3].lower()+"usd")
    if not all(d+DAY in bars and bars[d+DAY][4]>bars[d+DAY][3]>0 for d in dates):
        return dict(status="BLOCKED",n=len(dates),audit=audit)
    y = np.array([np.log(np.log(bars[d+DAY][4]/bars[d+DAY][3])) for d in dates])
    with Path(".local/review160-"+key+".csv").open("w",encoding="utf8",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        keys = ["C","X","HAR","Hplus"]
        w.writerow(["day","y",*keys])
        w.writerows(zip(dates,y,*(preds[k] for k in keys)))
    loss = {k:(v-y)**2 for k,v in preds.items()}
    mse = {k:float(v.mean()) for k,v in loss.items()}
    tests = {}
    for k,x in [("C","X"),("HAR","Hplus")]:
        t = compare(loss[k],loss[x],years,weekend)
        t["beaten_by"] = [name for name in mse if name not in ("X","Hplus") and mse[name]<=mse[x]]
        t["passed"] = bool(t["skill"]>=.01 and min(t["years"].values())>0 and
                           min(t["min_year"],t["omit_two"])>0 and min(t["weekday"],t["weekend"])>=-.01 and
                           all(b["adjusted"]<=.05 for b in t["bootstrap"].values()) and not t["beaten_by"])
        tests[k] = t
    status = "HISTORICAL_TRANSFER_ONLY" if all(t["passed"] for t in tests.values()) else "REJECTED"
    if min(weekend.sum(),(~weekend).sum())<150:
        status = "BLOCKED"
    return dict(freeze=LOCK,status=status,n=len(dates),weekend_n=int(weekend.sum()),tests=tests,mse=mse,
                audit=audit,forecast_sha256=sha256(p.read_bytes()).hexdigest(),
                method="Independent Agent, fixed R30 predictions, raw USD candles and explicit circular blocks")


if __name__=="__main__":
    check_frozen()
    result = {key:replay(key) for key in ("BTCUSDT","ETHUSDT")}
    Path("r160").mkdir(exist_ok=True)
    Path("r160/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    for k,v in result.items():
        print(k,v["status"],v["tests"])
