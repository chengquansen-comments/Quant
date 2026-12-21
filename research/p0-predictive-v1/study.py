"""P0 factor forecasting study. Python 3.11 + NumPy. No network or trading."""
import argparse
import csv
from datetime import date
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys

for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[var] = "1"
import numpy as np

ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent / "cross-library-factors-v1"
P = json.loads((ROOT / "protocol.json").read_bytes())
ASSETS = P["assets"]
TARGETS = list(P["labels"])
YEARS = P["folds"]
MODELS = ["mean", "gate", "base", "plus"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def export():
    sys.path.insert(0, str(PARENT))
    import audit
    days, prices, verified = audit.load()
    check(next(iter(verified.values()))["ledger.json"] == P["ledger_sha256"], "Archive mismatch")
    with (ROOT / "returns.csv").open("w", newline="", encoding="ascii") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["day_utc20", *ASSETS])
        for i in range(1, len(days)):
            w.writerow([days[i], *(math.log(prices[a][i]/prices[a][i-1]) for a in ASSETS)])


def inputs():
    panel = gzip.decompress((PARENT / "daily.csv.gz").read_bytes())
    check(sha(panel) == P["parent_panel_sha256"], "Factor panel mismatch")
    check(sha((PARENT / "protocol.json").read_bytes().replace(b"\r\n", b"\n"))
          == P["parent_protocol_sha256"], "Parent protocol mismatch")
    rows = list(csv.DictReader(panel.decode().splitlines()))
    days = [r["day_utc20"] for r in rows]
    check(days[0] == P["warmup"] and days[-1] == P["end"] and
          np.all(np.diff(np.array(days, dtype="datetime64[D]").astype(int)) == 1), "Calendar gap")
    text = (ROOT / "returns.csv").read_text(encoding="ascii")
    check(sha(text.encode()) == "34411c767987d95036d5821584bc2271d9d8869c6df460646bafef341f92311e",
          "Return series changed")
    data = list(csv.DictReader(text.splitlines()))
    check([r["day_utc20"] for r in data] == days[1:], "Return date mismatch")
    ret = np.array([[0.]*3] + [[float(r[a]) for a in ASSETS] for r in data])
    check(np.isfinite(ret).all(), "Non-finite returns")
    fields = [P[g][k] for g in "AB" for k in ("gate", "modifier")]
    fields += ["risk.realized_vol", "momentum.risk_adjusted"]
    x = {k: np.array([[float(r[k+"/"+a] or "nan") for a in ASSETS] for r in rows]) for k in fields}
    # Check the daily inputs from independently reconstructed normalized closes.
    logp = ret.cumsum(axis=0)
    price = np.exp(logp)
    start = days.index(P["train_start"])
    for t in range(start, len(days)):
        v = ret[t-20:t+1].std(axis=0, ddof=1)
        prior = ret[t-63:t]
        ref = [logp[t]-logp[t-55:t].max(axis=0), v/ret[t-62:t+1].std(axis=0, ddof=1)-1,
               price[t]/price[t-24:t+1].mean(axis=0)-1,
               (prior.mean(axis=0)-ret[t])/prior.std(axis=0, ddof=1),
               v*math.sqrt(365.25), (logp[t]-logp[t-21])/(v*math.sqrt(21))]
        check(np.allclose([x[k][t] for k in fields], ref, rtol=0, atol=1e-9), days[t])
    x["past"] = logp - np.roll(logp, 5, axis=0)
    return days, x, logp


def labels(logp, past, h, offset):
    n = len(logp)-h-offset
    path = np.stack([logp[offset+k:offset+k+n]-logp[offset:offset+n] for k in range(h+1)])
    r = path[-1]
    out = np.full((*past.shape, 4), np.nan)
    out[:n] = np.stack([r, -np.expm1(path.min(axis=0)), r > 0, r*past[:n] > 0], axis=-1)
    return out


def predict(train, test, y, weights):
    mu = np.average(train, axis=0, weights=weights)
    sd = np.sqrt(np.average((train-mu)**2, axis=0, weights=weights))
    def design(a):
        return np.column_stack((np.ones(len(a)), (a-mu)/np.where(sd < 1e-12, np.inf, sd)))
    a, b = design(train), design(test)
    reg = np.eye(a.shape[1])*P["ridge"]
    reg[0, 0] = 0.
    at = a.T * weights
    pred = np.empty((len(test), 4))
    pred[:, :2] = b @ np.linalg.solve(at @ a + reg, at @ y[:, :2])
    pred[:, 1] = np.clip(pred[:, 1], 0, 1)
    def sigmoid(z):
        return 1/(1+np.exp(-np.clip(z, -40, 40)))
    for k in (2, 3):
        if np.ptp(y[:, k]) == 0:
            pred[:, k] = y[0, k]
            continue
        coef = np.zeros(len(reg))
        for _ in range(100):
            p = sigmoid(a @ coef)
            delta = np.linalg.solve((at*(p*(1-p))) @ a + reg, at @ (p-y[:, k])+reg @ coef)
            coef -= delta
            if np.max(np.abs(delta)) < 1e-10:
                break
        else:
            raise ArithmeticError("Logistic did not converge")
        pred[:, k] = sigmoid(b @ coef)
    return pred


def forecast(days, x, y, group, cut, level, h):
    gate, modifier = (x[P[group][k]] for k in ("gate", "modifier"))
    if group == "A":
        mask = (gate > cut) & (np.roll(gate, 1, axis=0) <= cut)
        modifier = np.roll(modifier, 1, axis=0)
        treated = modifier < level
    else:
        mask, treated = gate <= cut, modifier >= level
    t, j = np.where(mask)
    z = np.stack((j == 1, j == 2, gate[t,j], x["past"][t,j], x["risk.realized_vol"][t,j],
                  x["momentum.risk_adjusted"][t,j], modifier[t,j], treated[t,j],
                  gate[t,j]*treated[t,j]), axis=1)
    target = y[t,j]
    weight = 1/np.bincount(t)[t]
    first = days.index(P["train_start"])
    out, folds = [], []
    for year in YEARS:
        left = days.index(f"{year}-01-01")
        right = days.index(f"{year+1}-01-01") if year != YEARS[-1] else len(days)
        tr = (t > first) & (t+h < left-h)
        te = (t > left) & (t+h < right)
        check(tr.any() and t[tr].max()+h < left-h, "Embargo")
        folds.append(dict(year=year, train_days=len(set(t[tr])), train_assets=int(tr.sum()),
                          last_train_label=days[t[tr].max()+h], test_days=len(set(t[te])),
                          test_assets=int(te.sum()), stop=days[right-1]))
        if not te.any():
            continue
        mean = np.average(target[tr], axis=0, weights=weight[tr])
        pred = np.stack([np.tile(mean, (int(te.sum()), 1))] +
                        [predict(z[tr,:m], z[te,:m], target[tr], weight[tr]) for m in (3,6,9)], axis=1)
        check(np.isfinite(pred).all() and np.isfinite(target[te]).all(), "Bad scores")
        for idx, p in zip(np.flatnonzero(te), pred):
            out.append((int(t[idx]), int(j[idx]), year, int(treated[t[idx],j[idx]]),
                        target[idx], p, bool(t[idx]+h+1 < right)))
    return out, folds


def group_rows(rows, h, asset=None, overlap=False):
    grouped = {}
    for r in rows:
        if asset is None or r[1] == asset:
            grouped.setdefault(r[0], []).append(r)
    events = []
    for t, rs in grouped.items():
        if events and not overlap and events[-1]["year"] == rs[0][2] and t-events[-1]["t"] < max(h,10):
            continue
        arm = {r[3] for r in rs}
        events.append(dict(t=t, year=rs[0][2], arm=arm.pop() if len(arm)==1 else -1,
                           y=np.mean([r[4] for r in rs], axis=0),
                           loss=np.mean([(r[4]-r[5])**2 for r in rs], axis=0), rows=rs))
    return events


def counts(events):
    return [sum(e["arm"] == a for e in events) for a in (1,0,-1)]


def gain(loss):
    return 100*(1-loss[3]/loss[2])


def snapshot(events):
    return dict(n=counts(events), gain=gain(np.mean([e["loss"] for e in events], axis=0))
                if events else [None]*4)


def raw(events, outcome=lambda e: e["y"]):
    means = []
    for a in (1,0):
        vals = [outcome(e) for e in events if e["arm"] == a]
        means.append(np.mean(vals, axis=0) if vals else np.full(4, np.nan))
    return np.array([*means, means[0]-means[1]])


def bootstrap(events, days, delta):
    rng = np.random.default_rng(P["seed"])
    size, draws = P["block_days"], P["resamples"]
    sums = np.zeros((draws, 15))
    nonempty = 0
    for year in YEARS[:-1]:
        start = days.index(f"{year}-01-01")
        length = days.index(f"{year+1}-01-01")-start
        m = math.ceil(length/size)
        blocks = np.zeros((m,15))
        for e in events:
            if e["year"] != year:
                continue
            b = blocks[(e["t"]-start)//size]
            b[:4] += e["loss"][2]-e["loss"][3]
            b[4] += 1
            if e["arm"] >= 0:
                i = 5 if e["arm"] else 10
                b[i:i+4] += e["y"]
                b[i+4] += 1
        nonempty += int(np.sum(blocks[:,4] > 0))
        sums += rng.multinomial(m, [1/m]*m, size=draws) @ blocks
    v = sums[sums[:,4]>0]
    boot = v[:,:4]/v[:,4:5]
    p = (1+np.sum(np.abs(boot-delta) >= np.abs(delta), axis=0))/(len(v)+1)
    v = sums[(sums[:,9]>0) & (sums[:,14]>0)]
    raw_boot = v[:,5:9]/v[:,9:10]-v[:,10:14]/v[:,14:15]
    return dict(blocks=nonempty, p=p if nonempty >= 8 else [None]*4,
                ci=np.quantile(boot, [.025,.975], axis=0), raw_draws=len(v),
                raw_ci=np.quantile(raw_boot,[.025,.975],axis=0) if len(v) else None)


def detail(events, rows, folds, delayed, days, h):
    review = [e for e in events if e["year"] < YEARS[-1]]
    hold = [e for e in events if e["year"] == YEARS[-1]]
    losses = np.array([e["loss"] for e in review])
    loss = losses.mean(axis=0)
    delta = losses[:,2]-losses[:,3]
    raw_means = raw(review)
    test = bootstrap(review, days, delta.mean(axis=0))
    impact = []
    for k in range(4):
        d = delta[:,k]
        order = np.argsort(-d, kind="stable")
        positive = np.maximum(d, 0)
        impact.append(dict(positive=int((d>0).sum()), negative=int((d<0).sum()),
                           best_days=[days[review[i]["t"]] for i in order[:3]],
                           positive_share=[positive[order[:m]].sum()/positive.sum() for m in (1,3)],
                           removed=[gain(losses[order[m:]].mean(axis=0))[k] for m in (1,3)]))
    common = [e for e in review if e["rows"][0][6]]
    def next_y(e):
        return np.mean([delayed[r[0],r[1]] for r in e["rows"]], axis=0)
    rolling = [r for r in rows if r[2] < YEARS[-1]]
    return dict(n=counts(review), raw=raw_means, loss=loss, gain=gain(loss),
                delta=delta.mean(axis=0), impact=impact, **test, folds=folds,
                annual=[snapshot([e for e in events if e["year"]==yr]) for yr in YEARS],
                hold_raw=raw(hold), hold_loss=np.mean([e["loss"] for e in hold],axis=0),
                delay=dict(n=counts(common), now=raw(common)[2], later=raw(common,next_y)[2]),
                overlap=snapshot(group_rows(rolling,h,overlap=True)),
                coins=[snapshot(group_rows(rolling,h,j)) for j in range(3)])


def correct(results):
    tests = [(r["p"][k] if r["p"][k] is not None else 1., key,k)
             for key,r in results.items() for k in range(4)]
    check(len(tests)==24, "Test family")
    adj = 0.
    for i,(p,key,k) in enumerate(sorted(tests)):
        adj = max(adj,min(1.,p*(len(tests)-i)))
        r = results[key]
        r.setdefault("holm",[None]*4)[k] = adj
        annual = r["annual"]
        gates = dict(positive=r["gain"][k]>0, corrected=adj<=.05, arms=min(r["n"][:2])>=10,
                     support=r["blocks"]>=8, deletion=min(r["impact"][k]["removed"])>0,
                     years=sum(a["gain"][k]>0 for a in annual[:-1])>=2,
                     hold_positive=annual[-1]["gain"][k]>0, hold_arms=min(annual[-1]["n"][:2])>=5,
                     primary=int(key[1:])==P["primary_h"])
        r.setdefault("failed", [[] for _ in range(4)])[k] = [g for g,ok in gates.items() if not ok]


def clean(v):
    if isinstance(v, dict):
        return {k:clean(a) for k,a in v.items()}
    if isinstance(v, (np.ndarray, list, tuple)):
        return [clean(a) for a in v]
    if isinstance(v, (float, np.floating)):
        return float(f"{v:.12g}") if math.isfinite(v) else None
    return v


def run():
    days,x,logp = inputs()
    results,grid = {},{}
    stream = io.StringIO()
    writer = csv.writer(stream,lineterminator="\n")
    writer.writerow(["spec","origin","maturity","asset","treated","nonoverlap"] +
                    [m+"_"+k for m in ["actual",*MODELS] for k in TARGETS])
    for h in P["horizons"]:
        y, delayed = [labels(logp, x["past"], h, offset) for offset in (0,1)]
        for g in "AB":
            key = g+str(h)
            grid[key] = []
            for i,cut in enumerate(P[g]["cuts"]):
                for j,level in enumerate(P[g]["levels"]):
                    rows,folds = forecast(days,x,y,g,cut,level,h)
                    events = group_rows(rows,h)
                    review = [e for e in events if e["year"]<YEARS[-1]]
                    hold = [e for e in events if e["year"]==YEARS[-1]]
                    grid[key].append(dict(cut=cut, level=level, **snapshot(review),
                                          diff=raw(review)[2], hold=snapshot(hold)))
                    if i==j==1:
                        results[key] = detail(events,rows,folds,delayed,days,h)
                        selected = {e["t"] for e in events}
                        for t,a,_,flag,yy,pp,_ in rows:
                            writer.writerow([key,days[t],days[t+h],ASSETS[a],flag,int(t in selected),
                                             *(f"{v:.12g}" for v in np.r_[yy,pp.flatten()])])
    correct(results)
    obj = clean(dict(id=P["id"], targets=TARGETS, models=MODELS, years=YEARS, assets=ASSETS,
                     results=results, grid=grid))
    return {"results.json":json.dumps(obj,separators=(",",":"),allow_nan=False)+"\n",
            "predictions.csv.gz":stream.getvalue()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-ledger", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.from_ledger:
        export()
    outputs = run()
    for name, data in outputs.items():
        path = ROOT/name
        if args.verify:
            saved = gzip.decompress(path.read_bytes()).decode() if name.endswith(".gz") else path.read_text()
            check(saved==data, name+" differs")
        elif name.endswith(".gz"):
            path.write_bytes(gzip.compress(data.encode(), mtime=0))
        else:
            path.write_bytes(data.encode())
        print(name, len(data), sha(data.encode()))
