"""Offline one-day check. No source retrieval, timers or service access."""
from datetime import datetime,timezone,date
from pathlib import Path
from hashlib import sha256
import csv,io,json,math,subprocess,sys,zipfile
PIN="e91a6cb14659a91ea7b78ef73b61352110453abe"
TARGET=date(2026,12,15)
MODELS="U latest priorweek S Sfull Sweekend C Cfull Cweekend".split()
def require(ok,why):
    if not ok:raise ValueError(why)
def payload(name):
    p="r272/"+name
    b=subprocess.check_output(["git","show",PIN+":./"+p])
    require(b==Path(p).read_bytes().replace(b"\r\n",b"\n"),"changed forecast")
    return b
def verify():
    stamp=json.loads(payload("receipt.json"))
    b=payload("predictions.csv")
    require(stamp["sha256_lf"]==sha256(b).hexdigest(),"hash")
    when=datetime.fromisoformat(stamp["recorded_utc"])
    require(when.tzinfo is not None and str(when.astimezone(timezone.utc).date())=="2026-12-14","clock")
    rows=list(csv.DictReader(io.StringIO(b.decode())))
    require(len(rows)==2 and {x["target"] for x in rows}=={"z","q"},"targets")
    out={}
    for r in rows:
        require(r["label"]==str(TARGET) and r["observed"]=="2026-12-13" and r["training_through"]=="2026-09-30","origin")
        v={m:float(r[m]) for m in MODELS}
        require(all(math.isfinite(x) for x in v.values()),"forecast")
        out[r["target"]]=v
    return out
def mature(t):
    require(t.tzinfo is not None and t.astimezone(timezone.utc).date()>TARGET,"PENDING_LABELS")
def path(blob,filename,day):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        require(z.namelist()==[filename] and z.infolist()[0].file_size<3000000,"members")
        rows=list(csv.reader(io.StringIO(z.read(filename).decode("utf8"))))
    if rows and rows[0][0]=="open_time":rows=rows[1:]
    require(len(rows)==1440,"incomplete")
    start=(day-date(1970,1,1)).days*86400000
    p=[]
    for i,r in enumerate(rows):
        require(len(r)>=7 and int(r[0])==start+i*60000 and int(r[6])==int(r[0])+59999,"time")
        o,h,l,c=map(float,r[1:5])
        require(math.isfinite(h) and 0<l<=min(o,c)<=max(o,c)<=h and math.isfinite(c),"prices")
        if not i:p.append(o)
        if i%5==4:p.append(c)
    return [math.log1p((v-u)/u) for u,v in zip(p,p[1:])]
def actual(x,y):
    require(len(x)==len(y)==288,"paths")
    dot=lambda a,b:math.fsum(v*w for v,w in zip(a,b))
    norm=math.sqrt(dot(x,x)*dot(y,y))
    require(norm>0 and abs(dot(x,y))<norm,"degenerate")
    return dict(z=math.atanh(dot(x,y)/norm),q=.5*math.log(math.fsum((v-w)**2 for v,w in zip(x,y))))
def score(folder):
    mature(datetime.now(timezone.utc))
    forecasts=verify()
    data=[]
    refs={}
    for k in ("BTCUSDT","ETHUSDT"):
        name=f"{k}-1m-{TARGET}.zip"
        p=folder/name
        blob=p.read_bytes()
        digest,record=(folder/(name+".CHECKSUM")).read_text().split()
        require(sha256(blob).hexdigest()==digest and record==name,"checksum")
        refs[k]=digest
        data.append(path(blob,p.stem+".csv",TARGET))
    y=actual(*data)
    return dict(origins=1,labels=y,hashes=refs,forecast=PIN,
        losses={k:{m:dict(abs=abs(p-y[k]),squared=(p-y[k])**2) for m,p in v.items()} for k,v in forecasts.items()})
if __name__=="__main__":
    try:print(json.dumps(score(Path(sys.argv[1]) if len(sys.argv)>1 else Path(".local/hours194")),allow_nan=False))
    except (ValueError,FileNotFoundError) as e:raise SystemExit(str(e))
