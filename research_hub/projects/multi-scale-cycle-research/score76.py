"""Manual offline evaluation for one immutable research batch. No clocks trigger jobs."""
import csv,hashlib,io,json,math,subprocess,sys,zipfile
from pathlib import Path
from datetime import date,datetime,timedelta,timezone
from collections import defaultdict

COMMIT="63f6a74649f7a49d82e0ee7188e80407ea7be880"
MODELS=["weekday_mean","C","C_weekend","C_dow","HAR","HAR_weekend","HAR_dow"]
LAST=date(2026,12,21)
ASSETS=["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT"]
def check(value,why):
    if not value:
        raise ValueError(why)
def pinned(name):
    b=subprocess.check_output(["git","show",COMMIT+":./r75/"+name])
    check(Path("r75",name).read_bytes().replace(b"\r\n",b"\n")==b,"prediction archive changed")
    return b
def predictions():
    stamp=json.loads(pinned("receipt.json"))
    b=pinned("predictions.csv")
    check(hashlib.sha256(b).hexdigest()==stamp["sha256_lf"],"prediction digest")
    out={}
    for row in csv.DictReader(io.StringIO(b.decode())):
        target=date.fromisoformat(row["target"])
        key=row["asset"],target
        check(key not in out,"duplicate forecast")
        check(date.fromisoformat(row["feature_day"])+timedelta(days=int(row["h"]))==target,"horizon")
        check(row["training_through"]=="2026-09-30" and row["feature_day"]=="2026-12-12","origin")
        v={k:float(row[k]) for k in MODELS}
        check(all(math.isfinite(x) for x in v.values()),"nonfinite prediction")
        out[key]=v
    check(set(out)=={(k,LAST-timedelta(days=i)) for k in ASSETS for i in range(7)},"coverage")
    return out
def mature(t):
    check(t.tzinfo is not None and t.astimezone(timezone.utc).date()>LAST,"PENDING_LABELS")
def candle(blob,asset,target):
    name=f"{asset}-1d-{target}.csv"
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        check(z.namelist()==[name] and z.infolist()[0].file_size<100000,"daily archive identity")
        rows=list(csv.reader(io.StringIO(z.read(name).decode())))
    check(len(rows)==1 and len(rows[0])==12,"one complete bar required")
    r=rows[0]
    start=(target-date(1970,1,1)).days*86400000000
    check(int(r[0])==start and int(r[6])==start+86400000000-1,"UTC boundaries")
    o,h,l,c=map(float,r[1:5])
    check(all(math.isfinite(x) for x in (o,h,l,c)) and 0<l<=min(o,c)<=max(o,c)<=h and l<h,"invalid OHLC")
    return math.log(math.log(h/l))
def aggregate(facts,observed):
    check(set(facts)==set(observed),"incomplete labels")
    rows=[]
    for k in ASSETS:
        keys=sorted(x for x in facts if x[0]==k)
        check(len(keys)==7,"dates")
        for model in MODELS:
            errors=[observed[x]-facts[x][model] for x in keys]
            check(all(math.isfinite(x) for x in errors),"nonfinite error")
            rows.append(dict(asset=k,model=model,mse=sum(e*e for e in errors)/7,errors=errors))
    ref={(r["asset"],r["model"]):r["mse"] for r in rows}
    for r in rows:
        model=r["model"]
        for base in ["C","HAR"]:
            r["delta_"+base]=ref[r["asset"],base]-r["mse"]
    return rows
def evaluate(folder):
    now=datetime.now(timezone.utc)
    mature(now)
    facts=predictions()
    labels={}
    hashes={}
    for asset,target in sorted(facts):
        p=folder/f"{asset}-1d-{target}.zip"
        data=p.read_bytes()
        digest=hashlib.sha256(data).hexdigest()
        check(Path(str(p)+".CHECKSUM").read_text().split()==[digest,p.name],"publisher checksum")
        hashes[p.name]=digest
        labels[asset,target]=candle(data,asset,target)
    out=dict(prediction_commit=COMMIT,checked=now.isoformat(),hashes=hashes,information_origins=1,
        scores=aggregate(facts,labels),verdict="DESCRIPTIVE_ONLY")
    target=Path(".local/r75-score.json")
    with target.open("x",encoding="utf8") as f:
        json.dump(out,f,indent=2,allow_nan=False)
if __name__=="__main__":
    evaluate(Path(sys.argv[1]))
