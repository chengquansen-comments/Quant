"""POLICY-REAL-RATE-AUDIT 1.0. Independent reconstruction using only source editions and frozen upstream tables."""
import csv
import hashlib
import math
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import date, datetime, timedelta
from itertools import product
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np


ROOT = Path(__file__).resolve().parent
SERIES = ("DGS5", "DGS10", "DFII5", "DFII10")
REGISTER = {
    "r1455/registry.csv": "f44c1786d73f8f050310285e1f692a6d1b365439f1b40d0c2a599fe09da768f7",
    "r289/clock.csv": "b013c21e0f3a94dae3b4929ff7513f934b6b0420b2cbc92418c5b18d3292004c",
    "r690/actions.csv": "e53bda4ef153e79cb080b71b2e42667cbc2599fd92e8b7383fc6de61d22c4662",
    "r1190/inputs.csv": "c00f399425d3af075844b015ebb53fbc2ae121aa5f477b0532037421f02b857c",
    "r1191/outcomes.csv": "312a5283d170c92aea4bedeed96f960a751fd3694891fdce76a1f9d8d5bbcffe",
}
PAIRS = (("Sx","S"), ("Cx","C"), ("Sx","U"), ("Cx","U"), ("Sx","hold"), ("Cx","hold"),
         ("Sx","zero"), ("Cx","zero"))


def number(ym):
    year, month = map(int, ym.split("-"))
    return year*12 + month - 1


def stamp(t):
    return f"{t//12:04d}-{t%12+1:02d}"


def read(name):
    raw = (ROOT/name).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != REGISTER[name]:
        raise ValueError(name)
    return csv.DictReader(raw.decode("utf8").splitlines())


def curves():
    raw = {s:{} for s in SERIES}
    files = set()
    for item in read("r1455/registry.csv"):
        p = ROOT / ".local/curve1455" / item["file"]
        b = p.read_bytes()
        if hashlib.sha256(b).hexdigest() != item["sha256"]:
            raise ValueError(p.name)
        assert p not in files and item["status"] == "ok"
        files.add(p)
        rows = csv.reader(b.decode("utf-8-sig").splitlines())
        header = next(rows)
        assert header[0] == "observation_date"
        k = item["series"]
        stamps = []
        for name in header[1:]:
            series, suffix = name.rsplit("_", 1)
            day = datetime.strptime(suffix,"%Y%m%d").date()
            assert k == series and day not in raw[k]
            raw[k][day] = {}
            stamps.append(day)
        dates = parse_qs(urlparse(item["url"]).query)["vintage_date"][0].split(",")
        assert list(map(str,stamps)) == dates and len(stamps) == int(item["n"])
        assert dates[0] == item["start"] and dates[-1] == item["end"]
        for cells in rows:
            obs = date.fromisoformat(cells[0])
            for v, value in zip(stamps, cells[1:], strict=True):
                if value not in ("", "."):
                    assert obs <= v and obs not in raw[k][v] and math.isfinite(float(value))
                    raw[k][v][obs] = float(value)
    assert all(raw[s].keys() == raw["DGS5"].keys() for s in SERIES)
    combined = {}
    for v in sorted(raw["DGS5"]):
        common = set.intersection(*(set(raw[s][v]) for s in SERIES))
        combined[v] = {d: np.array([raw[s][v][d] for s in SERIES]) for d in sorted(common)}
    print("Verified archives and matched editions:",len(files),len(combined))
    return combined


def meeting_inputs(snapshots):
    changes = {}
    for item in read("r690/actions.csv"):
        d = date.fromisoformat(item["date"])
        assert d not in changes
        changes[d] = (float(item["midpoint"]), float(item["delta"])*100)
    days = sorted(changes)
    meetings = [datetime.fromisoformat(item["date_time"]).date() for item in read("r289/clock.csv")
                if item["Unscheduled"] == "0" and item["Date"] > "2005-10-12"]
    assert meetings == sorted(set(meetings))
    assert set(snapshots) == {t+timedelta(days=i) for t in meetings for i in (-1,8)}
    invalid = Counter()
    sample = {}
    for t in meetings:
        cutoff = t + timedelta(days=8)
        prior, after = snapshots[t-timedelta(days=1)], snapshots[cutoff]
        old = list(prior)
        visible = list(after)
        if len(old) < 22 or (t-old[-1]).days > 10:
            invalid["stale_or_short"] += 1
            continue
        if t not in after:
            invalid["no_meeting_day"] += 1
            continue
        j = bisect_left(visible,t)
        if j == 0 or (t-visible[j-1]).days > 5:
            invalid["stale_predecessor"] += 1
            continue
        before = np.round((prior[old[-1]]-prior[old[-22]])[:2]*100,8)
        change = np.round((after[t]-after[visible[j-1]])*100,8)
        follow = np.round((after[visible[-1]]-after[t])[:2]*100,8)
        nominal, real = change[:2], change[2:]
        comp = np.round(nominal-real,8)
        assert np.allclose(real+comp,nominal,rtol=0,atol=1e-10)
        current = changes[days[bisect_right(days,t)-1]][0]
        delta = changes[t][1] if t in changes else 0.
        last = changes[days[bisect_left(days,t)-1]][0]
        old_rate = changes[days[bisect_right(days,t-timedelta(days=93))-1]][0]
        assert abs((current-last)*100 - delta)<1e-10
        prior93 = (last-old_rate)*100
        u = number(str(cutoff)[:7])
        assert u not in sample
        sample[u] = dict(meeting=str(t), primary=[delta,*nominal], secondary=[current,prior93,*before,*follow],
                         real=real, comp=comp)
    print("Scheduled, crossed months, retained, excluded:", len(meetings),
          sum((t+timedelta(days=8)).month != t.month for t in meetings),len(sample),dict(invalid))
    return sample


def macro():
    variables = ("M", "Mprior", "I", "P", "C", "slope", "spread")
    features = {}
    for r in read("r1190/inputs.csv"):
        u = number(r["origin"])
        assert stamp(u-1)==r["version"] and stamp(u-2)==r["last"]
        if all(r[k] for k in variables):
            features[u] = r["history"], [float(r[k]) for k in variables]
    outcomes = {}
    for r in read("r1191/outcomes.csv"):
        if r["target"] != "M" or r["h"] not in ("3","6") or not r["y"] or not r["hold"]:
            continue
        u, h = number(r["origin"]), int(r["h"])
        assert r["start"] == stamp(u+1) and r["end"] == stamp(u+h)
        assert r["edition"] == stamp(u+h+1) and r["mature"] == stamp(u+h+2) <= "2026-11"
        outcomes[u,h] = (float(r["y"]), float(r["hold"]), number(r["mature"]))
    return features, outcomes


def panel(snapshots, features, outcomes, h, sample, form):
    for u, meeting in sorted(snapshots.items()):
        if u not in features or (u,h) not in outcomes:
            continue
        history, known = features[u]
        if sample == "published" and history != "published":
            continue
        y, hold, mature = outcomes[u,h]
        x = [*known[:2], *meeting["primary"], *known[2:], *meeting["secondary"], *meeting[form]]
        assert len(x)==18 and np.isfinite([y, hold, *x]).all()
        yield meeting["meeting"], u, mature, y, hold, x


def predict(cases, h, sample, form):
    x = np.array([r[-1] for r in cases])
    y = np.array([r[3] for r in cases])
    dates = [r[2] for r in cases]
    assert dates == sorted(set(dates))
    designs = dict(S=list(range(5)), C=list(range(16)), Sx=[*range(5),16,17], Cx=list(range(18)))
    for i, (meeting, origin, mature, actual, hold, _) in enumerate(cases):
        n = bisect_left(dates, origin)
        if n < 48:
            continue
        assert dates[n-1]<origin<=dates[n] and stamp(origin)==str(date.fromisoformat(meeting)+timedelta(days=8))[:7]
        row = dict(h=h, sample=sample, form=form, meeting=meeting, origin=stamp(origin), mature=stamp(mature),
                   last=stamp(dates[n-1]), n_train=n, y=actual, hold=hold, U=float(y[:n].mean()))
        center, scale = x[:n].mean(axis=0), x[:n].std(axis=0)
        scale[scale<1e-12] = 1
        z = (x[:n]-center)/scale
        query = (x[i]-center)/scale
        for k, cols in designs.items():
            matrix = np.vstack([z[:,cols], 2*np.eye(len(cols))])
            target = np.r_[y[:n]-row["U"], np.zeros(len(cols))]
            beta = np.linalg.lstsq(matrix,target,rcond=None)[0]
            row[k] = float(row["U"] + query[cols] @ beta)
        yield row


def bootstrap(delta, length):
    n = len(delta)
    rng = np.random.default_rng(20261216)
    exceed = 0
    for start in range(0,99999,2500):
        batch = min(2500,99999-start)
        draw = rng.integers(n,size=(batch,math.ceil(n/length)))
        idx = (draw[:,:,None] + np.arange(length)) % n
        sample = delta[idx.reshape(batch,-1)[:,:n]]
        exceed += int(np.count_nonzero(sample.mean(axis=1) >= 2*delta.mean()))
    return (1+exceed)/100000


def assess(rows, cases, h, sample, form):
    additions = {r[0]: r[-1][-2:] for r in cases}
    x = np.array([additions[r["meeting"]] for r in rows])
    signs = np.vstack([(x>0).sum(axis=0),(x<0).sum(axis=0)])
    separate = []
    for i, row in enumerate(rows):
        if not separate or number(row["origin"]) >= number(rows[separate[-1]]["origin"])+h:
            separate.append(i)
    years = len({r["origin"][:4] for r in rows})
    supported = len(rows)>=60 and years>=8 and len(separate)>=20 and signs.min()>=10
    print(h, sample, form, "n, years, independent, signs, support:", len(rows), years,len(separate),
          signs.tolist(),bool(supported))
    for model, ref in PAIRS:
        a = np.abs([r["y"]-r[model] for r in rows])
        b = np.abs([r["y"]-r.get(ref,0.) for r in rows])
        gain = 1 - np.sum(a**2)/np.sum(b**2)
        mae = 1 - np.sum(a)/np.sum(b)
        if ref in ("S", "C") or (sample=="all" and form=="real"):
            print(model,ref,"gains",round(gain,7),round(mae,7))
        if sample=="all" and form=="real":
            for length in (4,8):
                yield dict(h=h,model=model,ref=ref,block=length,n=len(rows),p=bootstrap(b**2-a**2,length))


def save(name, data):
    directory = ROOT/"r1479"
    directory.mkdir(exist_ok=True)
    with (directory/name).open("w",encoding="utf8",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=list(data[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


if __name__ == "__main__":
    meetings = meeting_inputs(curves())
    features, outcomes = macro()
    rows, tests = [], []
    for h, sample, form in product((3,6), ("all","published"), ("real","comp")):
        cases = list(panel(meetings, features, outcomes, h, sample, form))
        scored = list(predict(cases, h, sample, form))
        rows.extend(scored)
        tests.extend(assess(scored, cases, h, sample, form))
    assert len(tests)==32
    save("independent.csv", rows)
    save("independent_tests.csv", tests)
    print("Rows",len(rows),"tests",len(tests),"passed",sum(r["p"]*896<=.05 for r in tests),
          "minimum p",min(tests,key=lambda r:r["p"]))
