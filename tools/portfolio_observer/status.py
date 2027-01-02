"""Audit private read-only progress separately from mandatory production evidence."""
from datetime import datetime
from decimal import Decimal as D
import json
from hashlib import sha256
from .agent import BINS
from .daily import ZONE, eligible
from .fees import check, canonical, recheck
from .observe import TAG


def verify_now(f):
    stamp = int(f.stem.split("-")[1])
    check(f.name == f"scheduler-{stamp}.json", "job id")
    scheduler = json.loads(f.read_bytes().decode("utf-8-sig"))
    request = json.loads((f.parent / f"request-{stamp}.json").read_bytes().decode("utf-8-sig"))
    payload = (f.parent / f"result-{stamp}.json").read_bytes()
    record = json.loads(payload)
    check(
        scheduler["task"] == "QuantSaaS-MS275E-ReadOnly-Observer"
        and scheduler["exit_code"] == 0
        and scheduler["proof"] == sha256(payload).hexdigest()
        and record["status"] == "RECORDED"
        and request["requested_ms"] == scheduler["requested_ms"] == record["requested_ms"] == stamp
        and record["kind"] == "task_now"
        and record["orders_enabled"] is False
        and request["orders_enabled"] is False,
        "job receipt",
    )
    fired = record["trigger_ms"]
    check(
        int((f.parent / f"claim-{stamp}").read_text()) == fired
        and stamp - 2000 <= scheduler["start_ms"] <= fired
        and stamp <= fired <= stamp + 90000
        and fired <= record["start_ms"] < record["end_ms"]
        and not eligible(datetime.fromtimestamp(fired / 1000, ZONE)),
        "invalid request time",
    )
    return record


def schedule_refs():
    out = {}
    for f in sorted((BINS / "scheduled").glob("attempt-*.json")):
        row = json.loads(f.read_bytes())
        if row["status"] != "RECORDED":
            continue
        actual = datetime.fromtimestamp(row["trigger_ms"] / 1000, ZONE)
        expected = actual.replace(second=0, microsecond=0)
        check(
            eligible(actual)
            and row["day"] == actual.date().isoformat()
            and row["scheduled_ms"] == int(expected.timestamp() * 1000)
            and row["scheduled_ms"] <= row["trigger_ms"] <= row["start_ms"] < row["end_ms"]
            and row["orders_enabled"] is False
            and row["record"] not in out,
            "trigger provenance",
        )
        out[row["record"]] = row
    for f in sorted((BINS / "now").glob("scheduler-*.json")):
        row = verify_now(f)
        check(row["record"] not in out, "duplicate trigger")
        out[row["record"]] = row
    return out


def audit_observation(p, task, chain):
    from tools.soxs_template import z8_ms275e_handoff as h

    doc = h.read_json(p)
    if not doc["fresh_capture"]:
        return None
    check(
        doc["tag"] == TAG
        and doc["orders_enabled"] is False
        and doc["quote_approval"] is False
        and doc["source_type"] == "authenticated_local_read_only"
        and doc["registration"] == h.REGISTRATION
        and doc["strategy"] == h.reg.ID
        and doc["trigger"] in ("manual", "05:20", "task_now"),
        "observation source",
    )
    req = doc["request"]
    day = req["Frame"]["day"]
    at = req["EndMS"]
    check(p.name == f"observation-{at}.json", "observation name")
    if doc["trigger"] in ("05:20", "task_now"):
        ev = task[p.name]
        check(
            ev.get("kind", "05:20") == doc["trigger"]
            and ev["checksum"] == h.digest(p)
            and ev["start_ms"] <= req["BeginMS"]
            and doc["checked_ms"] <= ev["end_ms"],
            "trigger binding",
        )
    bookfile = h.BOOK / (day + ".json")
    check(bookfile in chain and h.digest(bookfile) == req["Frame"]["receipt"], "receipt binding")
    book = h.read_json(bookfile)["body"]
    check(
        day == book["day"]
        and req["OriginalMS"] == book["at"] <= req["BeginMS"]
        and req["DecisionMS"] == req["SignalThrough"] == h.clock.times(day)[2],
        "clock binding",
    )
    check(doc["checked_ms"] <= h.rv.account.now(), "future observation")
    rawpath = h.ROOT / f"live-{at}.json"
    raw, _, activity = h.rv.snapshot(rawpath, doc["checked_ms"])
    check(
        h.digest(rawpath) == req["Snapshot"] and req["BeginMS"] == raw["asof"] and at == raw["end"],
        "snapshot binding",
    )
    act = h.read_json(activity)
    tracefile = BINS / f"fees-{at}.json"
    trace = h.read_json(tracefile)

    def stock(r, old, a, cost):
        return h.stock(r, old, dict(a, fills=recheck(a["fills"], trace)), cost)

    _, _, ages, _, files = h.shared(h.evidence, stock=stock)(rawpath, book, doc["checked_ms"])
    check(
        doc["files"] == [h.digest(v) for v in files + [tracefile]] and doc["age"] == ages,
        "inventory evidence",
    )
    check(
        doc["history"]
        == dict(start=act["start"], end=act["end"], orders=len(act["orders"]), fills=len(act["fills"])),
        "trade history",
    )
    account = raw["data"]["account:"]
    frame = req["Frame"]
    check(
        frame["actual_equity"] == account["actualEquity"]
        and frame["available_usdt"] == account["totalAvailableBalance"]
        and frame["as_of_ms"] == at
        and frame["registration"] == h.REGISTRATION
        and frame["strategy"] == h.reg.ID,
        "capital binding",
    )
    legs = h.rv.guard.verified(raw, h.clock.times(day)[2], doc["checked_ms"])
    wanted = {
        sym
        for sym, w in zip(h.ASSETS, book["approval"]["core"] + book["approval"]["third"], strict=True)
        if w or legs[sym].signed_position or legs[sym].orders
    }
    check(
        wanted == set(req["Reference"]) == {l["symbol"] for l in frame["legs"]}
        and len(wanted) == len(frame["legs"]) == doc["reply"]["Matched"],
        "instrument coverage",
    )
    conflicts = []
    for line in frame["legs"]:
        sym = line["symbol"]
        i = h.ASSETS.index(sym)
        leg = legs[sym]
        weight = D(str(book["approval"]["core"][i]))
        check(
            abs(weight - D(line["weight"])) <= D("0.0000000001")
            and D(line["mark"]) == D(str(raw["marks"][sym][0]))
            and D(line["held"]) == leg.signed_position
            and D(line["pending"]) == (leg.opening - leg.reducing) * leg.direction,
            "leg binding",
        )
        target = D(account["actualEquity"]) * weight / D(line["mark"])
        if req["Reference"][sym] == "CONFLICT":
            gap = abs(target) - abs(leg.signed_position)
            check(
                (leg.opening and gap < leg.opening) or (leg.reducing and gap > -leg.reducing),
                "unproved conflict",
            )
            conflicts.append(sym)
        else:
            check(leg.need(target, D(line["step"])) == D(req["Reference"][sym]), "net mismatch")
    reply = doc["reply"]
    check(
        reply["OrdersEnabled"] is False
        and sorted(reply["Conflicts"]) == sorted(conflicts)
        and reply["Status"] == ("HOLD_EXISTING_ORDER" if conflicts else "READ_ONLY"),
        "conflict state",
    )
    if conflicts:
        check(reply["Review"] is None, "forbidden proposal")
    return (doc["trigger"], day, req["Account"], bool(conflicts), at)


def progress():
    from tools.soxs_template import z8_ms275e_handoff as h

    current, _ = h.receipts()
    check(current is not None, "no registered anchor")
    chain = set(h.BOOK.glob("????-??-??.json"))
    tasks = schedule_refs()
    observations = []
    unbound = 0
    for p in sorted(BINS.glob("observation-*.json")):
        doc = h.read_json(p)
        if doc.get("fresh_capture") and "source_type" not in doc:
            unbound += 1
            continue
        item = audit_observation(p, tasks, chain)
        if item:
            observations.append(item)
    check(len({o[2] for o in observations}) <= 1, "mixed account")
    return dict(
        scope="local_read_only",
        manual=sum(o[0] == "manual" for o in observations),
        scheduled=sum(o[0] == "05:20" for o in observations),
        task_now=sum(o[0] == "task_now" for o in observations),
        distinct_days=len({o[1] for o in observations}),
        latest_held=observations[-1][3] if observations else None,
        missing_provenance=unbound,
        production_verified=False,
        orders_enabled=False,
    )


if __name__ == "__main__":
    print(json.dumps(progress()))
