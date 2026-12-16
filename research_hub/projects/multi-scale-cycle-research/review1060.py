"""EMPLOYMENT-NOWCAST 1.0. Independent raw-source replay of e67bcc565391dcfed2bde35b5e63095ce393747d."""
import csv
import hashlib
import json
import math
from statistics import median, pstdev
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import openpyxl
import xlrd


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / ".local/spf426"
HASH = {
    "employMvMd.xlsx": "2c12e798f5665982d7eccdb180aee3d73b77f95e1d4c642abc542ea35898b519",
    "employ_level_first_second_third.xlsx": "142bdb8cbf06a40415dfd424d7f139b663b11491732403dc30cc89ca175a150e",
    "Release_-Dates-Employment_Situation-BLS.xls": "b583847169fd5ca4074917e1105887b0bc5b8e3b4d2f9576023388b5b57565ee",
    "iptMvMd.xlsx": "8bb59c9c1632fe78f2c6910abe38295adba288ae6f7e0f074189c3da8996eaa4",
    "bls1034.csv": "ec9e298bc20404fbacf797631e367c952591c0dcabae454b9efeffe0b7f40fe2",
    "g17dates1060.csv": "8866385f69535fde659c8ccc960a53c5fab888c1a94048bdbc6f18c3a98a03cc",
    "r156/releases.csv": "aea202c960cb85b7bc0d86af19ac7253c2f8beb65bfb802fb7957b2695a3824c",
}


def number(ym):
    year, month = map(int, ym.replace(":", "-").split("-"))
    assert 1 <= month <= 12
    return 12 * year + month - 1


def stamp(t):
    return f"{t//12:04d}-{t%12+1:02d}"


BEGIN = number("1966-01")
FINAL = number("2026-09")


def raw(name):
    src = ROOT if name.endswith(".csv") else SOURCE
    data = (src / name).read_bytes()
    if name.endswith(".csv"):
        data = data.replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != HASH[name]:
        raise ValueError(name)
    return data


def table(name):
    return csv.DictReader(raw(name).decode("utf8").splitlines())


def workbook(name, tab):
    payload = BytesIO()
    with ZipFile(BytesIO(raw(name))) as src, ZipFile(payload, "w") as out:
        for path in src.namelist():
            if path != "docProps/core.xml":
                out.writestr(path, src.read(path))
    book = openpyxl.load_workbook(payload, read_only=True, data_only=True)
    try:
        yield from book[tab].values
    finally:
        book.close()


def calendars():
    bk = xlrd.open_workbook(file_contents=raw("Release_-Dates-Employment_Situation-BLS.xls"))
    sheet = bk.sheet_by_name("Release dates")
    jobs = {}
    for r in range(4, 48):
        year = int(sheet.cell_value(r, 0))
        assert year == 1966 + r - 4
        for m in range(1, 13):
            value = sheet.cell_value(r, m)
            if isinstance(value, str):
                published = datetime.strptime(value.rstrip("*"), "%m/%d/%y").date()
            else:
                published = xlrd.xldate_as_datetime(value, bk.datemode).date()
            jobs[year*12 + m-1] = published
    for row in table("bls1034.csv"):
        if "2010-01" <= row["period"] < "2016-12":
            jobs[number(row["period"])] = date.fromisoformat(row["day"])
    for row in table("r156/releases.csv"):
        if row["name"] == "jobs" and row["verified"] == "True" and "2016-12" <= row["period"] <= "2026-09":
            jobs[number(row["period"])] = date.fromisoformat(row["day"])
    g17 = {}
    for r in table("g17dates1060.csv"):
        if "|" in r["actual"]:
            # Both December 2025 releases are outside the eligible four-month employment run.
            assert r["publication_month"] == "2025-12"
            continue
        if r["actual"]:
            t = number(r["publication_month"])
            assert t not in g17 and r["actual"].startswith(stamp(t))
            g17[t] = date.fromisoformat(r["actual"])
    return jobs, g17


def vintage(name, tab, start, first):
    rows = workbook(name, tab)
    header = next(rows)
    v0 = number(first)
    columns = {}
    for i, label in enumerate(header[1:], 1):
        v = v0 + i - 1
        assert label == f"{tab.upper()}{v//12 % 100:02d}M{v%12 + 1}", (label, stamp(v))
        columns[v] = {}
    for j, row in enumerate(rows, number(start)):
        assert number(row[0]) == j
        for v in range(max(v0, j+1), min(v0+len(columns), j+8)):
            level = row[1+v-v0]
            if isinstance(level, (int, float)) and level > 0:
                columns[v][j] = float(level)
    return columns


def build():
    jobs, g17 = calendars()
    employ = vintage("employMvMd.xlsx", "employ", "1939-01", "1964-12")
    ip = vintage("iptMvMd.xlsx", "ipt", "1919-01", "1962-11")
    rows = workbook("employ_level_first_second_third.xlsx", "DATA")
    head = [next(rows) for _ in range(5)]
    assert head[-1][:2] == ("Date", "First")
    first = {number(row[0]): row[1] for row in rows}
    valid, skipped = {}, {}

    def growth(v, j):
        return 10000 * math.log(employ[v][j] / employ[v][j-1])

    for u in range(BEGIN, FINAL+1):
        t = u+1
        if u not in jobs or jobs[u].isoformat()[:7] != stamp(t):
            skipped[stamp(u)] = "missing or delayed employment report"
            continue
        assert employ[t][u] - employ[t][u-1] == first[u], stamp(u)
        valid[u] = growth(t, u)
    assert set(skipped) == {"2025-09", "2025-10"}
    data, initial = [], []
    for u in range(BEGIN, FINAL+1):
        t, e = u+1, u-1
        if u not in valid:
            continue
        if not all(m in valid for m in (u-1, u-2, u-3)):
            skipped[stamp(u)] = "incomplete prior jobs"
            continue
        if t not in g17:
            skipped[stamp(u)] = "missing G17 date"
            continue
        gap = (g17[t] - jobs[u]).days
        if gap <= 0:
            skipped[stamp(u)] = "same day" if gap == 0 else "G17 already released"
            continue
        prior = [valid[m] for m in (u-3, u-2, u-1)]
        center = float(np.median(prior))
        shock = valid[u] - center
        revision = sum(growth(t, m) - growth(t-1, m) for m in (u-1, u-2))
        def L(v, m):
            return 100 * math.log(ip[v][m])
        try:
            y = L(t, u) - L(t, u-1)
            previous = [L(t-1, e-k) for k in (0, 1, 3, 6)]
        except KeyError:
            skipped[stamp(u)] = "IP levels unavailable"
            continue
        # Both the one-month and three-month changes end at e, in the same t-1 file.
        e0, e1, e3, e6 = previous
        x = [e0-e1, e0-e3, e3-e6, prior[-1], center, float(np.std(prior)), shock, revision]
        # Check all eight columns independently via ratios, including the telescoping revision.
        v = t-1
        def ratio(series, a, b, scale):
            return scale * math.log(series[a] / series[b])
        history = [ratio(employ[k+1], k, k-1, 10000) for k in (u-1, u-2, u-3)]
        independent = [ratio(ip[v], u-1, u-2, 100), ratio(ip[v], u-1, u-4, 100),
                       ratio(ip[v], u-4, u-7, 100), history[0], median(history), pstdev(history),
                       ratio(employ[t], u, u-1, 10000) - median(history),
                       ratio(employ[t], u-1, u-3, 10000) - ratio(employ[v], u-1, u-3, 10000)]
        assert np.allclose(x, independent, atol=1e-10, rtol=0)
        assert abs(y - ratio(ip[t], u, u-1, 100)) < 1e-10
        assert stamp(t) == str(jobs[u])[:7] == str(g17[t])[:7] and jobs[u] < g17[t]
        data.append((t, gap, x, y))
        # Archive only: reproduce the original two-month second column for traceability.
        initial.append((t, gap, [e0-e1, e1-e3, e3-e6, *x[3:]], y))
    return data, skipped, initial


def predict(data, winsor):
    dates, gaps, x, y = map(np.asarray, zip(*data))
    maturity = dates + 1
    assert np.isfinite(x).all() and np.isfinite(y).all()
    designs = dict(S=[0, 1, 2], C=list(range(6)), Sx=[0, 1, 2, 6, 7], Cx=list(range(8)))
    for i, t in enumerate(dates):
        n = int(np.count_nonzero(maturity < t))
        if n < 60:
            continue
        assert maturity[n-1] < t <= maturity[n]
        sample = np.vstack([x[:n], x[i]])
        if winsor:
            lo, hi = np.quantile(sample[:n, 6:], [.01, .99], axis=0, method="linear")
            sample[:, 6:] = sample[:, 6:].clip(lo, hi)
        avg, std = sample[:n].mean(axis=0), sample[:n].std(axis=0)
        std[std < 1e-12] = 1
        z = (sample - avg) / std
        mu = float(y[:n].mean())
        row = dict(origin=stamp(t), period=stamp(t-1), n_train=n, last_mature=stamp(maturity[n-1]),
                   gap=int(gaps[i]), y=float(y[i]), U=mu, hold=float(x[i, 0]))
        for key, cols in designs.items():
            # Augmented least squares for a penalty of four, with centered y.
            a = np.vstack([z[:n, cols], 2 * np.eye(len(cols))])
            b = np.r_[y[:n] - mu, np.zeros(len(cols))]
            coef = np.linalg.lstsq(a, b, rcond=None)[0]
            row[key] = float(mu + z[n, cols] @ coef)
        yield row


def bootstrap(delta, length):
    n = len(delta)
    columns = math.ceil(n / length)
    tail = n - (columns-1)*length
    wrapped = np.r_[delta, delta[:length]]
    def sums(width):
        return np.array([math.fsum(wrapped[i:i+width]) for i in range(n)])
    blocks, tails = sums(length), sums(tail)
    rng = np.random.default_rng(20261216)
    cutoff = 2 * math.fsum(delta)
    count = 0
    for offset in range(0, 499999, 5000):
        m = min(5000, 499999-offset)
        starts = rng.integers(n, size=(m, columns))
        assert starts.dtype == np.int64
        values = blocks[starts[:, :-1]].sum(axis=1) + tails[starts[:, -1]]
        assert np.min(abs(values-cutoff)) > 1e-10
        count += int(np.count_nonzero(values >= cutoff))
    return (1 + count)/500000


def diagnostics(rows, run_tests):
    dates = np.array([number(r["origin"]) for r in rows])
    start, mature = dates//12, (dates+1)//12
    errors = {k: np.abs([r[k]-r["y"] for r in rows]) for k in ("U", "hold", "S", "C", "Sx", "Cx")}
    summary = dict(mse={k: float(np.mean(e**2)) for k,e in errors.items()},
                   mae={k: float(np.mean(e)) for k,e in errors.items()})
    tests, comparisons = [], {}
    for model in ("Sx", "Cx"):
        for ref in (model[0], "U", "hold"):
            a, b = errors[model], errors[ref]
            delta = b**2 - a**2
            key = model+"-"+ref
            stat = dict(skill=float(delta.sum()/np.sum(b**2)), mae_gain=float(1-a.sum()/b.sum()))
            good = stat["skill"] > 0 and stat["mae_gain"] > 0
            if ref == model[0]:
                good = good and stat["skill"] >= .01
                details = {}
                for power, kind in ((2, "mse"), (1, "mae")):
                    reference = b**power
                    difference = reference - a**power
                    def gain(mask):
                        return float(difference[mask].sum()/reference[mask].sum())
                    best = np.argsort(-difference, kind="stable")[:2]
                    metrics = dict(year=min(gain((start>yr)|(mature<yr)) for yr in range(start[0], mature[-1]+1)),
                                   ex=gain((start>2021)|(mature<2020)),
                                   drop=gain(~np.isin(np.arange(len(dates)), best)),
                                   pre1990=gain(mature<1990), mid=gain((start>=1990)&(mature<2010)),
                                   later=gain(start>=2010))
                    good = good and min(metrics.values()) > 0
                    details[kind] = dict(**metrics, top=[stamp(dates[i]) for i in best])
                stat.update(details)
            stat["passed"] = good
            comparisons[key] = stat
            if run_tests:
                for length in (6, 12):
                    p = bootstrap(delta, length)
                    tests.append(dict(model=model, control=ref, L=length, p=p, adjusted=min(1.,864*p)))
    summary["comparisons"] = comparisons
    return summary, tests


def run(data, excluded):
    rows = list(predict(data, True))
    raw_rows = list(predict(data, False))
    assert all(r[k] == s[k] for r, s in zip(rows, raw_rows) for k in ("origin", "y", "S", "C", "U", "hold"))
    main, tests = diagnostics(rows, True)
    sensitive, _ = diagnostics(raw_rows, False)
    signs = [sum(r["y"]*d>0 for r in rows) for d in (-1, 1)]
    years = len({r["origin"][:4] for r in rows})
    supported = len(rows) >= 60 and years >= 8 and min(signs) >= 10
    passed = all(test["adjusted"] <= .05 for test in tests) and all(s["passed"] for s in main["comparisons"].values())
    report = dict(status=("HISTORICAL_LIMITED" if passed else "REJECTED") if supported else "BLOCKED",
                  n=len(rows), eligible=len(data), years=years, positive=signs[1], negative=signs[0],
                  first=rows[0]["origin"], final=rows[-1]["origin"], excluded_by_period=excluded,
                  gap_days=[min(r["gap"] for r in rows), max(r["gap"] for r in rows)],
                  winsor=main, raw=sensitive, tests=tests)
    return rows, report


def write(folder, name, rows, report):
    with (folder / (name + ".csv")).open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (folder / (name + ".json")).write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8")


if __name__ == "__main__":
    folder = ROOT / "r1060"
    folder.mkdir(exist_ok=True)
    data, excluded, initial = build()
    rows, report = run(data, excluded)
    write(folder, "independent", rows, report)
    first_rows, first_report = run(initial, excluded)
    assert all(a[k] == b[k] for a,b in zip(rows, first_rows) for k in
               ("origin", "period", "n_train", "last_mature", "gap", "y", "U", "hold"))
    write(folder, "initial", first_rows, first_report)
    print({k:v for k,v in report.items() if k not in ("winsor","raw")})
    print(report["winsor"])
    print("unclipped", {k:v["skill"] for k,v in report["raw"]["comparisons"].items()})
