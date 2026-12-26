"""Reconcile P03/P04 against the frozen normalized inputs. Local only."""
from pathlib import Path
import csv
import json
import gzip
import math
from .p03.run import ROOT, RULES, digest, canonical, table
from .p03.predict import estimate

BASE = ROOT / "reports/research/p03-cycle"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def replay(row, tape, capital):
    pts = row["Rows"]
    cfg = row["Config"]
    require(len(pts) == len(tape), cfg["ID"])
    units = [0.0] * len(tape[0]["assets"])
    cash = 1.0
    gross = []
    for i, (p, t) in enumerate(zip(pts, tape)):
        require(t["day"] == p["Day"], "date")
        assets = t["assets"]
        prior = cash + sum(q * b["mark"] for q, b in zip(units, assets))
        positions = [0.0] * len(units)
        if p["Asset"] >= 0:
            positions[p["Asset"]] = p["Nominal"] / assets[p["Asset"]]["mark"]
        changes = [(v - u) * b["px"] for u, v, b in zip(units, positions, assets)]
        turnover = sum(map(abs, changes))
        cash -= sum(changes) + turnover * cfg["Fee"]
        nav = cash + sum(q * b["mark"] for q, b in zip(positions, assets))
        funding = sum(q * b["funding"] for q, b in zip(positions, assets))
        low = min(
            prior, nav, cash + sum(q * b["low" if q >= 0 else "high"] for q, b in zip(positions, assets))
        )
        for actual, stored in [
            (nav, p["Equity"]),
            (turnover, p["Traded"]),
            (funding, p["Funding"]),
            (low, p["Stress"]),
        ]:
            require(math.isclose(actual, stored, rel_tol=1e-8, abs_tol=1e-9), "ledger")
        gross.append(abs(p["Nominal"]) / nav)
        if not cfg["Perp"]:
            require(cash >= -1e-8 and min(positions) >= 0, "unfunded ETF")
        if cfg["Fraction"] == 1 and cfg["Mode"] != "anchor":
            require(gross[-1] <= cfg["Cap"] + 1e-8 or cfg["Mode"] == "matched", "gross cap")
        units = positions
        cash -= funding
    require(sum(map(abs, units)) == 0, "end position")
    return cash * capital, gross


def audit(folder, market):
    path = BASE / "research" / folder
    report = json.loads((path / "results.json").read_bytes())
    protocol = json.loads((path / "protocol.json").read_bytes())
    require(digest((path / "protocol.json").read_bytes()) == report["protocol_sha256"], "protocol")
    for name, sha in report["hashes"].items():
        require(digest((path / name).read_bytes()) == sha, name)
    for file, sha in protocol["code_sha256"].items():
        require(digest((ROOT / file).read_bytes().replace(b"\r\n", b"\n")) == sha, file)
    raw = (BASE / "inputs" / (market + ".json.gz")).read_bytes()
    require(digest(raw) == RULES["inputs"][market], "input")
    data = json.loads(gzip.decompress(raw))
    if market == "equity":
        record = json.loads((BASE / "backtest_catalog" / folder / "backtest_record.json").read_bytes())
        for name, sha in record["artifacts_sha256"].items():
            require(digest((path / name).read_bytes()) == sha, name)
    modern = folder.startswith("p04")
    if modern:
        parent = BASE / "research" / ("crypto_r2" if market == "crypto" else "p03_equity_20261226_r2")
        require(protocol["parent_sha256"] == digest((parent / "results.json").read_bytes()), "parent")
    else:
        # Remove the last seven months. Every earlier score must be unchanged.
        x = estimate(data, protocol)[1]
        prefix = estimate(data[:-210], protocol)[1]
        for before, after in zip(prefix, x):
            require(before["scores"] == after["scores"], "future affected signal")
    tape = [t for t in data if t["day"] >= protocol["from_date"]]
    records = {(v["id"], v["scenario"]): v for v in report["results"]}
    paths = {}
    with gzip.open(path / "ledger.jsonl.gz", "rt") as stream:
        for line in stream:
            row = json.loads(line)
            key = row["Config"]["ID"], row["Config"]["Scenario"]
            require(key not in paths and key in records, "key")
            value, paths[key] = replay(row, tape, protocol["initial_equity"])
            require(math.isclose(value, records[key]["final_equity"], rel_tol=1e-8), "terminal value")
    require(len(paths) == len(records), "records")
    for (key, scenario), v in paths.items():
        if key.startswith("match-"):
            require(max(abs(a - b) for a, b in zip(v, paths[key[6:], scenario])) < 1e-8, "match")
    print(folder, len(records), "paths", len(records) * len(tape), "daily marks, reconciled", flush=True)
    return records


def rank(market, version, r):
    rows = []
    for b in RULES["risk_budgets"]:
        both = []
        for (key, s), v in r.items():
            if s != "main" or v["mode"] == "matched":
                continue
            if version == "P03" and (v["mode"] not in RULES["models"] or v["budget"] != b):
                continue
            cases = [r[key, scenario] for scenario in RULES["scenarios"]]
            if all(row["status"] == "ok" and row["stress_dd"] <= b for row in cases[:2]):
                both.append(cases)
        both.sort(key=lambda g: (-min(g[0]["cagr"], g[1]["cagr"]), g[0]["turnover"], g[0]["cap"]))
        result = dict(
            version=version, market=market, cap=b, qualified_main_stress=len(both), target_met=False
        )
        if both:
            group = both[0]
            result.update(
                id=group[0]["id"],
                avg_gross=group[0]["avg_gross"],
                max_gross=group[0]["max_gross"],
                annual_trades=group[0]["annual_trades"],
                ex_best=group[0]["cagr_without_best_month"],
            )
            for v in group:
                result[v["scenario"] + "_cagr"] = v["cagr"]
                result[v["scenario"] + "_dd"] = v["stress_dd"]
            result["execution_caps_ok"] = all(row["stress_dd"] <= b for row in group)
            result["target_met"] = result["execution_caps_ok"] and all(row["cagr"] >= 10 for row in group)
        rows.append(result)
    return rows


if __name__ == "__main__":
    rows = []
    for folder in ["crypto_r2", "p04_crypto", "p03_equity_20261226_r2", "p04_equity_20261226"]:
        market = "crypto" if "crypto" in folder else "equity"
        rows.extend(rank(market, "P04" if folder.startswith("p04") else "P03", audit(folder, market)))
    target = BASE / "tiers.csv"
    if target.exists():
        require(target.read_bytes() == table(rows), "tier output")
    else:
        target.write_bytes(table(rows))
