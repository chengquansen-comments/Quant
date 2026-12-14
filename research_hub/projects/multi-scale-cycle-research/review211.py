"""Independent SIP 09:05 review. Run python -B review211.py with DuckDB, NumPy and tzdata."""
from pathlib import Path
from datetime import date,datetime
from zoneinfo import ZoneInfo
from hashlib import sha256
import csv,json,gzip,subprocess
import numpy as np
import duckdb
from review30 import fit,bootstrap,smooth

LOCK = "9f42ee0e472a4f36faf8a7849877765ea25f4b70"
CENTER = Path("H:/Quant/data/local/data_center")
ROOT = CENTER.parent/"soxs_template"
PRE = ROOT/"v7_hourly_inputs/sip_proxy_v1"
SIP = ROOT/"refill_intraday_inputs/20261107T140253_663650Z"
NY = ZoneInfo("America/New_York")
SYMS = ["SOXL","SOXS","SPY"]
FIRST,LAST = date(2017,1,1),date(2026,7,28)
SPLIT = date(2023,1,1)


def daily():
    for name in ["freeze211.md","design209.md","sync210.py","morning101.py","sip67.py","review30.py",
                 "screen.py","calendar28.py","snapshot.json","r66/checks.json","r209/inputs.json","validate30.py"]:
        blob = subprocess.check_output(["git","show",LOCK+":./"+name])
        assert blob.replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    m = (CENTER/"normalized/manifest.json").read_bytes()
    assert sha256(m).hexdigest()==json.loads(Path("snapshot.json").read_bytes())["manifest_sha256"]
    db = duckdb.connect(config={"threads":2})
    rows = db.execute("""select session,symbol,close from read_parquet(?) where
      source='alpaca' and market='us_equity' and adjustment='split' and interval='1d'
      and quality='PASS' and symbol in ('SOXS','SOXL','SPY') order by session,symbol,available_at""",
      [[str(CENTER/x) for x in json.loads(m)["files"]["bars"]]]).fetchall()
    by_day = {}
    for t,k,c in rows:
        d = date.fromisoformat(str(t))
        assert c>0
        prev = by_day.setdefault(d,{})
        if k in prev:
            assert prev[k]==c
        prev[k]=c
    return {d:by_day[d] for d in sorted(by_day) if "SOXS" in by_day[d]}


def slot(bar,interval):
    t = datetime.fromisoformat(bar["t"].replace("Z","+00:00")).astimezone(NY)
    assert not t.second and t.minute%interval==0
    return t.date(),t.hour*60+t.minute


def read30(days):
    meta = json.loads((PRE/"manifest.json").read_bytes())
    assert len(meta["files"])==20 and meta["timeframe"]=="30Min" and sorted(meta["assets"])==SYMS
    assert meta["scope"]==[str(FIRST),str(LAST)]
    pre,reg = {},{}
    for src,h in meta["files"].items():
        p = Path(src)
        assert p.parent.resolve()==PRE.resolve()
        data = p.read_bytes()
        assert sha256(data).hexdigest()==h
        pack = json.loads(gzip.decompress(data))
        assert all(pack["request"][k]==v for k,v in {"feed":"sip","adjustment":"split","timeframe":"30Min"}.items())
        for page in pack["pages"]:
            for k,bars in page["bars"].items():
                assert k in SYMS
                for bar in bars:
                    d,s = slot(bar,30)
                    if s not in (510,930) or d not in days or not FIRST<=d<=LAST:
                        continue
                    if s==510 and not (bar["n"]>0 and 0<bar["l"]<=bar["c"]<=bar["h"]):
                        continue
                    tgt = pre if s==510 else reg
                    assert (d,k) not in tgt or tgt[d,k]==bar["c"]
                    tgt[d,k] = bar["c"]
    digest = sha256(b"day,SOXL,SOXS,SPY\n")
    for d in days:
        if FIRST<=d<=LAST:
            values = [str(float(pre[d,k])) if (d,k) in pre else "" for k in SYMS]
            digest.update((str(d)+","+",".join(values)+"\n").encode())
    assert digest.hexdigest()==json.loads(Path("r209/inputs.json").read_bytes())["sha256"]
    return pre,reg


def read15():
    blob = (SIP/"manifest.json").read_bytes()
    assert sha256(blob).hexdigest()==json.loads(Path("r66/checks.json").read_bytes())["manifest"]
    meta = json.loads(blob)
    assert [meta[k] for k in ("symbol","adjustment","feed","timeframe")]==["SOXS","split","sip","15Min"]
    highs = {}
    for p in meta["pages"]:
        buf = (SIP/p["path"]).read_bytes()
        assert sha256(buf).hexdigest()==p["sha256"]
        bars = json.loads(buf)["bars"]["SOXS"]
        assert len(bars)==p["rows"]
        for bar in bars:
            d,t = slot(bar,15)
            if t in (570,585):
                assert (d,t) not in highs or highs[d,t]==bar["h"]
                highs[d,t] = bar["h"]
    return {d:max(highs[d,570],highs[d,585]) for d,t in highs if t==570 and (d,585) in highs}


def sample(days,pre,high):
    dates = list(days)
    c = 1/np.array([days[d]["SOXS"] for d in dates])
    lc = np.log(c)
    r = np.diff(lc,prepend=np.nan)
    ew = np.sqrt(smooth(r**2))
    rows,ds = [],[]
    for i in range(62,len(c)-1):
        d = dates[i+1]
        if not FIRST<=d<=LAST or d not in high or not all((d,k) in pre and k in days[dates[i]] for k in SYMS):
            continue
        bull,g,mkt = [np.log(pre[d,k]/days[dates[i]][k]) for k in SYMS]
        y = np.log(high[d]/pre[d,"SOXS"])
        rows.append([lc[i]-lc[i-21],np.log(c[i]/max(c[i-62:i+1])),r[i-20:i+1].std(ddof=1),
                     np.sqrt(np.mean(np.minimum(r[i-29:i+1],0)**2)),ew[i],g,abs(g),g*g,mkt,bull,y])
        ds.append(d)
    return np.array(ds),np.array(rows)


def walk(ds,a):
    cols = dict(S=[3,5,8],Splus=[3,5,8,9],C=list(range(9)),Cplus=list(range(10)),
                Sown=[3,5],Cown=list(range(8)),gap=[5])
    dates,parts,counts = [],[],{}
    for year in range(2017,2027):
        for m in (1,4,7,10):
            q = date(year,m,1)
            end = date(year,m+3,1) if m<10 else date(year+1,1,1)
            tr = a[ds<q]
            mask = (ds>=q)&(ds<end)
            if len(tr)<500 or not mask.any():
                continue
            te = a[mask]
            counts[str(q)] = len(tr)
            dates.extend(ds[mask])
            parts.append(np.column_stack([te[:,-1]]+[fit(tr,te,v)[0] for v in cols.values()]
                         +[np.full(len(te),tr[:,-1].mean()),np.zeros(len(te))]))
    return np.array(dates),dict(zip(["y",*cols,"U","zero"],np.vstack(parts).T)),counts


def audit(days,reg,ds,loss):
    following = dict(zip(list(days)[:-1],list(days)[1:]))
    ratios = {k:{d:reg[d,k]/days[d][k] for d in days if (d,k) in reg and k in days[d]} for k in SYMS}
    out = {}
    for period,ok in [("all",lambda d:True),("early",lambda d:d<SPLIT),("late",lambda d:d>=SPLIT)]:
        summary = {}
        for k in SYMS:
            eligible = {d:v for d,v in ratios[k].items() if ok(d)}
            worst = max(eligible,key=lambda d:abs(eligible[d]-1))
            worst_log = max(eligible,key=lambda d:abs(np.log(eligible[d])))
            nxt = following[worst]
            summary[k] = dict(day=str(worst),ratio=eligible[worst],next=str(nxt),
                              largest_abs_log_day=str(worst_log),scored=bool(nxt in ds))
        blocked = {date.fromisoformat(s["next"]) for s in summary.values()}
        sensitivity = {}
        for label,mask in [("early",ds<SPLIT),("late",ds>=SPLIT)]:
            mask &= np.array([t not in blocked for t in ds])
            sensitivity[label] = dict(n=int(mask.sum()),**{k:float(1-loss[k+"plus"][mask].sum()/loss[k][mask].sum()) for k in ("C","S")})
        out[period] = dict(worst=summary,removed=sensitivity)
    return out


def test(k,ds,y,loss):
    base = loss[k]
    gain = base-loss[k+"plus"]
    def skill(mask):
        return float(gain[mask].sum()/base[mask].sum())
    year = np.array([d.year for d in ds])
    annual = {str(t):skill(year==t) for t in sorted(set(year))}
    min_year = min(skill(year!=t) for t in set(year))
    sums = np.convolve(gain,np.ones(28),mode="valid")
    _,i,j = max((sums[t]+sums[u],t,u) for t in range(len(sums)-28) for u in range(t+28,len(sums)))
    mask = np.ones(len(ds),dtype=bool)
    mask[i:i+28] = mask[j:j+28] = False
    trim = np.ones(len(ds),dtype=bool)
    trim[np.argsort(abs(y))[-3:]] = False
    boot = {str(b):bootstrap(gain,b) for b in (28,84)}
    checks = dict(gain=skill(slice(None))>=.01,annual=min(annual.values())>0,
                  min_year=min_year>0,omit2=skill(mask)>0,drop3=skill(trim)>0,
                  own=loss[k+"plus"].mean()<loss[k+"own"].mean(),
                  p28=boot["28"]["adjusted"]<=.05,p84=boot["84"]["adjusted"]<=.05)
    if k=="C":
        checks["controls"] = loss["Cplus"].mean()<min(a.mean() for j,a in loss.items() if not j.endswith("plus"))
    return dict(skill=skill(slice(None)),years=annual,min_year=min_year,omit2=skill(mask),drop3=skill(trim),
                starts=[str(ds[i]),str(ds[j])],bootstrap=boot,failed=[k for k,v in checks.items() if not v])


def run():
    days = daily()
    pre,reg = read30(days)
    high = read15()
    ds,pred,counts = walk(*sample(days,pre,high))
    losses = {k:(v-pred["y"])**2 for k,v in pred.items() if k!="y"}
    anomalies = audit(days,reg,ds,losses)
    mask = ds>=SPLIT
    assert (~mask).sum()==744
    assert all(abs(1-losses[k+"plus"][~mask].sum()/losses[k][~mask].sum()-gain)<1e-10
               for k,gain in [("S",.0314223687264),("C",.0232366941037)])
    with Path(".local/review211.csv").open("w",encoding="utf8",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        keys = ["y","S","Splus","C","Cplus","Sown","Cown","gap","U"]
        w.writerow(["day"]+keys)
        w.writerows(zip(ds[mask],*(pred[k][mask] for k in keys)))
    loss = {k:v[mask] for k,v in losses.items()}
    tests = {k:test(k,ds[mask],pred["y"][mask],loss) for k in ("S","C")}
    status = "BLOCKED" if mask.sum()<500 or len(set(t.year for t in ds[mask]))<3 else "REJECTED"
    return dict(freeze=LOCK,status=status,n=int(mask.sum()),tests=tests,anomalies=anomalies,training=counts,
                mse={k:float(v.mean()) for k,v in loss.items()},
                method="Independent Agent, zoneinfo session slots, augmented least squares, explicit circular blocks")


if __name__=="__main__":
    result = run()
    Path("r211").mkdir(exist_ok=True)
    Path("r211/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(result["status"],result["n"],result["tests"],result["anomalies"])
