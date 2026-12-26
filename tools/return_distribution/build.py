"""P01. Lab-only read-only export of derived observations. No training or trading."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
PROTOCOL = HERE / "protocol.json"
P = json.loads(PROTOCOL.read_text(encoding="utf-8"))
X = [*P["factors"], *P["derived"]]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":"), sort_keys=True).encode()


def write_table(path, rows):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    raw = buf.getvalue().encode()
    if path.suffix == ".gz":
        with path.open("wb") as file:
            with gzip.GzipFile(fileobj=file, filename="", mode="wb", mtime=0) as stream:
                stream.write(raw)
    else:
        path.write_bytes(raw)


def query_market(root, market):
    from tools.data_center.factor_hub import read_panel

    query = dict(market, end=P["end"], as_of=P["as_of"], return_basis=P["return_basis"])
    data = read_panel(root, query)
    strict = read_panel(root, dict(query, mode="strict"))
    panel = data["panel"]
    if strict["panel"]["sessions"] != panel["sessions"]:
        raise ValueError("calendar mismatch")
    for frame in (data, strict):
        prepare_panel(root, dict(query, mode=frame["data_mode"]), frame["panel"])
    audit = {
        "query": query,
        "data_version": data["data_version"],
        "coverage": data["coverage"],
        "policy": data["source_policy"],
        "strict_version": strict["data_version"],
        "strict_coverage": strict["coverage"],
        "input_with_volume_sha256": digest(encode(panel)),
        "strict_with_volume_sha256": digest(encode(strict["panel"])),
    }
    return panel, strict["panel"], audit


def prepare_panel(root, query, panel):
    from tools.data_center.factor_hub import select_daily_bars, Store

    # Factor Hub exports quote turnover but not share volume. Match the exact vintage.
    if query["dataset"] == "us_equity":
        store = Store(root, read_only=True)
        try:
            by_asset = select_daily_bars(
                store,
                "alpaca",
                "us_equity",
                "split",
                query["assets"],
                panel["sessions"],
                query["mode"],
                query["as_of"],
                query["as_of"],
                query["decision_clock"],
            )
        finally:
            store.close()
        for asset, bars in panel["bars"].items():
            for s, b in zip(panel["sessions"], bars, strict=True):
                if b:
                    other = by_asset[asset][s["day"]]
                    if other["revision"] != b["revision"] or other["close"] != b["close"]:
                        raise ValueError("split share volume vintage mismatch")
                    b["activity"] = other["volume"]
    else:
        for bars in panel["bars"].values():
            for b in bars:
                if b:
                    b["activity"] = b.get("quote_volume")
    for bars in panel["bars"].values():
        for s, b in zip(panel["sessions"], bars, strict=True):
            cutoff = s["information_cutoff_at"]
            if cutoff != s["close_at"] + 900000 or cutoff > P["as_of"]:
                raise ValueError("incomplete information window")
            if b and query["mode"] == "strict" and b["observed_at"] > cutoff:
                raise ValueError("late strict vintage")
            if b and not (
                s["close_at"] == b["period_end_at"] <= b["available_at"] <= cutoff
                and 0 < b["observed_at"] <= P["as_of"]
                and b["revision"]
                and 0
                < b["low"]
                <= min(b["open"], b["close"])
                <= max(b["open"], b["close"])
                <= b["high"]
            ):
                raise ValueError("invalid session / vintage")


def factors(panel):
    specs = [
        {"id": name, "version": P["factor_version"], "params": params}
        for name, params in P["factors"].values()
    ]
    request = {
        "panel": panel,
        "assets": list(panel["bars"]),
        "keys": list(P["factors"]),
        "specs": specs,
    }
    output = subprocess.run(
        ["go", "run", str(HERE / "factor_bridge.go")],
        cwd=BASE,
        input=encode(request),
        stdout=subprocess.PIPE,
        check=True,
    )
    return json.loads(output.stdout)


def derived(bars, i, log_returns, annual):
    out = dict.fromkeys(P["derived"])
    b = bars[i]
    if not b:
        return out
    close = b["close"]
    out.update(
        from_high=math.log(b["high"] / close),
        from_low=math.log(close / b["low"]),
        body=math.log(close / b["open"]),
    )
    if i and bars[i - 1]:
        out["gap"] = math.log(b["open"] / bars[i - 1]["close"])
    if i >= 20:
        activity = [v.get("activity") for v in bars[i - 20 : i + 1]]
        if all(v is not None and math.isfinite(v) and v > 0 for v in activity):
            out["vol_ratio20"] = activity[-1] / statistics.median(activity[:-1])
        returns = log_returns[i - 19 : i + 1]
        if None not in returns:
            out["up20"] = math.sqrt(annual * sum(max(v, 0) ** 2 for v in returns) / 20)
    return out


def features(panel, market):
    computed = factors(panel)
    out = {}
    for asset, bars in panel["bars"].items():
        columns = computed[asset]
        rows = []
        for i, (s, b) in enumerate(zip(panel["sessions"], bars, strict=True)):
            values = {key: columns[key][i] for key in P["factors"]}
            values.update(derived(bars, i, columns["r1"], panel["periods_per_year"]))
            ready = all(v is not None and math.isfinite(v) for v in values.values())
            # Factoring in r60 requires all 61 close observations, including the anchor.
            history = bars[max(0, i - 60) : i + 1]
            if ready and (len(history) != 61 or not all(history)):
                raise ValueError("broken history")
            rows.append(
                dict(
                    asset=asset,
                    day=s["day"],
                    clock=market["decision_clock"],
                    mode=market["mode"],
                    close_at=s["close_at"],
                    cutoff_at=s["information_cutoff_at"],
                    available_at=b.get("available_at"),
                    observed_at=b.get("observed_at"),
                    revision=b.get("revision"),
                    window_observed_at=max(v["observed_at"] for v in history) if ready else None,
                    ready=int(ready),
                    **values
                )
            )
        out[asset] = rows
    return out


def prefix_check(panel, market, full):
    n = sum(s["day"] <= P["dev_end"] for s in panel["sessions"])
    prefix = dict(
        panel, sessions=panel["sessions"][:n], bars={a: bars[:n] for a, bars in panel["bars"].items()}
    )
    if features(prefix, market) != {a: rows[:n] for a, rows in full.items()}:
        raise ValueError("future affected development features")
    return n


def development_labels(rows, bars, h):
    free = 0
    for i, row in enumerate(rows[:-h]):
        end = rows[i + h]
        if end["day"] > P["dev_end"]:
            break
        path = bars[i : i + h + 1]
        if not row["ready"] or not all(path):
            continue
        returns = [b["close"] / path[0]["close"] - 1 for b in path]
        r = returns[-1]
        yield dict(
            asset=row["asset"],
            day=row["day"],
            h=h,
            end_day=end["day"],
            maturity_at=end["cutoff_at"],
            observed_maturity_at=max(b["observed_at"] for b in path),
            side=(r > 0) - (r < 0),
            simple_return=r,
            max_up=max(returns),
            max_down=-min(returns),
            nonoverlap=int(i >= free),
        )
        if i >= free:
            free = i + h


def run(root, folder):
    from .summarize import summarize
    from .verify import verify

    frozen = PROTOCOL.read_bytes()
    (folder / "protocol.json").write_bytes(frozen)
    audit = {"study": P["study"], "protocol_sha256": digest(frozen), "markets": [], "assets": {}}
    all_rows, labels = [], []
    for market in P["markets"]:
        panel, strict, info = query_market(root, market)
        full = features(panel, market)
        info["prefix_sessions_verified"] = prefix_check(panel, market, full)
        strict_x = features(strict, dict(market, mode="strict"))
        audit["markets"].append(info)
        for asset, rows in full.items():
            bars = panel["bars"][asset]
            ready = [r for r in rows if r["ready"]]
            if not ready:
                raise ValueError("no complete features for " + asset)
            audit["assets"][asset] = {
                "sessions": len(rows),
                "ready": len(ready),
                "first_ready": ready[0]["day"],
                "last_ready": ready[-1]["day"],
                "strict_ready": sum(r["ready"] for r in strict_x[asset]),
                "missing_by_feature": {key: sum(r[key] is None for r in rows) for key in X},
                "late_windows": sum(r["window_observed_at"] > r["cutoff_at"] for r in ready),
            }
            all_rows.extend(rows)
            for h in P["horizons"]:
                labels.extend(development_labels(rows, bars, h))
    write_table(folder / "features.csv.gz", all_rows)
    write_table(folder / "labels_dev.csv.gz", labels)
    verify(folder)
    summarize(folder)
    audit["outputs"] = {f.name: digest(f.read_bytes()) for f in sorted(folder.iterdir())}
    (folder / "audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=BASE / "data/local/data_center")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("output must be a new directory")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as temp:
        work = Path(temp) / "result"
        work.mkdir()
        run(args.root, work)
        work.rename(args.out)
