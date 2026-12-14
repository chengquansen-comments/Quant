"""R309 independent review. Run with OPENBLAS_NUM_THREADS=1 and python -B review309.py."""
from datetime import date,datetime,timezone,time
from zoneinfo import ZoneInfo
from pathlib import Path
from hashlib import sha256
import csv,json,io,os,sys,subprocess,zipfile
import numpy as np
import duckdb
import pandas as pd
from review30 import fit,DAY,bootstrap
from review202 import ROOT,MONTHS,EPOCH

LOCK = "517598cc70e38d3a37903e123e7c4cf75da5193a"
NY = ZoneInfo("America/New_York")
SIP = ROOT/"soxs_template/refill_intraday_inputs/20261107T140253_663650Z"
LAST = date(2026,10,21)
HALF = {date.fromisoformat(s) for s in ("2020-11-27 2020-12-24 2021-11-26 2022-11-25 "
        "2023-07-03 2023-11-24 2024-07-03 2024-11-29 2024-12-24 2025-07-03 2025-11-28 2025-12-24").split()}
ENV = dict(python=sys.version,executable=sys.executable,numpy=np.__version__,duckdb=duckdb.__version__,
           pandas=pd.__version__,OPENBLAS_NUM_THREADS=os.getenv("OPENBLAS_NUM_THREADS"),
           invocation="python -B review309.py")


def inputs():
    for name in ("freeze309.md","design306.md","advance308.py","notices307.py","r156/releases.csv","r306/notices.csv","freeze295.md","freeze235.md","snapshot.json","r173/quality.csv","r173/pages.csv",
                 "r66/checks.json","sip67.py","r34/tentative.csv","review30.py","review202.py","calendar28.py"):
        blob = subprocess.check_output(["git","show",LOCK+":./"+name])
        assert blob.replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    with open("r34/tentative.csv",encoding="utf8") as f:
        schedule = {date.fromisoformat(r["scheduled"]):date.fromisoformat(r["published"]) for r in csv.DictReader(f)}
    assert len(schedule)==88 and all(d.year>p.year for d,p in schedule.items())
    meta = json.loads(Path("snapshot.json").read_bytes())
    bars = Path(".local/bars.csv")
    assert sha256(bars.read_bytes()).hexdigest()==meta["inputs"]["bars"]
    with bars.open(encoding="utf8") as f:
        days = [date.fromisoformat(r["day"]) for r in csv.DictReader(f) if r["symbol"]=="SOXX"
                and "2020-01-02"<=r["day"]<=str(LAST) and r["quality"]=="PASS"]
    assert HALF.issubset(days) and sorted(set(days))==days and days[-1]==LAST
    days = [d for d in days if d not in HALF]
    db = duckdb.connect(config={"threads":2})
    manifest = (ROOT/"data_center/normalized/manifest.json").read_bytes()
    assert sha256(manifest).hexdigest()==meta["manifest_sha256"]
    files = [str(ROOT/"data_center"/p) for p in json.loads(manifest)["files"]["bars"]]
    marks = db.execute("""select symbol,session,close from read_parquet(?) where source='binance'
        and quality='PASS' and market='mark' and interval='1d' and symbol in ('BTCUSDT','ETHUSDT')""",[files]).fetchall()
    ref = {(k,date.fromisoformat(str(d))):v for k,d,v in marks}
    assert len(ref)==len(marks)
    return days,schedule,ref


def calendar(days):
    from bisect import bisect_left
    import calendar as cal
    with open("r306/notices.csv",encoding="utf8") as f:
        reports = {r["source"]:r for r in csv.DictReader(f)}
    events = {"cpi":{}, "jobs":{}}
    with open("r156/releases.csv",encoding="utf8") as f:
        for r in csv.DictReader(f):
            dt = date.fromisoformat(r["day"])
            if dt<date(2019,12,1):
                continue
            assert r["verified"]=="True" and dt not in events[r["name"]]
            report = reports.pop(r["url"])
            assert (r["name"]=="cpi")==(report["type"]=="Consumer Price Index")
            target = None
            if report["target"]:
                target = date.fromisoformat(report["target"])
                period = target.replace(day=1)-DAY
                assert report["zone"] in ("ET","EST","EDT") and report["line"]
                assert dt<target and cal.month_name[period.month].lower()==report["month_notice"].lower()
                assert not report["year_explicit"] or int(report["year_explicit"])==period.year
            events[r["name"]][dt] = target
    assert not reports and sum(map(len,events.values()))==164
    assert sum(v is not None for g in events.values() for v in g.values())==163
    announced = {}
    audit = {}
    for d in days:
        joint = []
        for name,g in events.items():
            dates = sorted(g)
            j = bisect_left(dates,d)-1
            assert j>=0 and dates[j]<d
            scheduled = g[dates[j]]
            joint.append(None if scheduled is None or scheduled<d else scheduled==d)
        if None not in joint:
            announced[d] = int(any(joint))
    # Realized dates below serve only to audit the frozen calendar.
    for d in days:
        actual = [k for k,g in events.items() if d in g]
        if announced.get(d)!=int(bool(actual)) and (actual or announced.get(d)):
            audit[str(d)] = dict(actual=actual,scheduled=announced.get(d))
    # Also retain each stale single-series notice excluded from the joint calendar.
    for name,g in events.items():
        ordered = sorted(g)
        for i,dt in enumerate(ordered[:-1]):
            promised = g[dt]
            observed = ordered[i+1]
            if promised is not None and promised!=observed and promised in days:
                item = audit.setdefault(str(promised),dict(
                    actual=[k for k,r in events.items() if promised in r],scheduled=announced.get(promised)))
                item["stale_notice"] = dict(series=name,published=str(dt),observed=str(observed),
                                            joint_known=promised in announced)
    return announced,audit


def measure(a):
    if not np.isfinite(a).all() or a.min()<=0:
        return np.nan
    hi,lo = a[:,1].max(),a[:,2].min()
    return np.log(np.log(hi/lo)) if hi>lo else np.nan


def stock(days):
    control = json.loads(Path("r66/checks.json").read_bytes())
    data = (SIP/"manifest.json").read_bytes()
    assert sha256(data).hexdigest()==control["manifest"]
    spec = json.loads(data)
    assert spec["symbol"]=="SOXS" and spec["feed"]=="sip" and spec["timeframe"]=="15Min" and spec["adjustment"]=="split"
    rows = {}
    for p in spec["pages"]:
        buf = (SIP/p["path"]).read_bytes()
        assert sha256(buf).hexdigest()==p["sha256"]
        group = json.loads(buf)["bars"]["SOXS"]
        assert len(group)==p["rows"]
        for row in group:
            t = datetime.fromisoformat(row["t"].replace("Z","+00:00")).astimezone(NY)
            assert t.minute%15==0 and t.second==0
            pos = (60*t.hour+t.minute-570)//15
            if 0<=pos<26 or (pos in (-5,-4) and row['n']>0):
                v = [row[k] for k in "ohlc"]
                assert (t.date(),pos) not in rows or rows[t.date(),pos]==v
                rows[t.date(),pos] = v
    out = {}
    for d in days:
        def window(indices):
            return measure(np.array([rows.get((d,j),[np.nan]*4) for j in indices]))
        out[d] = (window([-5,-4]),window(range(26)))
    return out,dict(pages=len(spec["pages"]))


def crypto(k,days,ref):
    with open("r173/pages.csv",encoding="utf8") as f:
        pages = {r["month"]:r["sha"] for r in csv.DictReader(f) if r["symbol"]==k}
    assert len(pages)==82
    out,stats = {},{}
    for ym,digest in sorted(pages.items()):
        p = (MONTHS/k/"1m" if ym>="2020-12" else Path(".local/mark173"))/f"{k}-1m-{ym}.zip"
        h,filename = Path(str(p)+".CHECKSUM").read_text().split()
        buf = p.read_bytes()
        assert h==digest==sha256(buf).hexdigest() and filename==p.name
        with zipfile.ZipFile(io.BytesIO(buf)) as z:
            assert z.namelist()==[p.stem+".csv"] and z.infolist()[0].file_size<30000000
            body = z.read(z.namelist()[0])
        t = pd.read_csv(io.BytesIO(body),header=None,skiprows=int(body.startswith(b"open_time")),usecols=[0,1,2,3,4,6])
        assert (t[0]%60000==0).all() and (t[6]-t[0]==59999).all()
        first = date.fromisoformat(ym+"-01")
        end = date(first.year+1,1,1) if first.month==12 else first.replace(month=first.month+1)
        minutes = (end-first).days*1440
        ix = t[0].to_numpy()//60000-(first-EPOCH).days*1440
        assert ix.min()>=0 and ix.max()<minutes
        slots = np.bincount(ix,minlength=minutes).reshape(-1,1440)
        prices = np.full((minutes,4),np.nan)
        prices[ix] = t[[1,2,3,4]].to_numpy()
        for i,a in enumerate(prices.reshape(-1,1440,4)):
            d = first+i*DAY
            if d>LAST:
                break
            counts = stats.setdefault(d.year,[0,0,0,0])
            counts[0]+=1
            if not (slots[i]==1).all() or not np.isfinite(a[:,[0,3]]).all() or a[:,[0,3]].min()<=0:
                continue
            counts[1]+=1
            if not np.isclose(a[-1,3],ref.get((k,d),np.nan),atol=1e-8,rtol=1e-10):
                counts[2]+=1
                continue
            counts[3]+=1
            if d in days:
                utc = datetime.combine(d,time(9,30),tzinfo=NY).astimezone(timezone.utc)
                begin = 60*utc.hour+utc.minute
                assert utc.date()==d and begin in (810,870)
                out[d] = (measure(a[begin-75:begin-45]),measure(a[begin:begin+390]))
    with open("r173/quality.csv",encoding="utf8") as f:
        control = {int(r["year"]):[int(r[c]) for c in ("n","valid","mismatch","kept")]
                   for r in csv.DictReader(f) if r["asset"]==k}
    assert stats==control
    return out,dict(pages=len(pages),complete=len(out),annual_utc_counts=stats)


def forecasts(days,sched,values,announced):
    past = np.array([values.get(d,(np.nan,np.nan)) for d in days])
    samples,dates = [],[]
    for i,d in enumerate(days):
        if i<15 or not np.isfinite(past[i,0]) or d not in announced:
            continue
        cols = []
        for j in (0,1):
            for window,minimum in [(1,1),(5,4),(21,15)]:
                hist = past[max(0,i-window):i,j]
                valid = hist[np.isfinite(hist)]
                cols.append(valid.mean() if len(valid)>=minimum else np.nan)
        if not np.isfinite(cols).all():
            continue
        assert d.weekday()<5
        dates.append(d)
        samples.append([*cols,*np.eye(5)[d.weekday()],float(d.month%3==0),
                        *np.eye(4)[min(3,(d.day-1)//7)],float(d in sched),float(announced[d]),past[i,0]])
    a = np.array(samples)
    dates = np.array(dates)
    calendar = list(range(6,17))
    features = dict(S=[0,1,2]+calendar,C=list(range(17)),Sx=[0,1,2]+calendar+[17],Cx=list(range(18)))
    parts,ix,counts = [],[],{}
    for y in range(2025,2027):
        for m in (1,4,7,10):
            q = date(y,m,1)
            end = date(y,m+3,1) if m<10 else date(y+1,1,1)
            tr = a[dates<q]
            if len(tr)<500:
                continue
            mask = (dates>=q)&(dates<end)
            te = a[mask]
            ix.extend(dates[mask])
            counts[str(q)] = len(tr)
            dow = np.array([tr[tr[:,j]==1,-1].mean() for j in range(6,11)])
            cond = [tr[tr[:,17]==j,-1].mean() for j in (0,1)]
            parts.append(np.column_stack([te[:,-1],te[:,17],np.full(len(te),tr[:,-1].mean()),
                         te[:,6:11]@dow,np.take(cond,te[:,17].astype(int))]+[fit(tr,te,c)[0] for c in features.values()]))
    return np.array(ix),dict(zip(["y","scheduled","U","W","A",*features],np.vstack(parts).T)),counts


def evaluate(key,ds,pred,counts,audit):
    with Path(".local/review309-"+key+".csv").open("w",encoding="utf8",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["day",*pred])
        w.writerows(zip(ds,*pred.values()))
    year = np.array([d.year for d in ds])
    event = pred["scheduled"]==1
    err = {k:abs(v-pred["y"]) for k,v in pred.items() if k not in ("y","scheduled")}
    loss = {k:v**2 for k,v in err.items()}
    mse = {k:float(v.mean()) for k,v in loss.items()}
    tests,contributions = {},{}
    for b in ["S","C"]:
        x = b+"x"
        gain = loss[b]-loss[x]
        def skill(mask):
            return float(gain[mask].sum()/loss[b][mask].sum())
        annual = {str(y):skill(year==y) for y in sorted(set(year))}
        min_year = min(skill(year!=y) for y in set(year))
        sums = np.convolve(gain,np.ones(28),mode="valid")
        _,i,j = max((sums[p]+sums[u],p,u) for p in range(len(sums)-28) for u in range(p+28,len(sums)))
        keep = np.ones(len(ds),dtype=bool)
        keep[i:i+28] = keep[j:j+28] = False
        omit = np.ones(len(ds),dtype=bool)
        omit[np.flatnonzero(event)[np.argsort(gain[event])[-2:]]] = False
        mae = float(1-err[x].sum()/err[b].sum())
        contributions[b] = dict(meeting_gain=float(gain[event].sum()),other_gain=float(gain[~event].sum()),
                                by_date={str(d):float(v) for d,v in zip(ds[event],gain[event])})
        for length in (28,84,3,6):
            idx = event if length<=6 else slice(None)
            p = bootstrap(gain[idx],length)["p"]
            adj = min(1.,24*p)
            checks = dict(gain=skill(slice(None))>=.01,mae=mae>0,
                    years=sum(v>0 for v in annual.values())>len(annual)/2,min_year=min_year>0,
                    drop2days=skill(omit)>0,drop2blocks=skill(keep)>0,on=skill(event)>0,
                    off=skill(~event)>=-.01,p=adj<=.05)
            if b=="C":
                checks["controls"] = mse[x]<min(mse[k] for k in ["U","W","A","S","C"])
            tests[b+"_"+str(length)] = dict(skill=skill(idx),adjusted=adj,p=p,raw=p,year=annual,annual=annual,ordinary=skill(~event),drop=skill(keep),trim=skill(omit),omit=min_year,mae=mae,
                min_year=min_year,omit2=skill(keep),omit_events=skill(omit),removed=[str(d) for d in ds[~omit]],
                block_starts=[str(ds[i]),str(ds[j])],on=skill(event),off=skill(~event),
                failed=[name for name,ok in checks.items() if not ok])
    status = "REJECTED" if any(t["failed"] for t in tests.values()) else "HISTORICAL_LIMITED"
    if len(set(year))<3 or event.sum()<30:
        status = "BLOCKED"
    return dict(freeze=LOCK,status=status,n=len(ds),meetings=int(event.sum()),tests=tests,mse=mse,
                events=contributions,training=counts,audit=audit,environment=ENV,
                method="Independent raw SIP and UTC minute panels, target-day rolling history, augmented least squares, explicit circular blocks")


if __name__=="__main__":
    days,schedule,ref = inputs()
    out = {}
    announced,errors = calendar(days)
    for key in ("SOXS","BTCUSDT","ETHUSDT"):
        v,audit = stock(days) if key=="SOXS" else crypto(key,set(days),ref)
        a = np.array([v.get(d,(np.nan,np.nan)) for d in days])
        audit.update(pre_valid=int(np.isfinite(a[:,0]).sum()),whole_valid=int(np.isfinite(a[:,1]).sum()),
                     calendar_unknown=len(days)-len(announced))
        r = out[key] = evaluate(key,*forecasts(days,schedule,v,announced),audit)
        r["discrepancies"] = {}
        for ds,detail in errors.items():
            if ds<"2025":
                continue
            by_date = {k:v["by_date"].get(ds) for k,v in r["events"].items()}
            r["discrepancies"][ds] = dict(**detail,excess_squared_loss_reduction=by_date)
        print(key,r["status"],r["n"],r["meetings"],[(k,t["skill"],t["adjusted"],t["failed"]) for k,t in r["tests"].items()],flush=True)
    Path("r309").mkdir(exist_ok=True)
    Path("r309/independent.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
