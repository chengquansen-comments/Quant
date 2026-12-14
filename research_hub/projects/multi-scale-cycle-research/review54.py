"""Independent R54 confirmation. No trading or portfolio controls. Run python -B review54.py."""
from datetime import date,timedelta
from pathlib import Path
from hashlib import sha256
import csv,json,subprocess
import numpy as np
from review30 import fit,smooth,bootstrap

LOCK = "909177480d130a3f4e437859bf9c877493311325"
DAY = timedelta(days=1)
SEAM = date(2025,9,4)
LAST = date(2026,12,4)


def inputs():
    for name in ("freeze54.md","clock51.py","design51.md","basket.json","review30.py",
                 "screen.py","calendar28.py","validate30.py","conditional23.py"):
        frozen = subprocess.check_output(["git","show",LOCK+":./"+name])
        assert frozen.replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    p = Path(".local/basket.csv")
    meta = json.loads(Path("basket.json").read_bytes())
    assert sha256(p.read_bytes()).hexdigest()==meta["panel_sha"] and str(SEAM)==meta["seam"]
    with p.open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    ds = np.array([date.fromisoformat(row["day"]) for row in rows])
    assert list(ds)==[date(2021,9,1)+i*DAY for i in range(1921)] and ds[-1]==LAST
    legs = np.array([[float(row[k] or "nan") for k in ("eth","sol","hype")] for row in rows])
    assert np.array_equal(np.isnan(legs[:,2]),ds<SEAM)
    assert (legs[:,:2]>0).all() and (legs[ds>=SEAM,2]>0).all()
    btc = np.array([float(row["btc"]) for row in rows])
    basket = np.array([float(row["basket"]) for row in rows])
    assert np.all(btc>0) and np.all(basket>0)
    r = np.log(legs[1:]/legs[:-1])
    growth = np.where(ds[1:]>SEAM,r.mean(axis=1),r[:,:2].mean(axis=1))
    assert np.allclose(growth,np.diff(np.log(basket)),atol=1e-12,rtol=0)
    return ds,dict(BTC20USDT=btc,Z2ALTUSDT=basket,RATIOUSDT=btc/basket)


def samples(ds,c):
    lc = np.log(c)
    ret = np.diff(lc,prepend=np.nan)
    amp = abs(ret)
    rms = np.sqrt(smooth(ret**2))
    rows = []
    for i in range(62,len(ds)-1):
        day = ds[i+1].weekday()
        rows.append([amp[i],amp[i-6:i+1].mean(),amp[i-29:i+1].mean(),
                     lc[i]-lc[i-21],np.log(c[i]/max(c[i-62:i+1])),ret[i-20:i+1].std(ddof=1),
                     np.sqrt(np.mean(np.minimum(ret[i-29:i+1],0)**2)),rms[i],
                     float(day>=5),*np.eye(7)[day],amp[i+1]])
    return ds[62:-1],ds[63:],np.array(rows)


def compare(base,alt,dates,means):
    delta = base-alt
    years = np.array([d.year for d in dates])
    def skill(mask):
        return float(delta[mask].sum()/base[mask].sum())
    all_days = skill(slice(None))
    annual = {str(y):skill(years==y) for y in sorted(set(years))}
    min_year = min(skill(years!=y) for y in set(years))
    sums = np.convolve(delta,np.ones(28),mode="valid")
    _,i,j = max((sums[k]+sums[m],k,m) for k in range(len(sums)-28)
                for m in range(k+28,len(sums)))
    retain = np.ones(len(base),dtype=bool)
    retain[i:i+28] = retain[j:j+28] = False
    omit2 = skill(retain)
    boot = {}
    for block in (28,84):
        p = bootstrap(delta,block)["p"]
        boot[str(block)] = dict(p=p,adjusted=min(1.,12*p))
    checks = dict(gain=all_days>=.01,annual=min(annual.values())>0,omit2=omit2>0,
                  vs_U=alt.mean()<means["U"],vs_type=alt.mean()<means["type"],
                  p28=boot["28"]["adjusted"]<=.05,p84=boot["84"]["adjusted"]<=.05)
    return dict(skill=all_days,years=annual,min_year=min_year,omit2=omit2,
                omitted_starts=[str(dates[i]),str(dates[j])],bootstrap=boot,
                failed=[name for name,ok in checks.items() if not ok])


def replay(symbol,dates,c):
    starts,ends,a = samples(dates,c)
    mask = (ends>SEAM)&(ends<=LAST)
    ds = starts[mask]
    assert list(ds)==[SEAM+i*DAY for i in range((LAST-SEAM).days)]
    cols = dict(C=list(range(8)),Cweekend=list(range(9)),HAR=[0,1,2],HARweekend=[0,1,2,8],
                Cfull=[*range(8),*range(9,16)],HARfull=[0,1,2,*range(9,16)])
    parts,counts = [],{}
    for y,m in [(2025,7),(2025,10),(2026,1),(2026,4),(2026,7),(2026,10)]:
        q = date(y,m,1)
        end = date(y+1,1,1) if m==10 else date(y,m+3,1)
        tr = a[ends<q]
        te = a[(starts>=q)&(starts<end)&mask]
        assert len(tr)>=500
        counts[str(q)] = len(tr)
        mt = [tr[tr[:,9+i]==1,-1].mean() for i in range(7)]
        parts.append(np.column_stack([te[:,-1]]+[fit(tr,te,v)[0] for v in cols.values()]
                    +[np.full(len(te),tr[:,-1].mean()),te[:,9:16]@np.array(mt)]))
    rows = np.vstack(parts)
    assert len(rows)==len(ds) and np.array_equal(rows[:,0],a[mask,-1])
    with Path(".local/review54-"+symbol+".csv").open("w",encoding="utf8",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["day","y",*cols,"U","type"])
        w.writerows([d,*r] for d,r in zip(ds,rows))
    loss = {k:(rows[:,i]-rows[:,0])**2 for i,k in enumerate([*cols,"U","type"],1)}
    mse = {k:float(l.mean()) for k,l in loss.items()}
    tests = {k:compare(loss[k],loss[k+"weekend"],ds,mse) for k in ("C","HAR")}
    status = "BLOCKED" if len(set(d.year for d in ds))<3 else (
        "REJECTED" if any(t["failed"] for t in tests.values()) else "HISTORICAL_PREDICTIVE")
    return dict(status=status,freeze=LOCK,n=len(ds),first=str(ds[0]),last=str(ds[-1]),training=counts,
                method="Independent Agent, geometric linking audit, augmented least squares, explicit blocks",
                mse=mse,tests=tests)


if __name__=="__main__":
    dates,prices = inputs()
    results = {k:replay(k,dates,v) for k,v in prices.items()}
    Path("r54").mkdir(exist_ok=True)
    Path("r54/independent.json").write_text(json.dumps(results,indent=2,allow_nan=False)+"\n",encoding="utf8")
    for k,v in results.items():
        print(k,v["status"],v["n"],v["tests"])
