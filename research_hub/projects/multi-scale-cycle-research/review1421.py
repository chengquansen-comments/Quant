"""GDP-NOW-TURN-AUDIT 1.0 independent first-release and fixed-calendar comparison."""
import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from statistics import fmean, median
from urllib.parse import parse_qs, urlparse

import openpyxl


ROOT = Path(__file__).resolve().parent
STAGES = {"end": 0, "plus10": 10, "plus20": 20}
REFS = ("ever", "mean", "median", "prior_spf", "current_spf", "always")


def quarter(year, q):
    assert int(year) == year and int(q) == q and 1 <= q <= 4
    return 4 * int(year) + int(q) - 1


def label(t):
    return f"{t//4}Q{t%4+1}"


def end_date(t):
    return date((t+1)//4, 3*((t+1)%4)+1, 1) - timedelta(days=1)


def inputs():
    registry = (ROOT/"r1387/registry.csv").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(registry).hexdigest() != "72324bea0f58690ea13292cdd3eebfaa75dea38ce111182663d10a882a185533":
        raise ValueError("Unexpected registry")
    editions = {"GDPNOW": {}, "GDPC1": {}}
    files = set()
    for r in csv.DictReader(registry.decode("utf8").splitlines()):
        path = ROOT/".local/atl1386"/r["file"]
        blob = path.read_bytes()
        if r["status"] != "ok" or hashlib.sha256(blob).hexdigest() != r["sha256"]:
            raise ValueError(path)
        assert path not in files
        files.add(path)
        records = csv.reader(blob.decode("utf-8-sig").splitlines())
        header = next(records)
        assert header[0] == "observation_date"
        key = r["series"]
        stamps = []
        for column in header[1:]:
            name, suffix = column.rsplit("_", 1)
            stamp = datetime.strptime(suffix, "%Y%m%d").date()
            assert name == key and stamp not in editions[key]
            stamps.append(stamp)
            editions[key][stamp] = {}
        dates = parse_qs(urlparse(r["url"]).query)["vintage_date"][0].split(",")
        assert list(map(str, stamps)) == dates and len(dates) == int(r["n"])
        assert r["start"] == dates[0] and r["end"] == dates[-1]
        for line in records:
            day = date.fromisoformat(line[0])
            assert day.day == 1 and day.month in (1,4,7,10)
            t = quarter(day.year, (day.month+2)//3)
            for stamp, value in zip(stamps, line[1:], strict=True):
                if value:
                    assert t not in editions[key][stamp] and math.isfinite(float(value))
                    editions[key][stamp][t] = float(value)
    assert len(files) == 98
    first, nowcast = {}, defaultdict(list)
    for stamp, values in sorted(editions["GDPC1"].items()):
        t = max(values)
        assert stamp > end_date(t) and min(values[t], values[t-1]) > 0
        rate = 100*((values[t]/values[t-1])**4 - 1)
        first.setdefault(t, (stamp, rate))
    for stamp, values in sorted(editions["GDPNOW"].items()):
        t = max(values)
        nowcast[t].append((stamp, values[t]))
    assert sorted(first) == list(range(quarter(2014,1), quarter(2026,3)+1))
    print("Verified", len(files), "files", {k:len(v) for k,v in editions.items()}, len(first), "first releases")
    return first, nowcast


def survey():
    index = json.loads((ROOT/"r426/inputs.json").read_bytes())
    raw = (ROOT/".local/spf426/medianGrowth.xlsx").read_bytes()
    if hashlib.sha256(raw).hexdigest() != index["medianGrowth.xlsx"]:
        raise ValueError("Unexpected SPF workbook")
    result = {}
    book = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
    try:
        rows = iter(book["RGDP"].values)
        assert next(rows)[:4] == ("YEAR", "QUARTER", "drgdp2", "drgdp3")
        for row in rows:
            t = quarter(row[0], row[1])
            assert t not in result
            result[t] = row[2:4]
    finally:
        book.close()
    return result


def forecast(first, nowcast, spf):
    for t in range(quarter(2016, 2), quarter(2026, 3)+1):
        release, actual = first[t]
        previous_date, prev = first[t-1]
        prior_date, older = first[t-2]
        assert prior_date < previous_date < release
        def reversal(value):
            return int((value - prev) * (prev - older) < 0)
        close = end_date(t)
        for stage, lag in STAGES.items():
            origin = close + timedelta(days=lag)
            if origin >= release:
                continue
            for delay in (0, 1):
                cutoff = origin - timedelta(days=delay)
                visible = [(d, x) for d, x in nowcast[t] if d <= cutoff]
                if previous_date > cutoff or not visible:
                    continue
                last, live = visible[-1]
                any_turn = any(reversal(x) for d, x in visible if d >= previous_date)
                past = [val for q, (d, val) in first.items() if q >= quarter(2014, 1) and d < cutoff]
                assert last <= cutoff <= origin < release
                yield dict(quarter=label(t), stage=stage, delay=delay, origin=origin, cutoff=cutoff, release=release,
                           last=last, y=reversal(actual), live=reversal(live), ever=int(any_turn),
                           mean=reversal(fmean(past)), median=reversal(median(past)), prior_spf=reversal(spf[t-1][1]),
                           current_spf=reversal(spf[t][0]) if cutoff >= close else None, always=1)


def pairs(rows):
    for stage in STAGES:
        for ref in REFS:
            paired = [r for r in rows if r["stage"] == stage and r["delay"] == 0 and r[ref] is not None]
            won = sum(r["live"] == r["y"] != r[ref] for r in paired)
            lost = sum(r["live"] != r["y"] == r[ref] for r in paired)
            d = won + lost
            p = sum(math.comb(d, j) for j in range(won, d+1)) / (1 << d)
            yield dict(stage=stage, ref=ref, n=len(paired), won=won, lost=lost, p=p)


def save(name, rows):
    folder = ROOT / "r1421"
    folder.mkdir(exist_ok=True)
    with (folder/name).open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    rows = list(forecast(*inputs(), survey()))
    tests = list(pairs(rows))
    for stage in STAGES:
        for delay in (0, 1):
            sample = [r for r in rows if r["stage"] == stage and r["delay"] == delay]
            correct = {k: sum(r[k] == r["y"] for r in sample) for k in ("live", *REFS)
                       if all(r[k] is not None for r in sample)}
            hits = sum(r["y"] for r in sample)
            enough = len(sample) >= 60 and min(hits, len(sample)-hits) >= 15
            print(stage, delay, len(sample), hits, correct, "SUPPORTED" if enough else "BLOCKED")
    print("Rows", len(rows), "paired comparisons", len(tests), "passed", sum(r["p"]*360 <= .05 for r in tests))
    print("Smallest p", min(tests, key=lambda v: v["p"]))
    save("independent.csv", rows)
    save("independent_tests.csv", tests)
