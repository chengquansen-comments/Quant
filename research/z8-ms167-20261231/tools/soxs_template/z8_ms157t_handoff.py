"""MS157T-only user-directed first adoption and adjacent close review. No order API."""
import argparse
import json
import inspect
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path
from datetime import date, timedelta
import numpy as np
from . import (
    z8_ms157t_official as reg,
    z8_ms157t_review as rv,
    z8_ms157t_inventory_age as age,
)
from . import z8_msz_capital as cap, z8_mte_model as policy, z8_bzw31_ticket as ticket
from . import z3_dual_bridge as br
from .z8_jx43_guard import live_room
from .z8_jlr96_official import (
    check,
    digest,
    read_json,
    write_frozen,
    canonical,
    catalog_lock,
)

ID = "Z8.MS157T-takeover@0.1.0"
ROOT = rv.HOME
BOOK = ROOT / "takeover-v1"
DAY = "2026-12-30"
ASSETS = rv.ASSETS
clock = rv.clock


def sources(day):
    paths = [ROOT / "market" / f"{n}-{day}.json" for n in ("facts", "semi")]
    facts, semi = map(read_json, paths)
    source = clock.HOME / (day + ".json")
    upstream = read_json(source)
    for v in (facts, semi):
        check(
            v["day"] == day
            and v["strategy"] == reg.ID
            and v["source"] == digest(source),
            "独立行情衔接不符",
        )
    check(semi["main"]["matched"] == semi["stress"]["matched"] == 1301, "半导体历史未齐")
    check(reg.gear(semi["semi_base"], semi["prior_base"]) == semi["semi_used"], "增强未对齐")
    frame = upstream["inputs"]["main"]
    prev, cur = facts["crypto"]
    check(
        frame["previous"] == prev["day"] == facts["third"][0]["day"]
        and cur["day"] == day == facts["third"][1]["day"],
        "共同日不连续",
    )
    np.testing.assert_allclose(facts["shares"], frame["share"], atol=1.0e-12, rtol=0)
    # Rebuild the shared funding clock from market inputs and verify the current multiplier.
    src = inspect.getsource(br.run)
    src = (
        src[: src.index("    pending=")]
        + src[src.index("    table=") : src.index("        M=np.array")]
        + """
        if cost=='main':return pair['v7_orders'],u[x.r.closes(LAST)]*b[x.r.closes(LAST)]
"""
    )
    folder = br.OUT.with_name(
        "z3-dual-inputs_"
        + (date.fromisoformat(day) + timedelta(days=1)).strftime("%Y%m%d")
    )
    ns = dict(vars(br), LAST=day, OUT=folder)
    exec(src, ns)
    funding, mult = ns["run"]()
    check(
        funding[-1]["target"] == 1 and funding[-1]["timestamp"] <= clock.times(DAY)[2],
        "半导体资金变更需重核",
    )
    coin_source = read_json(folder / "main.json")["goals"][day]
    np.testing.assert_allclose(
        frame["protected"], [coin_source[k] * mult for k in ASSETS[:4]], atol=1e-10
    )
    scales = cur["scales"]
    coin = (
        np.asarray(cur["raw"]) * np.r_[scales[0], np.repeat(min(scales[1:]), 3)] * mult
    )
    e = np.asarray(semi["main"]["exposure"])
    ref = np.asarray(frame["position"])[4:, 4:].sum(0)
    check(not ((abs(e) > 1e-10) & (abs(ref) < 1e-11)).any(), "新增半导体工具需独立核准")
    v = (
        e
        * frame["share"][1]
        * 1.05
        * np.asarray(upstream["outputs"]["main"]["permitted"][4:])
    )
    return dict(
        day=day,
        prior=frame["previous"],
        upstream=digest(source),
        facts_hash=digest(paths[0]),
        semi_hash=digest(paths[1]),
        semi_base=semi["semi_base"],
        semi_used=semi["semi_used"],
        prior_base=semi["prior_base"],
        request=(np.r_[coin, v] * 1.075).tolist(),
        brake=semi["main"]["brake"],
        mult=float(mult),
        votes=facts["votes"],
        shares=facts["shares"],
        selection=facts["third"][-1],
    )


def allocate(row, prev, held, pend, ages, eq):
    held = np.asarray(held, float)
    pend = np.asarray(pend, float)
    check(
        held.shape == pend.shape == (11,)
        and np.isfinite(np.r_[held, pend, eq]).all()
        and eq > 0
        and min(pend) >= 0,
        "账户数据无效",
    )
    check(not pend[7:].any() and not held[7:].any(), "第三仓实有或在途须专门审计")
    new = prev is None
    day = row["day"]
    if new:
        check(day == DAY and not pend.any(), "不得跳期或带单首次接管")
        # No fabricated preceding receipt. This state exists only at the actual adoption.
        prior = dict(
            semi_base=row["prior_base"],
            intention=[0.0] * 7,
            age_cut=[0.0, 0.0],
            deferred=0.0,
            recovering=False,
            next_v7=held[4:7].tolist(),
        )
        window = None
        last = 0.0
        owner = -1
        ramp0 = 0.0
        granted = prior_amt = np.zeros(2)
    else:
        check(
            prev["strategy"] == ID
            and prev["day"] == row["prior"]
            and rv.account.jf.legacy.following(prev["day"]) == day,
            "重复或跨期",
        )
        state = prev["memory"]
        prior = prev["approval"]["state"]
        check(prior["semi_base"] == row["prior_base"], "原档断链")
        window = cap.Window(*map(np.array, state["window"]))
        last = state["last"]
        owner = state["owner"]
        ramp0 = state["ramp"]
        granted = np.array(state["granted"])
        prior_amt = np.array(state["prevnom"])
    request = np.array(row["request"])
    carry = np.r_[held[:4], prior["next_v7"]]
    check(
        request.shape == (7,)
        and np.isfinite(request).all()
        and min(request * rv.SIGN) >= 0,
        "方向异常",
    )
    risk = rv.risk_fn(eq)
    envelope = np.maximum(abs(held[:7]), abs(carry)) + pend[:7]
    room = live_room(envelope * rv.SIGN, 1.0, request, 0.75)
    window, need = cap.demand(window, request, held[:7], pend[:7], 3)
    ramp = min(0.75, room, ramp0 + (0.025 if ramp0 <= 1.0e-10 else 0.05))
    rank = row["selection"]
    check(rank["day"] == day and -1 <= rank["lead"] <= 3, "资格日期或候选错误")
    # Explicit instruction: no new third sleeve until the next monthly review.
    paused = day[:7] == DAY[:7]
    slot = (
        -1
        if paused
        else ticket.fresh_ticket(
            owner, rank["lead"], rank["valid"], min(0.5, ramp), need, "ticket"
        )
    )
    target, refund = cap.request(slot, ramp, held[7:], need)
    if slot >= 0 and rank["guard"][slot] == 2:
        target[slot] = min(target[slot], 0.0125)
    space = max(
        0.0,
        (0.8 - risk(np.maximum(envelope, abs(request)), 0.0))
        / (0.45 + 1.05 * 0.15 * 0.55 + 0.01),
    )
    third = target * min(
        1.0, min(space, 0.025 if last <= 1.0e-10 else 0.05) / max(1.0e-12, sum(target))
    )
    passive = max(0.0, ramp - sum(third))
    if refund > 0:
        passive = max(min(0.025, passive), passive - refund)
    passive -= min(passive, max(0.0, sum(third) + passive - 0.5))
    passive -= min(0.05, max(0.0, passive - 0.025))
    reserve = float(sum(third) + passive)
    if paused:
        reserve = min(0.025, reserve)
    votes = row["votes"]
    gross = np.array([sum(abs(request[:4])), sum(abs(request[4:]))])
    desired = np.ones(2)
    if not new and room <= 1.0e-10:
        desired += 0.15 * policy.budget(
            "demand", np.array([votes[0], 0.5, votes[1]]), gross
        )
    boost, _ = cap.paced(gross * (1 - reserve), granted, prior_amt, desired)
    if max(boost) > 1:
        for f in [1.0, 0.75, 0.5, 0.25, 0.0]:
            trial = 1 + f * (boost - 1)
            if (
                f == 0
                or live_room(
                    envelope * rv.SIGN,
                    1 - reserve,
                    request * np.repeat(trial, [4, 3]),
                    0.75,
                )
                > 0
            ):
                break
        boost = trial
    raw = request * (1.0 - reserve) * np.repeat(boost, [4, 3])
    frame = dict(
        day=day,
        scale=1.075,
        semi_base=row["semi_base"],
        semi_used=row["semi_used"],
        prior_core=carry.tolist(),
        held=held.tolist(),
        pending=pend.tolist(),
        pre_age_core=raw.tolist(),
        inventory_age=ages,
        boost=boost.tolist(),
        reserve=reserve,
        third_limit=min(reserve, ramp),
        third=third.tolist(),
        brake=row["brake"],
    )
    approval = rv.close(frame, prior, eq)
    pressure = risk(np.maximum(envelope, abs(np.array(approval["core"]))), sum(third))
    check(
        pressure <= 0.80
        and approval["pressure_after"] <= approval["ceiling"] + 1.0e-9
        and not approval["submission_approved"],
        "压力超限，需人工复核",
    )
    return dict(
        frame=frame,
        approval=approval,
        inventory_pressure=risk(held[:7], 0.0),
        buy_first_pressure=pressure,
        paused=paused,
        initial_at_adoption=prior if new else None,
        memory=dict(
            window=[q.tolist() for q in window],
            claim=need,
            owner=slot,
            last=float(sum(third)),
            ramp=float(ramp),
            granted=(boost - 1).tolist(),
            prevnom=((boost - 1) * gross * (1 - reserve)).tolist(),
        ),
    )


def receipts():
    reg.identity()
    prev = None
    link = digest(reg.REC)
    for path in sorted(BOOK.glob("????-??-??.json")):
        packet = read_json(path)
        b = packet["body"]
        check(
            sha256(canonical(b)).hexdigest() == packet["sha256"]
            and b["strategy"] == ID
            and b["parent"] == link
            and b["day"] == path.stem == b["inputs"]["day"],
            "接管收据断链",
        )
        for k, v in b["files"].items():
            check(digest(rv.local(ROOT / k)) == v, "收据源变化")
        check(digest(clock.HOME / path.name) == b["inputs"]["upstream"], "共同日变化")
        f = b["frame"]
        result = allocate(
            b["inputs"], prev, f["held"], f["pending"], f["inventory_age"], b["equity"]
        )
        check(all(canonical(result[k]) == canonical(b[k]) for k in result), "复核差异")
        prev = b
        link = digest(path)
    return prev, link


def evidence(path, prev):
    snap, p, act = rv.snapshot(path, rv.account.now())
    day = snap["decisionDay"]
    end = snap["end"]
    a = read_json(act)
    check(not a["missing"] and 0 <= rv.account.now() - end < 900000, "活动缺口或快照失效")
    if prev is None:
        check(not any(v for k, v in snap["data"].items() if "Orders:" in k), "首次要求无在途")
    for o in a["orders"]:
        trades = [
            f for f in a["fills"] if rv.guard.order_key(f) == rv.guard.order_key(o)
        ]
        check(
            sum(D(x["qty"]) for x in trades) == D(o["executedQty"])
            and abs(sum(D(x["quoteQty"]) for x in trades) - D(o["cumQuote"]))
            < D(".00001"),
            "成交回报不一致",
        )
    check(
        all(
            any(rv.guard.order_key(f) == rv.guard.order_key(o) for o in a["orders"])
            for f in a["fills"]
        ),
        "未核实成交来源",
    )
    file = rv.local(ROOT / f"fills-from-flat-{end}.json")
    h = read_json(file)
    check(h["strategy"] == reg.ID and h["snapshot"] == digest(p), "仓龄未绑定")
    cuts = [clock.times(d)[2] for d in clock.model.x.PH.F.schedule("2026-06-01", day)]
    actual = {x["symbol"]: x["positionAmt"] for x in snap["data"]["positionRisk:"]}
    check(set(actual) == set(h["rows"]), "实仓覆盖不完整")
    traced = {
        s: age.from_flat(h["rows"][s]["events"], q, cuts) for s, q in actual.items()
    }
    if prev:
        for sym in ASSETS:
            change = sum(
                D(x["qty"]) * (1 if x["side"] == "BUY" else -1)
                for x in a["fills"]
                if x["symbol"] == sym and x["time"] > prev["at"] + prev["offset"]
            )
            check(
                D(prev["quantities"].get(sym, "0")) + change == D(actual.get(sym, "0")),
                "库存断链",
            )
    acct = rv.account.inventory(snap)
    check(not any(acct["held"][11:] + acct["pending"][11:]), "存在未归属义务")
    return (
        acct,
        actual,
        [traced[s]["age"] if s in traced else 0.0 for s in ASSETS[:7]],
        a["server_offset"],
        [p, act, file],
    )


def append(path, initial):
    prev, parent = receipts()
    check(initial == (prev is None), "禁止重复接管或无锚续账")
    status = rv.status()
    check(
        not status["independent_records"] and status["asof"] == status["upstream"],
        "原版账本或时钟变化",
    )
    day = status["asof"]
    row = sources(day)
    acct, actual, ages, offset, files = evidence(path, prev)
    eq = acct["equity"]
    result = allocate(
        row,
        prev,
        np.array(acct["held"][:11]) / eq,
        np.array(acct["pending"][:11]) / eq,
        ages,
        eq,
    )
    files.extend([ROOT / "market" / f"{k}-{day}.json" for k in ("facts", "semi")])
    b = dict(
        strategy=ID,
        day=day,
        cost="main",
        at=acct["asof"],
        parent=parent,
        inputs=row,
        quantities=actual,
        offset=offset,
        equity=eq,
        files={f.relative_to(ROOT).as_posix(): digest(f) for f in files},
        orders_enabled=False,
        **result,
    )
    BOOK.mkdir(parents=True, exist_ok=True)
    with catalog_lock(BOOK):
        stamp = rv.account.now()
        check(
            0 <= stamp - b["at"] < 900000
            and not (BOOK / f"{day}.json").exists()
            and clock.latest(stamp) == day,
            "过期或重复收据",
        )
        rv.snapshot(path, stamp)
        b["recorded_ms"] = stamp
        write_frozen(
            BOOK / f"{day}.json", dict(body=b, sha256=sha256(canonical(b)).hexdigest())
        )


def net(path, b):
    raw, p, _ = rv.snapshot(path, rv.account.now())
    check(raw["decisionDay"] == b["day"], "需当前日收据")
    legs = rv.guard.verified(raw, clock.times(b["day"])[2], rv.account.now())
    eq = D(raw["data"]["account:"]["actualEquity"])
    result = {}
    for i, s in enumerate(ASSETS[:7]):
        w = D(str(b["approval"]["core"][i]))
        q = legs[s].signed_position
        check(not w or s in raw["marks"], "无标记价")
        price = D(str(raw["marks"][s][0])) if w else D(1)
        step = D(".001" if i < 2 else ".01")
        result[s] = str(legs[s].need(eq * w / price, step))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["adopt", "append", "verify", "net"])
    parser.add_argument("path", nargs="?", type=Path)
    args = parser.parse_args()
    check(__debug__ and (args.action == "verify") == (args.path is None), "参数错误")
    if args.action in ("adopt", "append"):
        append(args.path, args.action == "adopt")
    b, _ = receipts()
    check(b and b["day"] == clock.latest(rv.account.now()), "接管链未到当前日")
    print(
        json.dumps(
            dict(
                strategy=ID,
                day=b["day"],
                result=b["approval"],
                net=net(args.path, b) if args.action == "net" else None,
            ),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
