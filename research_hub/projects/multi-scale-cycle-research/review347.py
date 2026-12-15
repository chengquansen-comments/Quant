"""Independent R347 replay. Run python -B review347.py with OPENBLAS_NUM_THREADS=1."""
from pathlib import Path
from datetime import datetime,date,time,timezone
from zoneinfo import ZoneInfo
from bisect import bisect_left
from hashlib import sha256
import io, csv, json, zipfile, subprocess, os, sys
import pandas as pd
import numpy as np
from review30 import DAY,fit,smooth,bootstrap
from review202 import MONTHS,EPOCH

LOCK = "96928d389be89d02962121e2a406d8b1993f7b3d"
FIRST,LAST = date(2021,9,1),date(2025,9,4)
NY,UTC = ZoneInfo("America/New_York"),timezone.utc
KEYS = ["BTC20USDT","Z2ALTUSDT","RATIOUSDT"]
ENV = dict(python=sys.version,executable=sys.executable,numpy=np.__version__,pandas=pd.__version__,
           OPENBLAS_NUM_THREADS=os.getenv("OPENBLAS_NUM_THREADS"),invocation="python -B review347.py")


def read(name):
    with open(name,encoding="utf8") as f:
        return list(csv.DictReader(f))


def inputs():
    for file in ("freeze347.md","design344.md","bridge344.py","calendar341.py","clock51.py",
                 "review30.py","review202.py","basket.json","r284/files.csv","r270/files.csv","r173/pages.csv",
                 "r344/minutes.csv","r306/notices.csv","r156/releases.csv","r34/tentative.csv","r341/known.csv"):
        frozen = subprocess.check_output(["git","show",LOCK+":./"+file])
        assert frozen.replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
    p = Path(".local/basket.csv")
    assert sha256(p.read_bytes()).hexdigest()==json.loads(Path("basket.json").read_bytes())["panel_sha"]
    prices = np.array([[float(r[k]) for k in ("btc","eth","sol","basket")] for r in read(p)
                       if FIRST<=date.fromisoformat(r["day"])<=LAST])
    assert len(prices)==(LAST-FIRST).days+1 and (prices>0).all()
    assert np.allclose(np.diff(np.log(prices[:,3])),np.diff(np.log(prices[:,1:3]),axis=0).mean(axis=1),rtol=0,atol=1e-12)
    return prices


def calendar():
    notices = {r["source"]:r for r in read("r306/notices.csv")}
    groups = {"jobs":{},"cpi":{}}
    for r in read("r156/releases.csv"):
        if r["url"] not in notices or r["day"]>=str(LAST):
            continue
        d = date.fromisoformat(r["day"])
        t = notices[r["url"]]["target"]
        assert r["verified"]=="True" and (not t or t>str(d))
        groups[r["name"]][d] = datetime.combine(date.fromisoformat(t),time(8,30),NY).astimezone(UTC) if t else None
    fed = {date.fromisoformat(r["scheduled"]) for r in read("r34/tentative.csv") if r["published"]<r["scheduled"]}
    assert len(fed)==88
    out = {}
    for i in range((LAST-FIRST).days):
        d = FIRST+i*DAY
        start = datetime.combine(d,time(20),UTC)
        flags = []
        for releases in groups.values():
            days = sorted(releases)
            j = bisect_left(days,d)-1
            assert j>=0 and days[j]<d
            target = releases[days[j]]
            if target and target>start:
                flags.append(target<=start+DAY)
        if len(flags)==2:
            out[d] = (int(any(flags)),int(d+DAY in fed))
    for r in read("r341/known.csv"):
        if r["phase"]!="two":
            continue
        eligible = [values[0] for d,values in out.items() if (d+DAY).year==int(r["year"])]
        assert len(eligible)==int(r["eligible"]) and sum(eligible)==int(r["pre"])
    return out


def path(k,prices):
    spot = k=="BTCUSDT"
    step = 5 if spot else 1
    length = 1440//step
    raw = np.full(1+length*(len(prices)-1),np.nan)
    anchors = (FIRST-EPOCH).days*1440+1200
    checks = {(r["asset"],r["month"]):r["sha"] for r in read("r284/files.csv")}
    checks.update({(r["asset"],r["period"]):r["sha"] for r in read("r270/files.csv")})
    checks.update({(r["symbol"],r["month"]):r["sha"] for r in read("r173/pages.csv") if r["symbol"]=="ETHUSDT"})
    checks.update({(r["asset"],r["month"]):r["sha256"] for r in read("r344/minutes.csv")})
    pages,irregular = {},[]
    for ym in pd.period_range("2021-09","2025-09",freq="M").astype(str):
        name = f"{k}-{step}m-{ym}.zip"
        if spot:
            p = Path(".local/spot223",name)
            if ym<"2024-04" or not p.exists():
                p = Path(".local/spot270",name)
        else:
            p = MONTHS/k/"1m"/name
        b = p.read_bytes()
        digest,fn = Path(str(p)+".CHECKSUM").read_text().split()
        assert sha256(b).hexdigest()==digest and fn==name
        if spot or k=="ETHUSDT" or (k,ym) in checks:
            assert digest==checks[k,ym]
        pages[str(ym)] = digest
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            assert z.namelist()==[p.stem+".csv"] and z.infolist()[0].file_size<30000000
            payload = z.read(z.namelist()[0])
        t = pd.read_csv(io.BytesIO(payload),header=None,skiprows=int(payload.startswith(b"open_time")),usecols=[0,4,6])
        scale = 1000 if spot and ym>="2025-01" else 1
        dur = 60000*scale*step
        assert (t[0]%dur==0).all()
        stamps = t[0].to_numpy()//(60000*scale)
        idx = (stamps+step-anchors)//step
        valid = ((t[6]-t[0])==dur-1).to_numpy(copy=True)
        for ts in stamps[~valid]:
            irregular.append(datetime.fromtimestamp(int(ts)*60,tz=UTC).isoformat())
        flagged = set(stamps[t[0].duplicated(keep=False)])
        if flagged:
            bad = {int(ts//1440) for ts in flagged}
            valid &= ~np.isin(stamps//1440,list(bad))
        valid &= (idx>=0)&(idx<len(raw))
        assert np.isnan(raw[idx[valid]]).all()
        raw[idx[valid]] = t[4].to_numpy()[valid]
    assert len(pages)==49
    windows = np.lib.stride_tricks.sliding_window_view(raw,length+1)[::length]
    ok = np.isfinite(windows).all(axis=1)&(windows>0).all(axis=1)
    delta = abs(windows[:,[0,-1]]/np.column_stack([prices[:-1],prices[1:]])-1)
    matched = (delta<1e-10).all(axis=1)
    keep = ok&matched
    moves = np.diff(np.log(windows[:,::length//288]),axis=1)
    moves[~keep] = np.nan
    assert moves.shape==(len(prices)-1,288)
    return moves,dict(pages=pages,irregular=irregular,complete=int(ok.sum()),usable=int(keep.sum()),
                      invalid_days=[str(FIRST+int(i)*DAY) for i in np.flatnonzero(~ok)],
                      anchor_mismatches=[str(FIRST+int(i)*DAY) for i in np.flatnonzero(ok&~matched)],
                      max_kept_error=float(delta[keep].max()))


def labels(prices):
    p,meta = [],{}
    for j,k in enumerate(("BTCUSDT","ETHUSDT","SOLUSDT")):
        a,meta[k] = path(k,prices[:,j])
        p.append(a)
    alt = (p[1]+p[2])/2
    daily = [prices[:,0],prices[:,3],prices[:,0]/prices[:,3]]
    targets = {}
    err = 0.
    for i in range(len(alt)):
        d = FIRST+i*DAY
        opening = datetime.combine(d,time(20),UTC)
        ny = datetime.combine(d+DAY,time(8,15),NY).astimezone(UTC)
        pos = int((ny-opening).total_seconds()/300)
        assert pos in (195,207)
        values = []
        for c,x in zip(daily,(p[0][i],alt[i],p[0][i]-alt[i])):
            if not np.isfinite(x).all():
                continue
            err = max(err,abs(x.sum()-np.log(c[i+1]/c[i])))
            total = x@x
            seg = x[pos:pos+6]
            piece = seg@seg
            if total>0 and piece>0:
                values.append(np.log(piece/total))
        if len(values)==3:
            targets[d] = values
    assert err<2.1e-10
    meta.update(common=len(targets),max_link_error=float(err))
    return targets,daily,meta


def predict(j,c,targets,events):
    lc = np.log(c)
    ret = np.diff(lc,prepend=np.nan)
    ew = np.sqrt(smooth(ret**2))
    dates,rows = [],[]
    for i in range(62,len(c)-1):
        d = FIRST+i*DAY
        if d not in targets or d not in events:
            continue
        event,fed = events[d]
        end = d+DAY
        rows.append([*np.eye(7)[end.weekday()],float(fed),float(end.month%3==0),
                     abs(ret[i]),abs(ret[i-6:i+1]).mean(),abs(ret[i-29:i+1]).mean(),
                     lc[i]-lc[i-21],np.log(c[i]/max(c[i-62:i+1])),ret[i-20:i+1].std(ddof=1),
                     np.sqrt(np.mean(np.minimum(ret[i-29:i+1],0)**2)),ew[i],event,targets[d][j]])
        dates.append(d)
    ds,a = np.array(dates),np.array(rows)
    cols = dict(S=list(range(9)),C=list(range(17)),Sx=list(range(9))+[17],Cx=list(range(18)))
    parts,ix,counts = [],[],{}
    for y in range(2021,2026):
        for m in (1,4,7,10):
            q = date(y,m,1)
            until = date(y+1,1,1) if m==10 else date(y,m+3,1)
            tr = a[ds<q-DAY]
            test = (ds>=q)&(ds<until)
            if len(tr)<500 or not test.any():
                continue
            counts[str(q)] = len(tr)
            te = a[test]
            ix.extend(ds[test])
            means = [tr[tr[:,i]==1,-1].mean() for i in range(7)]
            types = [tr[tr[:,17]==t,-1].mean() for t in [0,1]]
            parts.append(np.column_stack([te[:,-1],te[:,17],np.full(len(te),tr[:,-1].mean()),
                     te[:,:7]@means,np.take(types,te[:,17].astype(int)),np.full(len(te),np.log(6/288))]
                     +[fit(tr,te,v)[0] for v in cols.values()]))
    arr = np.vstack(parts)
    names = ["y","scheduled","U","W","A","H",*cols]
    assert max(ix)+DAY<=LAST
    with Path(".local","review347-"+KEYS[j]+".csv").open("w",encoding="utf8",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["day",*names])
        w.writerows([d,*row] for d,row in zip(ix,arr))
    return np.array(ix),dict(zip(names,arr.T)),counts


def evaluate(ds,pred,counts,audit):
    event = pred["scheduled"]==1
    years = np.array([t.year for t in ds])
    abs_err = {k:abs(v-pred["y"]) for k,v in pred.items() if k not in ("y","scheduled")}
    loss = {k:v**2 for k,v in abs_err.items()}
    mse = {k:float(v.mean()) for k,v in loss.items()}
    tests = {}
    for b in ("S","C"):
        x = b+"x"
        gain = loss[b]-loss[x]
        def skill(idx):
            return float(gain[idx].sum()/loss[b][idx].sum())
        annual = {str(t):skill(years==t) for t in sorted(set(years))}
        omit = min(skill(years!=t) for t in set(years))
        u = np.convolve(gain,np.ones(28),mode="valid")
        _,i,j = max((u[t]+u[v],t,v) for t in range(len(u)-28) for v in range(t+28,len(u)))
        keep = np.ones(len(ds),dtype=bool)
        keep[i:i+28] = keep[j:j+28] = False
        trim = np.ones(len(ds),dtype=bool)
        trim[np.flatnonzero(event)[np.argsort(gain[event])[-2:]]] = False
        mae = float(1-abs_err[x].sum()/abs_err[b].sum())
        for length in (28,84,3,6):
            idx = event if length<10 else slice(None)
            p = bootstrap(gain[idx],length)["p"]
            adj = min(1.,24*p)
            ok = dict(gain=skill(slice(None))>=.01,mae=mae>0,annual=min(annual.values())>0,
                      omit=omit>0,trim=skill(trim)>0,drop=skill(keep)>0,on=skill(event)>0,
                      ordinary=skill(~event)>=-.01,p=adj<=.05)
            if b=="C":
                ok["controls"] = mse["Cx"]<min(mse[m] for m in ("U","W","A","H","S","C"))
            tests[b+"_"+str(length)] = dict(skill=skill(idx),raw=p,adjusted=adj,annual=annual,
                mae=mae,omit=omit,trim=skill(trim),drop=skill(keep),ordinary=skill(~event),
                removed=[str(d) for d in ds[~trim]],starts=[str(ds[i]),str(ds[j])],failed=[m for m,v in ok.items() if not v])
    status = "REJECTED" if any(t["failed"] for t in tests.values()) else "HISTORICAL_LIMITED"
    if len(set(years))<3 or event.sum()<30:
        status = "BLOCKED"
    return dict(freeze=LOCK,n=len(ds),meetings=int(event.sum()),status=status,tests=tests,training=counts,
                first=str(ds[0]),last=str(ds[-1]),mse=mse,audit=audit,environment=ENV,
                method="Independent UTC-20 anchored returns, complete raw paths and explicit circular resampling")


if __name__=="__main__":
    prices = inputs()
    events = calendar()
    targets,series,meta = labels(prices)
    print(meta["common"],meta["max_link_error"],flush=True)
    for k in ("BTCUSDT","ETHUSDT","SOLUSDT"):
        print(k,{n:v for n,v in meta[k].items() if n!="pages"},flush=True)
    out = {}
    for j,k in enumerate(KEYS):
        r = out[k] = evaluate(*predict(j,series[j],targets,events),meta)
        print(k,r["status"],r["n"],r["meetings"],[(m,t["skill"],t["adjusted"],t["failed"]) for m,t in r["tests"].items()],flush=True)
    Path("r347").mkdir(exist_ok=True)
    Path("r347/independent.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf8")
