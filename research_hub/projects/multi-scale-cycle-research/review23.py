"""FEE-CONDITIONAL 1.0 independent evidence. Run from project root, with
$env:PYTHONPATH='H:/Quant/data/local/ai_all_weather/.deps'; python review23.py
Requires DuckDB, NumPy, SciPy, git history and the local normalized archives.
No main implementation, fitted predictions or main results are imported.
"""
from collections import defaultdict
import csv
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import json
import subprocess

import duckdb
import numpy as np
from scipy.optimize import minimize, root
from scipy.special import expit

LOCK = "8954ef703b28e06cb66f6368baea86e15ccbdfed"
WEEK = timedelta(days=7)
DAY = timedelta(days=1)
DATA = Path("H:/Quant/data/local/data_center")
PRICE = Path(".local/bars.csv")
FIRST = date(2024, 1, 1)
END = date(2026, 10, 21)


def locked(path):
    data = subprocess.check_output(["git", "show", LOCK + ":./" + path])
    assert data.replace(b"\r\n", b"\n") == Path(path).read_bytes().replace(b"\r\n", b"\n")
    return data


def load():
    for path in ["freeze23.md", "design21.md", "confirm.py", "screen.py"]:
        locked(path)
    meta = json.loads(locked("snapshot.json"))
    manifest = (DATA / "normalized/manifest.json").read_bytes()
    assert sha256(manifest).hexdigest() == meta["manifest_sha256"]
    assert sha256(PRICE.read_bytes()).hexdigest() == meta["inputs"]["bars"]
    with PRICE.open(encoding="utf8") as file:
        source = [r for r in csv.DictReader(file) if r["symbol"] == "ETHUSDT"]
    days = [date.fromisoformat(r["day"]) for r in source]
    assert days == [days[0] + DAY*i for i in range(len(days))] and days[-1] == END
    prices = np.array([float(r["close"]) if r["quality"] == "PASS" else np.nan for r in source])
    db = duckdb.connect(config={"threads": 3})
    files = [str(DATA / f) for f in json.loads(manifest)["files"]["observations"]]
    db.read_parquet(files).create_view("archive")
    slots = defaultdict(dict)
    for k, ts, publication, v in db.execute("""
        SELECT instrument_id,observation_time,published_at,value FROM archive
        WHERE quality='PASS' AND series='funding_rate'
          AND instrument_id IN ('binance:usdm:BTCUSDT','binance:usdm:ETHUSDT')
        """).fetchall():
        t = datetime.fromtimestamp(ts/1000, timezone.utc)
        w = slots[k.split(":")[-1], t.date()]
        assert ts == publication and t.hour in [0, 8, 16] and t.minute == 0
        assert t.hour not in w and np.isfinite(v)
        w[t.hour] = v
    db.close()
    rates = {}
    for ticker, expected in json.loads(locked("r22/input.json"))["valid"].items():
        sums = {}
        for t in days:
            previous = [slots.get((ticker, t-DAY*j), {}) for j in range(1, 8)]
            if all(len(z) == 3 for z in previous):
                sums[t] = sum(z[h] for z in previous for h in (0, 8, 16))
        assert [str(min(sums)), str(max(sums)), len(sums)] == expected
        rates[ticker] = sums
    return days, prices, rates


def make_panel():
    days, prices, rates = load()
    ret = np.diff(np.log(prices), prepend=np.nan)
    ema, weight = None, 1.
    features, labels, dates = [], [], []
    eth, btc = rates["ETHUSDT"], rates["BTCUSDT"]
    for i, t in enumerate(days[:-7]):
        weight *= .94
        if np.isfinite(ret[i]):
            rv = ret[i]**2
            ema = rv if ema is None else (weight*ema + .06*rv)/(weight+.06)
            weight = 1.
        if t not in eth or t not in btc:
            continue
        assert i >= 62 and np.all(prices[i-62:i+8] > 0)
        r = ret[i-29:i+1]
        features.append([
            np.log(prices[i]/prices[i-21]),
            np.log(prices[i]/max(prices[i-62:i+1])),
            r[-21:].std(ddof=1), np.linalg.norm(np.minimum(r, 0))/np.sqrt(30),
            np.sqrt(ema), eth[t]-btc[t], np.linalg.norm(r[-5:])/np.sqrt(5),
            (eth[t]+btc[t])/2,
        ])
        dates.append(t)
        labels.append(any(prices[i+j]/prices[i] <= 1-.07 for j in range(1, 8)))
    return np.array(dates), np.array(features), np.array(labels, dtype=float)


def predict(train, y, test):
    def design(values):
        scale = np.maximum(np.std(train, axis=0), 1e-10)
        z = np.clip((values-train.mean(axis=0))/scale, -5, 5)
        return np.column_stack([np.ones(len(z)), z])
    a, b = design(train), design(test)
    penalty = np.full(a.shape[1], 10.)
    penalty[0] = 0.
    def objective(w):
        return np.logaddexp(0, (1-2*y)*(a@w)).sum() + 5*(w[1:]@w[1:])
    def grad(w):
        return a.T @ (expit(a@w)-y) + penalty*w
    sol = minimize(objective, np.zeros(len(penalty)), jac=grad, method="BFGS",
                   options={"gtol": 1e-9})
    w = sol.x
    if np.max(np.abs(grad(w))) > 1e-9:
        # Solve score equations by independent numerical differentiation on precision loss.
        w = root(grad, w, method="hybr", options={"xtol": 1e-11}).x
    assert np.max(np.abs(grad(w))) < 1e-8 and np.max(np.abs(b@w)) < 35
    return expit(b@w)


def replay():
    t, f, y = make_panel()
    specs = dict(EWMA=[4], EWMAx=[4, 5], Down=[3], Downx=[3, 5],
                 B=[0, 1, 2, 3, 4], Bx=[0, 1, 2, 3, 4, 5],
                 T=[0], TD=[0, 1], TDV=[0, 1, 2],
                 fast=[0, 1, 2, 3, 4, 6], control=[0, 1, 2, 3, 4, 7])
    output = {k: [] for k in [*specs, "U"]}
    starts = [date(year, month, 1) for year in (2024, 2025, 2026) for month in (1, 4, 7, 10)]
    sizes = {}
    for start, stop in zip(starts, starts[1:]+[END]):
        train = t < start-WEEK
        test = (t >= start) & (t < stop)
        assert train.sum() >= 500 and t[train][-1]+WEEK < t[test][0]
        sizes[str(start)] = int(train.sum())
        for k, cols in specs.items():
            output[k].extend(predict(f[train][:, cols], y[train], f[test][:, cols]))
        output["U"].extend([y[train].mean()]*int(test.sum()))
    test = t >= FIRST
    dates, labels = t[test], y[test]
    assert list(dates) == [FIRST+DAY*j for j in range((END-FIRST-WEEK).days+1)]
    with Path(".local/review23.csv").open("w", encoding="utf8", newline="") as fp:
        writer = csv.writer(fp, lineterminator="\n")
        writer.writerow(["day", "y", *output])
        writer.writerows(zip(dates, labels, *output.values(), strict=True))
    losses = {k: np.square(np.array(v)-labels) for k, v in output.items()}
    return dates, labels, losses, sizes


def circular(d):
    n = len(d)
    rng = np.random.default_rng(20261214)
    sims = []
    for i in range(0, 19999, 500):
        count = min(500, 19999-i)
        origins = rng.integers(n, size=(count, (n+27)//28))
        blocks = (origins[:, :, None]+np.arange(28)) % n
        samples = d[blocks.reshape(count, -1)[:, :n]]
        sims.extend(samples.mean(axis=1))
    means = np.asarray(sims)
    p = (1+int(np.sum(means-d.mean() >= d.mean())))/20000
    return dict(p=p, bonferroni=min(1., 9*p),
                ci=np.quantile(means, [.025, .975]).tolist())


def audit():
    t, y, losses, sizes = replay()
    years = np.array([d.year for d in t])
    phases = [np.arange(j, len(t), 7) for j in range(7)]
    counts = [int(y[i].sum()) for i in phases]
    brier = {k: v.mean() for k, v in losses.items()}
    summary = {}
    failed = []
    for k in ("EWMA", "Down", "B"):
        a, b = losses[k], losses[k+"x"]
        def score(index):
            return 1-b[index].sum()/a[index].sum()
        annual = [score(years == yr) for yr in (2024, 2025, 2026)]
        omitted = [score(years != yr) for yr in (2024, 2025, 2026)]
        phase = [score(idx) for idx in phases]
        keep = np.arange(len(t))
        omit28 = min(score((keep < i) | (keep >= i+28)) for i in range(len(t)-27))
        bs = circular(a-b)
        s = score(slice(None))
        summary[k] = dict(skill=s, annual=annual, omitted_year=omitted,
                          worst_omit28=omit28, phases=phase, **bs)
        if s < .01:
            failed.append(k+" skill")
        if sum(v > 0 for v in annual) < 2:
            failed.append(k+" annual")
        if min(omitted) <= 0:
            failed.append(k+" omit_year")
        if omit28 <= 0:
            failed.append(k+" omit28")
        if bs["bonferroni"] > .05:
            failed.append(k+" adjusted_p")
        if k == "EWMA" and sum(v > 0 for v in phase) < 5:
            failed.append(k+" phases")
    for k in ("U", "T", "TD", "TDV", "Down", "B", "fast", "control"):
        if brier["EWMAx"] >= brier[k]:
            failed.append("EWMAx vs "+k)
    if len(phases[0]) < 100 or counts[0] < 30:
        failed.append("separated counts")
    result = dict(freeze=LOCK, method="Independent Agent, raw UTC slots, explicit path labels, "
                  "BFGS and numerical score polish, explicit circular blocks",
                  first=str(t[0]), last=str(t[-1]), n=len(y), events=int(y.sum()),
                  training=sizes, separated=len(phases[0]), separated_events=counts[0],
                  phase_events=counts, brier=brier, comparisons=summary, failed=failed,
                  status="REJECTED" if failed else "HISTORICAL_ONLY")
    Path("r23").mkdir(exist_ok=True)
    Path("r23/independent.json").write_text(
        json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf8")
    print(result)


if __name__ == "__main__":
    audit()
