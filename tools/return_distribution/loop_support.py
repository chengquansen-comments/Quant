"""P02 planning only. Count event support from pinned P01 development labels."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "reports/research/return-distribution-p01"
LOOP = ROOT / "loop"


def checked(name, expected):
    path = ROOT / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"unexpected P01 input {name}")
    return path


def events(row, scale, k):
    side = int(row["side"])
    up = float(row["max_up"]) > math.expm1(k * scale)
    down = float(row["max_down"]) > -math.expm1(-k * scale)
    return dict(
        n=1,
        end_up=side > 0,
        end_flat=side == 0,
        end_down=side < 0,
        hit_up=up,
        no_hit_up=not up,
        hit_down=down,
        no_hit_down=not down,
        both=up and down,
        neither=not up and not down,
        finish_up_after_down=side > 0 and down,
        finish_down_after_up=side < 0 and up,
    )


def build():
    plan = json.loads((LOOP / "queue.json").read_text(encoding="utf8"))
    support = plan["support"]
    hashes = json.loads(checked("audit.json", plan["input_audit_sha256"]).read_text(encoding="utf8"))[
        "outputs"
    ]
    protocol = json.loads(checked("protocol.json", hashes["protocol.json"]).read_text(encoding="utf8"))
    if protocol["dev_end"] != support["dev_end"] or protocol["horizons"] != plan["horizons"]:
        raise ValueError("protocol mismatch")
    if len(plan["primary"]) * len(plan["gates"]) != plan["primary_comparisons"]:
        raise ValueError("unaccounted comparison")
    keys = set(protocol["factors"]) | set(protocol["derived"])
    if any(set(cols) - keys for cols in plan["candidate_features"].values()):
        raise ValueError("unknown feature")
    origins = {}
    with gzip.open(checked("features.csv.gz", hashes["features.csv.gz"]), "rt") as f:
        for row in csv.DictReader(f):
            if row["day"] > support["dev_end"] or row["ready"] != "1":
                continue
            if row["asset"] not in plan["daily_clocks"][row["clock"]]:
                raise ValueError("clock mismatch")
            annual = support["periods_per_year"][row["clock"]]
            origins[row["asset"], row["day"]] = float(row["rv20"]) / math.sqrt(annual)
    counts = defaultdict(Counter)
    totals = Counter()
    free = {}
    with gzip.open(checked("labels_dev.csv.gz", hashes["labels_dev.csv.gz"]), "rt") as f:
        for row in csv.DictReader(f):
            if row["end_day"] > support["dev_end"]:
                raise ValueError("outside development")
            if row["nonoverlap"] != "1":
                continue
            a, h = row["asset"], int(row["h"])
            if row["day"] < free.get((a, h), ""):
                raise ValueError("overlap")
            free[a, h] = row["end_day"]
            scale = origins[a, row["day"]] * math.sqrt(h)
            if not math.isfinite(scale) or scale <= 0:
                raise ValueError("invalid scale")
            totals[a, h] += 1
            for k in support["diagnostic_multipliers"]:
                values = events(row, scale, k)
                for y in ("all", row["end_day"][:4]):
                    counts[a, h, k, y].update(values)
    with checked("baseline_dev.csv", hashes["baseline_dev.csv"]).open(encoding="utf8") as f:
        for row in csv.DictReader(f):
            if totals[row["asset"], int(row["h"])] != int(row["n"]):
                raise ValueError("baseline mismatch")
    if len(totals) != plan["budget"]["development_cells"]:
        raise ValueError("missing series")
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["asset", "h", "k", "end_year", *next(iter(counts.values())).keys()])
    for key, c in sorted(counts.items()):
        if (
            c["end_up"] + c["end_down"] + c["end_flat"] != c["n"]
            or c["hit_up"] + c["hit_down"] - c["both"] + c["neither"] != c["n"]
        ):
            raise ValueError("inconsistent counts")
        writer.writerow([*key, *c.values()])
    return buf.getvalue()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true", help="create a new support table")
    target = LOOP / "support.csv"
    content = build()
    if cli.parse_args().write:
        with target.open("x", encoding="utf8", newline="") as f:
            f.write(content)
    elif target.read_text(encoding="utf8") != content:
        raise ValueError("support table mismatch")
    print("P02 support OK", len(content.splitlines()) - 1, "rows")
