"""Independent P05/P06 ledger audit. No raw market data requests."""
import csv, gzip, hashlib, json, math
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
D = BASE / "reports/research/p05-universe"
F = D / "inputs"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def near(a, b):
    return math.isclose(a, b, abs_tol=2e-9, rel_tol=1e-8)


def reconcile(rows, panel, names):
    cash, qty, old = 1.0, 0.0, None
    high = 1.0
    worst = 0.0
    gross = []
    for z, t in zip(rows, panel):
        require(z["Day"] == t["day"], "misaligned")
        book = t["quotes"]
        nav = cash + qty * book[old]["mark"] if old else cash
        target = names[z["Asset"]] if z["Asset"] >= 0 else None
        if target:
            require(book[target]["valid"], "held through unresolved exit")
        q = z["Nominal"] / book[target]["mark"] if target else 0.0
        sale = qty * book[old]["px"] if old else 0.0
        buy = q * book[target]["px"] if target else 0.0
        turnover = abs(sale - buy) if old == target else abs(sale) + abs(buy)
        require(near(turnover, z["Traded"]), "turnover")
        cash += sale - buy - z["Fees"]
        end = cash + z["Nominal"]
        stress = cash + q * book[target]["low" if q > 0 else "high"] if target else cash
        fee = q * book[target]["funding"] if target else 0.0
        require(
            near(end, z["Equity"])
            and near(fee, z["Funding"])
            and near(min(nav, stress, end), z["Stress"]),
            "ledger",
        )
        high = max(high, end)
        worst = max(worst, 1 - min(nav, stress, end) / high)
        gross.append(z["Nominal"] / end)
        old, qty = target, q
        cash -= fee
    return cash, worst, gross


def verify():
    names = load(F / "audit.json")["symbols"]
    tape = json.loads(gzip.decompress((F / "panel.json.gz").read_bytes()))[1:]
    ranks = json.loads(gzip.decompress((F / "ranks.json.gz").read_bytes()))
    require(len(ranks) == 48 and len(tape) == 1461, "universe")
    for r in tape:
        allowed = {s for s, v in ranks[r["day"][:7]][:10]}
        require(set(r["sig"]) <= allowed, "membership")
    summary = []
    curves = {}
    metrics = {}
    for family in ["p05", "p06"]:
        folder = D / family
        plan = load(folder / "protocol.json")
        for f, v in plan["code"].items():
            require(hashlib.sha256((BASE / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == v, f)
        if family == "p05":
            for f, v in plan["inputs"].items():
                require(sha(F / f) == v, f)
        else:
            require(sha(D / "p05/results.json") == plan["parent_sha256"], "P05 link")
        evidence = load(folder / "results.json")
        for f, v in evidence["hashes"].items():
            require(sha(folder / f) == v, f)
        m = {(x["id"], x["scenario"]): x for x in evidence["records"]}
        metrics.update(m)
        total = partial = 0
        with gzip.open(folder / "ledger.jsonl.gz", "rt") as stream:
            for line in stream:
                r = json.loads(line)
                k = r["Config"]["ID"], r["Config"]["Scenario"]
                rec = m[k]
                require(r["Status"] == rec["status"] and k not in curves, "status")
                require(all(near(p["Fees"], p["Traded"] * r["Config"]["Fee"]) for p in r["Rows"]), "cost")
                cash, dd, curve = reconcile(r["Rows"], tape, names)
                curves[k] = curve
                if rec["status"] == "ok":
                    require(
                        len(curve) == 1461
                        and near(cash * 1e5, rec["final_equity"])
                        and near(dd, rec["stress_dd"]),
                        k,
                    )
                    total += 1
                else:
                    require(
                        rec["last"] == "2022-05-12"
                        and rec["instrument"] == "LUNAUSDT"
                        and "cagr" not in rec,
                        k,
                    )
                    partial += 1
        print(family, total, "complete,", partial, "unresolved")
        for b in [0.2, 0.35, 0.5]:
            candidates = []
            for (key, s), v in m.items():
                if s != "main" or key.startswith("match-"):
                    continue
                if family == "p05" and key.split("-")[1] not in ("ten", "scaled"):
                    continue
                runs = [m[key, scenario] for scenario in ["main", "stress", "delay", "partial"]]
                if all(x["status"] == "ok" and x["stress_dd"] <= b for x in runs[:2]):
                    candidates.append(runs)
            candidates.sort(key=lambda vs: (-min(v["cagr"] for v in vs[:2]), vs[0]["turnover"]))
            if not candidates:
                continue
            group = candidates[0]
            line = dict(version=family, budget=b, qualified=len(candidates), id=group[0]["id"])
            for case in group:
                for col in ["cagr", "stress_dd"]:
                    line[case["scenario"] + "_" + col] = case.get(col)
            line["all_caps"] = all(x["status"] == "ok" and x["stress_dd"] <= b for x in group)
            line["ex_best"] = group[0]["cagr_without_best_month"]
            line["ex_2023"] = (group[0]["final_equity"] / 1e5 / (1 + group[0]["2023"])) ** (1 / 3) - 1
            summary.append(line)
    matches = 0
    for (k, s), v in curves.items():
        if k.startswith("match-") and metrics[k[6:], s]["status"] == "ok":
            require(all(near(a, b) for a, b in zip(v, curves[k[6:], s], strict=True)), k)
            matches += 1
        if k.startswith("P06-route") and s in ("main", "stress"):
            ref = k.replace("P06-route-T0", "match-P05-ten-leader")
            require(near(metrics[k, s]["cagr"], metrics[ref, s]["cagr"]), "route parity")
    old = load(BASE / "reports/research/p03-cycle/research/p04_crypto/results.json")
    controls = 0
    for x in old["results"]:
        if x["cap"] != 2 or x["mode"] in ("matched", "filter") or "V50-" in x["id"]:
            continue
        key = f'P05-core-{x["mode"]}-V{150 if "V15-" in x["id"] else 300}@0.1.0'
        for col in ["final_equity", "stress_dd", "fees", "net_funding_paid", "turnover"]:
            require(near(metrics[key, x["scenario"]][col], x[col]), (key, col))
        controls += 1
    print("matched comparisons", matches, "P04 controls", controls)
    return summary


if __name__ == "__main__":
    rows = verify()
    path = D / "tiers.csv"
    if path.exists():
        with path.open(encoding="utf8") as f:
            require(list(csv.DictReader(f)) == [{k: str(v) for k, v in r.items()} for r in rows], "tiers")
    else:
        with path.open("w", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
