"""Independent path and loss reconstruction using the empirical CDF integral."""
import argparse
import csv
import math
from pathlib import Path

import numpy as np
from .engine import HERE, PLAN, GATES, RULES, read, load_market, sha


def require(valid, *msg):
    if not valid:
        raise ValueError(msg)


def crps_integral(v, y):
    a = np.sort(v)
    cdf = np.arange(1, len(v)) / len(v)
    left = np.diff(np.minimum(a, y))
    right = np.diff(np.maximum(a, y))
    return float(cdf**2 @ left + (1 - cdf) ** 2 @ right + max(0, y - a[-1], a[0] - y))


def scores(log_paths, actual):
    x = np.expm1(log_paths)
    r = x[:, -1]
    u = x.max(axis=1).clip(min=0)
    d = -x.min(axis=1).clip(max=0)
    truth, high, low = actual
    auc = sum((np.mean(np.sign(r) == s) - int(np.sign(truth) == s)) ** 2 for s in [-1, 0, 1])
    return np.array(
        [
            auc,
            crps_integral(r, truth),
            (r.clip(min=0).mean() - max(truth, 0)) ** 2,
            (r.clip(max=0).mean() - min(truth, 0)) ** 2,
            crps_integral(u, high),
            crps_integral(d, low),
        ]
    )


def reconstruct(fit, p, i):
    x = np.array([p.x[k][i] for k in fit["names"]])
    y = (x - fit["mean"]) / fit["sd"] @ np.array(fit["weights"]) + fit["intercept"]
    paths = np.array(fit["paths"])
    paths[np.logical_not(fit["flat"])] += y
    return paths


def check_market(root, market):
    folder = root / market
    protocol = read(folder / "protocol.json")
    require(protocol["queue"] == PLAN and protocol["rules"] == RULES, "queue")
    hashes = read(folder / "selection_freeze.json")
    hashes.update({"__main__.py": protocol["runner"], "engine.py": protocol["engine"]})
    for k, v in hashes.items():
        require(sha(HERE / k) == v, "code", k)
    for file in folder.glob("*.gz"):
        require(sha(file) == Path(str(file) + ".sha256").read_text().strip(), file.name)
    counts = dict(captures=0, nonoverlap=0, primary=0, unavailable_cells=0)
    panels = load_market(market, RULES["sample_end"])
    paired = []
    primary = next(a + "-5" for a, h in PLAN["primary"] if a in panels)
    for year in PLAN["calendar"]["review_years"]:
        first = read(folder / f"{year}-L1.json.gz")
        last = read(folder / f"{year}-L5.json.gz")
        selected = read(folder / f"{year}-L4.json.gz")
        for key, c in last.items():
            s = first[key]["split"]
            p = panels[c["asset"]]
            h = c["h"]
            start = next(i for i, d in enumerate(p.days) if d.startswith(str(year)))
            span = sum(d.startswith(str(year)) for d in p.days)
            for left, right in (
                ("fit", "residual"),
                ("residual", "select"),
                ("select", "calibrate"),
                ("refit", "calibrate"),
                ("calibrate", None),
            ):
                boundary = p.days.index(s[right]["first"]) if right else start
                require(p.days.index(s[left]["end"]) + h < boundary, key, left)
            if not c["rows"]:
                require(s["residual"]["n"] < 12 or s["calibrate"]["n"] < 12, "unexpected missing model")
                counts["unavailable_cells"] += 1
                continue
            require(len(c["rows"]) == span - h and c["key"] == selected[key]["selection"]["key"], key)
            require(c["baselines"] == first[key]["winners"], key, "control")
            for j in range(6):
                best = min(first[key]["models"], key=lambda k: first[key]["models"][k]["scores"][j])
                require(best == c["baselines"][j], key, "benchmark")
            ret = p.x["r1"]
            realized = np.stack([ret[j : j + len(ret) - h] for j in range(1, h + 1)], axis=1).cumsum(
                axis=1
            )
            realized[abs(realized) < 1e-12] = 0.0
            for offset, row in enumerate(c["rows"]):
                counts["captures"] += 1
                i = start + offset
                require(
                    row["day"] == p.days[i]
                    and row["end_day"] == p.days[i + h]
                    and row["phase"] == offset % h
                    and row["maturity"] == p.cut[i + h],
                    key,
                    "timing",
                )
                path = np.expm1(realized[i])
                require(np.allclose(path, row["path"], atol=1e-12, rtol=0), key, "path")
                truth = [path[-1], max(0, max(path)), max(0, -min(path))]
                f = row["forecast"]
                require(abs(f["p_up"] + f["p_down"] + f["p_flat"] - 1) < 1e-12, key, "mass")
                require(
                    abs(f["mean_return"] - f["expected_positive_part"] + f["expected_negative_part"])
                    < 1e-12,
                    key,
                    "mean",
                )
                if offset % h:
                    continue
                counts["nonoverlap"] += 1
                scenarios = reconstruct(c["fit"], p, i)
                need = scores(scenarios, truth)
                require(np.allclose(need, row["loss"], atol=1e-12, rtol=0), key, "model scores")
                if key != primary:
                    continue
                counts["primary"] += 1
                cut = i - 2 * h
                past = realized[:cut]
                alternative = {
                    "B0": past,
                    "B1": past[-252:],
                    "B2": past * (p.x["rv20"][i] / p.x["rv20"][:cut])[:, None],
                }
                by_key = {k: scores(v, truth) for k, v in alternative.items()}
                control = [by_key[model][j] for j, model in enumerate(c["baselines"])]
                require(np.allclose(control, row["control"], atol=1e-12, rtol=0), key, "control scores")
                paired.append(need - control)
    gates = read(folder / "2025-decision.json.gz")[primary]
    for j, g in enumerate(GATES):
        require(abs(np.mean(paired, axis=0)[j] - gates["metrics"][g]["delta"]) < 1e-12, g)
    if not gates["passed"]:
        require(
            not read(folder / "stop.json")["holdout_opened"]
            and not any(folder.glob("*L6*"))
            and not (folder / "holdout.lock").exists(),
            "holdout",
        )
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    root = parser.parse_args().root
    for m in RULES["markets"]:
        print(m, check_market(root, m))
