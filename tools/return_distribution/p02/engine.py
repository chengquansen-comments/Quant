"""P02 historical Lab. Only frozen P01 features are needed; never access account state."""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2] / "reports/research/return-distribution-p01"
RULES = json.loads((HERE / "rules.json").read_text(encoding="utf8"))


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def check(file, expected):
    if sha(file) != expected:
        raise ValueError(f"changed input: {file.name}")
    return file


def read_json(file):
    return json.loads(file.read_text(encoding="utf8"))


def encoded(obj):
    return json.dumps(
        obj, ensure_ascii=False, allow_nan=False, separators=(",", ":"), sort_keys=True
    ).encode()


def write(file, obj):
    raw = encoded(obj) + b"\n"
    temp = file.with_suffix(file.suffix + ".part")
    if file.suffix == ".gz":
        with temp.open("wb") as f, gzip.GzipFile(fileobj=f, filename="", mode="wb", mtime=0) as z:
            z.write(raw)
    else:
        temp.write_bytes(raw)
    temp.replace(file)


def read(file):
    with gzip.open(file, "rb") if file.suffix == ".gz" else file.open("rb") as stream:
        return json.load(stream)


PLAN = read_json(check(ROOT / "loop/queue.json", RULES["queue_sha256"]))
check(ROOT / "loop/README.md", RULES["readme_sha256"])
AUDIT = read_json(check(ROOT / "audit.json", PLAN["input_audit_sha256"]))
GATES = PLAN["gates"]
IDS = dict(zip(RULES["model_order"], [*PLAN["baseline_ids"], *PLAN["candidate_features"]], strict=True))
FEATURES = {k: PLAN["candidate_features"][v] for k, v in IDS.items() if k.startswith("C")}
COLS = sorted(set().union(*FEATURES.values()))


def load_market(market, through):
    clock = RULES["markets"][market]
    assets = PLAN["daily_clocks"][clock]
    rows = {s: [] for s in assets}
    file = check(ROOT / "features.csv.gz", AUDIT["outputs"]["features.csv.gz"])
    with gzip.open(file, "rt", encoding="utf8") as stream:
        for r in csv.DictReader(stream):
            asset = r["asset"]
            if asset not in rows or r["day"] > through:
                continue
            if r["clock"] != clock or int(r["cutoff_at"]) != int(r["close_at"]) + 900000:
                raise ValueError("clock mismatch")
            if r["ready"] == "1":
                if int(r["available_at"]) > int(r["cutoff_at"]):
                    raise ValueError("late theoretical input")
                rows[asset].append(r)
            elif rows[asset]:
                raise ValueError("cannot bridge an interior gap")
    return {asset: Panel(asset, clock, values) for asset, values in rows.items()}


class Panel:
    def __init__(self, asset, clock, rows):
        self.asset = asset
        self.days = [r["day"] for r in rows]
        if not rows or self.days != sorted(set(self.days)):
            raise ValueError("missing or unordered sessions")
        self.annual = PLAN["support"]["periods_per_year"][clock]
        self.cut = np.array([int(r["cutoff_at"]) for r in rows])
        self.x = {k: np.array([float(r[k]) for r in rows]) for k in COLS + ["r1"]}
        if not all(np.isfinite(v).all() for v in self.x.values()) or min(self.x["rv20"]) <= 0:
            raise ValueError("bad input")
        self.n = len(rows)

    def paths(self, h):
        # Start at t+1, never include the origin's close-to-close move.
        returns = np.lib.stride_tricks.sliding_window_view(self.x["r1"][1:], h)
        y = returns.cumsum(axis=1)
        y[np.abs(y) < 1e-12] = 0
        return y


def partitions(boundary, h):
    # A label ending at boundary-h is already inside the embargo.
    eligible = np.arange(boundary - 2 * h)
    a, b = eligible[int(0.6 * len(eligible))], eligible[int(0.8 * len(eligible))]
    fit_end = a - 2 * h
    temp = int(0.8 * fit_end)
    out = dict(
        fit=np.arange(temp - 2 * h),
        residual=np.arange(temp, fit_end, h),
        select=np.arange(a, b - 2 * h, h),
        refit=np.arange(b - 2 * h),
        calibrate=np.arange(b, len(eligible), h),
    )
    for left, right in (
        ("fit", "residual"),
        ("residual", "select"),
        ("select", "calibrate"),
        ("refit", "calibrate"),
    ):
        if not len(out[left]) or not len(out[right]) or out[left][-1] + 2 * h >= out[right][0]:
            raise ValueError("invalid purged split")
    return out


def ranges(panel, split, h):
    return {
        k: dict(n=len(v), first=panel.days[v[0]], last=panel.days[v[-1]], end=panel.days[v[-1] + h])
        for k, v in split.items()
    }


def benchmark(panel, y, i, h, key, locked=None):
    n = (i if locked is None else locked) - 2 * h
    if n <= 0 or key not in ("B0", "B1", "B2"):
        raise ValueError("benchmark scope")
    if key == "B1":
        return y[max(0, n - 252) : n]
    if key == "B2":
        return y[:n] * (panel.x["rv20"][i] / panel.x["rv20"][:n, None])
    return y[:n]


def crps(sample, observed):
    # Equal-weight empirical CRPS, including multiplicity of tied paths.
    s = np.sort(sample)
    n = len(s)
    return float(np.abs(s - observed).mean() - (np.arange(1 - n, n, 2) @ s) / (n * n))


def outcomes(path):
    return np.array([path[-1], max(0.0, path.max()), max(0.0, -path.min())])


def scores(returns, u, d, truth):
    r, hi, lo = truth
    pu = float((returns > 0).mean())
    pd = float((returns < 0).mean())
    pf = float((returns == 0).mean())
    a = float(np.maximum(returns, 0).mean())
    b = float(np.maximum(-returns, 0).mean())
    return np.array(
        [
            (pu - int(r > 0)) ** 2 + (pd - int(r < 0)) ** 2 + (pf - int(r == 0)) ** 2,
            crps(returns, r),
            (a - max(0, r)) ** 2,
            (b - max(0, -r)) ** 2,
            crps(u, hi),
            crps(d, lo),
        ]
    )


def distribution(paths):
    terminal = np.expm1(paths[:, -1])
    high = np.expm1(np.maximum(0, paths.max(axis=1)))
    low = -np.expm1(np.minimum(0, paths.min(axis=1)))
    return terminal, high, low


def small_record(samples, truth, scale):
    r, u, d = samples
    return dict(
        loss=scores(r, u, d, truth).tolist(),
        p_up=float((r > 0).mean()),
        p_down=float((r < 0).mean()),
        hit_up=float((u > math.expm1(scale)).mean()),
        hit_down=float((d > -math.expm1(-scale)).mean()),
    )


def evaluate_inner(p, y, h, idx, paths):
    results = []
    for i in idx:
        truth = outcomes(np.expm1(y[i]))
        scale = p.x["rv20"][i] * math.sqrt(h / p.annual)
        s = small_record(distribution(paths(i)), truth, scale)
        results.append(
            dict(
                day=p.days[i],
                truth=truth.tolist(),
                threshold_log=scale,
                r20=p.x["r20"][i],
                rv20=p.x["rv20"][i],
                **s,
            )
        )
    losses = np.array([r["loss"] for r in results])
    return dict(status="ok", scores=losses.mean(axis=0).tolist(), rows=results)


def first_round(p, h, year):
    split = partitions(p.n, h)
    y = p.paths(h)
    key = f"{p.asset}-{h}"
    models = {
        name: evaluate_inner(p, y, h, split["select"], lambda i: benchmark(p, y, i, h, name))
        for name in ["B0", "B1", "B2"]
    }
    winners = [min(models, key=lambda k: models[k]["scores"][j]) for j in range(len(GATES))]
    return key, dict(
        year=year,
        asset=p.asset,
        h=h,
        split=ranges(p, split, h),
        models=models,
        winners=winners,
        seed_end=p.days[-1],
        vol_median=float(np.median(p.x["rv20"][split["fit"]])),
    )
