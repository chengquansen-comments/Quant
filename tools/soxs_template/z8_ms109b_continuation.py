"""Read-only MS109b continuation. Real exchange inventory, no trading or retrospective adoption."""
import argparse, json, inspect
from hashlib import sha256
from decimal import Decimal as D
from pathlib import Path
from datetime import date, timedelta
import numpy as np
from . import z8_ms109b_takeover as first, z8_ms109b_continuation_market as market
from . import (
    z8_ms109b_review as rev,
    z8_core_order_review as guard,
    z8_ms109b_inventory as inv,
)
from . import z8_jf_paper as paper, z8_msz_capital as cap, z3_dual_bridge as br
from .z8_jlr96_official import (
    read_json,
    digest,
    write_frozen,
    check,
    canonical,
    catalog_lock,
)
from .z8_jx43_guard import live_room

ID = "Z8.MS109b-continuation@0.1.0"
BOOK = first.DEST / "continuation-v1"
SYMS = rev.ASSETS
clock = rev.clock
source = first.ROOT


def market_request(day, prior):
    sig = read_json(source / f"signals-{day}.json")
    upstream = clock.HOME / f"{day}.json"
    ref = read_json(upstream)
    check(
        ref["inputs"]["main"]["previous"] == prior
        and sig["strategy"] == first.reg.ID
        and sig["source"] == digest(upstream)
        and sig["day"] == day
        and sig["history_max_error"] == 0
        and sig["history_rows"] == 1301,
        "信号来源或前缀错误",
    )
    video = market.inputs(day)
    check(
        video["strategy"] == first.ID and video["source"] == sig["source"], "SV44来源错误"
    )
    old, cur = sig["crypto"]
    check(old["day"] == prior and cur["day"] == day, "日线不连续")
    _, votes, shares = paper.votes("main", ["2026-12-24", prior, day])
    frame = ref["inputs"]["main"]
    np.testing.assert_allclose(frame["share"], shares[-1])
    # Rebuild the actual overlay funding clock, never apply the upper envelope as a goal.
    src = inspect.getsource(br.run)
    src = (
        src[: src.index("    pending=")]
        + src[src.index("    table=") : src.index("        M=np.array")]
        + """
        if cost=='main':return pair['v7_orders'],u[x.r.closes(LAST)]*b[x.r.closes(LAST)]
"""
    )
    out = br.OUT.with_name(
        "z3-dual-inputs_"
        + (date.fromisoformat(day) + timedelta(days=1)).strftime("%Y%m%d")
    )
    ns = dict(vars(br), LAST=day, OUT=out)
    exec(src, ns)
    funding, mult = ns["run"]()
    check(
        funding[-1]["target"] == 1
        and funding[-1]["timestamp"] <= clock.times(first.DAY)[2],
        "半导体资金事件须重核",
    )
    np.testing.assert_allclose(
        frame["protected"],
        [read_json(out / "main.json")["goals"][day][k] * mult for k in SYMS[:4]],
        atol=1e-10,
    )
    scale = cur["scales"]
    crypto = np.array(cur["raw"]) * np.r_[scale[0], np.repeat(min(scale[1:]), 3)] * mult
    expo = np.array(video["main"]["exposure"])
    reflegs = np.asarray(frame["position"])[4:, 4:].sum(axis=0)
    check(not ((abs(expo) > 1e-10) & (abs(reflegs) < 1e-11)).any(), "新增半导体工具需独立复核上游许可")
    semi = (
        expo
        * shares[-1, 1]
        * 1.05
        * np.asarray(ref["outputs"]["main"]["permitted"][4:])
    )
    core = np.r_[crypto, semi] * 1.075
    scores = sig["third"]["scores"]
    slot = int(np.argmax(scores)) if max(scores) > 0 else -1
    check(
        sig["third"]["month"][:7] == day[:7]
        and sig["third"]["slot"]
        == (["LLY", "GLD", "SLV", "BNO"][slot] if slot >= 0 else "CASH"),
        "月选未更新",
    )
    return dict(
        request=core.tolist(),
        brake=video["main"]["brake"],
        votes=votes[-1, ::2].tolist(),
        shares=shares[-1].tolist(),
        slot=slot,
        day=day,
        prior=prior,
        source=sig["source"],
        mult=float(mult),
    )


def advance(prev, row, held, pend, ages, eq):
    state = prev["continuation"]
    check(
        prev["approval"]["day"] == row["prior"]
        and rev.account.jf.legacy.following(row["prior"]) == row["day"],
        "跳日或重复",
    )
    core = np.asarray(row["request"], float)
    check(np.isfinite(core).all() and (core * rev.SIGN >= 0).all() and eq > 0, "方向错误")
    check(not np.any(pend[7:]) and sum(held[7:]) == 0, "第三仓未退义务需逐项核对")
    check(
        np.isfinite(held).all()
        and np.isfinite(pend).all()
        and np.all(pend >= 0)
        and np.all(held[:7] * rev.SIGN >= 0)
        and -1 <= row["slot"] < 4,
        "账户方向或月选异常",
    )
    carry = held[:7].copy()
    carry[4:] = np.asarray(state["next_v7"])
    window, need = cap.demand(
        cap.Window(*map(np.array, state["window"])), core, held[:7], pend[:7], 3
    )
    risk = rev.risk_fn(eq)
    envelope = np.maximum(abs(held[:7]), abs(carry)) + pend[:7]
    room = live_room(envelope * rev.SIGN, 1.0, core, 0.5)
    ramp = min(0.5, room, state["ramp"] + (0.025 if state["ramp"] <= 1e-10 else 0.05))
    want, refund = cap.request(row["slot"], ramp, held[7:], need)
    peak = np.maximum(abs(core), np.maximum(abs(held[:7]), abs(carry))) + pend[:7]
    space = max(0.0, (0.8 - risk(peak, 0.0)) / (0.45 + 1.05 * 0.15 * 0.55 + 0.01))
    third = want * min(
        1.0,
        space / max(1.0e-12, sum(want)),
        (0.025 if state["last"] <= 1e-10 else 0.05) / max(1.0e-12, sum(want)),
    )
    passive = max(0.0, ramp - sum(third))
    if refund > 0:
        passive = max(min(0.025, passive), passive - refund)
    reserve = float(sum(third) + passive)
    vote = np.array(row["votes"])
    check(vote.shape == (2,) and np.all((vote >= 0) & (vote <= 1)), "票数异常")
    frac = np.mean((vote > 0.5) + 0.5 * (vote == 0.5))
    desired = np.ones(2)
    if room <= 1.0e-10:
        desired += 0.15 * np.array([frac, 1 - frac])
    gross = (1 - reserve) * np.array([sum(abs(core[:4])), sum(abs(core[4:]))])
    boost, _ = cap.paced(
        gross, np.array(state["granted"]), np.array(state["prevnom"]), desired
    )
    if np.any(boost > 1):
        for factor in (1.0, 0.75, 0.5, 0.25, 0.0):
            trial = 1 + (boost - 1) * factor
            if (
                live_room(
                    envelope * rev.SIGN,
                    1 - reserve,
                    core * np.repeat(trial, [4, 3]),
                    0.5,
                )
                > 0
                or factor == 0
            ):
                break
        boost = trial
    raw = core * (1 - reserve) * np.repeat(boost, [4, 3])
    frame = dict(
        day=row["day"],
        held=held.tolist(),
        pending=pend.tolist(),
        inventory_age=ages,
        prior_core=carry.tolist(),
        pre_age_core=raw.tolist(),
        boost=boost.tolist(),
        reserve=reserve,
        third_limit=min(reserve, ramp),
        third=third.tolist(),
        brake=row["brake"],
    )
    # Old inventory stays charged. Only the actual third allocation is the approval ceiling.
    result = rev.close(frame, state, eq)
    pressure = risk(np.maximum(envelope, np.abs(result["core"])), sum(third))
    check(
        pressure <= 0.8
        and result["pressure_after"] <= 0.975
        and not result["submission_approved"],
        "风险审批需要复核",
    )
    return dict(
        frame=frame,
        approval=result,
        inventory_pressure=risk(held[:7], 0.0),
        buy_first_pressure=float(pressure),
        continuation=dict(
            window=[z.tolist() for z in window],
            granted=(boost - 1).tolist(),
            prevnom=(gross * (boost - 1)).tolist(),
            ramp=float(ramp),
            slot=row["slot"],
            last=float(sum(third)),
            **result["state"],
        ),
        claim=need,
    )


def receipts():
    prev = first.run()
    link = digest(first.RECEIPT)
    for path in sorted(BOOK.glob("????-??-??.json")):
        item = read_json(path)
        body = item["body"]
        check(
            item["sha256"] == sha256(canonical(body)).hexdigest()
            and body["strategy"] == ID
            and body["parent"] == link
            and body["approval"]["day"] == path.stem
            and rev.account.jf.legacy.following(prev["approval"]["day"]) == path.stem,
            "收据断链",
        )
        for name, h in body["files"].items():
            check(digest(source / name) == h, "历史资料变化")
        check(digest(clock.HOME / path.name) == body["request"]["source"], "时钟摘要不符")
        check(
            digest(first.DEST / "market" / path.name) == body["market_hash"], "半导体输入变化"
        )
        check(
            body["previous"] == prev["approval"] and not body["orders_enabled"],
            "上一期或交易权限错误",
        )
        frame = body["frame"]
        again = advance(
            prev,
            body["request"],
            np.array(frame["held"]),
            np.array(frame["pending"]),
            frame["inventory_age"],
            body["equity"],
        )
        check(all(canonical(again[k]) == canonical(body[k]) for k in again), "审批复算差异")
        prev, link = body, digest(path)
    return prev, link


def check_fills(activity):
    for o in activity["orders"]:
        fills = [
            f
            for f in activity["fills"]
            if f["symbol"] == o["symbol"] and f["orderId"] == o["orderId"]
        ]
        check(
            sum(D(f["qty"]) for f in fills) == D(o["executedQty"])
            and abs(sum(D(f["quoteQty"]) for f in fills) - D(o["cumQuote"]))
            <= D(".00001"),
            "逐笔成交金额或数量不符",
        )
    check(
        all(
            any(
                f["orderId"] == o["orderId"] and f["symbol"] == o["symbol"]
                for o in activity["orders"]
            )
            for f in activity["fills"]
        ),
        "成交无原单",
    )


def append(path):
    check(__debug__, "断言未启用")
    gate = first.reg.verify()
    check(
        gate["independent_records"] == 0 and gate["asof"] == gate["upstream"],
        "正式链或时钟已改变",
    )
    prev, link = receipts()
    day = gate["asof"]
    prior = prev["approval"]["day"]
    check(rev.account.jf.legacy.following(prior) == day, "只可追加相邻共同日")
    row = market_request(day, prior)
    checked, raw = guard.review("MS109b", path, with_raw=True)
    end = raw["end"]
    act = source / f"activity-{end}.json"
    history = source / f"verified-since-flat-{end}.json"
    a = read_json(act)
    h = read_json(history)
    check(
        a["prior"] == prior and a["day"] == day and h["snapshot"] == path.name,
        "活动或仓龄不匹配",
    )
    check_fills(a)
    acct = rev.account.inventory(raw)
    eq = acct["equity"]
    check(not any(acct["held"][11:] + acct["pending"][11:]), "外部仓位需单核")
    inv0 = inv.reconcile(raw, h["positions"], day)
    check(set(inv0) == {x["symbol"] for x in raw["data"]["positionRisk:"]}, "持仓未溯源")
    ages = [inv0[s]["age"] if s in inv0 else 0.0 for s in SYMS[:7]]
    before = prev["inventory"]
    for s in SYMS[:7]:
        changes = sum(
            D(f["qty"]) * (1 if f["side"] == "BUY" else -1)
            for f in a["fills"]
            if f["symbol"] == s and f["time"] > prev["at"]
        )
        check(
            D(before.get(s, {}).get("quantity", "0")) + changes
            == checked[s].signed_position,
            "实仓与上期成交不连续",
        )
    result = advance(
        prev,
        row,
        np.array(acct["held"][:11]) / eq,
        np.array(acct["pending"][:11]) / eq,
        ages,
        eq,
    )
    files = {
        f.name: digest(f)
        for f in (
            path,
            act,
            history,
            source / f"signals-{day}.json",
            source / f"direction-{day}.json",
        )
    }
    body = dict(
        strategy=ID,
        parent=link,
        request=row,
        inventory=inv0,
        at=end,
        files=files,
        equity=eq,
        market_hash=digest(first.DEST / "market" / f"{day}.json"),
        previous=prev["approval"],
        orders_enabled=False,
        **result,
    )
    BOOK.mkdir(exist_ok=True, parents=True)
    with catalog_lock(BOOK):
        check(
            not (BOOK / f"{day}.json").exists()
            and 0 <= rev.account.now() - end < 900000
            and clock.latest(rev.account.now()) == day,
            "重复、快照过期或跨日",
        )
        guard.review("MS109b", path)
        write_frozen(
            BOOK / f"{day}.json",
            dict(body=body, sha256=sha256(canonical(body)).hexdigest()),
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["append", "verify"])
    parser.add_argument("path", nargs="?", type=Path)
    args = parser.parse_args()
    if args.action == "append":
        append(args.path)
    b, _ = receipts()
    check(
        b["strategy"] == ID and b["approval"]["day"] == clock.latest(rev.account.now()),
        "缺少当期独立续账",
    )
    print(json.dumps(b["approval"], ensure_ascii=False))


if __name__ == "__main__":
    main()
