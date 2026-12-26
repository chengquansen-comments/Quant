"""Reproduce development frequencies and feature support from the two published panels."""
import argparse
from collections import defaultdict
import csv
import gzip
import io
import json
import math
from pathlib import Path
import random
import statistics as st


def grouped(path, keys):
    out = defaultdict(list)
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            out[tuple(row[k] for k in keys)].append(row)
    return out


def payoff(x):
    gains, losses = [v for v in x if v > 0], [-v for v in x if v < 0]
    up = st.fmean(gains) if gains else None
    down = st.fmean(losses) if losses else None
    return up, down, up / down if up and down else None


def intervals(x, h, seed):
    # Circular blocks of adjacent non-overlapping observations spanning >=20 sessions.
    size = max(2, math.ceil(20 / h))
    rng = random.Random(seed)
    probs, ratios = [], []
    for _ in range(1000):
        starts = [rng.randrange(len(x)) for _ in range(math.ceil(len(x) / size))]
        obs = [x[(i + j) % len(x)] for i in starts for j in range(size)][: len(x)]
        probs.append(sum(v > 0 for v in obs) / len(obs))
        ratio = payoff(obs)[-1]
        if ratio is not None:
            ratios.append(ratio)

    def bounds(samples):
        if len(samples) != 1000:
            return None, None
        q = st.quantiles(samples, n=40, method="inclusive")
        return q[0], q[-1]

    return (*bounds(probs), *bounds(ratios))


def describe(asset, h, rows):
    sample = [r for r in rows if int(r["nonoverlap"])]
    x = [float(r["simple_return"]) for r in sample]
    n = len(x)
    up, down, ratio = payoff(x)
    pos, neg = sum(v > 0 for v in x), sum(v < 0 for v in x)
    p_lo, p_hi, ratio_lo, ratio_hi = intervals(x, h, f"P01/{asset}/{h}")
    gains = sorted((v for v in x if v > 0), reverse=True)
    total = sum(gains)
    return dict(
        asset=asset,
        h=h,
        first_origin=sample[0]["day"],
        last_end=sample[-1]["end_day"],
        all_origins=len(rows),
        n=n,
        up=pos,
        flat=n - pos - neg,
        down=neg,
        p_up=pos / n,
        p_flat=(n - pos - neg) / n,
        p_down=neg / n,
        avg_gain=up,
        avg_loss=down,
        payoff=ratio,
        mean_return=st.fmean(x),
        p_up_lo=p_lo,
        p_up_hi=p_hi,
        payoff_lo=ratio_lo,
        payoff_hi=ratio_hi,
        largest_gain_share=gains[0] / total if total else None,
        top3_gain_share=sum(gains[:3]) / total if total else None,
        mean_ex_best=st.fmean(sorted(x)[:-1]) if n > 1 else None,
    )


def support(asset, series, k):
    ready = [r for r in series if int(r["ready"])]
    years = sorted({r["day"][:4] for r in ready})
    for category in ("below", "at_or_above", "high_red_after_rise"):
        active, next_free, events, spaced, days = False, 0, 0, 0, 0
        by_year = dict.fromkeys(years, 0)
        for i, r in enumerate(series):
            if not int(r["ready"]):
                active = False
                continue
            high = float(r["vol_ratio20"]) >= k
            yes = {
                "below": not high,
                "at_or_above": high,
                "high_red_after_rise": high and float(r["body"]) < 0 and float(r["r20"]) > 0,
            }[category]
            days += yes
            if yes and not active:
                events += 1
                if i >= next_free:
                    spaced += 1
                    by_year[r["day"][:4]] += 1
                    next_free = i + 5
            active = yes
        yield dict(
            asset=asset,
            ratio=k,
            group=category,
            ready_days=len(ready),
            days=days,
            episodes=events,
            spaced_5=spaced,
            years=sum(v > 0 for v in by_year.values()),
            spaced_by_year=" ".join(f"{y}={v}" for y, v in by_year.items()),
        )


def diagnostics(asset, dev, keys):
    complete = [r for r in dev if int(r["ready"])]
    x = {key: [float(r[key]) for r in complete] for key in keys}
    for key, values in x.items():
        quantiles = st.quantiles(values, n=20, method="inclusive")
        pairs = {}
        for other in keys:
            if key != other:
                try:
                    pairs[other] = st.correlation(values, x[other])
                except st.StatisticsError:
                    continue
        nearest = max(pairs, key=lambda k: abs(pairs[k]), default=None)
        yield dict(
            asset=asset,
            feature=key,
            dev_sessions=len(dev),
            present=sum(r[key] != "" for r in dev),
            complete=len(complete),
            p05=quantiles[0],
            median=quantiles[9],
            p95=quantiles[-1],
            nearest=nearest,
            correlation=pairs.get(nearest),
        )


def summarize(folder, check=False):
    protocol = json.loads((folder / "protocol.json").read_text(encoding="utf-8"))
    labels = grouped(folder / "labels_dev.csv.gz", ["asset", "h"])
    features = grouped(folder / "features.csv.gz", ["asset"])
    desc, counts, profile = [], [], []
    for market in protocol["markets"]:
        for asset in market["assets"]:
            for h in protocol["horizons"]:
                desc.append(describe(asset, h, labels[asset, str(h)]))
            dev = [r for r in features[asset,] if r["day"] <= protocol["dev_end"]]
            profile.extend(diagnostics(asset, dev, [*protocol["factors"], *protocol["derived"]]))
            for k in protocol["support_only"]["volume_ratio_neighbors"]:
                counts.extend(support(asset, dev, k))
    for name, values in (
        ("baseline_dev.csv", desc),
        ("support_dev.csv", counts),
        ("profile_dev.csv", profile),
    ):
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=list(values[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(values)
        path = folder / name
        if check:
            if path.read_text(encoding="utf-8") != buffer.getvalue():
                raise ValueError("mismatch: " + name)
            print("OK", name)
        else:
            path.write_bytes(buffer.getvalue().encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    summarize(parser.parse_args().folder, check=True)
