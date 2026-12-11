"""Compare the frozen 30-day risk models on aligned BTC price archives."""
import argparse
import csv
import io
import json
import subprocess
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from research_hub.pilot_recompute import replay, spans

HERE = Path(__file__).resolve().parent
ROOT = "data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery"


def git(*args):
    return subprocess.check_output(["git", *args])


def digest(raw):
    import hashlib
    return hashlib.sha256(raw).hexdigest()


def table(raw):
    reader = csv.DictReader(io.StringIO(raw.decode()))
    return list(reader), reader.fieldnames


def eligible(rows, keys, h):
    horizon = np.zeros(len(rows), dtype=bool)
    close_ok = np.array([bool(row["close"]) and np.isfinite(float(row["close"])) and float(row["close"]) > 0
                         for row in rows])
    complete = sliding_window_view(close_ok, h + 2).all(axis=1)
    horizon[:len(complete)] = complete
    factors_ok = np.array([all(row[key] and np.isfinite(float(row[key])) for key in keys) for row in rows])
    return horizon & factors_ok


def restrict(rows, fields, allowed):
    # The original shared mask already requires trend for every model. Clearing that
    # column excludes a decision origin without changing the original price path.
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(row if valid else {**row, "trend": ""} for row, valid in zip(rows, allowed, strict=True))
    return stream.getvalue().encode()


def paired_blocks(origins, base, model, dates, width):
    groups = (dates[origins].astype("int64") // width)
    _, ids = np.unique(groups, return_inverse=True)
    return np.column_stack((np.bincount(ids, weights=base[origins]),
                            np.bincount(ids, weights=model[origins]),
                            np.bincount(ids)))


def totals(rows):
    base, model, n = np.sum(rows, axis=0)
    return {"base_mse": float(base / n), "candidate_mse": float(model / n),
            "relative_improvement": float(1 - model / base), "origins": int(n)}


def sensitivity(blocks):
    if len(blocks) < 2:
        return None
    largest = int(np.argmax(np.abs(blocks[:, 0] - blocks[:, 1])))
    return totals(np.delete(blocks, largest, axis=0))["relative_improvement"]


def measure(fold_groups, losses, dates, p, baseline):
    h, cfg = p["horizon_days"], p["diagnostics"]
    base, candidate = losses[baseline], losses[baseline + "+Trend"]
    folds, draws, origins, block_rows = [], [], [], []
    rng = np.random.default_rng(cfg["bootstrap_seed"])
    for start, train, test in fold_groups:
        blocks = paired_blocks(test, base, candidate, dates, cfg["calendar_block_days"])
        block_rows.append(blocks)
        picks = rng.integers(0, len(blocks), size=(cfg["bootstrap_replications"], len(blocks)))
        draws.append(blocks[picks].sum(axis=1))
        origins.append(test)
        folds.append({"start": start, "train_origins": len(train), "separated": spans(test, h), **totals(blocks)})
    pool = np.concatenate(block_rows)
    boot = np.sum(draws, axis=0)
    band = np.quantile(1 - boot[:, 1] / boot[:, 0], [0.025, 0.975])
    fold_sums = np.array([blocks.sum(axis=0) for blocks in block_rows])
    return {"baseline": baseline, **totals(pool), "separated": spans(np.concatenate(origins), h),
            "folds": folds, "paired_block_95_interval": band.tolist(),
            "excluding_largest_absolute_block": sensitivity(pool),
            "excluding_largest_absolute_fold": sensitivity(fold_sums)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--code", required=True)
    args = parser.parse_args()
    root = Path(git("rev-parse", "--show-toplevel").decode().strip())
    if args.code != git("rev-parse", "HEAD").decode().strip():
        raise ValueError("use the recorded code checkout")
    relative = (HERE / "protocol.json").relative_to(root).as_posix()
    protocol = git("show", f"{args.code}:{relative}")
    if protocol != (HERE / "protocol.json").read_bytes().replace(b"\r\n", b"\n"):
        raise ValueError("local protocol differs from the recorded commit")
    p = json.loads(protocol)
    source_hashes = {}

    def load(relative):
        path = f"{ROOT}/{relative}"
        raw = git("show", f"{p['source_commit']}:{path}")
        source_hashes[path] = digest(raw)
        return raw

    original = json.loads(load("artifacts/protocol.json"))
    sealed = json.loads(load("results.json"))
    ref_name, spot_name = "factors/BTC-REF.csv", "factors/BTCUSDT.csv"
    ref_raw, spot_raw = load(ref_name), load(spot_name)
    for path, raw in ((ref_name, ref_raw), (spot_name, spot_raw)):
        if digest(raw) != sealed["provenance"]["input_evidence"][path.replace("/", chr(92))]:
            raise ValueError(f"source hash differs for {path}")
    ref, ref_fields = table(ref_raw)
    spot, spot_fields = table(spot_raw)
    dates = np.array([row["utc_session"] for row in ref], dtype="datetime64[D]")
    if not np.array_equal(dates, np.array([row["utc_session"] for row in spot], dtype="datetime64[D]")):
        raise ValueError("BTC-REF and BTCUSDT no longer use the same calendar")
    if not np.all(np.diff(dates) == np.timedelta64(1, "D")):
        raise ValueError("the frozen date index must be contiguous")

    h = p["horizon_days"]
    keys = {col for setting in original["C"]["models"].values() for col in setting}
    allowed = eligible(ref, keys, h) & eligible(spot, keys, h)
    names = {name for base in p["baselines"] for name in (base, base + "+Trend")}
    summary = {}
    matched_schedule = None
    for key, raw in (("spot_matched", restrict(spot, spot_fields, allowed)),
                     ("reference_matched", restrict(ref, ref_fields, allowed)),
                     ("reference_longest", ref_raw)):
        folds, losses = replay(raw, original, "C", h, names)
        if key != "reference_longest":
            schedule = [(start, train.tolist(), test.tolist()) for start, train, test in folds]
            if matched_schedule is None:
                matched_schedule = schedule
            elif matched_schedule != schedule:
                raise ValueError("train or test origins differ across matched scopes")
        results = [measure(folds, losses, dates, p, name) for name in p["baselines"]]
        summary[key] = results

    # Match the original Binance evaluation whenever the reconstructed overlap
    # contains its entire scoring window, and report the actual scope either way.
    prior = {row["id"]: row["holdout"] for row in sealed["C"]["common"]}
    for row in summary["spot_matched"]:
        name = row["baseline"]
        original_stats = prior[f"{h}/{name}+Trend-{name}"]
        if row["origins"] == original_stats["n"]:
            if not np.isclose(row["relative_improvement"], original_stats["skill"], rtol=1e-10, atol=1e-13):
                raise ValueError(f"original Binance estimate differs for {name}")

    results = {"version": p["version"], "code_commit": args.code, "protocol_sha256": digest(protocol),
               "source_commit": p["source_commit"], "source_sha256": source_hashes,
               "forward_samples": 0, "matched_valid_origins_including_training": int(allowed.sum()),
               "scopes": summary}
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                              encoding="utf-8", newline="\n")
    with (args.output / "evidence.csv").open("w", encoding="utf-8", newline="") as stream:
        wr = csv.writer(stream, lineterminator="\n")
        wr.writerow(("scope", "baseline", "fold", "mature_train_origins", "test_origins", "separated",
                     "base_mse", "candidate_mse", "relative_improvement", "interval_low", "interval_high"))
        for scope, rows in summary.items():
            for row in rows:
                wr.writerow((scope, row["baseline"], "all", "", row["origins"], row["separated"],
                             row["base_mse"], row["candidate_mse"], row["relative_improvement"], *row["paired_block_95_interval"]))
                for fold in row["folds"]:
                    wr.writerow((scope, row["baseline"], fold["start"], fold["train_origins"], fold["origins"],
                                 fold["separated"], fold["base_mse"], fold["candidate_mse"], fold["relative_improvement"], "", ""))


if __name__ == "__main__":
    main()
