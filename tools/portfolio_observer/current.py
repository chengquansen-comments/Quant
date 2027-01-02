"""Immediate paired audit. Reads sealed inputs, never places, changes or cancels orders."""
from collections import defaultdict
from decimal import Decimal as D
from hashlib import sha256
import json

from .agent import BINS
from .fees import canonical, check
from .status import audit_observation, schedule_refs

VERSION = "ms275e-current-clock@1.0.0"


def fill_map(activity):
    rows = {}
    for f in activity["fills"]:
        key = (f["symbol"], str(f["id"]))
        check(
            key not in rows
            and f["side"] in ("BUY", "SELL")
            and D(f["qty"]) > 0
            and D(f["quoteQty"]) > 0
            and D(f["price"]) > 0,
            "trade identity",
        )
        rows[key] = f
    return rows


def order_map(activity):
    rows = {}
    for o in activity["orders"]:
        key = (o["symbol"], str(o["orderId"]))
        check(key not in rows and o["side"] in ("BUY", "SELL"), "order identity")
        rows[key] = o
    return rows


def transition(previous, current, old_positions, positions):
    check(
        previous["start"] == current["start"]
        and previous["end"] < current["end"]
        and not previous["missing"]
        and not current["missing"],
        "coverage",
    )
    old = fill_map(previous)
    new = fill_map(current)
    before = order_map(previous)
    after = order_map(current)
    check(all(new.get(k) == v for k, v in old.items()), "missing or mutated fill")
    for k, x in before.items():
        check(k in after, "missing order")
        y = after[k]
        check(
            all(
                x[t] == y[t]
                for t in ("time", "clientOrderId", "side", "positionSide", "origQty", "price")
            )
            and D(y["executedQty"]) >= D(x["executedQty"])
            and D(y["cumQuote"]) >= D(x["cumQuote"]),
            "changed order",
        )
        if x["status"] not in ("NEW", "PARTIALLY_FILLED"):
            check(
                x["status"] == y["status"]
                and x["executedQty"] == y["executedQty"]
                and x["cumQuote"] == y["cumQuote"],
                "terminal reversal",
            )
    movements = defaultdict(D)
    totals = defaultdict(lambda: [D(0), D(0)])
    for key, f in new.items():
        k = (f["symbol"], str(f["orderId"]))
        check(k in after and after[k]["side"] == f["side"], "orphan fill")
        totals[k][0] += D(f["qty"])
        totals[k][1] += D(f["quoteQty"])
        if key not in old:
            check(
                previous["end"] + previous["server_offset"]
                < f["time"]
                <= current["end"] + current["server_offset"],
                "late fill",
            )
            movements[k[0]] += D(f["qty"]) * (1 if f["side"] == "BUY" else -1)
    rows = []
    for k, o in after.items():
        qty, cash = totals[k]
        check(
            qty == D(o["executedQty"]) and abs(cash - D(o["cumQuote"])) < D(".00001"), "executed mismatch"
        )
        left = D(o["origQty"]) - qty
        check(left >= 0 and (o["status"] != "FILLED" or left == 0), "invalid residual")
        active = o["status"] in ("NEW", "PARTIALLY_FILLED")
        if active:
            check(left > 0 and D(o["price"]) > 0, "unvalued commitment")
        rows.append(
            dict(
                symbol=k[0],
                order=k[1],
                side=o["side"],
                state=o["status"],
                filled=str(qty),
                quote=str(cash),
                unfilled=str(left),
                working=str(left if active else 0),
                open_usdt=str(left * D(o["price"]) if active else 0),
            )
        )
    for k in set(movements) | set(old_positions) | set(positions):
        check(
            D(old_positions.get(k, "0")) + movements[k] == D(positions.get(k, "0")), "inventory mismatch"
        )
    return dict(
        orders=rows,
        distinct_trades=len(new),
        incremental_trades=len(new) - len(old),
        incremental_usdt=str(sum((D(x["quoteQty"]) for k, x in new.items() if k not in old), D(0))),
        turnover=str(sum((D(x["quoteQty"]) for x in new.values()), D(0))),
        total_open=str(sum((D(r["open_usdt"]) for r in rows), D(0))),
    )


def current_audit():
    from tools.soxs_template import z8_ms275e_handoff as h
    from .observe import identified

    anchor = identified()
    refs = schedule_refs()
    chain = set(h.BOOK.glob("????-??-??.json"))
    candidates = []
    for p in sorted(BINS.glob("observation-*.json"), reverse=True):
        t = h.read_json(p)
        if not t.get("fresh_capture") or not t.get("source_type"):
            continue
        if t["request"]["Frame"]["receipt"] != anchor["checksum"]:
            continue
        if not candidates:
            check(t["trigger"] == "task_now", "newer observation superseded immediate run")
        if candidates and t["trigger"] != "manual":
            continue
        check(audit_observation(p, refs, chain), "invalid observation")
        candidates.append((p, t))
        if len(candidates) == 2:
            break
    check(len(candidates) == 2, "need paired real observations")
    (current_path, curr), (old_path, prev) = candidates
    r = curr["request"]
    o = prev["request"]
    check(
        r["Account"] == o["Account"]
        and r["Session"] == o["Session"]
        and r["EndMS"] > o["EndMS"]
        and r["Snapshot"] != o["Snapshot"]
        and r["DecisionMS"] == o["DecisionMS"],
        "identity",
    )
    check(0 <= h.rv.account.now() - r["EndMS"] < 900000, "stale worker observation")

    def load(req):
        raw = h.read_json(h.ROOT / f"live-{req['EndMS']}.json")
        p = {v["symbol"]: v["positionAmt"] for v in raw["data"]["positionRisk:"]}
        return h.read_json(h.ROOT / f"activity-{req['EndMS']}.json"), p

    prior, pos0 = load(o)
    act, pos = load(r)
    changes = transition(prior, act, pos0, pos)
    pg = h.read_json(BINS / ("pg-" + current_path.name))
    check(
        pg["source"] == h.digest(current_path)
        and pg["scope"] == "isolated_controls_only"
        and pg["result"]["Winners"] == 1
        and not pg["result"]["ExchangeWrites"]
        and all(
            pg["result"][k] is True
            for k in ("ReplaySafe", "OldWriterBlocked", "StopBlocked", "Canceled", "Rollback")
        ),
        "postgres evidence",
    )
    hold = bool(curr["reply"]["Conflicts"])
    check(not hold or pg["result"]["ConflictsHeld"], "blocked input")
    proof = dict(
        version=VERSION,
        manual=h.digest(old_path),
        immediate=h.digest(current_path),
        same_decision=True,
        distinct_common_days=1,
        timed_daily=False,
        production_verified=False,
        history=changes,
        orders_enabled=False,
        real_batch_approved=False,
        action="HOLD_EXISTING_ORDER" if hold else "READ_ONLY",
        postgres=sha256(canonical(pg)).hexdigest(),
    )
    dest = BINS / ("paired-" + current_path.name)
    if not dest.exists():
        h.write_frozen(dest, proof)
    check(canonical(h.read_json(dest)) == canonical(proof), "sealed pair changed")
    return proof


if __name__ == "__main__":
    result = current_audit()
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in ("history", "manual", "immediate", "postgres")}
        )
    )
