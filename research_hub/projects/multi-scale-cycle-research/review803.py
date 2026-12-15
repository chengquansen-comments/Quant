"""Independent CN-PRICE-RELEASE 1.1 audit at 18ff813c9e4635fdc660136ddb9a4d771467dc03."""
import base64
import csv
import gzip
import hashlib
import html
import json
import re
from calendar import monthrange
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb
import numpy as np

from review431 import ROOT, RAW, bootstrap, estimate
from review478 import month, stamp

LOCAL = RAW / "china790"
KINDS = {"PMI", "PPI", "CPI"}
CUTOFF = date(2026, 12, 16)


def archived():
    root = Path("H:/Quant/data/local/data_center")
    manifest = json.loads((root / "normalized/manifest.json").read_bytes())
    files = [str(root / f) for f in manifest["files"]["observations"]]
    with duckdb.connect(":memory:") as db:
        paths = db.execute("""SELECT DISTINCT raw_ref FROM read_parquet(?)
                              WHERE series IN ('HH2027__CHINA_PPI_MOM','HH2027__CN_PMI_NEW_ORDERS')""",
                           [files]).fetchall()
    documents = {}
    for ref, in paths:
        raw = json.loads(gzip.decompress((root / ref).read_bytes()))
        payload = raw["payload"]
        if isinstance(payload, str):
            data = payload.encode("utf8")
        else:
            data = base64.b64decode(payload["bytes_base64"])
            assert hashlib.sha256(data).hexdigest() == payload["sha256"]
        documents[raw["request"]["source_url"], hashlib.sha256(data).hexdigest()] = data
    return documents


def table(path, digest):
    b = (ROOT / path).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(b).hexdigest() == digest
    rows = [r for r in csv.DictReader(b.decode("utf8").splitlines()) if r["kind"] in KINDS]
    indexed = {(r["kind"], month(*map(int, r["month"].split("-")))): r for r in rows}
    assert len(indexed) == len(rows) == 180
    return indexed


def text(fragment):
    return re.sub(r"\s+", "", html.unescape(re.sub("<[^>]*>", "", fragment))).replace("−", "-")


def page_info(r, docs):
    name = r["url"].split("/")[-1]
    listing = (LOCAL / r["page"]).read_text(encoding="utf8")
    item, = (li for li in re.findall(r"<li\b.*?</li>", listing, re.I | re.S) if name in li)
    posted, = set(re.findall(r"\d{4}-\d{2}-\d{2}", item))
    assert posted == r["posted"]
    mode = r["mode"]
    if mode == "archived_html":
        data = docs[r["document"], r["sha256"]]
    elif mode == "html":
        data = (LOCAL / name).read_bytes()
    else:
        data = (LOCAL / "web" / (name + ".json")).read_bytes()
    assert hashlib.sha256(data).hexdigest() == r["sha256"]
    if mode in ("web_extract", "alternate_date_only"):
        article = json.loads(data)
        assert article["url"] == r["url"] and article.get("evidence", article["url"]) == r["document"]
        title = text(article["title"])
        published = article["date"]
        cells = [[text(s) for s in line.split("|")] for line in article["tables"]]
        body = text("".join(article["body"]))
    else:
        source = data.decode("utf8")
        title = text(re.search(r"<title>(.*?)</title>", source, re.S).group(1))
        published = re.search(r'name="PubDate"\s+content="([^"]+)"', source).group(1)
        tables = re.findall(r"<table\b.*?</table>", source, re.I | re.S)
        raw = tables[1 if r["kind"] == "PMI" else 0]
        cells = [[text(s) for s in re.findall(r"<t[dh]\b.*?>(.*?)</t[dh]>", row, re.I | re.S)]
                 for row in re.findall(r"<tr\b.*?>(.*?)</tr>", raw, re.I | re.S)]
        body = text("".join(re.findall(r"<p\b.*?>(.*?)</p>", source, re.I | re.S)))
        if r["kind"] == "PMI":
            assert any(line[4:6] == ["主要原材料购进价格", "出厂价格"] for line in cells)
        else:
            assert any(len(line) >= 3 and "环比" in line[1] and "同比" in line[2] for line in cells)
    y, m = map(int, r["month"].split("-"))
    ym = f"{y}年{m}月"
    assert title.startswith(ym) and ym in text(item), (r["month"], title)
    stamp_time = datetime.fromisoformat(published.replace("/", "-"))
    assert stamp_time == datetime.fromisoformat(r["stamp"]), (r["month"], published)
    path = datetime.strptime(name[1:9], "%Y%m%d").date()
    assert path.isoformat() == r["path_date"]
    public = date.fromisoformat(posted)
    latest = max(public, stamp_time.date(), path)
    known = latest + timedelta(days=3)
    delay = (latest - date(y, m, monthrange(y, m)[1])).days
    timely = (-7 if r["kind"] == "PMI" else 0) <= delay <= 45 and known <= CUTOFF
    assert (str(known), str(delay), str(timely)) == (r["known"], r["delay"], r["timely"])
    return public, known, timely, ym, cells, body


def monthly_change(body, kind):
    # Use the current change, including cases described as a switch from the previous month's sign.
    if kind == "CPI":
        match = re.search(r"居民消费价格环比", body)
    else:
        match = re.search(r"工业生产者出厂价格.{0,120}?环比", body)
    assert match, (kind, body[:250])
    phrase = body[match.end():match.end()+48]
    if phrase.startswith("由"):
        phrase = phrase.split("转为", 1)[1]
    phrase = phrase.removeprefix("分别").removeprefix("均").removeprefix("继续")
    if phrase.startswith("持平"):
        return 0.
    value = re.match(r"(上涨|下降)([\d.]+)[%％]", phrase)
    assert value, phrase
    return float(value[2]) * (1 if value[1] == "上涨" else -1)


def inputs():
    clock = table("r790/clock.csv", "cddbffcb0f1426ccb2ee980d7653eeaf497823a4a37545f0827d68cb3ee21880")
    facts = table("r791/facts.csv", "f05f9e01f9af8619b961331e334f76ad0379d6f7a6179e18d34ea1c14e6954c9")
    assert clock.keys() == facts.keys()
    docs = archived()
    values, modes, timely_counts = {}, Counter(), Counter()
    for key, r in clock.items():
        kind, t = key
        fact = facts[key]
        modes[r["mode"]] += 1
        public, known, timely, ym, cells, body = page_info(r, docs)
        assert (fact["known"], fact["timely"]) == (str(known), str(timely))
        if kind == "PMI":
            # First nine-column monthly row in the excerpt is the manufacturing table 2 row.
            line = next(line for line in cells if len(line) in (8, 9) and line[0] == ym)
            value = tuple(map(float, line[4:6]))
            assert value == (float(fact["inputs"]), float(fact["factory"])), (key, value)
            if r["mode"] in ("web_extract", "alternate_date_only"):
                assert list(map(float, cells[0][1:4])) == [float(fact[k]) for k in ("pmi", "production", "orders")]
        else:
            value = monthly_change(body, kind)
            if cells:
                label = "居民消费价格" if kind == "CPI" else "工业生产者出厂价格"
                line = next(line for line in cells if line and line[0].endswith(label))
                assert value == float(line[1]), (key, line, value)
            assert value == float(fact["mom"]), (key, value, fact["mom"])
        if timely:
            values[key] = (public, known, value)
            timely_counts[kind] += 1
    return values, dict(total=len(clock), sources=dict(modes), timely=dict(timely_counts))


def samples(values):
    for t in range(month(2021, 12), month(2026, 11) + 1):
        lagged = [("PPI", t-1), ("CPI", t-1), ("PPI", t-2)]
        if not all(k in values for k in [("PPI", t), ("PMI", t), *lagged]):
            continue
        _, origin, (inputs, factory) = values["PMI", t]
        public, mature, target = values["PPI", t]
        if origin >= public or any(values[k][1] >= origin for k in lagged):
            continue
        p, c, old = (values[k][2] for k in lagged)
        yield t, origin, mature, target, [p, c, (p + old) / 2, inputs - 50, factory - 50]


def forecasts(panel):
    months, origins, mature, y, x = map(np.asarray, zip(*panel))
    assert all(t < u for t, u in zip(origins, mature))
    assert all(a < b for a, b in zip(mature, mature[1:]))
    columns = dict(S=[0], C=[0, 1, 2], Sx=[0, 3, 4], Cx=list(range(5)))
    for i, t in enumerate(months):
        keep = mature < origins[i]
        n = int(keep.sum())
        if n < 18:
            continue
        assert mature[n-1] < origins[i] <= mature[n] <= mature[i] <= CUTOFF
        rec = dict(month=stamp(t), origin=str(origins[i]), mature=str(mature[i]), last=str(mature[n-1]),
                   n_train=n, y=y[i], U=float(y[keep].mean()), hold=x[i, 0])
        for key, idx in columns.items():
            rec[key] = estimate(x[keep][:, idx], y[keep], x[i, idx], binary=False)
        yield rec


def compare(model, rows, errors):
    months = np.array([month(*map(int, r["month"].split("-"))) for r in rows])
    origin = np.array([int(r["origin"][:4]) for r in rows])
    end = np.array([int(r["mature"][:4]) for r in rows])
    old, new = errors[model], errors[model + "x"]
    delta = old**2 - new**2

    def gain(mask):
        return float(delta[mask].sum() / np.sum(old[mask]**2))

    top = np.argsort(-delta, kind="stable")[:2]
    _, j = max((delta[i:i+3].sum(), i) for i in range(len(rows)-2) if months[i+2] == months[i]+2)
    ids = np.arange(len(rows))
    drop = gain(~np.isin(ids, top))
    block = gain((ids < j) | (ids > j+2))
    year = min(gain((origin > y) | (end < y)) for y in range(origin[0], end[-1]+1))
    p3, p6 = (bootstrap(delta, length) for length in (3, 6))
    return dict(skill=gain(slice(None)), mae_gain=float(1-new.mean()/old.mean()),
                drop=drop, block=block, year=year, p3=p3, p6=p6, adj3=min(1., 8*p3), adj6=min(1., 8*p6),
                top=[stamp(months[k]) for k in top], block_months=[stamp(m) for m in months[j:j+3]])


def report(rows, panel, coverage, values):
    errors = {k: np.abs([r.get(k, 0.) - r["y"] for r in rows]) for k in ("U", "hold", "zero", "S", "C", "Sx", "Cx")}
    tests = {k: compare(k, rows, errors) for k in ("S", "C")}
    remaining = [(values["PPI", t][0] - origin).days for t, origin, *_ in panel]
    assert len(rows) < 60 and min(remaining) > 0
    return dict(n=len(rows), status="BLOCKED", minimum=60, eligible=len(panel), first=rows[0]["month"],
                final=rows[-1]["month"], days_before_publication=[min(remaining), max(remaining)], tests=tests,
                mse={k: float((v**2).mean()) for k, v in errors.items()}, mae={k: float(v.mean()) for k, v in errors.items()},
                coverage=dict(**coverage, directories=180, signed_monthly_text=120, monthly_price_tables=118,
                              manufacturing_rows=60, manufacturing_html_headers=23,
                              note="37 PMI excerpts use the same manufacturing table 2 column order as the 23 HTML releases. "
                                   "2023-11 has an alternate date-only PMI source. CPI 2026-01 and 2026-02 use body text only."))


if __name__ == "__main__":
    values, coverage = inputs()
    panel = list(samples(values))
    rows = list(forecasts(panel))
    audit = report(rows, panel, coverage, values)
    with (RAW / "review803.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    folder = ROOT / "r803"
    folder.mkdir(exist_ok=True)
    (folder / "independent.json").write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(audit)
