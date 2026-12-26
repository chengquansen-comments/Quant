"""Derived tables only. No re-fitting, no holdout access."""
import argparse
from collections import defaultdict
import csv
import math
from pathlib import Path

import numpy as np
from .engine import PLAN, GATES, IDS, sha, read
from .research import STAGES, cohort, decide


def put(path, rows):
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", encoding="utf8", newline="") as f:
        out = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def avg(values):
    return sum(values) / len(values) if values else None


def calibration_interval(rows, sign):
    # Resample consecutive periods BEFORE filtering to the bin.
    n = len(rows)
    if n < 8:
        return {}
    rng = np.random.default_rng(20261226)
    starts = rng.integers(0, n, (1000, math.ceil(n / 4)))
    idx = ((starts[:, :, None] + np.arange(4)) % n).reshape(1000, -1)[:, :n]
    pfield = "p_up" if sign > 0 else "p_down"
    codes = np.array([min(9, int(10 * r[pfield])) for r in rows])
    actual = np.array([r["truth"][0] * sign > 0 for r in rows])
    results = {}
    for code in set(codes):
        mask = codes == code
        if mask.sum() < 8:
            continue
        num = (mask & actual)[idx].sum(axis=1)
        den = mask[idx].sum(axis=1)
        if (den > 0).sum() >= 950:
            results[code] = np.quantile(num[den > 0] / den[den > 0], [0.025, 0.975])
    return results


def diagnostics(tables, base, rows):
    if not rows:
        return
    for side, sign, j in [("up", 1, 1), ("down", -1, 2)]:
        info = dict(base, side=side)
        pk = "p_" + side
        bins = defaultdict(list)
        groups = defaultdict(list)
        for r in rows:
            bins[min(9, int(10 * r[pk]))].append(r)
            groups[r["state"]].append(r)
        intervals = calibration_interval(rows, sign)
        for code, items in sorted(bins.items()):
            lo, hi = intervals.get(code, (None, None))
            tables["calibration"].append(
                dict(
                    info,
                    bin_low=code / 10,
                    bin_high=(code + 1) / 10,
                    n=len(items),
                    predicted=avg([x[pk] for x in items]),
                    observed=avg([int(x["truth"][0] * sign > 0) for x in items]),
                    lo=lo,
                    hi=hi,
                )
            )
        for state, items in [("all", rows), *sorted(groups.items())]:
            actual = [r for r in items if sign * r["truth"][0] > 0]
            threshold = lambda r: sign * math.expm1(sign * r["scale"])
            tables["sides"].append(
                dict(
                    info,
                    state=state,
                    n=len(items),
                    realized=len(actual),
                    predicted=avg([r[pk] for r in items]),
                    observed=len(actual) / len(items),
                    brier=avg([(r[pk] - int(sign * r["truth"][0] > 0)) ** 2 for r in items]),
                    hit_brier=avg(
                        [(r["hit_" + side] - int(r["truth"][j] > threshold(r))) ** 2 for r in items]
                    ),
                    contribution_mse=avg([r["loss"][1 + j] for r in items]),
                    excursion_crps=avg([r["loss"][3 + j] for r in items]),
                )
            )
        for target in ["terminal", "path"]:
            mag = lambda r: sign * r["truth"][0] if target == "terminal" else r["truth"][j]
            prob = lambda r: r[pk] if target == "terminal" else r["hit_" + side]
            eligible = [r for r in rows if mag(r) > 0]
            if not eligible:
                continue
            for kind, sorter in [
                ("largest", lambda r: (mag(r), -prob(r))),
                ("low_probability", lambda r: (-prob(r), mag(r))),
            ]:
                pool = eligible
                if kind == "low_probability" and target == "path":
                    pool = [row for row in eligible if mag(row) > threshold(row)]
                if not pool:
                    continue
                row = max(pool, key=sorter)
                tables["extremes"].append(
                    dict(
                        info,
                        target=target,
                        kind=kind,
                        day=row["day"],
                        state=row["state"],
                        prob=prob(row),
                        magnitude=mag(row),
                        terminal=row["truth"][0],
                        max_up=row["truth"][1],
                        max_down=row["truth"][2],
                        threshold=threshold(row) if target == "path" else 0.0,
                    )
                )


def process(root):
    tables = defaultdict(list)
    for child in root.glob("*.gz"):
        if sha(child) != Path(str(child) + ".sha256").read_text().strip():
            raise ValueError("changed receipt")
    reviews = []
    for year in PLAN["calendar"]["review_years"]:
        get = lambda stage: read(root / f"{year}-{stage}.json.gz")
        l1 = get("L1")
        inner = {k: get(k) for k in STAGES}
        outer = get("L5")
        reviews.append(outer)
        for name, cell in l1.items():
            base = dict(asset=cell["asset"], h=cell["h"], year=year)
            selection = inner["L4"][name]["selection"]
            models = {**cell["models"]}
            for stage, keys in STAGES.items():
                models.update({k: inner[stage][name][k] for k in keys})
            for key, m in models.items():
                stage = next((s for s, keys in STAGES.items() if key in keys), "L1")
                parent = {"C4": "C3", "C5": "C3", "C6": "C3"}.get(key)
                meta = dict(base, stage=stage, model=key)
                data = dict(
                    meta,
                    id=IDS[key],
                    status=m["status"],
                    selected=selection.get("key") == key,
                    features=" ".join(m.get("columns", [])),
                    duplicate=m.get("duplicate_of"),
                    calibration_n=cell["split"]["residual"]["n"] if stage != "L1" else None,
                    n=len(m.get("rows", [])),
                    parent=parent,
                )
                tables["development"].append(data)
                if m["status"] != "ok":
                    continue
                data.update(zip(GATES, m["scores"]))
                if parent:
                    for ref in [parent, "C4", "C5"] if key == "C6" else [parent]:
                        d = np.array(m["scores"]) / models[ref]["scores"] - 1
                        tables["ablation"].append(dict(meta, reference=ref, **dict(zip(GATES, d))))
                rows = []
                for r in m["rows"]:
                    state = "up" if r["r20"] > 0 else "down" if r["r20"] < 0 else "flat"
                    state += "_high" if r["rv20"] > cell["vol_median"] else "_low"
                    rows.append(dict(r, state=state, scale=r["threshold_log"]))
                diagnostics(tables, meta, rows)
            test = outer[name]
            picked = test.get("key")
            meta = dict(base, stage="L5", model=picked)
            sample = cohort(test)
            tables["coverage"].append(
                dict(
                    meta,
                    eligible=test["eligible"],
                    predictions=len(test["rows"]),
                    status=test["status"],
                    nonoverlap=len(sample),
                    missing=test["eligible"] - len(test["rows"]),
                    flat_unsupported=sum(not r["forecast"]["flat_supported"] for r in sample),
                    ratio_missing=sum(r["forecast"]["gross_payoff"] is None for r in sample),
                )
            )
            if not sample:
                continue
            rows = []
            for r in sample:
                f = r["forecast"]
                rows.append(
                    dict(
                        r,
                        p_up=f["p_up"],
                        p_down=f["p_down"],
                        hit_up=f["1.0"]["p_hit_up"],
                        hit_down=f["1.0"]["p_hit_down"],
                    )
                )
                tables["origins"].append(
                    dict(
                        meta,
                        day=r["day"],
                        end=r["end_day"],
                        state=r["state"],
                        **{
                            k: f[k]
                            for k in [
                                "p_up",
                                "p_down",
                                "p_flat",
                                "gain_if_up",
                                "loss_if_down",
                                "gross_payoff",
                                "mean_return",
                                "mean_se",
                                "dispersion",
                            ]
                        },
                        **f["1.0"],
                        q05=f["terminal_q05_q50_q95"][0],
                        q95=f["terminal_q05_q50_q95"][2],
                        realized=r["truth"][0],
                        max_up=r["truth"][1],
                        max_down=r["truth"][2],
                    )
                )
            diagnostics(tables, meta, rows)
            for sign, k in [(1, "gain_if_up"), (-1, "loss_if_down")]:
                winners = [r for r in sample if r["truth"][0] * sign > 0]
                paired = [r for r in winners if r["forecast"][k] is not None]
                bounds = [r["forecast"]["terminal_q05_q50_q95"] for r in sample]
                tables["amplitude"].append(
                    dict(
                        meta,
                        side="up" if sign == 1 else "down",
                        realized_count=len(winners),
                        paired_count=len(paired),
                        predicted=avg([r["forecast"][k] for r in paired]),
                        realized=avg([r["truth"][0] * sign for r in paired]),
                        mse=avg([(r["forecast"][k] - r["truth"][0] * sign) ** 2 for r in paired]),
                        interval90_coverage=avg(
                            [int(b[0] <= r["truth"][0] <= b[2]) for r, b in zip(sample, bounds)]
                        ),
                        interval_width=avg([b[2] - b[0] for b in bounds]),
                    )
                )
            for phase in range(cell["h"]):
                v = cohort(test, phase)
                loss = np.mean([r["loss"] for r in v], axis=0)
                control = np.mean([r["control"] for r in v], axis=0)
                for j, g in enumerate(GATES):
                    tables["phases"].append(
                        dict(
                            meta,
                            phase=phase,
                            n=len(v),
                            gate=g,
                            baseline=cell["winners"][j],
                            candidate=loss[j],
                            control=control[j],
                            delta=loss[j] - control[j],
                            relative=loss[j] / control[j] - 1 if control[j] else None,
                        )
                    )
    check = read(root / "2025-decision.json.gz")
    if check != decide(reviews):
        raise ValueError("gate replay failed")
    for name, review in check.items():
        for g in GATES:
            r = review["metrics"][g]
            tables["gates"].append(
                dict(
                    primary=name,
                    gate=g,
                    status=r["status"],
                    n24=r["n"][0],
                    n25=r["n"][1],
                    base=r["base"],
                    candidate=r["candidate"],
                    delta=r["delta"],
                    relative=r["relative"],
                    lo=r["interval"][0],
                    hi=r["interval"][1],
                    relative24=r["annual"][0] / r["annual_base"][0],
                    relative25=r["annual"][1] / r["annual_base"][1],
                    without_best=r["without_best"],
                    best_group_zero_based=r["best_group"],
                    top1=r["top1"],
                    top3=r["top3"],
                    effective_positive=r["effective_positive"],
                    negative_contribution=r["negative_contribution"],
                )
            )
    for key, rows in tables.items():
        put(root / (key + ".csv"), rows)
    print(root.name, {k: len(v) for k, v in tables.items()})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    root = p.parse_args().root
    for market in ("crypto", "equity"):
        process(root / market)
