"""LOAN-SURVEY-QUANTITY 1.1. Independent support and stability check."""
import csv
import hashlib
import json
import math
from contextlib import ExitStack
from datetime import datetime
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / ".local/spf426"
REGISTER = {
    "r1003/calendar.csv": "4a7ac411864012971afeec96988b2e431970e9f90c945082ba6c500ea526b6ee",
    "r1004/vintages.csv": "8d20ba5eb809f81e6367f1297af5f631a7f190be02999315ca678f938c9c1db8",
    "r1190/inputs.csv": "c00f399425d3af075844b015ebb53fbc2ae121aa5f477b0532037421f02b857c",
    "r437/months.csv": "f76a88aae1e36d1fa59d2f7182fe4fcd0c49c17e6e269b029ccabaa220908ac8",
    "r432/archives.json": "bff23db3c851ac734e781d9de9357c5a9e304817d0516b9ca8390f6b4a276817",
}


def month(ym):
    year, number = map(int, ym.split("-"))
    assert 1 <= number <= 12
    return 12 * year + number - 1


def stamp(t):
    return f"{t // 12:04d}-{t % 12 + 1:02d}"


def quarter(t):
    return t // 3


END = month("2026-11")


def checked(raw, digest):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(digest)
    return raw


def registry(name):
    raw = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
    return checked(raw, REGISTER[name]).decode("utf-8-sig")


def rows(name):
    return csv.DictReader(registry(name).splitlines())


def releases():
    usable = {r["quarter"]: (float(r["supply"]), float(r["demand"]))
              for r in rows("r1004/vintages.csv") if r["usable"] == "True"}
    indexed = {}
    for row in rows("r1003/calendar.csv"):
        key = row["quarter"]
        if not row["known"] or key not in usable:
            continue
        dt = datetime.fromisoformat(row["known"])
        origin = 12 * dt.year + dt.month - 1
        q = quarter(origin)
        assert key == f"{q//4}Q{q%4+1}" and q not in indexed
        indexed[q] = (origin, *usable[key])
    return indexed


def controls():
    result = {}
    for row in rows("r1190/inputs.csv"):
        t = month(row["origin"])
        assert row["version"] == stamp(t-1) and row["last"] == stamp(t-2)
        fields = ("I", "P", "M", "C", "spread", "slope")
        if all(row[k] for k in fields):
            result[t] = (row["history"], [float(row[k]) for k in fields])
    return result


def archives():
    catalog = json.loads(registry("r432/archives.json"))
    files = {"historical": "historical_fred-md.zip",
             "published": "historical-vintages-of-fred-md-2015-01-to-2025-12.zip"}
    books = {}
    with ExitStack() as stack:
        containers = {}
        for mode, name in files.items():
            raw = checked((SOURCE / name).read_bytes(), catalog[name])
            containers[mode] = stack.enter_context(ZipFile(BytesIO(raw)))
        for row in rows("r437/months.csv"):
            v = month(row["vintage"])
            name = row["path"]
            if v > month("2026-10") or "rev" in name.lower():
                continue
            assert v not in books and stamp(v-1) == row["end"] and stamp(v+1) == row["known"]
            assert row["vintage"] in name or row["vintage"].replace("-", "m") in name
            raw = (SOURCE / name).read_bytes() if v >= month("2026-01") else containers[row["mode"]].read(name)
            content = checked(raw, row["sha256"]).decode("utf-8-sig").splitlines()
            sheet = {}
            for r in csv.DictReader([content[0], *content[-13:]]):
                m, d, year = map(int, r["sasdate"].split("/"))
                t = year*12 + m-1
                assert d == 1 and 1 <= m <= 12 and t not in sheet
                sheet[t] = {}
                for k in ("BUSLOANS", "M2SL"):
                    if r[k].strip():
                        value = float(r[k])
                        if value > 0 and math.isfinite(value):
                            sheet[t][k] = 100 * math.log(value)
            assert list(sheet) == list(range(v-13, v))
            books[v] = sheet
    assert set(books) == set(range(month("1999-08"), END)) - {month("2026-08")}
    return books


def change(sheet, start, stop, key="BUSLOANS"):
    if any(key not in sheet[t] for t in range(start, stop+1)):
        return math.nan
    return round(sheet[stop][key] - sheet[start][key], 10)


def panel(survey, macro, books, offset):
    for q, (t, supply, demand) in sorted(survey.items()):
        if q - 1 not in survey or t not in macro or t + 14 > END:
            continue
        if t-1 not in books or t+13 not in books:
            continue
        previous, old_supply, old_demand = survey[q-1]
        assert previous < t and quarter(previous) == quarter(t)-1
        history, axes = macro[t]
        known, final = books[t-1], books[t+13]
        e = t-2
        inputs = [change(known, e-3, e), change(known, e-6, e-3), old_supply, old_demand,
                  change(known, e-3, e, "M2SL"), *axes, supply, demand]
        y = change(final, t+offset, t+12)
        hold = change(known, e-(12-offset), e)
        if all(map(math.isfinite, [*inputs, y, hold])):
            yield (t, history, inputs, y, hold)


def score(data, offset, sample):
    selected = [r for r in data if sample == "all" or r[1] == "published"]
    dates = np.array([r[0] for r in selected])
    x = np.array([r[2] for r in selected])
    y = np.array([r[3] for r in selected])
    assert np.all(np.diff(dates) > 0) and x.shape[1] == 13
    mature = dates + 14
    models = dict(S=[0, 1, 2, 3, 12], C=[*range(11), 12],
                  Sx=[0, 1, 2, 3, 11, 12], Cx=list(range(13)))
    for i, (t, _, _, target, hold) in enumerate(selected):
        use = mature < t
        n = int(use.sum())
        if n < 24:
            continue
        assert mature[n-1] < t <= mature[n] <= t + 14 <= END
        row = dict(offset=offset, sample=sample, origin=stamp(t), start=stamp(t+offset+1),
                   end=stamp(t+12), mature=stamp(t+14), last=stamp(mature[n-1]), n_train=n,
                   supply=x[i, 11], demand=x[i, 12], y=target, hold=hold, U=y[use].mean())
        for name, cols in models.items():
            train = x[use][:, cols]
            mean = train.mean(axis=0)
            sd = train.std(axis=0)
            sd[sd < 1e-12] = 1
            standardized = (train-mean)/sd
            matrix = np.vstack((standardized, 2*np.eye(len(cols))))
            rhs = np.r_[y[use]-row["U"], np.zeros(len(cols))]
            beta = np.linalg.lstsq(matrix, rhs, rcond=None)[0]
            row[name] = float(row["U"] + ((x[i, cols]-mean)/sd) @ beta)
        yield row


def windows(scored):
    # Calendar quarters come from publication dates, not the survey title or fitted row index.
    q = np.array([quarter(month(r["origin"])) for r in scored])
    assert np.all(np.diff(q) > 0)
    sign = np.sign([r["supply"] for r in scored])
    start = 0
    for i in range(1, len(scored)+1):
        if i == len(scored) or q[i] != q[i-1]+1 or sign[i] == 0 or sign[i] != sign[i-1]:
            yield "run", np.arange(start, i)
            start = i
    for value in q:
        yield "year4", np.flatnonzero((q >= value) & (q < value+4))


def gain(rows, key):
    base = math.fsum((r[key] - r["y"])**2 for r in rows)
    candidate = math.fsum((r[key+"x"] - r["y"])**2 for r in rows)
    return 1 - candidate/base


def deletes(scored):
    for rule, drop in windows(scored):
        keep = [r for i, r in enumerate(scored) if i not in drop]
        yield dict(offset=scored[0]["offset"], sample=scored[0]["sample"], rule=rule,
                   from_month=scored[drop[0]]["origin"], through_month=scored[drop[-1]]["origin"],
                   removed=len(drop), S_gain=gain(keep, "S"), C_gain=gain(keep, "C"))


def support(rows, drops):
    years = len({r["origin"][:4] for r in rows})
    counts = [sum(int(r["supply"]*d > 0) for r in rows) for d in (-1, 1)]
    separate = []
    for r in rows:
        if not separate or r["origin"] >= separate[-1]["end"]:
            separate.append(r)
    ok = len(rows) >= 60 and years >= 8 and len(separate) >= 20 and min(counts) >= 10
    print(rows[0]["offset"], rows[0]["sample"], rows[0]["origin"], rows[-1]["origin"],
          len(rows), years, len(separate), counts, "SUPPORTED" if ok else "BLOCKED")
    for key in ("S", "C"):
        print(key, gain(rows, key))
        for rule in ("run", "year4"):
            selected = [r for r in drops if r["rule"] == rule]
            print(rule, len(selected), min(selected, key=lambda r:r[key+"_gain"]))
    return ok


def save(name, rows):
    folder = ROOT / "r1310"
    folder.mkdir(exist_ok=True)
    with (folder / name).open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    survey, macro, books = releases(), controls(), archives()
    print("survey releases", len(survey), "verified vintages", len(books))
    output, drops, supported = [], [], []
    for offset in (0, 6):
        data = list(panel(survey, macro, books, offset))
        for sample in ("all", "published"):
            rows = list(score(data, offset, sample))
            diag = list(deletes(rows))
            supported.append(support(rows, diag))
            output.extend(rows)
            drops.extend(diag)
    save("independent.csv", output)
    save("independent_drop.csv", drops)
    print("Total", len(output), len(drops), "BLOCKED" if not all(supported) else "Further checks required")
