"""Historical monthly universe and compact, date-aligned contract evidence."""
from collections import Counter
from datetime import datetime, timezone, date, timedelta
import gzip, json, math, csv, io
from zipfile import ZipFile
from .source import CACHE, ROOT, MONTHS, CORE, sha, symbol, name, tasks
from ..p03.prepare import canonical, packed
from ..p03.run import table
import statistics as stats

H = 3600000
DAY = 24 * H
PARENT = ROOT / "reports/research/p03-cycle"


def stamp(d):
    return (d - date(1970, 1, 1)).days * DAY


def archives(ranks):
    index = {}
    marks = {}
    trades = {}
    fees = {}
    for key in tasks(ranks):
        p = CACHE / key
        if not p.is_file():
            index[key] = None
            continue
        raw = p.read_bytes()
        index[key] = sha(raw)
        kind, s = key.split("/")[:2]
        with ZipFile(io.BytesIO(raw)) as z:
            for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="ascii")):
                if not r[0].isdigit():
                    continue
                t = int(r[0])
                if kind == "fundingRate":
                    minute = round(t / H) * H
                    if abs(t - minute) >= 1000 or (s, minute) in fees:
                        raise ValueError((s, t, key))
                    fees[s, minute] = float(r[2])
                else:
                    o, h, l, c = map(float, r[1:5])
                    if (
                        t % H
                        or int(r[6]) != t + H - 1
                        or not (0 < l <= min(o, c) <= max(o, c) <= h < math.inf)
                    ):
                        raise ValueError((s, t, r[:6]))
                    if kind == "klines":
                        trades[s, t] = (o, float(r[7]))
                    else:
                        marks[s, t] = (o, l, h)
    counts = Counter()
    for file in sorted((CACHE / "rest").rglob("*.json")):
        key = file.relative_to(CACHE / "rest").as_posix()
        kind, s = key.split("/")[:2]
        index["rest/" + key] = sha(file.read_bytes())
        for r in json.loads(file.read_bytes()):
            t = int(r[0])
            o, h, l, c = map(float, r[1:5])
            if t % H or int(r[6]) != t + H - 1 or not 0 < l <= min(o, c) <= max(o, c) <= h:
                raise ValueError(key)
            data, value = (trades, (o, float(r[7]))) if kind == "klines" else (marks, (o, l, h))
            if (s, t) in data:
                if value != data[s, t]:
                    raise ValueError((key, t, value, data[s, t]))
            else:
                data[s, t] = value
                counts[kind] += 1
    print("REST missing rows filled", counts, flush=True)
    return index, trades, marks, fees


def quote(s, t, trades, marks, fees, final):
    if (s, t) not in trades or (s, t) not in marks or trades[s, t][1] <= 0:
        return None
    op = marks[s, t][0]
    low = high = peak = op
    cost = 0.0
    valid = True
    count = 0
    for a in range(t, t + (0 if final else DAY), H):
        if (s, a) not in marks or (s, a) not in trades:
            valid = False
            break
        price, l, h = marks[s, a]
        if (s, a) in fees:
            cost += fees[s, a] * price
            count += 1
        low = min(low, l - cost)
        high = max(high, h - cost)
        peak = max(peak, h)
    if not final and (count < 3 or s == "LUNAUSDT" and t >= 1652313600000):
        valid = False
    return dict(
        px=trades[s, t][0], mark=op, low=low, high=high, peak=peak, funding=cost, valid=valid, n=count
    )


def generate():
    ranks = json.loads((CACHE / "ranks.json").read_bytes())
    names = CORE + sorted({s for r in ranks.values() for s, _ in r[:10]} - set(CORE))
    spot = {s: {} for s in names}
    rows = json.loads(gzip.decompress((CACHE / "spot.json.gz").read_bytes()))
    for s, d, c, v, _ in rows:
        if s in names and min(c, v) > 0:
            spot[s][stamp(date.fromisoformat(d))] = c
    raw = (PARENT / "inputs/crypto.json.gz").read_bytes()
    if sha(raw) != "4860c030b018168c09e8e98eafaa3c585c29395966b8fca7be30cf13bb2fec75":
        raise ValueError("parent changed")
    core = [v for v in json.loads(gzip.decompress(raw)) if v["day"] >= "2021-12-31"]
    index, trades, marks, fees = archives(ranks)
    panels = []
    issues = Counter()
    stats_by = {}
    unit = {}
    for i, r in enumerate(core):
        d = date.fromisoformat(r["day"])
        t = stamp(d)
        m = r["day"][:7]
        pool = {s: j + 1 for j, (s, _) in enumerate(ranks.get(m, [])[:10])}
        sig = {}
        q = {}
        for s in names:
            code = symbol(s)
            if s in CORE:
                b = r["assets"][CORE.index(s)]
                q[s] = dict({k: v for k, v in b.items() if k != "x"}, valid=True)
                x = b["x"]
                sig[s] = [x["r20"], x["r60"], x["rv20"] / math.sqrt(365.25), pool.get(s, 0)]
            else:
                b = quote(code, t + H, trades, marks, fees, i == len(core) - 1)
                if b:
                    v = unit.setdefault(s, b["px"])
                    for k in ["px", "mark", "low", "high", "peak", "funding"]:
                        b[k] /= v
                    q[s] = b
                if s not in pool:
                    continue
                # No current-day quote, survival or funding information enters selection.
                prices = [spot[s].get(t - j * DAY) for j in range(90, 0, -1)]
                prior = [trades.get((code, t - j * H)) for j in range(1, 25)]
                if None in prices:
                    issues["incomplete_90d"] += 1
                    continue
                if any(v is None or v[1] <= 0 for v in prior):
                    issues["prior_contract_unconfirmed"] += 1
                    continue
                if s == "LUNAUSDT" and m > "2022-05":
                    continue
                returns = [math.log(prices[j] / prices[j - 1]) for j in range(-20, 0)]
                vol = stats.stdev(returns)
                if vol <= 0:
                    continue
                sig[s] = [
                    math.log(prices[-1] / prices[-21]),
                    math.log(prices[-1] / prices[-61]),
                    vol,
                    pool[s],
                ]
                if not b or not b["valid"]:
                    issues["admitted_then_gap"] += 1
        panels.append(dict(day=r["day"], sig=sig, quotes=q))
    monthly = []
    for m in MONTHS:
        for i, (s, v) in enumerate(ranks[m][:10]):
            samples = [p for p in panels if p["day"].startswith(m)]
            monthly.append(
                dict(
                    month=m,
                    rank=i + 1,
                    spot=s,
                    contract=symbol(s),
                    median_quote=v,
                    days=len(samples),
                    eligible=sum(s in p["sig"] for p in samples),
                )
            )
    audit = dict(
        symbols=names,
        candidates=len(set(s for m, v in ranks.items() for s, _ in v)),
        admitted=sorted(set(s for p in panels for s in p["sig"])),
        issue_days=dict(issues),
        failed=[
            (r["day"], s) for r in panels for s in r["sig"] if not r["quotes"].get(s, {}).get("valid")
        ],
        first=panels[1]["day"],
        last=panels[-1]["day"],
        raw_sources=len(index),
        missing=[k for k, v in index.items() if v is None],
        core_sha256=sha(raw),
        spot_hash=sha((CACHE / "spot.json.gz").read_bytes()),
    )
    print(
        {k: v for k, v in audit.items() if k not in ("symbols", "admitted", "failed", "missing")},
        flush=True,
    )
    print(len(names), len(audit["admitted"]), audit["failed"][:12], audit["missing"][:8], flush=True)
    dest = CACHE / "frozen"
    dest.mkdir(exist_ok=True)
    (dest / "membership.csv").write_bytes(table(monthly))
    (dest / "panel.json.gz").write_bytes(packed(panels))
    (dest / "audit.json").write_bytes(canonical(audit))
    (dest / "pages.json").write_bytes(canonical(index))
    (dest / "ranks.json.gz").write_bytes(packed(ranks))


if __name__ == "__main__":
    generate()
