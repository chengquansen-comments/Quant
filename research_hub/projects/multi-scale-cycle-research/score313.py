"""Manual offline scoring only. No harvesting, scheduling or writeback."""
from score274 import datetime,timezone,date,csv,io,json,math,subprocess,sys,zipfile,Path,sha256,require
from zoneinfo import ZoneInfo
DAY=date(2026,12,14)
NY=ZoneInfo("America/New_York")
PIN="6c3cfb77702a714d49c69ef048fcfa651e13e55d"
ASSETS=("BTCUSDT","ETHUSDT")
WINDOWS={"BLS-ADVANCE-1.1":(495,525),"MEETING-RANGE-1.0":(825,930)}
def verify():
    def content(p):
        b=subprocess.check_output(["git","show",PIN+":./r312/"+p])
        require(Path("r312",p).read_bytes().replace(b"\r\n",b"\n")==b,"payload differs")
        return b
    meta=json.loads(content("receipt.json"))
    raw=content("predictions.csv")
    require(sha256(raw).hexdigest()==meta["sha256_lf"],"forecast hash")
    t=datetime.fromisoformat(meta["recorded_utc"]).astimezone(NY)
    require(t.date()==DAY and t.hour<8,"clock")
    out={}
    for r in csv.DictReader(io.StringIO(raw.decode())):
        k=(r["asset"],r["version"])
        require(k not in out and r["day"]==str(DAY) and r["observed"]=="2026-12-11" and r["scheduled"]=="0","forecast")
        require(r["training_through"]=="2026-09-30","training")
        out[k]={m:float(r[m]) for m in ("U","A","W","S","C","Sx","Cx")}
        require(all(math.isfinite(x) for x in out[k].values()),"value")
    require(set(out)=={(s,w) for s in ASSETS for w in WINDOWS},"coverage")
    return out
def mature(t):
    require(t.tzinfo is not None and t.astimezone(timezone.utc).date()>DAY,"PENDING_LABELS")
def data(p):
    b=p.read_bytes()
    sha,name=Path(str(p)+".CHECKSUM").read_text().split()
    require(name==p.name and sha256(b).hexdigest()==sha,"checksum")
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        require(z.namelist()==[p.stem+".csv"] and z.infolist()[0].file_size<3000000,"member")
        rows=list(csv.reader(io.StringIO(z.read(p.stem+".csv").decode("utf8"))))
    if rows and rows[0][0]=="open_time":rows=rows[1:]
    return rows,sha
def ranges(day,minrows,daily):
    require(len(minrows)==1440 and len(daily)==1,"incomplete")
    start=(day-date(1970,1,1)).days*86400000
    for rows,n in ((minrows,60000),(daily,86400000)):
        for j,r in enumerate(rows):
            require(len(r)>=7 and int(r[0])==start+n*j and int(r[6])==int(r[0])+n-1,"timestamp")
            o,h,l,c=map(float,r[1:5])
            require(all(map(math.isfinite,(o,h,l,c))) and 0<l<=min(o,c)<=max(o,c)<=h,"invalid quote")
    require(minrows[-1][4] and math.isclose(float(minrows[-1][4]),float(daily[-1][4]),abs_tol=1e-8,rel_tol=1e-10),"close")
    y={}
    for window,(lo,hi) in WINDOWS.items():
        t=datetime(day.year,day.month,day.day,lo//60,lo%60,tzinfo=NY)
        j=(int(t.timestamp())*1000-start)//60000
        v=minrows[j:j+hi-lo]
        require(len(v)==hi-lo,"window")
        a=max(float(r[2]) for r in v)
        b=min(float(r[3]) for r in v)
        require(a>b>0,"empty range")
        y[window]=math.log(math.log(a/b))
    return y
def score(folder):
    mature(datetime.now(timezone.utc))
    pred=verify()
    out=[]
    for k in ASSETS:
        minute,h=data(folder/f"{k}-1m-{DAY}.zip")
        daily,d=data(folder/f"{k}-1d-{DAY}.zip")
        for name,y in ranges(DAY,minute,daily).items():
            out.append(dict(asset=k,version=name,y=y,minute_hash=h,daily_hash=d,
                loss={m:dict(squared=(p-y)**2,absolute=abs(p-y)) for m,p in pred[k,name].items()}))
    return dict(origins=1,results=out,pin=PIN)
if __name__=="__main__":
    try:print(json.dumps(score(Path(sys.argv[1]) if len(sys.argv)>1 else Path(".local/hours194")),allow_nan=False))
    except (FileNotFoundError,ValueError) as e:raise SystemExit(str(e))
