"""Independent checks, matched-sign selection, and ex-post cost and event diagnostics."""
import argparse
import csv, gzip, json, math
from pathlib import Path
from collections import Counter
from .prepare import ROOT, ASSETS, sha


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_trade(s, event, r):
    bars = event["bars"]
    direction = s["Side"]
    a = r["Entry"]
    b = r["Exit"]
    trigger = r["Trigger"]
    require(a >= s["Entry"] and b > a and b <= 39 and bars[a][0] > 0, "timing")
    entry = bars[a][0] * (1 + direction * s["Slip"])
    qty = s["Share"] * s["Leverage"] * s["Fill"] / entry
    fees = s["Fee"] * entry * qty
    funding = 0.0
    pnl = 0.0
    if trigger >= 0:
        low = entry * (1 - direction * s["Stop"])
        adverse = bars[trigger][3 if direction == 1 else 2]
        require(direction * (adverse - low) <= 0 and a <= trigger < b, "stop trigger")
    if s["Fill"] == 1:
        first = min(a + s["Hold"], trigger + s["Exit"] if trigger >= 0 else 999)
        require(first <= b <= first + 2 and all(q[0] <= 0 for q in bars[first:b]), "exit")
        portions = [(b, qty)]
    else:
        first = min(a + s["Hold"], trigger + s["Exit"] if trigger >= 0 else 999)
        execute = next(t for t in range(first, first + 3) if bars[t][0] > 0)
        require(execute < b and not any(q[0] > 0 for q in bars[execute + 1 : b]), "partial")
        portions = [(execute, qty / 2), (b, qty / 2)]
    for end, size in portions:
        close = bars[end][0] * (1 - direction * s["Slip"])
        fees += s["Fee"] * close * size
        funding += direction * size * sum(q[4] for q in bars[a + 1 : end + 1])
        pnl += direction * size * (close - entry)
    require(abs(r["Net"] - (pnl - funding - fees)) < 1e-10, "cash flow")
    require(abs(r["Funding"] - funding) < 1e-10 and abs(r["Fees"] - fees) < 1e-10, "fees")


def table(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def verify(src, out):
    protocol = json.loads((out / "protocol.json").read_bytes())
    raw = gzip.decompress((src / "events.json.gz").read_bytes())
    require(sha(raw) == protocol["events_sha256"], "event file")
    for f, digest in protocol["code"].items():
        require(sha((ROOT / f).read_bytes().replace(b"\r\n", b"\n")) == digest, f)
    events = json.loads(raw)
    del raw
    with (out / "results.csv").open(encoding="utf8") as stream:
        rows = {(r["ID"], r["Cost"], r["years"]): r for r in csv.DictReader(stream)}
    require(len(rows) == 3 * len(protocol["variants"]), "family coverage")
    pairs = {}
    detail = []
    diagnostics = []
    total = 0
    sensitivity = Counter()
    with gzip.open(out / "primary.jsonl.gz", "rt") as ledger:
        for line in ledger:
            batch = json.loads(line)
            s = batch["Spec"]
            trades = batch["Trades"]
            side = s["Side"]
            origins = [events[r["Index"]]["t"] for r in trades]
            require(all(y - x >= 60 for x, y in zip(origins, origins[1:])), "overlap")
            pair = (s["Family"], side if s["Arm"] == "follow" else -side, s["Cost"])
            require(pairs.setdefault(pair, origins) == origins, "opposite mismatch")
            for r in trades:
                if r["Status"] == "ok":
                    check_trade(s, events[r["Index"]], r)
                    total += 1
            for sample, first, last in [
                ("2021-2023", 2021, 2023),
                ("2024-2025", 2024, 2025),
                ("2021-2025", 2021, 2025),
            ]:
                stats = rows[s["ID"], s["Cost"], sample]
                selected = [v for v in trades if first <= events[v["Index"]]["year"] <= last]
                if any(v["Status"] not in ("ok", "unfilled") for v in selected):
                    require(not stats["cagr"], "invalid account")
                    continue
                filled = [v for v in selected if v["Status"] == "ok"]
                wealth = sum(math.log1p(v["Net"]) for v in filled)
                years = last - first + 1
                require(abs(math.expm1(wealth / years) - float(stats["cagr"])) < 1e-10, "annualization")
                if sample != "2024-2025" or s["Cost"] != "main":
                    continue
                best = max(filled, key=lambda v: v["Net"])
                worst = min(filled, key=lambda v: v["Net"])
                days = Counter()
                by_coin = Counter()
                for v in filled:
                    e = events[v["Index"]]
                    days[e["day"][:10]] += math.log1p(v["Net"])
                    by_coin[e["asset"]] += math.log1p(v["Net"])

                def when(v):
                    e = events[v["Index"]]
                    return ASSETS[e["asset"]] + " " + e["day"]

                diagnostics.append(
                    dict(
                        id=s["ID"],
                        n=len(filled),
                        net_cagr=stats["cagr"],
                        best=when(best),
                        best_trade=best["Net"],
                        worst=when(worst),
                        worst_trade=worst["Net"],
                        ex_best_trade=math.expm1((wealth - math.log1p(best["Net"])) / years),
                        ex_best_day=math.expm1((wealth - max(days.values())) / years),
                        **{
                            "ex_" + symbol: math.expm1((wealth - by_coin[j]) / years)
                            for j, symbol in enumerate(ASSETS)
                        }
                    )
                )
            if s["Cost"] != "main":
                continue
            for r in trades:
                e = events[r["Index"]]
                if e["year"] < 2024 or r["Status"] == "unfilled":
                    continue
                a = r["Entry"]
                px = e["bars"][a][0] * (1 + side * s["Slip"])
                # Re-evaluate the same intended path under alternate maintenance assumptions.
                start = a
                buffer = math.inf
                stop_at = -1
                end = a + s["Hold"]
                for j in range(a, end + 1):
                    q = e["bars"][j]
                    if j > a:
                        start = j
                    if j == end and q[0] > 0:
                        break
                    mark = q[3 if side > 0 else 2]
                    if mark <= 0:
                        break
                    if side * (mark / px - 1) <= -s["Stop"]:
                        stop_at = j
                        end = min(end, j + s["Exit"])
                if end != start or not e["bars"][end][0]:
                    continue
                for leverage in [5, 10, 20]:
                    for mm in [0.005, 0.01, 0.03]:
                        charge = s["Fee"]
                        buffer = 1.0
                        for j in range(a, end + 1):
                            q = e["bars"][j]
                            if j > a:
                                charge += side * q[4] / px
                            mark = q[1] if j == end else q[3 if side > 0 else 2]
                            buffer = min(
                                buffer, 1 / leverage - charge + side * (mark / px - 1) - mm * mark / px
                            )
                        k = (s["ID"], leverage, mm)
                        sensitivity[k] += int(buffer <= 0)
                detail.append(
                    dict(
                        id=s["ID"],
                        day=e["day"],
                        asset=ASSETS[e["asset"]],
                        status=r["Status"],
                        entry=a,
                        exit=r["Exit"],
                        trigger=r["Trigger"],
                        return_net=r["Net"] if r["Status"] == "ok" else None,
                        overrun=r["Overrun"],
                        buffer=r["Buffer"],
                    )
                )
    counts = Counter(v["id"] for v in detail)
    table(out / "withdrawals.csv", diagnostics)
    table(out / "events_review.csv", detail)
    table(
        out / "margin.csv",
        [
            dict(id=k, leverage=l, maintenance=m, n=counts[k], touches=v)
            for (k, l, m), v in sorted(sensitivity.items())
        ],
    )
    print(
        "reconciled", total, "trade observations across primary executions,", len(pairs), "matched pairs"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    verify(a.src, a.out)
