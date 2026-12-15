"""Manual, offline scoring of the afternoon-only second ordinary observation."""
from score313 import DAY,ASSETS,Path,sha256,subprocess,require,datetime,timezone,NY,io,csv,json,math,data,ranges,sys
from datetime import timedelta
PIN="941d4559ca9738326b4ffbdf362da0731e827625"
LABEL=DAY+timedelta(days=1)
def pinned(name):
    b=subprocess.check_output(["git","show",PIN+":./r321/"+name])
    require(b==Path("r321",name).read_bytes().replace(b"\r\n",b"\n"),"changed payload")
    return b
def verify():
    receipt=json.loads(pinned("receipt.json"))
    b=pinned("predictions.csv")
    require(sha256(b).hexdigest()==receipt["sha256_lf"],"checksum")
    t=datetime.fromisoformat(receipt["recorded_utc"]).astimezone(NY)
    require(t.date()==LABEL and (t.hour,t.minute)<(9,20),"clock")
    rows=list(csv.DictReader(io.StringIO(b.decode())))
    require(len(rows)==2 and {r["asset"] for r in rows}==set(ASSETS),"coverage")
    forecasts={}
    for r in rows:
        require(r["version"]=="MEETING-RANGE-1.0" and r["scheduled"]=="0" and r["day"]==str(LABEL)
            and r["observed"]==str(DAY) and r["training_through"]=="2026-09-30","origin")
        v={m:float(r[m]) for m in ["U","A","W","S","C","Sx","Cx"]}
        require(all(math.isfinite(x) for x in v.values()),"values")
        forecasts[r["asset"]]=v
    return forecasts
def mature(t):
    require(t.tzinfo is not None and t.astimezone(timezone.utc).date()>LABEL,"PENDING_LABELS")
def score(root):
    mature(datetime.now(timezone.utc))
    out=[]
    for k,f in verify().items():
        m,h=data(root/f"{k}-1m-{LABEL}.zip")
        d,s=data(root/f"{k}-1d-{LABEL}.zip")
        v=ranges(LABEL,m,d)["MEETING-RANGE-1.0"]
        out.append(dict(asset=k,y=v,minute_hash=h,daily_hash=s,loss={key:dict(squared=(x-v)**2,absolute=abs(x-v)) for key,x in f.items()}))
    return dict(pin=PIN,results=out,origins=1)
if __name__=="__main__":
    try:print(json.dumps(score(Path(sys.argv[1]) if len(sys.argv)>1 else Path(".local/hours194")),allow_nan=False))
    except (ValueError,FileNotFoundError) as e:raise SystemExit(str(e))
