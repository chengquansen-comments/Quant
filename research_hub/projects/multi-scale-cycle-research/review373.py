"""Independent historical check of CPI release precision and SOXS SIP timing. Run python -B review373.py."""
from pathlib import Path
from datetime import date,datetime,timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal,ROUND_HALF_UP
from bisect import bisect_left
from hashlib import sha256
import csv,json,sys,subprocess
import numpy as np

LOCK = "0f062f1d536069eb8bb25fd7cac166091f02f79a"
SIP = Path("H:/Quant/data/local/soxs_template/refill_intraday_inputs/20261107T140253_663650Z")
NY = ZoneInfo("America/New_York")
FIELDS = ["news","after","preopen","regular"]


def read(p):
    with open(p,encoding="utf8") as stream:
        return list(csv.DictReader(stream))


def price_events(days):
    control = json.loads(Path("r66/checks.json").read_bytes())
    blob = (SIP/"manifest.json").read_bytes()
    assert sha256(blob).hexdigest()==control["manifest"]
    m = json.loads(blob)
    assert [m[k] for k in ("symbol","timeframe","adjustment","feed")]==["SOXS","15Min","split","sip"]
    rows = {}
    for page in m["pages"]:
        buf = (SIP/page["path"]).read_bytes()
        assert sha256(buf).hexdigest()==page["sha256"]
        bars = json.loads(buf)["bars"]["SOXS"]
        assert len(bars)==page["rows"]
        for b in bars:
            t = datetime.fromisoformat(b["t"]).astimezone(NY)
            slot = 60*t.hour+t.minute
            d = t.date()
            if d not in days or slot not in (495,510,525,570,585):
                continue
            assert t.second==0 and b["n"]>0 and 0<b["l"]<=min(b["o"],b["c"])<=max(b["o"],b["c"])<=b["h"]
            assert (d,slot) not in rows or rows[d,slot]==b
            rows[d,slot]=b
    assert len(rows)==5*len(days)
    for d in days:
        p = np.array([rows[d,j][field] for j,field in [(495,"c"),(510,"c"),(525,"c"),(570,"o"),(585,"c")]])
        v = np.log(p[1:]/p[:-1])
        assert abs(v.sum()-np.log(p[-1]/p[0]))<1e-12
        yield dict(zip(FIELDS,v))


def points(series,month):
    out = {}
    yr,mo = month
    for t in series["data"]:
        if not t["value"]:
            continue
        label = t["tooltext"].split("{br}")[1]
        a,b = [int(z) for z in label.split("/")]
        d = date(yr+(a<mo),a,b)
        assert d not in out
        out[d] = Decimal(t["value"])
    return out


def events():
    for name in ("freeze373.md","r370/releases.csv","r156/releases.csv","r306/notices.csv",
                 "r367/input.json","snapshot.json","r66/checks.json"):
        data = subprocess.check_output(["git","show",LOCK+":./"+name])
        assert data.replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    p = Path(".local/bars.csv")
    assert sha256(p.read_bytes()).hexdigest()==json.loads(Path("snapshot.json").read_bytes())["inputs"]["bars"]
    sessions = [date.fromisoformat(r["day"]) for r in read(p) if r["symbol"]=="SOXX" and r["quality"]=="PASS"]
    assert sessions==sorted(set(sessions))
    doc = Path(".local/month367.json").read_bytes()
    assert sha256(doc).hexdigest()==json.loads(Path("r367/input.json").read_bytes())["sha256"]
    charts = {tuple(map(int,r["chart"]["subcaption"].split("-"))):r for r in json.loads(doc)}
    released = {r["url"]:r for r in read("r156/releases.csv") if r["name"]=="cpi" and r["verified"]=="True"}
    prior = {date.fromisoformat(released[r["source"]]["day"]):r["target"] for r in read("r306/notices.csv")
             if r["type"]=="Consumer Price Index"}
    observed = sorted(prior)
    rows = {}
    audit = {}
    for r in read("r370/releases.csv"):
        event = released[r["url"]]
        month = tuple(map(int,event["period"].split("-")))
        d = date.fromisoformat(event["day"])
        assert d in sessions and d not in rows and r["url"].endswith(d.strftime("cpi_%m%d%Y.htm"))
        last_notice = observed[bisect_left(observed,d)-1]
        assert prior[last_notice]==str(d)
        cutoff = sessions[bisect_left(sessions,d)-1]
        chart = {u["seriesname"]:u for u in charts[month]["dataset"]}
        rows[d] = {}
        bounds = {}
        for key,series in [("core","Core CPI Inflation"),("headline","CPI Inflation")]:
            act = points(chart["Actual "+series],month)
            pred = points(chart[series],month)
            assert set(act)=={d}, (str(d),list(act))
            shown = Decimal(r[key])
            assert act[d].quantize(Decimal("0.1"),rounding=ROUND_HALF_UP)==shown
            stamp = max(t for t in pred if t<=cutoff)
            assert d-timedelta(days=7)<=stamp<=cutoff<d
            value = pred[stamp]
            rows[d][key+"_release"] = float(shown-value)
            rows[d][key+"_exact"] = float(act[d]-value)
            rows[d][key+"_both"] = float(shown-value.quantize(Decimal("0.1"),rounding=ROUND_HALF_UP))
            bounds[key] = str(stamp)
        audit[str(d)] = dict(period=event["period"],notice=str(last_notice),cutoff=str(cutoff),forecasts=bounds)
    assert len(rows)==48
    days = sorted(rows)
    for d,prices in zip(days,price_events(days)):
        rows[d].update(prices)
    keys = ["core_release","core_exact","core_both",*FIELDS]
    with Path(".local/review373.csv").open("w",encoding="utf8",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["day",*keys])
        for d in days:
            w.writerow([d,*[rows[d][name] for name in keys]])
    return days,{k:np.array([rows[d][k] for d in days]) for k in rows[days[0]]},audit


def describe(x,y):
    keep = np.ones(len(x),dtype=bool)
    keep[np.argsort(-abs(x),kind="stable")[:2]] = False
    return dict(n=len(x),pearson=float(np.corrcoef(x,y)[0,1]),same_sign=int((x*y>0).sum()),
                nonzero_pairs=int((x*y!=0).sum()),drop_two=float(np.corrcoef(x[keep],y[keep])[0,1]))


def permute(years,x,y,direction):
    rng = np.random.default_rng(20261215)
    dx = x-x.mean()
    dy = y-y.mean()
    z = np.empty((19999,len(x)))
    for yr in sorted(set(years)):
        ix = np.flatnonzero(years==yr)
        order = np.argsort(rng.random((19999,len(ix))),axis=1)
        z[:,ix] = dx[ix][order]
    norm = np.linalg.norm(dx)*np.linalg.norm(dy)
    observed = (dx@dy)/norm
    sim = (z@dy)/norm
    hits = int((direction*sim>=direction*observed).sum())
    raw = (hits+1)/20000
    return dict(pearson=float(observed),hits=hits,raw=raw,adjusted=min(1.,24*raw))


def run():
    days,columns,audit = events()
    year = np.array([d.year for d in days])
    summaries = {}
    for label,mask in [("early",year<2025),("late",year>=2025),("all",year>0)]:
        summaries[label] = {k:{f:describe(x[mask],columns[f][mask]) for f in FIELDS}
                            for k,x in columns.items() if k not in FIELDS}
    tests = {name:permute(year,columns["core_release"],columns[name],direction)
             for name,direction in [("news",1),("regular",-1)]}
    return dict(freeze=LOCK,status="DESCRIPTIVE_ONLY",n=len(days),tests=tests,summary=summaries,
                alignment=audit,matched_rounding=dict(core=48,headline=48),
                method="Independent point timestamps, Decimal one-place rounding and raw SIP prices, within-year permutations",
                environment=dict(python=sys.version,numpy=np.__version__,invocation="python -B review373.py"))


if __name__=="__main__":
    result = run()
    Path("r373").mkdir(exist_ok=True)
    Path("r373/independent.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(result["tests"])
    for tag,r in result["summary"].items():
        print(tag,r["core_release"])
        print("sensitivity",[(k,r[k]["news"]["pearson"],r[k]["regular"]["pearson"]) for k in ["core_exact","core_both"]])
