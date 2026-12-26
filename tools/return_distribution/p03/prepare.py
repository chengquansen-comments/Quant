"""Audit and compress historical price ratios. No credentials, network, or strategy changes."""
import csv
from datetime import date, datetime, timedelta, timezone
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
LAB = ROOT / "data/local/market_research"
P01 = ROOT / "reports/research/return-distribution-p01"
OUT = ROOT / "data/local/return_distribution/p03"
SYMBOLS = {"crypto": ["BTCUSDT", "ETHUSDT", "SOLUSDT"], "equity": ["SPY", "QQQ", "SOXX", "SMH"]}
H = 3600000
DAY = H * 24
FEATURES = [
    "r1",
    "r5",
    "r20",
    "r60",
    "rv20",
    "up20",
    "down20",
    "shock20",
    "from_low",
    "from_high",
    "vol_ratio20",
    "eff20",
    "gap",
]
START = {"crypto": "2020-10-31", "equity": "2017-03-30"}
END = "2025-12-31"


def digest(b):
    return hashlib.sha256(b).hexdigest()


def canonical(v):
    return json.dumps(
        v, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False
    ).encode()


def packed(v):
    return gzip.compress(canonical(v), mtime=0)


def event_time(day):
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp() * 1000) + H


def inputs(market):
    name = "features.csv.gz"
    data = (P01 / name).read_bytes()
    expected = "074bb81a09a3ec02c23edfa81bebce2685c5544dc8d86ae6c62f77d2f4314ff3"
    if digest(data) != expected:
        raise ValueError("P01 hash")
    rows = {s: [] for s in SYMBOLS[market]}
    for r in csv.DictReader(io.StringIO(gzip.decompress(data).decode())):
        if r["asset"] in rows and START[market] <= r["day"] <= END:
            if r["ready"] != "1" or int(r["available_at"]) > int(r["cutoff_at"]):
                raise ValueError("P01 gap")
            rows[r["asset"]].append(r)
    return rows, expected


def contract(symbol, days, proof):
    first = event_time(days[0])
    last = event_time(days[-1])
    btc = symbol == "BTCUSDT"
    candles = LAB / "jm7_btc_inputs" if btc else LAB / "eth_sol_hourly_inputs" / symbol
    funding = LAB / "aiyuan_btc_cycle_perp_inputs" if btc else LAB / "eth_sol_roll_inputs" / symbol

    def load(path):
        b = path.read_bytes()
        proof[path.relative_to(LAB).as_posix()] = digest(b)
        return b

    def pages(folder):
        for p in sorted(folder.glob("*.json")):
            t = int(p.stem.split("_")[0])
            if t <= last:
                yield from json.loads(load(p))

    times = list(range(first, last + 1, H))
    if len(times) != 24 * (len(days) - 1) + 1:
        raise ValueError("UTC calendar")
    values = []
    for name in ("klines", "markPriceKlines"):
        bars = {}
        for r in pages(candles / name):
            t = int(r[0])
            if not first <= t <= last:
                continue
            o, h, l, c = map(float, r[1:5])
            if (
                t in bars
                or int(r[6]) != t + H - 1
                or not 0 < l <= min(o, c) <= max(o, c) <= h < math.inf
            ):
                raise ValueError((symbol, t, name))
            bars[t] = (o, h, l)
        if sorted(bars) != times:
            raise ValueError("missing hourly data")
        values.append(bars)
    trade, mark = values
    scheduled = {t for t in times[:-1] if t % (8 * H) == 0}
    nov = {}
    if symbol == "SOLUSDT":
        archive = load(funding / "SOLUSDT-fundingRate-2022-11.zip")
        with ZipFile(io.BytesIO(archive)) as z:
            for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="ascii")):
                nov[round(int(r["calc_time"]) / H) * H] = float(r["last_funding_rate"])
        scheduled = {t for t in scheduled if not 1667260800000 <= t < 1669852800000} | nov.keys()
    payments = {}
    fallback = 0
    for r in pages(funding / "fundingRate"):
        raw = int(r["fundingTime"])
        t = round(raw / H) * H
        if not first <= t < last:
            continue
        rate = float(r["fundingRate"])
        if r["symbol"] != symbol or abs(t - raw) >= 1000 or t in payments or rate != nov.get(t, rate):
            raise ValueError("invalid settlement")
        fallback += int(not r["markPrice"])
        basis = float(r["markPrice"] or mark[t][0])
        if not 0 < basis < math.inf or not math.isfinite(rate):
            raise ValueError("bad funding")
        payments[t] = rate * basis
    if set(payments) != scheduled:
        raise ValueError((symbol, "funding schedule", len(scheduled), len(payments)))
    anchor = trade[first][0]
    rows = []
    for t in times[::24]:
        fees = 0.0
        low = high = mark[t][0]
        for hour in range(t, min(t + DAY, last), H):
            fees += payments.get(hour, 0.0)
            low = min(low, mark[hour][2] - fees)
            high = max(high, mark[hour][1] - fees)
        peak = max(mark[hh][1] for hh in range(t, min(t + DAY, last), H)) if t < last else mark[t][0]
        rows.append(
            dict(
                px=trade[t][0] / anchor,
                mark=mark[t][0] / anchor,
                low=low / anchor,
                high=high / anchor,
                peak=peak / anchor,
                funding=fees / anchor,
            )
        )
    return rows, dict(
        hourly_pairs=len(times),
        funding_events=len(payments),
        open_mark_substitute=fallback,
        special_sol_november=len(nov),
    )


def prepare(market):
    data, source = inputs(market)
    proof = {}
    audit = {"source": source, "market": market, "inputs": proof, "symbols": {}}
    records = []
    calendar = None
    for symbol, src in data.items():
        days = [r["day"] for r in src]
        if calendar is not None and calendar != days:
            raise ValueError("cross-asset alignment")
        calendar = days
        if market == "crypto":
            tape, audit["symbols"][symbol] = contract(symbol, days[1:], proof)
        else:
            prices = np.exp(np.cumsum([float(r["r1"]) for r in src]))
            tape = []
            for i, row in enumerate(src[1:], 1):
                opening = prices[i - 1] * math.exp(float(row["gap"]))
                peak = prices[i] * math.exp(float(row["from_high"]))
                low = prices[i] / math.exp(float(row["from_low"]))
                if low > opening * (1 + 1e-9) or peak < opening * (1 - 1e-9):
                    raise ValueError("bad equity range")
                tape.append(dict(px=opening, mark=opening, high=peak, low=low, peak=peak, funding=0.0))
            audit["symbols"][symbol] = dict(split_sessions=len(tape))
        for i, b in enumerate(tape):
            b["x"] = {k: float(src[i][k]) for k in FEATURES}
            if i >= len(records):
                records.append(
                    dict(day=days[i + 1], origin=days[i], cut=int(src[i]["cutoff_at"]), assets=[])
                )
            records[i]["assets"].append(b)
    audit.update(first=records[0]["day"], last=records[-1]["day"], sessions=len(records))
    return records, audit


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    for market in SYMBOLS:
        tape, audit = prepare(market)
        binary = packed(tape)
        audit["tape_sha256"] = digest(binary)
        (OUT / (market + ".json.gz")).write_bytes(binary)
        (OUT / (market + "-inputs.json")).write_bytes(canonical(audit))
        print({k: v for k, v in audit.items() if k != "inputs"}, flush=True)
