"""Independent TURN-REACTION 1.1 audit at 620bbe12b953357747bb0935734113c2d79bf3fc."""
import csv
import hashlib
import json
import math
from bisect import bisect_right
from datetime import datetime, time, timedelta, timezone
from io import BytesIO
from pathlib import Path
from statistics import fmean
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import exchange_calendars as xc
import openpyxl

ROOT = Path(__file__).resolve().parent
RAW = ROOT / ".local"
NY = ZoneInfo("America/New_York")
UTC = timezone.utc
LIMIT = datetime(2026, 12, 15, tzinfo=UTC)
SPLIT = datetime(2016, 10, 1, tzinfo=UTC)
BANDS = (0., .10, .25)


def verified(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(path)
    return raw


def quarter(y, q):
    return 4*y + q - 1


def label(t):
    return f"{t // 4}Q{1 + t % 4}"


def growth():
    raw = verified(RAW / "ROUTPUTQvQd.xlsx", "f4713b7a4bdf718500b415ca8e0b55b624af1211daeb286a1703b07776003764")
    book = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=True)
    try:
        header, *rows = book["ROUTPUT"].values
    finally:
        book.close()
    levels = {}
    for t, row in enumerate(rows, quarter(1947, 1)):
        assert row[0] == label(t).replace("Q", ":Q")
        levels[t] = row
    changes = {}
    for q in range(quarter(1999, 2), quarter(2026, 3)+1):
        col = header.index("ROUTPUT" + label(q)[2:])
        e = q - 2
        x = [levels[t][col] for t in range(e-5, e+1)]
        assert min(x) > 0
        changes[q] = 100 * (math.log(x[5]/x[1]) - math.log(x[4]/x[0]))
        assert abs(changes[q] - 100 * (math.log(x[5]/x[4]) - math.log(x[1]/x[0]))) < 1e-10
    assert len(changes) == 110
    return changes


def market():
    raw = verified(RAW / "spf426/daily498.zip", "22ddbe90cb8a14084074524f6c5c2b7d64f79ae31c7575143cefc0e68e0199fa")
    with ZipFile(BytesIO(raw)) as archive:
        member, = archive.namelist()
        lines = archive.read(member).decode("latin1").splitlines()
    header = next(i for i, line in enumerate(lines) if line.startswith(",Mkt-RF,"))
    columns = [s.strip() for s in lines[header].split(",")]
    returns = {}
    for row in csv.reader(lines[header+1:]):
        if not row or not row[0].isdigit():
            break
        if row[0] < "19990101":
            continue
        day = datetime.strptime(row[0], "%Y%m%d").date()
        rf, excess = [float(row[columns.index(k)]) for k in ("RF", "Mkt-RF")]
        assert min(rf, excess) > -99.99 and day not in returns
        returns[day] = 100 * math.log1p((rf + excess) / 100)
    calendar = xc.get_calendar("XNYS", start="1999-01-01", end="2026-10-31")
    closes = [ts.to_pydatetime().astimezone(UTC) for ts in calendar.schedule["close"]]
    assert [d.date() for d in closes] == list(returns)
    return closes, list(returns.values())


def path(changes, closes, returns):
    windows = {}
    for q in changes:
        nxt = q + 1
        release = datetime(nxt//4, 1 + 3*(nxt % 4), 1, tzinfo=NY).astimezone(UTC)
        i = bisect_right(closes, release)
        j = i + 63
        if j >= len(closes):
            continue
        assert closes[i-1] <= release < closes[i]
        mature = datetime.combine(closes[j].date(), time.min, UTC) + timedelta(days=94)
        if mature < LIMIT:
            windows[q] = (closes[i], closes[j], mature, math.fsum(returns[i+1:j+1]))
    return windows


def phases(changes, band):
    prior = last = 0
    states = {}
    for q, delta in changes.items():
        side = int(delta > band) - int(delta < -band)
        updated = side if side != 0 and side == last else prior
        stage = "other"
        if prior and side == -prior:
            stage = "watch" if updated == prior else "confirm"
        states[q] = prior, stage
        prior, last = updated, side
    return states


def comparison(changes, windows, band):
    states = phases(changes, band)
    for q, (origin, end, mature, truth) in windows.items():
        prior, stage = states[q]
        if not prior or stage == "other":
            continue
        past = [t for t in windows if windows[t][2] < origin]
        peers = [t for t in past if states[t] == (prior, "other")]
        assert all(t < q for t in past)
        def gap(subset):
            return truth - fmean(windows[t][3] for t in subset) if len(subset) >= 4 else None
        yield dict(band=band, k="I", side=-prior, stage=stage, q=label(q), origin=str(origin), end=str(end),
                   mature=str(mature), truth=truth, past=len(past), peers=len(peers),
                   unconditional=gap(past), conditional=gap(peers))


def stats(rows):
    out = dict(n=len(rows), years=len({v["origin"][:4] for v in rows}))
    for key in ("truth", "unconditional", "conditional"):
        values = [r[key] for r in rows if r[key] is not None]
        out[key] = dict(n=len(values), mean=fmean(values) if values else None,
                        positive=sum(v > 0 for v in values))
    return out


def summarize(rows):
    eligible = [r for r in rows if r["conditional"] is not None]
    selected = []
    for r in eligible:
        if not selected or r["origin"] >= selected[-1]["end"]:
            selected.append(r)
    before = [r for r in eligible if datetime.fromisoformat(r["end"]) < SPLIT]
    after = [r for r in eligible if r["q"] >= "2016Q4"]
    ex = [r for r in eligible if r["mature"][:4] < "2020" or r["origin"][:4] > "2021"]
    biggest = sorted(eligible, key=lambda r: abs(r["conditional"]), reverse=True)[:2]
    return dict(all=stats(rows), matched=stats(eligible), independent=stats(selected),
                independent_origins=[r["q"] for r in selected], before=stats(before), after=stats(after),
                cross=[r["q"] for r in eligible if r not in before and r not in after],
                omit_2020_21=stats(ex), omit_two=stats([r for r in eligible if r not in biggest]))


def run():
    changes = growth()
    windows = path(changes, *market())
    rows = [r for band in BANDS for r in comparison(changes, windows, band)]
    groups = {}
    for band in BANDS:
        for side in (-1, 1):
            for stage in ("watch", "confirm"):
                group = [r for r in rows if r["band"] == band and r["side"] == side and r["stage"] == stage]
                groups[f"{band:.2f}/{side:+d}/{stage}"] = summarize(group)
    down, up = (groups[f"0.00/{side:+d}/confirm"]["independent"] for side in (-1, 1))
    assert down["n"] < 20
    return rows, dict(status="BLOCKED", n=len(rows), versions=len(changes), mature_windows=len(windows),
                      last_mature_origin=label(max(windows)), independent_down=down["n"], independent_up=up["n"],
                      minimum_down=20, groups=groups)


if __name__ == "__main__":
    rows, report = run()
    folder = ROOT / "r1033"
    folder.mkdir(exist_ok=True)
    with (folder / "independent.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (folder / "independent.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print({k:v for k,v in report.items() if k != "groups"})
    for k,v in report["groups"].items():
        print(k,v["all"]["n"],v["independent"]["n"],v["matched"]["conditional"]["mean"])
    print(report["groups"]["0.00/-1/confirm"])
