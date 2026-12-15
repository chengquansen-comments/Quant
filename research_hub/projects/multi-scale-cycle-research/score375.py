"""Offline audit and scoring for the immutable second one-day record only."""
from score274 import (actual,require,path,datetime,timezone,Path,date,sha256,json,csv,io,math,subprocess,sys,MODELS)
PIN="8b6b0094898765835a6bcdfcbcdd1b1de9133136"
TARGET=date(2026,12,16)
def verify():
    def blob(p):
        f="r374/"+p
        b=subprocess.check_output(["git","show",PIN+":./"+f])
        require(Path(f).read_bytes().replace(b"\r\n",b"\n")==b,"payload")
        return b
    receipt=json.loads(blob("receipt.json"))
    b=blob("predictions.csv")
    require(sha256(b).hexdigest()==receipt["sha256_lf"],"digest")
    t=datetime.fromisoformat(receipt["recorded_utc"])
    require(t.tzinfo is not None and t.astimezone(timezone.utc).date()==date(2026,12,15),"recording")
    require(receipt["inputs"]==json.loads(Path("r321/receipt.json").read_bytes())["inputs"],"prior day hashes")
    forecasts={}
    for r in csv.DictReader(io.StringIO(b.decode())):
        k=r["target"]
        require(k not in forecasts and r["observed"]=="2026-12-14" and r["label"]==str(TARGET),"target")
        require(r["training_through"]=="2026-09-30" and int(r["n_train"])==2136,"fit")
        f={m:float(r[m]) for m in MODELS}
        require(all(math.isfinite(v) for v in f.values()),"prediction")
        forecasts[k]=f
    require(set(forecasts)=={"z","q"},"coverage")
    return forecasts
def mature(t):
    require(t.tzinfo is not None and t.astimezone(timezone.utc).date()>TARGET,"PENDING_LABELS")
def score(folder):
    mature(datetime.now(timezone.utc))
    f=verify()
    data=[]
    hashes={}
    for k in ("BTCUSDT","ETHUSDT"):
        p=folder/f"{k}-1m-{TARGET}.zip"
        b=p.read_bytes()
        h,name=Path(str(p)+".CHECKSUM").read_text().split()
        require(name==p.name and sha256(b).hexdigest()==h,"archive")
        hashes[k]=h
        data.append(path(b,p.stem+".csv",TARGET))
    y=actual(*data)
    losses={k:{m:dict(abs=abs(p-y[k]),squared=(p-y[k])**2) for m,p in values.items()} for k,values in f.items()}
    return dict(origins=1,labels=y,losses=losses,forecast=PIN,hashes=hashes)
if __name__=="__main__":
    try:print(json.dumps(score(Path(sys.argv[1]) if len(sys.argv)>1 else Path(".local/hours194")),allow_nan=False))
    except (ValueError,FileNotFoundError) as e:raise SystemExit(str(e))
