"""Authenticated read-only observations for the official MS275E branch.
No takeover, official journal append, live order, transfer or cancellation methods.
"""
from decimal import Decimal as D, localcontext
from datetime import datetime, timezone
from pathlib import Path
from hashlib import sha256
import argparse
import json
import sys

from .agent import BINS, PROFILE, binding, pipe, bound, capture_adapter
from .fees import canonical, check, normalize, recheck, read_minute

TAG = "ms275e-observer@1.0.0"


def identified():
    from tools.soxs_template.z8_official_review import verify
    from tools.soxs_template import z8_ms275e_handoff as h

    r = verify()
    check(
        r["default_review"]
        and r["daily_review"]
        and r["strategy"] == h.reg.ID
        and r["registration"] == h.REGISTRATION
        and r["read_only"]
        and not r["orders_enabled"],
        "identity",
    )
    ledger = r["account_ledger"]
    check(
        ledger
        and ledger["strategy"] == h.ID
        and ledger["complete"]
        and r["receipts_current"]
        and not ledger["orders_enabled"]
        and ledger["recorded"] == r["verification"]["upstream"],
        "ledger",
    )
    return ledger


def collect():
    from tools.soxs_template import (
        z8_ms275e_handoff as h,
        z8_ms275e_inputs as inputs,
        z8_ms275e_cost as cost,
    )

    agent = capture_adapter(h.rv)
    raw = agent.capture()
    h.rv.snapshot(raw, h.rv.account.now())
    inputs.shared(inputs.age.trace, rv=agent)(raw)
    bound(cost.bind_cost, rv=agent)(raw)
    return raw


def seal_costs(path, book):
    from tools.soxs_template import z8_ms275e_handoff as h, z8_ms275e_cost as cost

    raw, _, ap = h.rv.snapshot(path, h.rv.account.now())
    act = h.read_json(ap)
    dest = BINS / ("fees-" + str(raw["end"]) + ".json")
    if not dest.exists():
        cost.market.proxy()

        def get_mark(t):
            p = BINS / ("bnb-minute-" + str(t) + ".json")
            if not p.exists():
                h.write_frozen(p, read_minute(t))
            return h.read_json(p)

        _, trace = normalize(act["fills"], get_mark)
        h.write_frozen(dest, trace)
    trace = h.read_json(dest)

    def marked(raw, previous, activity, costs):
        # Scope: memory-only inventory validation. Never overwrite the signed
        # activity, the historical stock implementation or strategy permissions.
        shadow = dict(activity, fills=recheck(activity["fills"], trace))
        return h.stock(raw, previous, shadow, costs)

    inv, qty, age, offset, files = h.shared(h.evidence, stock=marked)(path, book)
    return raw, act, inv, age, files + [dest]


def replay(ledger):
    from tools.soxs_template import z8_ms275e_native_review as native, z8_ms275e_handoff as h

    rows = sorted(h.BOOK.glob("????-??-??.json"))
    prior = None
    result = None
    for p in rows:
        current = h.read_json(p)["body"]
        f = current["frame"]
        result = native.calculate(
            current["inputs"], prior, f["held"], f["pending"], f["inventory_age"], current["equity"]
        )
        native.compare(result, current)
        prior = current
    check(
        prior
        and h.digest(rows[-1]) == ledger["checksum"]
        and prior["day"] == ledger["recorded"]
        and not result["approval"]["submission_approved"],
        "close replay",
    )
    return prior, result


def make(path, account, ledger):
    from tools.soxs_template import z8_ms275e_handoff as h, z8_portfolio_review_inputs as workbench

    book, result = replay(ledger)
    raw, act, inventory, ages, files = seal_costs(path, book)
    day = book["day"]
    close, crypto, decision = h.clock.times(day)
    check(
        day == raw["decisionDay"] and book["at"] <= raw["asof"] and not any(result["approval"]["third"]),
        "observation interval",
    )
    all_legs = h.rv.guard.verified(raw, decision, h.rv.account.now())
    meta = h.read_json(h.ROOT / f"cost-{raw['end']}.json")
    core = result["approval"]["core"]
    check(
        all(not x.signed_position and not x.orders for k, x in all_legs.items() if k not in h.ASSETS[:7]),
        "unsupported exposure",
    )
    account_row = raw["data"]["account:"]
    eq = D(account_row["actualEquity"])
    frame = dict(
        version="position-basis@1.0.0",
        strategy=h.reg.ID,
        registration=h.REGISTRATION,
        day=day,
        receipt=ledger["checksum"],
        as_of_ms=raw["end"],
        actual_equity=account_row["actualEquity"],
        available_usdt=account_row["totalAvailableBalance"],
        legs=[],
    )
    ref = {}
    for i, sym in enumerate(h.ASSETS[:7]):
        leg = all_legs[sym]
        if not core[i] and not leg.signed_position and not leg.orders:
            continue
        mark = D(str(raw["marks"][sym][0]))
        tick = D(meta["specs"][sym]["step"])
        check(mark > 0 and tick > 0 and not (leg.opening and leg.reducing), "mark or order")
        w = D(str(book["approval"]["core"][i]))
        with localcontext() as ctx:
            ctx.prec = 65
            target = eq * w / mark
            check(target * leg.direction >= 0, "direction")
            gap = abs(target) - abs(leg.signed_position)
            if (leg.opening and gap < leg.opening) or (leg.reducing and -gap < leg.reducing):
                ref[sym] = "CONFLICT"
            else:
                ref[sym] = format(leg.need(target, tick), "f")
        frame["legs"].append(
            dict(
                symbol=sym,
                weight=format(D(str(core[i])), "f"),
                step=str(tick),
                mark=str(mark),
                held=str(leg.signed_position),
                pending=str((leg.opening - leg.reducing) * leg.direction),
            )
        )
    prices = {}
    if "CONFLICT" not in ref.values():
        original = h.net(path, book)
        check(all(D(original[k]) == D(v) for k, v in ref.items()), "net comparison")
        if any(D(v) for v in ref.values()):
            proposal = workbench.quote.preview(path)
            check(
                proposal["receipt"] == ledger["checksum"]
                and proposal["snapshot"] == h.digest(path)
                and proposal["at"] == raw["end"]
                and proposal["preview_only"]
                and proposal["orders_enabled"] is False,
                "unbound quote",
            )
            prices = {item["symbol"]: item for item in proposal["quotes"]}
    frame["review"] = dict(limits=workbench.risk_specs(frame, meta, prices))
    for sym, limits in frame["review"]["limits"].items():
        limits["pending_open_usdt"] = format(all_legs[sym].pending_value, "f")
    uid = h.digest(path)
    request = dict(
        Account=account,
        Snapshot=uid,
        Session=dict(Day=day, Previous=book["inputs"]["prior"], CloseMS=close),
        DecisionMS=decision,
        SignalThrough=max(close, crypto),
        BeginMS=raw["asof"],
        EndMS=raw["end"],
        OriginalMS=book["at"],
        Frame=frame,
        Reference=ref,
    )
    response = json.loads(pipe("review-observer", canonical(request)))
    check(
        not response["OrdersEnabled"]
        and response["Matched"] == len(ref)
        and sorted(response["Conflicts"]) == sorted(k for k, v in ref.items() if v == "CONFLICT"),
        "discrepancy",
    )
    check(
        response["Status"] != "HOLD_EXISTING_ORDER" or response["Review"] is None,
        "conflict leaked target",
    )
    check(h.receipts()[1] == ledger["checksum"], "ledger changed")
    h.rv.snapshot(path, h.rv.account.now())
    return dict(
        tag=TAG,
        request=request,
        reply=response,
        files=[h.digest(p) for p in files],
        age=ages,
        history=dict(
            start=act["start"], end=act["end"], orders=len(act["orders"]), fills=len(act["fills"])
        ),
        original_fees_unchanged=True,
        quote_approval=False,
        orders_enabled=False,
    )


def observe(path=None, trigger="manual"):
    from tools.soxs_template import z8_ms275e_handoff as h

    BINS.mkdir(parents=True, exist_ok=True)
    ledger = identified()
    principal = binding()
    profile = h.digest(PROFILE)
    captured = path is None
    if captured:
        path = collect()
    record = make(path, principal, ledger)
    check(
        binding() == principal and h.digest(PROFILE) == profile and identified() == ledger,
        "source changed",
    )
    h.rv.snapshot(path, h.rv.account.now())
    dest = BINS / ("observation-" + str(record["request"]["EndMS"]) + ".json")
    record.update(
        trigger=trigger if captured else "diagnostic_replay",
        fresh_capture=captured,
        checked_ms=h.rv.account.now(),
        source_type="authenticated_local_read_only",
        strategy=h.reg.ID,
        registration=h.REGISTRATION,
    )
    h.write_frozen(dest, record)
    print(
        json.dumps(
            dict(
                status=record["reply"]["Status"],
                matched=record["reply"]["Matched"],
                clock_verified=True,
                history_verified=True,
                orders_enabled=False,
                fresh_capture=captured,
            )
        )
    )
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--recheck", type=Path)
    opt = parser.parse_args()
    try:
        observe(opt.recheck)
    except Exception as exc:
        print("observation stopped", type(exc).__name__, file=sys.stderr)
        sys.exit(2)
