"""CONDITIONAL-LEADS 1.1. Independent historical audit at 09543da1c0ac20fdf66956729b952d64bad75d31."""
import csv
import hashlib
import json
import math
from contextlib import ExitStack
from io import BytesIO
from pathlib import Path
from statistics import NormalDist
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / ".local/spf426"
FIELDS = ("INDPRO", "CPIAUCSL", "FEDFUNDS", "BAA", "AAA", "GS10", "TB3MS")


def month(ym):
    year, m = map(int, ym.split("-"))
    return 12 * year + m - 1


def stamp(t):
    return f"{t//12:04d}-{t%12+1:02d}"


FIRST = month("1999-09")
END = month("2026-11")


def checked(blob, sha):
    if hashlib.sha256(blob).hexdigest() != sha:
        raise ValueError("Source fingerprint failed: " + sha)
    return blob


def read():
    def register(name, sha):
        data = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
        return checked(data, sha).decode("utf8")
    index = json.loads(register("r432/archives.json", "bff23db3c851ac734e781d9de9357c5a9e304817d0516b9ca8390f6b4a276817"))
    catalog = register("r437/months.csv", "f76a88aae1e36d1fa59d2f7182fe4fcd0c49c17e6e269b029ccabaa220908ac8")
    books = {}
    with ExitStack() as stack:
        archives = {}
        for mode, name in zip(("historical", "published"), list(index)[:2]):
            blob = checked((INPUT / name).read_bytes(), index[name])
            archives[mode] = stack.enter_context(ZipFile(BytesIO(blob)))
        for r in csv.DictReader(catalog.splitlines()):
            v = month(r["vintage"])
            if v > END-1:
                continue
            y, m = r["vintage"].split("-")
            assert r["vintage"] in r["path"] or y + "m" + m in r["path"]
            assert stamp(v-1) == r["end"] and stamp(v+1) == r["known"]
            mode = "historical" if v < month("2015-01") else "published"
            assert mode == r["mode"] and v not in books
            data = (INPUT / r["path"]).read_bytes() if y == "2026" else archives[mode].read(r["path"])
            lines = checked(data, r["sha256"]).decode("utf-8-sig").splitlines()
            # The longest target and hold both require 13 consecutive monthly levels.
            obs = {}
            for row in csv.DictReader([lines[0], *lines[-13:]]):
                mm, day, yy = map(int, row["sasdate"].split("/"))
                t = yy * 12 + mm - 1
                assert 1 <= mm <= 12 and day == 1 and t not in obs
                ind, prices, funds, baa, aaa, long, bill = (float(row[k]) if row[k].strip() else math.nan for k in FIELDS)
                obs[t] = dict(I=ind, P=prices, M=funds, C=baa-aaa, slope=long-bill)
            assert list(obs) == list(range(v-13, v))
            books[v] = obs
    assert set(books) == set(range(FIRST-1, END)) - {month("2026-08")}
    return books


def change(sheet, key, start, stop):
    if sheet is None:
        return math.nan
    window = [sheet[j][key] for j in range(start, stop+1)]
    if not all(map(math.isfinite, window)):
        return math.nan
    if key in ("I", "P"):
        assert min(window) > 0
        return round(100 * math.log(window[-1] / window[0]), 10)
    return round(window[-1]-window[0], 10)


def panel(books):
    own, common = [], []
    for t in range(FIRST, END-7):
        v, e = t-1, t-2
        sheet = books.get(v)
        if sheet is None:
            continue
        latest = {k: change(sheet, k, e-3, e) for k in "IPMC"}
        prior = {k: change(sheet, k, e-6, e-3) for k in "IPMC"}
        row = [latest["M"], prior["M"], latest["I"], latest["P"], prior["I"], prior["P"],
               sheet[e]["slope"], sheet[e]["C"], prior["C"], latest["C"]]
        if not all(map(math.isfinite, row)):
            continue
        def pair(k, h):
            hold = change(sheet, k, e-h, e)
            target = change(books.get(t+h+1), k, t, t+h) if t+h+2 <= END else math.nan
            return target, hold
        y, hold = pair("M", 6)
        if not math.isfinite(y+hold):
            continue
        own.append((t, row, y, hold))
        if all(math.isfinite(a) for k in "IPMC" for h in (1, 3, 6, 12) for a in pair(k, h)):
            common.append((t, row, y, hold))
    return own, common


def regression(common):
    t, x, y, _ = map(np.array, zip(*common))
    n = len(t)
    x = (x - x.mean(axis=0)) / x.std(axis=0)
    design = np.column_stack([np.ones(n), x])
    k = design.shape[1]
    coef = np.linalg.lstsq(design, y, rcond=None)[0]
    residuals = y - design @ coef
    rest, source = design[:, :-1], design[:, -1]
    innovation = source - rest @ np.linalg.lstsq(rest, source, rcond=None)[0]
    effect = float((innovation @ y)/(innovation @ innovation))
    assert abs(effect - coef[-1]) < 1e-12
    # Sandwich contribution of the residualized spread change. Missing dates contribute zero.
    score = innovation * residuals / (innovation @ innovation)
    calendar = np.zeros(t[-1]-t[0]+1)
    calendar[t-t[0]] = score
    distances = abs(t[:, None] - t[None, :])
    result = dict(common_n=n, common_first=stamp(t[0]), common_final=stamp(t[-1]), effect=effect,
                  common_missing=[stamp(j) for j in range(t[0], t[-1]+1) if j not in set(t)])
    critical = NormalDist().inv_cdf(1-0.025/48)
    result["critical"] = critical
    for width in (9, 15):
        value = calendar @ calendar
        for lag in range(1, width+1):
            value += 2 * (1 - lag/(width+1)) * (calendar[:-lag] @ calendar[lag:])
        se = math.sqrt(value*n/(n-k))
        # Check with the full regression and an explicit calendar-month kernel.
        kernel = np.maximum(0, 1 - distances/(width+1))
        scores = residuals[:, None]*design
        inverse = np.linalg.inv(design.T @ design)
        sandwich = inverse @ scores.T @ kernel @ scores @ inverse
        assert abs(se - math.sqrt(sandwich[-1,-1]*n/(n-k))) < 1e-12
        result[f"se{width}"] = se
        result[f"interval{width}"] = [effect-critical*se, effect+critical*se]
        result[f"pointwise{width}"] = [effect-1.96*se, effect+1.96*se]
    return result


def forecast(own):
    t, x, y, hold = map(np.array, zip(*own))
    models = dict(S=[0, 1], Sx=[0, 1, 9], C=list(range(9)), Cx=list(range(10)))
    mature = t + 8
    for i, now in enumerate(t):
        use = mature < now
        n = int(use.sum())
        if n < 60:
            continue
        assert mature[n-1] < now <= mature[n] <= mature[i] <= END
        center = x[use].mean(axis=0)
        sd = x[use].std(axis=0)
        sd[sd < 1e-12] = 1
        z = (x[use]-center)/sd
        test = (x[i]-center)/sd
        mean = float(y[use].mean())
        row = dict(origin=stamp(now), mature=stamp(mature[i]), last=stamp(mature[n-1]), n_train=n,
                   y=float(y[i]), hold=float(hold[i]), U=mean)
        for name, cols in models.items():
            a = np.vstack([z[:, cols], 2*np.eye(len(cols))])
            b = np.r_[y[use]-mean, np.zeros(len(cols))]
            fit = np.linalg.lstsq(a, b, rcond=None)[0]
            row[name] = float(mean + test[cols] @ fit)
        yield row


def report(rows, own):
    dates = np.array([month(r["origin"]) for r in rows])
    years = dates//12
    end_years = (dates+8)//12
    errors = {key: np.abs([r[key]-r["y"] for r in rows]) for key in ("U", "hold", "S", "Sx", "C", "Cx")}
    separate = []
    for i, t in enumerate(dates):
        if not separate or t >= dates[separate[-1]]+6:
            separate.append(i)
    source = {t: cols[-1] for t, cols, *_ in own}
    signs = [sum(source[t]*d > 0 for t in dates) for d in (-1, 1)]
    comparisons = {}
    for base in ("S", "C"):
        candidate = base + "x"
        checks = {}
        for unit, power in (("mse", 2), ("mae", 1)):
            ref, pred = errors[base]**power, errors[candidate]**power
            delta = ref - pred
            def gain(mask):
                return float(delta[mask].sum()/ref[mask].sum())
            _, i, j = max((delta[i]+delta[j], i, j) for j in range(len(dates)) for i in range(j)
                          if dates[i]+6 <= dates[j])
            checks[unit] = dict(gain=gain(slice(None)), separate=gain(separate),
                                omit_two=gain(~np.isin(np.arange(len(rows)), (i, j))),
                                omit_year_min=min(gain((years > yr) | (end_years < yr))
                                                  for yr in range(years[0], end_years[-1]+1)),
                                omit_2020_21=gain((years > 2021) | (end_years < 2020)),
                                vs_U=float(1 - pred.sum()/np.sum(errors["U"]**power)),
                                vs_hold=float(1 - pred.sum()/np.sum(errors["hold"]**power)))
        checks["passed"] = checks["mse"]["gain"] >= .01 and all(min(v.values()) > 0 for v in checks.values())
        comparisons[base] = checks
    eligible = len(rows) >= 60 and len(set(years)) >= 8 and len(separate) >= 20 and min(signs) >= 10
    passed = all(v["passed"] for v in comparisons.values())
    return dict(n=len(rows), first=rows[0]["origin"], final=rows[-1]["origin"], independent=len(separate),
                negative=signs[0], positive=signs[1], comparisons=comparisons,
                mse={k: float(np.mean(e**2)) for k, e in errors.items()},
                mae={k: float(np.mean(e)) for k, e in errors.items()},
                status=("REVIEW_ONLY" if passed else "REJECTED") if eligible else "BLOCKED")


if __name__ == "__main__":
    books = read()
    own, common = panel(books)
    rows = list(forecast(own))
    audit = dict(**regression(common), **report(rows, own), eligible_n=len(own), input_count=len(books),
                 missing_vintage="2026-08", calendar="R437 known month is the vintage month plus one.")
    folder = ROOT / "r1197"
    folder.mkdir(exist_ok=True)
    with (folder / "independent.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(audit)
