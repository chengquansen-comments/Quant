"""Post-run price attribution on the fixed basis events. No new trades."""
import argparse, csv, gzip, json, math, statistics
from .prepare import ASSETS, LAB, sha
from pathlib import Path


def study(src, out):
    raw = gzip.decompress((src / "events.json.gz").read_bytes())
    if sha(raw) != json.loads((src / "evidence.json").read_bytes())["sha256"]:
        raise ValueError("input mismatch")
    data = json.loads(raw)
    by = {}
    for line in gzip.open(out / "primary.jsonl.gz", "rt"):
        row = json.loads(line)
        s = row["Spec"]
        if (s["Family"], s["Arm"], s["Cost"]) != ("basis", "follow", "main"):
            continue
        for x in row["Trades"]:
            r = data[x["Index"]]
            if abs(r["basis"]) < 0.001:
                raise ValueError("event identity")
            tag = "premium" if s["Side"] == 1 else "discount"
            year = "2021-2023" if r["year"] < 2024 else "2024-2025"
            for asset in ("all", ASSETS[r["asset"]]):
                by.setdefault((tag, year, asset), []).append(r)
    with (out / "dislocation.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "initial",
                "period",
                "symbol",
                "minutes",
                "signals",
                "observed",
                "median_abs_basis_bp",
                "narrower_share",
                "median_abs_remaining_bp",
                "mean_abs_initial_bp",
                "mean_trade_change_bp",
                "mean_mark_change_bp",
                "mean_signed_remaining_bp",
                "toward_initial_mark_share",
            ]
        )
        for (tag, y, symbol), rows in sorted(by.items()):
            for t in (0, 1, 5, 15, 30):
                values = []
                for r in rows:
                    trade, mark = r["bars"][t][:2]
                    if min(trade, mark) <= 0:
                        continue
                    b = r["basis"]
                    a = math.log(trade)
                    m = math.log(mark) + b
                    remaining = math.log(trade / mark)
                    if not math.isclose(b + a - m, remaining, abs_tol=1e-10):
                        raise ValueError("decomposition")
                    values.append(
                        [
                            abs(b),
                            float(abs(remaining) < abs(b)),
                            abs(remaining),
                            a,
                            m,
                            math.copysign(1, b) * remaining,
                            float(a * b < 0),
                        ]
                    )
                if not values:
                    continue
                v = list(zip(*values))
                mean = lambda i: statistics.fmean(v[i]) * 10000
                writer.writerow(
                    [
                        tag,
                        y,
                        symbol,
                        t,
                        len(rows),
                        len(values),
                        statistics.median(v[0]) * 10000,
                        statistics.fmean(v[1]),
                        statistics.median(v[2]) * 10000,
                        mean(0),
                        mean(3),
                        mean(4),
                        mean(5),
                        statistics.fmean(v[6]),
                    ]
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", type=Path, default=LAB)
    parser.add_argument("--out", type=Path, default=LAB / "study")
    a = parser.parse_args()
    study(a.src, a.out)
