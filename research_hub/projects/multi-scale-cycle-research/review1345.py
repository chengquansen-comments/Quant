"""WEEKLY-CREDIT-DISTRIBUTION 1.0 independent raw-vintage replay."""
import csv
import hashlib
import math
from bisect import bisect_left
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np


ROOT = Path(__file__).resolve().parent
WEEK = timedelta(days=7)
SCALE = 10**10
PAIRS = ((4, 1), (13, 1), (13, 4))
REFS = ("recent", "H", "P0", "D", "A", "S", "C", "G")


def read():
    manifest = (ROOT / "r1331/registry.csv").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(manifest).hexdigest() != "fb285e37308975a1215222fae78bfefdda131a4900e528a20c6a7f30ce88254e":
        raise ValueError("Registry hash mismatch")
    entries = list(csv.DictReader(manifest.decode().splitlines()))
    assert len(entries) == len({r["file"] for r in entries}) == 150
    series = {"NFCICREDIT": {}, "NFCIRISK": {}}
    for r in entries:
        key = r["series"]
        path = ROOT / ".local/week1331" / r["file"]
        blob = path.read_bytes()
        if hashlib.sha256(blob).hexdigest() != r["sha256"] or r["status"] != "ok":
            raise ValueError(path.name)
        query = parse_qs(urlparse(r["url"]).query)
        vintages = [date.fromisoformat(v) for v in query["vintage_date"][0].split(",")]
        assert len(vintages) == int(r["n"]) and query["id"][0].split(",") == [key]*len(vintages)
        assert str(vintages[0]) == r["start"] and str(vintages[-1]) == r["end"]
        records = csv.reader(blob.decode("utf-8-sig").splitlines())
        header = next(records)
        assert header == ["observation_date"] + [key + t.strftime("_%Y%m%d") for t in vintages]
        for t in vintages:
            assert t not in series[key]
            series[key][t] = {}
        for row in records:
            d = date.fromisoformat(row[0])
            assert d.weekday() == 4
            for t, raw in zip(vintages, row[1:], strict=True):
                if not raw:
                    continue
                assert d <= t and d not in series[key][t]
                # Keep exact decimal differences to prevent spurious signs at zero.
                scaled = Decimal(raw) * SCALE
                assert scaled == scaled.to_integral_value()
                series[key][t][d] = int(scaled)
    credit, risk = series.values()
    assert len(credit) == 750 and credit.keys() == risk.keys()
    for t in sorted(credit):
        assert credit[t].keys() == risk[t].keys()
        points = sorted(credit[t])
        assert len(points) == 17 and points[-1]-points[0] == 16*WEEK
    return credit, risk


def panel(credit, risk, w, h):
    dates = sorted(credit)
    latest = [max(credit[t]) for t in dates]
    assert all(u < v for u, v in zip(latest, latest[1:]))
    for t, e in zip(dates, latest):
        u = e + h*WEEK
        b = u - w*WEEK
        i = bisect_left(latest, u)
        if i == len(dates):
            continue
        m = dates[i]
        assert t < m and latest[i-1] < u <= latest[i]
        c, z = credit[t], risk[t]
        change = c[e] - c[e-w*WEEK]
        known = c[e] - c[b]
        target = credit[m][u] - credit[m][b]
        residual = target - known
        values = [c[e], change, known, c[e]-c[e-(17-w)*WEEK], c[e]-c[e-WEEK], z[e], z[e]-z[e-WEEK]]
        yield dict(origin=t, known=e, end=u, mature=m, y=int(target > 1), k=known,
                   residual=residual, d=int(change > 1), x=[v/SCALE for v in values])


def ridge(x, y, test):
    mu, sd = x.mean(axis=0), x.std(axis=0)
    sd[sd < 1e-12] = 1.
    z = (x - mu) / sd
    centered = y - y.mean()
    matrix = np.vstack([z, 2*np.eye(z.shape[1])])
    response = np.r_[centered, np.zeros(z.shape[1])]
    beta = np.linalg.lstsq(matrix, response, rcond=None)[0]
    return float(np.clip(y.mean() + (test-mu)/sd @ beta, 0., 1.))


def score(data, w, h, sample):
    selected = [r for r in data if sample == "all" or r["origin"] >= date(2018,1,1)]
    maturity = [r["mature"] for r in selected]
    assert maturity == sorted(maturity)
    residual = np.array([r["residual"] for r in selected], dtype=np.int64)
    x = np.array([r["x"] for r in selected])
    y = np.array([r["y"] for r in selected], dtype=float)
    for i, row in enumerate(selected):
        n = bisect_left(maturity, row["origin"])
        if n < 104:
            continue
        assert maturity[n-1] < row["origin"] <= maturity[n] <= row["mature"]
        sample_error = residual[:n]
        k = row["k"]
        crosses = sample_error + k > 1
        scaled = sample_error / SCALE
        stdev = scaled.std(ddof=0)
        assert stdev > 0
        normal = .5*math.erfc(-(k/SCALE + scaled.mean())/(stdev*math.sqrt(2)))
        yield dict(w=w, h=h, sample=sample, origin=row["origin"], known=row["known"], end=row["end"],
                   mature=row["mature"], last=maturity[n-1], n_train=n, y=row["y"], K=k/SCALE,
                   E=float(crosses.mean()), recent=float(crosses[-104:].mean()), H=float(y[:n].mean()),
                   P0=.5, D=row["d"], A=int(k > 1), S=ridge(x[:n,:3], y[:n], x[i,:3]),
                   C=ridge(x[:n], y[:n], x[i]), G=normal)


def differences(rows):
    truth = np.array([r["y"] for r in rows])
    candidate = np.array([r["E"] for r in rows])
    refs = np.array([[r[k] for k in REFS] for r in rows])
    return (refs - truth[:, None])**2 - ((candidate - truth)**2)[:, None]


def tests(rows):
    delta = differences(rows)
    n = len(rows)
    threshold = 2 * delta.sum(axis=0)
    for length in (13, 26):
        rng = np.random.default_rng(20261216)
        count = math.ceil(n/length)
        tail = n - (count-1)*length
        wrap = np.vstack([delta, delta[:length]])
        sums = np.array([wrap[i:i+length].sum(axis=0) for i in range(n)])
        rem = np.array([wrap[i:i+tail].sum(axis=0) for i in range(n)])
        greater = np.zeros(len(REFS), dtype=int)
        for begin in range(0, 99999, 2000):
            batch = min(2000, 99999-begin)
            starts = rng.integers(n, size=(batch, count))
            totals = sums[starts[:, :-1]].sum(axis=1) + rem[starts[:, -1]]
            assert np.min(abs(totals - threshold)) > 1e-11
            greater += (totals >= threshold).sum(axis=0)
        for ref, extreme in zip(REFS, greater):
            yield dict(w=rows[0]["w"], h=rows[0]["h"], ref=ref, block=length, n=n, p=(int(extreme)+1)/100000)


def report(rows):
    selected = []
    for r in rows:
        if not selected or r["origin"] > selected[-1]["mature"]:
            selected.append(r)
    positives = sum(r["y"] for r in rows)
    years = len({r["origin"].year for r in rows})
    supported = (len(rows) >= 156 and years >= 6 and len(selected) >= 20 and min(positives,len(rows)-positives) >= 25)
    loss = {key: math.fsum((r[key]-r["y"])**2 for r in rows) for key in (*REFS, "E")}
    gains = {k: 1-loss["E"]/loss[k] for k in REFS}
    print(rows[0]["w"], rows[0]["h"], rows[0]["sample"], len(rows), positives, years, len(selected), supported, gains)


def save(filename, rows):
    folder = ROOT / "r1345"
    folder.mkdir(exist_ok=True)
    with (folder / filename).open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    credit, risk = read()
    predictions, results = [], []
    for w, h in PAIRS:
        cases = list(panel(credit, risk, w, h))
        for sample in ("all", "since2018"):
            rows = list(score(cases, w, h, sample))
            report(rows)
            predictions.extend(rows)
            if sample == "all":
                p = list(tests(rows))
                print("passed",sum(r["p"]*96 <= .05 for r in p), "of", len(p))
                print("failed refs", sorted({r["ref"] for r in p if r["p"]*96 > .05}))
                results.extend(p)
    assert len(results) == 48
    save("independent.csv", predictions)
    save("independent_tests.csv", results)
    print("Rows",len(predictions),len(results))
