"""Recompute sample and regime support on original BTC research folds."""
import csv
import hashlib
import io
import json
import math
import subprocess
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = "data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery"
DAY = timedelta(days=1)


def git(*args):
    return subprocess.check_output(["git", *args])


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def fill(row, key):
    val = row[key]
    return bool(val) and math.isfinite(float(val))


def spaced(origins, h):
    chosen = []
    for origin in origins:
        if not chosen or origin - chosen[-1] >= h + 1:
            chosen.append(origin)
    return chosen


def read_grid(raw, cutoff):
    rows = list(csv.DictReader(io.StringIO(raw.decode())))
    dates = [date.fromisoformat(row["utc_session"]) for row in rows]
    if dates[-1].isoformat() != cutoff or any(right - left != DAY for left, right in zip(dates, dates[1:])):
        raise ValueError("frozen calendar is no longer a complete fixed daily grid")
    return rows, dates


def audit_origins(rows, dates, settings, family, h):
    config = settings["validation"]
    fields = {key for keys in settings[family]["models"].values() for key in keys}
    missing = [0]
    for row in rows:
        valid = fill(row, "close") and float(row["close"]) > 0
        missing.append(missing[-1] + int(not valid))
    valid_origins = {i for i in range(len(rows) - h - 1)
                     if missing[i + h + 2] == missing[i] and all(fill(rows[i], name) for name in fields)}
    opens = config["fold_starts"]
    positions = {day.isoformat(): i for i, day in enumerate(dates)}
    folds, scored = [], []
    groups = {}
    for start, end in zip(opens, [*opens[1:], None], strict=True):
        left = positions[start]
        right = positions[end] if end else len(rows)
        train_end = max(0, left - 2 * h - 1)
        test_end = max(left, right - h - 1)
        train = sum(i in valid_origins for i in range(train_end))
        mature = [i for i in range(left, test_end) if i in valid_origins]
        fit_possible = train >= config["stats"]["minimum_n"]
        picks = mature if fit_possible else []
        separate = spaced(picks, h)
        folds.append({
            "start": start, "end_exclusive": end or (dates[-1] + DAY).isoformat(),
            "complete": start in config["complete_test_folds"], "train_origin_count": train,
            "test_mature_origin_count": len(mature), "test_scored_origin_count": len(picks),
            "separated_labels": len(separate), "calendar_cap_with_train_min": len(spaced(range(left, test_end), h)) if fit_possible else 0,
            "first_origin": dates[picks[0]].isoformat() if picks else None,
            "last_origin": dates[picks[-1]].isoformat() if picks else None,
        })
        groups[start] = picks
        scored.extend(picks)
    return folds, groups, scored


def audit_sides(rows, dates, scored, h, edges):
    outcome = []
    for threshold in edges:
        episode_by_index = {}
        last = None
        first = None
        for i, row in enumerate(rows):
            current = float(row["drawdown"]) >= threshold if fill(row, "drawdown") else None
            if current != last:
                first = i
                last = current
            if current is not None:
                episode_by_index[i] = current, first

        for side in (False, True):
            positions = [i for i in scored if episode_by_index[i][0] == side]
            episodes = Counter(episode_by_index[i][1] for i in positions)
            largest = max(episodes, key=lambda i: (episodes[i], -i)) if episodes else None
            remain = [i for i in positions if episode_by_index[i][1] != largest]
            outcome.append({
                "threshold": threshold, "side": "ge" if side else "lt",
                "scorable_origins": len(positions), "separated_labels": len(spaced(positions, h)),
                "nonempty_sided_episodes": len(episodes),
                "largest_episode_start": dates[largest].isoformat() if largest is not None else None,
                "largest_episode_origin_share": episodes[largest] / len(positions) if episodes else None,
                "remaining_separated_after_largest_episode": len(spaced(remain, h)),
            })
    return outcome


def baseline_rows(frozen, family, h, names, folds, total, separate):
    index = {row["id"]: row for row in frozen[family]["common"]}
    items = []
    for name in names:
        old = index[f"{h}/{name}"]
        held = old["holdout"]
        if (total, separate) != (held["n"], held["nonoverlapping_n"]):
            raise ValueError(f"cannot independently reproduce original totals: {family}/{h}/{name}")
        for checked, recorded in zip(folds, old["folds"], strict=True):
            ours = (checked["start"], checked["test_scored_origin_count"], checked["separated_labels"])
            theirs = (recorded["start"], recorded["n"], recorded["separated"])
            if ours != theirs:
                raise ValueError(f"cannot independently reproduce original fold {ours[0]}")
        items.append({
            "comparison": name, "archived_relative_mse_improvement": held["skill"],
            "archived_gate_passed": old["gate"]["passed"],
            "archived_failed_checks": [key for key, passed in old["gate"]["checks"].items() if not passed],
        })
    return items


def run(protocol, load):
    original = json.loads(load("artifacts/protocol.json"))
    frozen = json.loads(load("results.json"))
    grids = {}
    for asset in {job["asset"] for job in protocol["scope"]}:
        path = f"factors/{asset}.csv"
        raw = load(path)
        if digest(raw) != frozen["provenance"]["input_evidence"][path.replace("/", chr(92))]:
            raise ValueError(f"mismatched source hash for {path}")
        grids[asset] = read_grid(raw, original["cutoff"])
    edges = protocol["thresholds"]
    if edges != original["validation"]["price_time_cells"]["drawdown_edges"]:
        raise ValueError("thresholds do not match the frozen protocol")
    records = []
    for job in protocol["scope"]:
        asset, family = job["asset"], job["family"]
        rows, dates = grids[asset]
        control = original[family]
        for h in job["horizons"]:
            if h not in control["horizons"]:
                raise ValueError("audit limited to horizons from the original family")
            folds, groups, scored = audit_origins(rows, dates, original, family, h)
            separate = len(spaced(scored, h))
            largest = max(groups, key=lambda start: len(groups[start]))
            largest_picks = set(groups[largest])
            after = [i for i in scored if i not in largest_picks]
            supported = sum(f["complete"] and f["separated_labels"] >= 2 for f in folds)
            records.append({
                "scope": job["id"], "asset": asset, "family": family, "horizon_days": h,
                "observation_source_days": sum(fill(row, "close") for row in rows),
                "scorable_origins": len(scored), "separated_labels": separate,
                "fold_calendar_cap_with_train_min": sum(f["calendar_cap_with_train_min"] for f in folds),
                "eligible_complete_folds": supported, "min_separated_from_frozen_family": control["minimum_spans"],
                "min_complete_folds_from_frozen_family": control["minimum_complete_cycles"],
                "sample_counts_pass": separate >= control["minimum_spans"] and supported >= control["minimum_complete_cycles"],
                "largest_fold_start": largest, "largest_fold_origin_share": len(largest_picks) / len(scored) if scored else None,
                "after_largest_fold_separated_labels": len(spaced(after, h)),
                "folds": folds, "threshold_sides": audit_sides(rows, dates, scored, h, edges),
                "archived_comparisons": baseline_rows(frozen, family, h, job["reference_comparisons"], folds, len(scored), separate),
            })
    return records


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--code", required=True)
    args = parser.parse_args()
    source_files = {}
    protocol_raw = (HERE / "protocol.json").read_bytes()
    protocol = json.loads(protocol_raw)
    if args.code != git("rev-parse", "HEAD").decode().strip():
        raise ValueError("check out the frozen code commit before reproducing")
    repo_root = Path(git("rev-parse", "--show-toplevel").decode().strip())
    protocol_path = (HERE / "protocol.json").relative_to(repo_root).as_posix()
    tracked = git("show", f"{args.code}:{protocol_path}")
    if protocol_raw.replace(b"\r\n", b"\n") != tracked:
        raise ValueError("the protocol differs from the code commit")
    protocol_raw = tracked

    def load(relative):
        path = f"{ROOT}/{relative}"
        raw = git("show", f"{protocol['source_commit']}:{path}")
        source_files[path] = digest(raw)
        return raw

    records = run(protocol, load)
    results = {
        "version": protocol["version"], "code_commit": args.code, "protocol_sha256": digest(protocol_raw),
        "source_commit": protocol["source_commit"], "source_sha256": source_files,
        "closed_effect_review": protocol["closed_effect_review"],
        "status": "EXPORT_DIAGNOSTIC_ONLY", "forward_samples": 0,
        "horizons": records,
    }
    columns = ("scope", "asset", "horizon_days", "scorable_origins", "separated_labels",
               "fold_calendar_cap_with_train_min", "eligible_complete_folds", "min_separated_from_frozen_family",
               "min_complete_folds_from_frozen_family", "sample_counts_pass", "largest_fold_start",
               "largest_fold_origin_share", "after_largest_fold_separated_labels")
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                              encoding="utf-8", newline="\n")
    with (args.output / "evidence.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, columns, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    main()
