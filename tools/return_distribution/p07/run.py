"""Preregistered P07 screening and blocked review. Standard-library I/O plus NumPy."""
import argparse, csv, gzip, itertools, json, math, subprocess
from collections import Counter
from pathlib import Path
import numpy as np
from .prepare import ASSETS, HERE, ROOT, LAB, sha

PLAN = json.loads((HERE / "plan.json").read_bytes())
PRIMARY = (4, 15, 0.01, "L10")


def specs():
    grid = [PRIMARY]
    for i, values in enumerate([[3, 5], [5, 30], [0.006, 0.014], ["L20", "L20H", "L5H"]]):
        for v in values:
            point = list(PRIMARY)
            point[i] = v
            grid.append(tuple(point))
    grid += [(4, h, d, "L20H") for h, d in [(5, 0.01), (30, 0.01), (15, 0.006), (15, 0.014)]]
    for family, arm, side in itertools.product(PLAN["families"], PLAN["arm"], [1, -1]):
        for k, hold, stop, tier in grid:
            leverage, share = PLAN["tiers"][tier]
            direction = "long" if side == 1 else "short"
            identifier = f"P07-{family}-{arm}-{direction}-K{k}-H{hold}-S{round(stop*10000)}-{tier}@0.1.0"
            for cost, (fee, slip, entry, exit_, fill) in PLAN["costs"].items():
                yield dict(
                    ID=identifier,
                    Family=family,
                    Arm=arm,
                    Side=side,
                    K=k,
                    Hold=hold,
                    Stop=stop,
                    Tier=tier,
                    Leverage=leverage,
                    Share=share,
                    Cost=cost,
                    Fee=fee,
                    Slip=slip,
                    Entry=entry,
                    Exit=exit_,
                    Fill=fill,
                )


def write_csv(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n"
        )
        w.writeheader()
        w.writerows(rows)


def less_best(values):
    return float(np.expm1(values.sum() - values.max()))


def summary(trades, meta, start, end):
    status = Counter(t["Status"] for t in trades)
    bad = [t for t in trades if t["Status"] not in ("ok", "unfilled")]
    filled = [t for t in trades if t["Status"] == "ok"]
    monthly = np.zeros((end - start + 1) * 12)
    for t in filled:
        day = meta[t["Index"]]["day"]
        j = 12 * (int(day[:4]) - start) + int(day[5:7]) - 1
        monthly[j] += math.log1p(t["Net"])
    r = dict(
        years=f"{start}-{end}",
        signals=len(trades),
        n=len(filled),
        unfilled=status["unfilled"],
        margin=status["margin_stress"] + status["collateral_exhausted"],
        missing=status["missing_mark"] + status["exit_missing"],
        status="invalid" if bad else "ok",
        first_failure=meta[bad[0]["Index"]]["day"] if bad else "",
    )
    if not filled or bad:
        if not filled and not bad:
            r["status"] = "no_fills"
        return r, None
    a = np.array([t["Net"] for t in filled])
    win = a[a > 0]
    loss = -a[a < 0]
    nav = np.cumprod(1 + a)
    prior = np.r_[1.0, nav[:-1]]
    worst = prior * (1 + np.array([t["Low"] for t in filled]))
    dd = 1 - worst / np.maximum.accumulate(prior)
    stops = [t for t in filled if t["Trigger"] >= 0]
    annual = monthly.reshape(-1, 12).sum(axis=1)
    r.update(
        cagr=float(np.expm1(annual.mean())),
        final=float(PLAN["account"] * nav[-1]),
        drawdown=float(max(dd)),
        worst=float(a.min()),
        win=len(win) / len(a),
        mean=float(a.mean()),
        avg_gain=float(win.mean()) if len(win) else None,
        avg_loss=float(loss.mean()) if len(loss) else None,
        payoff=float(win.mean() / loss.mean()) if len(win) * len(loss) else None,
        tail5=float(np.sort(a)[: math.ceil(0.05 * len(a))].mean()),
        ex_best_month=less_best(monthly),
        positive_years=int((annual > 0).sum()),
        stops=len(stops),
        beyond_stop=sum(t["Overrun"] > 0 for t in stops),
        max_overrun=max([t["Overrun"] for t in stops] or [0]),
        min_buffer=min(t["Buffer"] for t in filled),
        funding_paid=float(prior @ np.array([t["Funding"] for t in filled]) * PLAN["account"]),
        fees_paid=float(prior @ np.array([t["Fees"] for t in filled]) * PLAN["account"]),
        annual_trades=len(a) * 2 / (end - start + 1),
        time_in_market=sum(t["Exit"] - t["Entry"] for t in filled),
        **{str(start + i): float(np.expm1(v)) for i, v in enumerate(annual)},
    )
    return r, monthly


def identity(s):
    return (s["Family"], s["Arm"], s["Side"], s["K"], s["Hold"], s["Stop"], s["Tier"], s["Cost"])


def accept(rows, monthly):
    out = []
    rng = np.random.default_rng(20261227)
    starts = rng.integers(24, size=(30000, 8))
    grid = ((starts[:, :, None] + np.arange(3)) % 24).reshape(-1, 24)

    def lower(values):
        return float(np.quantile(values[grid].mean(axis=1), 0.05 / 48))

    for key, stats in rows.items():
        family, arm, side, k, h, d, tier, cost = key
        if (k, h, d, tier) != PRIMARY or cost != "stress":
            continue

        def get(cost, part, level=4, other=False):
            x = ("follow" if arm == "fade" else "fade") if other else arm
            return rows[(family, x, -side if other else side, level, h, d, tier, cost)][part]

        def good(r, years):
            return (
                r["status"] == "ok"
                and r["n"] >= 30
                and r["cagr"] > 0
                and r["positive_years"] >= years
                and r["ex_best_month"] > 0
            )

        dev = all(good(get(mode, 0), 2) for mode in ("main", "stress"))
        review = all(good(get(mode, 1), 2) for mode in PLAN["costs"])
        neighbors = all(good(get("stress", 1, level), 1) for level in (3, 5))
        lever = all(
            rows[family, arm, side, k, h, d, t, "stress"][1]["status"] == "ok"
            for t in ["L20", "L20H", "L5H"]
        )
        m = monthly[key]
        opposite = monthly[family, "follow" if arm == "fade" else "fade", -side, k, h, d, tier, cost]
        lo = lower(m) if m is not None else None
        delta = lower(m - opposite) if m is not None and opposite is not None else None
        confirmed = bool(
            dev
            and review
            and neighbors
            and lever
            and lo is not None
            and lo > 0
            and delta is not None
            and delta > 0
        )
        out.append(
            dict(
                family=family,
                arm=arm,
                side=side,
                dev_gate=dev,
                review_gate=review,
                neighbors=neighbors,
                leverage_survived=lever,
                lower_log=lo,
                lower_vs_opposite=delta,
                passed=confirmed,
                development_stress=stats[0].get("cagr"),
                n=stats[1]["n"],
                review_main=get("main", 1).get("cagr"),
                review_stress=stats[1].get("cagr"),
                review_late=get("late", 1).get("cagr"),
                review_partial=get("partial", 1).get("cagr"),
            )
        )
    return out


def run(src, out):
    out.mkdir(parents=True, exist_ok=False)
    eventfile = src / "events.json.gz"
    audit = json.loads((src / "evidence.json").read_bytes())
    raw = gzip.decompress(eventfile.read_bytes())
    if sha(raw) != audit["sha256"]:
        raise ValueError("changed events")
    # Keep only event metadata, never send future bars into the decision function.
    meta = []
    for line in json.loads(raw):
        del line["bars"]
        meta.append(line)
    del raw
    variants = list(specs())
    if len(variants) != len({(s["ID"], s["Cost"]) for s in variants}):
        raise ValueError("duplicate ID")
    files = [
        HERE / "run.py",
        HERE / "cmd/main.go",
        ROOT / "internal/saas/p07lab/step.go",
        HERE / "events.py",
        HERE / "prepare.py",
        HERE / "repair.py",
    ]
    freeze = dict(
        plan=PLAN,
        events_sha256=audit["sha256"],
        variants=variants,
        code={
            p.relative_to(ROOT).as_posix(): sha(p.read_bytes().replace(b"\r\n", b"\n")) for p in files
        },
    )
    frozen = json.dumps(freeze, sort_keys=True, allow_nan=False).encode()
    (out / "protocol.json").write_bytes(frozen)
    print("frozen", sha(frozen), len(variants), flush=True)
    rows = {}
    monthly = {}
    results = []
    with (out / "orders.json").open("wb") as f:
        f.write(json.dumps(variants).encode())
    with (out / "orders.json").open("rb") as stdin, (out / "primary.jsonl.gz").open("wb") as z:
        with gzip.GzipFile(filename="", mode="wb", fileobj=z, mtime=0) as ledger, subprocess.Popen(
            ["go", "run", "./tools/return_distribution/p07/cmd", str(eventfile.resolve())],
            cwd=ROOT,
            stdin=stdin,
            stdout=subprocess.PIPE,
        ) as proc:
            for line in proc.stdout:
                v = json.loads(line)
                s = v["Spec"]
                key = identity(s)
                if key[3:7] == PRIMARY:
                    ledger.write(line)
                fills = v["Trades"]
                groups = []
                for start, end in [(2021, 2023), (2024, 2025), (2021, 2025)]:
                    sample = [r for r in fills if start <= meta[r["Index"]]["year"] <= end]
                    r, m = summary(sample, meta, start, end)
                    results.append(dict(s, **r))
                    groups.append(r)
                    if start == 2024:
                        monthly[key] = m
                rows[key] = groups
            if proc.wait() != 0:
                raise ValueError("SaaS failed")
    if len(rows) != len(variants):
        raise ValueError("incomplete family")
    gates = accept(rows, monthly)
    write_csv(out / "results.csv", results)
    write_csv(out / "gates.csv", gates)
    write_csv(out / "events.csv", [dict(index=i, **r) for i, r in enumerate(meta)])
    (out / "orders.json").unlink()
    print(len(rows), "runs", sum(r["passed"] for r in gates), "passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", type=Path, default=LAB)
    parser.add_argument("--out", type=Path, default=LAB / "study")
    a = parser.parse_args()
    run(a.src, a.out)
