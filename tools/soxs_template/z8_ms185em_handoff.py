"""MS185EM-only user-directed first adoption and adjacent close review. No order API."""
import argparse
import json
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path
import numpy as np
from . import (
    z8_ms185em_official as reg,
    z8_ms185em_review as rv,
    z8_ms157t_inventory_age as age,
)
from . import z8_msz_capital as cap, z8_bzw31_ticket as ticket
from . import z8_ms157t_handoff as shared
from .z8_ms185em_inputs import bound, resolve
from .z8_jx43_guard import live_room
from .z8_jlr96_official import (
    check,
    digest,
    read_json,
    write_frozen,
    canonical,
    catalog_lock,
)

ID = "Z8.MS185EM-takeover@0.1.0"
ROOT = rv.HOME
BOOK = ROOT / "takeover-v1"
DAY = "2026-12-30"
ASSETS = rv.ASSETS
clock = rv.clock


def marks(day):
    """Pre-transfer common-close marks only. Never read a portfolio forecast or receipt."""
    path = reg.R / "z2-baseline-transfer-audit_20261219" / "ledger.json"
    check(digest(path) == "3dc56096174bd7ea100336348c909eda6a5f0371287793adf8201a441f19be07",
          "冻结调拨前净值变更")
    data = read_json(path)["main"]
    ds = data["sessions"][-253:]
    pairs = np.asarray(data["marks"])[-253:, :, 0].tolist()
    root = clock.model.HOME
    base = root.parent / "z3-dual-inputs_20261220" / "complete.json"
    frames = [x["frame"] for x in read_json(base)["main"]]
    legacy = sorted(p for p in (root / "closes").glob("????-??-??.json") if p.stem < clock.FIRST)
    current = sorted(p for p in clock.HOME.glob("????-??-??.json") if p.stem <= day)
    for f in legacy + current:
        v = read_json(f)["inputs"]["main"]
        check(v["day"] == f.stem, "日期错配")
        frames.append(v)
    for v in frames:
        check(ds[-1] == v["previous"] and v["day"] <= day, "参考净值断链")
        r = np.array(v["sleeve_returns"], float)
        check(r.shape == (2,) and np.isfinite(r).all() and min(r) > -1, "调拨前收益无效")
        ds.append(v["day"])
        pairs.append((np.asarray(pairs[-1]) * (1 + r)).tolist())
    dates, pairs = ds[-253:], pairs[-253:]
    check(dates[-1] == day and dates == list(clock.model.x.PH.F.schedule(dates[0], day)),
          "缺少连续253个共同收盘")
    return dates, pairs


def sources(day):
    # Bind the common input formulas to this version's namespace and private files.
    get = bound(shared.sources, rv=rv, ROOT=ROOT, DAY=DAY, ASSETS=ASSETS, clock=clock)
    row = get(day)
    dates, pairs = marks(day)
    votes, energy = rv.kernel.signals(pairs)
    np.testing.assert_allclose(votes[::2], row["votes"], atol=1e-12, rtol=0)
    check(dates[-2] == row["prior"], "资金与信号不同日")
    return dict(row, mark_days=dates, sleeve_marks=pairs, energy=energy.tolist())


def validate_marks(row, previous):
    days, pairs = row["mark_days"], row["sleeve_marks"]
    check(len(days) == 253 and days == list(clock.model.x.PH.F.schedule(days[0], row["day"]))
          and days[-2:] == [row["prior"], row["day"]], "收盘日期不连续")
    votes, energy = rv.kernel.signals(pairs)
    np.testing.assert_allclose(votes[::2], row["votes"], atol=1e-12, rtol=0)
    np.testing.assert_allclose(energy, row["energy"], atol=1e-12, rtol=0)
    if previous is not None:
        check(sha256(canonical(pairs[:-1])).hexdigest() == previous["marks_tail"],
              "前252对双核调拨前净值被改写")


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
    validate_marks(row, None if new else prev["approval"]["state"])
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
            granted=[0., 0.], prevnom=[0., 0.],
        )
        window = None
        last = 0.0
        owner = -1
        ramp0 = 0.0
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
    frame = dict(
        day=day,
        scale=1.075,
        semi_base=row["semi_base"],
        semi_used=row["semi_used"],
        prior_core=carry.tolist(),
        held=held.tolist(),
        pending=pend.tolist(),
        unboosted_core=request.tolist(),
        inventory_age=ages,
        sleeve_marks=row["sleeve_marks"],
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
        ),
    )


def receipts():
    role = resolve()
    check(role["strategy"] == reg.ID and role["registration"] == digest(reg.REC), "正式版本变更")
    reg.identity()
    prev = None
    link = digest(reg.REC)
    for path in sorted(BOOK.glob("????-??-??.json")):
        packet = read_json(path)
        b = packet["body"]
        check(
            sha256(canonical(b)).hexdigest() == packet["sha256"]
            and b["strategy"] == ID
            and b["parent"] == link and b["cost"] == "main" and b["orders_enabled"] is False
            and b["day"] == path.stem == b["inputs"]["day"],
            "接管收据断链",
        )
        for k, v in b["files"].items():
            check(digest(rv.local(ROOT / k)) == v, "收据源变化")
        check(digest(clock.HOME / path.name) == b["inputs"]["upstream"], "共同日变化")
        check((b["inputs"]["mark_days"], b["inputs"]["sleeve_marks"]) == marks(b["day"]), "参考净值源发生变化")
        f = b["frame"]
        info = evidence(ROOT / f"live-{b['at']}.json", prev, b["recorded_ms"])
        inv, qty, ages, offset, paths = info
        check(inv["equity"] == b["equity"] and clock.latest(b["recorded_ms"]) == b["day"]
              and qty == b["quantities"] and ages == f["inventory_age"] and offset == b["offset"],
              "账户输入变化")
        paths += [ROOT / "market" / f"{k}-{b['day']}.json" for k in ("facts", "semi")]
        check(b["files"] == {p.relative_to(ROOT).as_posix(): digest(p) for p in paths},
              "收据缺少必需的源文件")
        for name in ["held", "pending"]:
            np.testing.assert_array_equal(np.array(inv[name][:11]) / b["equity"], f[name])
        result = allocate(
            b["inputs"], prev, f["held"], f["pending"], f["inventory_age"], b["equity"]
        )
        check(all(canonical(result[k]) == canonical(b[k]) for k in result), "复核差异")
        prev = b
        link = digest(path)
    return prev, link


def evidence(path, prev, recorded=None):
    now = rv.account.now() if recorded is None else recorded
    snap, p, act = rv.snapshot(path, now)
    day = snap["decisionDay"]
    end = snap["end"]
    a = read_json(act)
    check(not a["missing"] and 0 <= now - end < 900000, "活动缺口或快照失效")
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
        check(resolve()["strategy"] == reg.ID and not any(rv.BOOK.glob("*.json")), "切换或账本冲突")
        rv.snapshot(path, stamp)
        b["recorded_ms"] = stamp
        write_frozen(
            BOOK / f"{day}.json", dict(body=b, sha256=sha256(canonical(b)).hexdigest())
        )


def net(path, b):
    raw, p, _ = rv.snapshot(path, rv.account.now())
    check(raw["decisionDay"] == b["day"] and raw["end"] >= b["at"], "需当日接管后快照")
    legs = rv.guard.verified(raw, clock.times(b["day"])[2], rv.account.now())
    eq = D(raw["data"]["account:"]["actualEquity"])
    result = {}
    for i, s in enumerate(ASSETS[:7]):
        w = D(str(b["approval"]["core"][i]))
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
    current = rv.status()
    check(not current["independent_records"], "原版账本冲突")
    ok = bool(b and b["day"] == current["asof"] == current["upstream"])
    if not ok:
        check(args.action == "verify", "接管链未到当前日")
        print(json.dumps(dict(strategy=ID, complete=False, asof=current["asof"],
                              recorded=b["day"] if b else None, orders_enabled=False)))
        return
    print(
        json.dumps(
            dict(
                strategy=ID,
                day=b["day"],
                complete=True, orders_enabled=False, result=b["approval"],
                net=net(args.path, b) if args.action == "net" else None,
            ),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
