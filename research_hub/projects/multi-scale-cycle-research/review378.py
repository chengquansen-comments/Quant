"""Independent R378 SOXS review. Run python -B review378.py with OPENBLAS_NUM_THREADS=1."""
from datetime import date,datetime
from pathlib import Path
from hashlib import sha256
import subprocess,json,csv
import numpy as np
from review309 import calendar, SIP, NY, HALF, ENV
from review30 import DAY,fit,bootstrap

LOCK = "5e10540e50939a518f16e1fb6ff103944dca9efb"
ENV = dict(ENV,invocation="python -B review378.py")
FIRST,LAST = date(2020,1,2),date(2026,10,21)


def records(p):
    with open(p,encoding="utf8") as f:
        return list(csv.DictReader(f))


def inputs():
    for file in ("freeze378.md","freeze295.md","design376.md","clock355.py","minutes377.py","dealer260.py",
                 "review30.py","review309.py","snapshot.json","r66/checks.json","r34/tentative.csv",
                 "r156/releases.csv","r306/notices.csv","r260/inputs.json"):
        frozen = subprocess.check_output(["git","show",LOCK+":./"+file])
        assert frozen.replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
    p = Path(".local/bars.csv")
    assert sha256(p.read_bytes()).hexdigest()==json.loads(Path("snapshot.json").read_bytes())["inputs"]["bars"]
    full = [date.fromisoformat(r["day"]) for r in records(p) if r["symbol"]=="SOXX" and r["quality"]=="PASS"]
    days = [d for d in full if FIRST<=d<=LAST and d not in HALF]
    bls,_ = calendar(days)
    fed = {date.fromisoformat(r["scheduled"]) for r in records("r34/tentative.csv")
           if r["published"][:4]<r["scheduled"][:4]}
    assert len(fed)==88
    minutes = {d+21*DAY for d in fed if FIRST<=d+21*DAY<=LAST}
    pages = json.loads(Path("r260/inputs.json").read_bytes())
    early,afternoon,seen = set(),set(),set()
    skipped,missing,notices = [],[],[]
    count = 0
    for year,m in sorted(pages.items()):
        blob = Path(".local/auction260",year+".json").read_bytes()
        assert sha256(blob).hexdigest()==m["sha256"]
        rows = json.loads(blob)
        assert len(rows)==m["rows"]
        for r in rows:
            d = date.fromisoformat(r["auction_date"])
            assert int(year)<=d.year<=int(year)+1 and d<=LAST
            if d.year<2020 or r["security_type"] not in ("Bond","Note"):
                continue
            if r["floating_rate"]!="No" or r["inflation_index_security"]!="No":
                continue
            assert (d,r["cusip"]) not in seen
            seen.add((d,r["cusip"]))
            pub = date.fromisoformat(r["announcemt_date"])
            assert pub<=d<=date.fromisoformat(r["issue_date"])
            if pub==d:
                skipped.append(str(d))
                continue
            assert d in full
            slot = r["closing_time_comp"]
            assert slot in ("11:30 AM","01:00 PM"), (d,slot)
            (early if slot=="11:30 AM" else afternoon).add(d)
            count+=1
            notices.append((d-pub).days)
            if any(r[k] in ("null","",None) for k in ("direct_bidder_accepted","indirect_bidder_accepted",
                    "primary_dealer_accepted","comp_accepted","bid_to_cover_ratio")):
                missing.append(str(d))
    audit = dict(auction_pages=len(pages),advance_rows=count,days_1130=len(early),days_1300=len(afternoon),
                 missing_result_included=missing,same_day_skipped=skipped,notice_days=[min(notices),max(notices)],
                 half_days_excluded=[str(d) for d in sorted((early|afternoon)&HALF)],
                 scheduled_off_grid=[str(d) for d in sorted(minutes-set(days))],
                 minutes_without_bls=[str(d) for d in sorted(minutes.intersection(days)-set(bls))])
    return days,bls,fed,minutes,early,afternoon,audit


def candles(days):
    blob = (SIP/"manifest.json").read_bytes()
    assert sha256(blob).hexdigest()==json.loads(Path("r66/checks.json").read_bytes())["manifest"]
    spec = json.loads(blob)
    assert spec["symbol"]=="SOXS" and spec["feed"]=="sip" and spec["adjustment"]=="split" and spec["timeframe"]=="15Min"
    bars = {}
    for p in spec["pages"]:
        data = (SIP/p["path"]).read_bytes()
        assert sha256(data).hexdigest()==p["sha256"]
        rows = json.loads(data)["bars"]["SOXS"]
        assert len(rows)==p["rows"]
        for r in rows:
            dt = datetime.fromisoformat(r["t"]).astimezone(NY)
            assert dt.minute%15==0 and dt.second==0
            j = (dt.hour*60+dt.minute-570)//15
            if 0<=j<26:
                key = dt.date(),j
                row = [float(r[k]) for k in "ohlc"]
                assert key not in bars or row==bars[key]
                bars[key]=row
    def size(a):
        h,l = max(a[:,1]),min(a[:,2])
        return np.log(np.log(h/l)) if h>l else np.nan
    values = np.full((len(days),2),np.nan)
    invalid = {}
    for i,d in enumerate(days):
        absent = [j for j in range(26) if (d,j) not in bars]
        if absent:
            invalid[str(d)] = dict(missing_slots=absent)
            continue
        a = np.array([bars[d,j] for j in range(26)])
        if not np.isfinite(a).all() or a.min()<=0:
            invalid[str(d)] = "nonpositive or missing price"
            continue
        assert (a[:,1]>=np.maximum(a[:,0],a[:,3])).all() and (a[:,2]<=np.minimum(a[:,0],a[:,3])).all()
        values[i]=[size(a[17:19]),size(a)]
        if not np.isfinite(values[i]).all():
            invalid[str(d)] = "zero range"
    return values,invalid


def sample():
    days,bls,fed,minutes,early,afternoon,audit = inputs()
    paths,invalid = candles(days)
    audit["invalid_windows"] = invalid
    dates,rows = [],[]
    for i,d in enumerate(days):
        if d not in bls or not np.isfinite(paths[i,0]):
            continue
        means = []
        for j in (0,1):
            for n,m in [(1,1),(5,4),(21,15)]:
                old = paths[max(0,i-n):i,j]
                old = old[np.isfinite(old)]
                if len(old)>=m:
                    means.append(old.mean())
        if len(means)<6:
            continue
        dates.append(d)
        rows.append([*means,float(d in early),bls[d],float(d.month%3==0),float(d in afternoon),
                     float(d in fed),*np.eye(5)[d.weekday()],*np.eye(4)[min(3,(d.day-1)//7)],float(d in minutes),paths[i,0]])
    audit["full_days"] = len(days)
    audit["unknown_bls"] = len(days)-len(bls)
    audit["other_event_exclusions"] = [str(d) for d in sorted(minutes.intersection(days).intersection(bls)-set(dates))]
    return np.array(dates),np.array(rows),audit


def replay(dates,matrix,usefed):
    pieces,counts,ds = [],{},[]
    for year in (2025,2026):
        for m in (1,4,7,10):
            q = date(year,m,1)
            end = date(year+1,1,1) if m==10 else date(year,m+3,1)
            tr = matrix[dates<q]
            mask = (dates>=q)&(dates<end)
            te = matrix[mask]
            assert len(tr)>=500
            ds.extend(dates[mask])
            counts[str(q)] = len(tr)
            w = [tr[tr[:,j]==1,-1].mean() for j in range(11,16)]
            a = [tr[tr[:,20]==i,-1].mean() for i in (0,1)]
            cols = {}
            for b,n in [("S",3),("C",6)]:
                c = [i for i in list(range(n))+list(range(6,20)) if (usefed or i!=10) and np.ptp(tr[:,i])>0]
                cols[b] = c
                cols[b+"x"] = c+[20]
            pieces.append(np.column_stack([te[:,-1],te[:,20],np.full(len(te),tr[:,-1].mean()),te[:,11:16]@w,
                         np.take(a,te[:,20].astype(int))]+[fit(tr,te,cols[k])[0] for k in ["S","C","Sx","Cx"]]))
    keys = ["y","scheduled","U","W","A","S","C","Sx","Cx"]
    rows = np.vstack(pieces)
    if usefed:
        with Path(".local/review378.csv").open("w",encoding="utf8",newline="") as f:
            writer = csv.writer(f,lineterminator="\n")
            writer.writerow(["day",*keys])
            writer.writerows([d,*r] for d,r in zip(ds,rows))
    return np.array(ds),dict(zip(keys,rows.T)),counts


def assess(ds,pred,counts):
    event = pred["scheduled"]==1
    years = np.array([d.year for d in ds])
    err = {k:abs(v-pred["y"]) for k,v in pred.items() if k not in ("y","scheduled")}
    loss = {k:v**2 for k,v in err.items()}
    mse = {k:float(v.mean()) for k,v in loss.items()}
    tests = {}
    for b in ("S","C"):
        x = b+"x"
        gain = loss[b]-loss[x]
        def skill(mask):
            return float(gain[mask].sum()/loss[b][mask].sum())
        annual = {str(y):skill(years==y) for y in sorted(set(years))}
        omit = min(skill(years!=y) for y in set(years))
        sums = np.convolve(gain,np.ones(28),mode="valid")
        _,i,j = max((sums[p]+sums[u],p,u) for p in range(len(sums)-28) for u in range(p+28,len(sums)))
        keep = np.ones(len(ds),dtype=bool)
        keep[i:i+28] = keep[j:j+28] = False
        trim = np.ones(len(ds),dtype=bool)
        trim[np.flatnonzero(event)[np.argsort(gain[event])[-2:]]] = False
        mae = float(1-err[x].sum()/err[b].sum())
        for l in (28,84,3,6):
            idx = event if l<=6 else slice(None)
            p = bootstrap(gain[idx],l)["p"]
            adj = min(1.,24*p)
            ok = dict(gain=skill(slice(None))>=.01,mae=mae>0,years=sum(v>0 for v in annual.values())>len(annual)/2,
                      omit=omit>0,drop=skill(keep)>0,trim=skill(trim)>0,meeting=skill(event)>0,ordinary=skill(~event)>=-.01,p=adj<=.05)
            if b=="C":
                ok["controls"] = mse[x]<min(mse[c] for c in ["S","C","U","W","A"])
            tests[b+"_"+str(l)] = dict(skill=skill(idx),adjusted=adj,raw=p,annual=annual,mae=mae,
                    omit=omit,drop=skill(keep),trim=skill(trim),ordinary=skill(~event),
                    starts=[str(ds[i]),str(ds[j])],removed=[str(d) for d in ds[~trim]],failed=[k for k,v in ok.items() if not v])
    status = "REJECTED" if any(t["failed"] for t in tests.values()) else "HISTORICAL_LIMITED"
    if len(set(years))<3 or event.sum()<30:
        status = "BLOCKED"
    return dict(status=status,n=len(ds),meetings=int(event.sum()),dates=[str(d) for d in ds[event]],mse=mse,training=counts,tests=tests)


if __name__=="__main__":
    dates,features,audit = sample()
    out = assess(*replay(dates,features,True))
    out.update(freeze=LOCK,audit=audit,environment=ENV,without_fed=assess(*replay(dates,features,False)))
    Path("r378").mkdir(exist_ok=True)
    Path("r378/independent.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(out["status"],out["n"],out["meetings"],out["dates"],audit)
    for z in [out,out["without_fed"]]:
        print([(k,t["skill"],t["adjusted"],t["failed"]) for k,t in z["tests"].items()])
