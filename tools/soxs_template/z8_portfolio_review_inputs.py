"""Read-only workbench inputs. Never initializes or writes the official account journal."""
import argparse
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from datetime import date

import numpy as np
from tools.quant_research_slots import reserve
from . import z8_position_basis_export as source, z8_ms275e_handoff as h
from . import z8_ms275e_native_review as native
from . import z8_ms275e_preview as quote
from .z3_short_lots import TABLE, g

ID = "Z8.MS275E-flat-entry@0.1.0"
check = h.check


def native_controller(day):
    controller = h.shared(h.allocate, DAY=day, ID=ID)
    scope = SimpleNamespace(**dict(vars(h), allocate=controller))
    return h.shared(native.calculate, h=scope)


def empty_start(day, principal, row):
    """Only market inputs cross into this branch. No account or inherited permissions."""
    check(principal.is_finite() and principal > 0 and row["day"] == day, "起始资金或日期不符")
    check(len(row["mark_days"]) == 253 and len(row["signal"]["direction"]) == 64, "缺少独立预热")
    check("stock" not in row and "approval" not in row, "拒绝导入实盘库存或审批")
    stock = {k: [0.0] * 7 for k in ("qty", "price", "basis", "pnl", "high")}
    stock.update(returns=[], credit=[], down=[], transfer_limit=0.0)
    row["stock"] = stock
    out = native_controller(day)(row, None, np.zeros(11), np.zeros(11), [0.0] * 7, float(principal))
    check(out["approval"]["submission_approved"] is False, "禁止执行")
    check(not any(out["frame"]["held"]) and not any(out["frame"]["pending"]), "必须空仓起算")
    return out


def validated_settlements(source_path, expected_hash, frame, dates):
    import json

    data = source_path.read_bytes()
    check(sha256(data).hexdigest() == expected_hash, "回放文件摘要不符")
    run = json.loads(data)
    check(
        set(run)
        == {
            "id",
            "strategy",
            "registration",
            "cost",
            "initial",
            "requested",
            "seed",
            "effective",
            "prior",
            "warm_through",
            "periods",
            "day",
            "clock",
            "orders_enabled",
        },
        "只接收结算证据，不能输入终点权重、成品净值或外部调拨",
    )
    check(
        run["id"] == ID
        and run["strategy"] == frame["strategy"]
        and run["registration"] == frame["registration"]
        and run["cost"] == "main"
        and run["initial"] == "flat"
        and run["orders_enabled"] is False
        and run["day"] == frame["day"]
        and run["clock"] == h.clock.CLOCK,
        "版本、成本或时钟不符",
    )
    check(
        run["effective"] == dates[0]
        and run["prior"] == run["warm_through"] < run["requested"] <= dates[0]
        and [p["day"] for p in run["periods"]] == dates[1:],
        "预热或交易日缺口",
    )
    check(
        list(h.clock.model.x.PH.F.schedule(run["prior"], run["day"])) == [run["prior"], *dates],
        "缺失共同收盘",
    )
    return run


def settle(prev, capital, positions, item):
    """Revalue the simulation's remaining contracts. Never use broker account cash."""
    check(
        set(item)
        == {
            "day",
            "previous",
            "opening_usdt",
            "marks",
            "fills",
            "pending",
            "funding_pnl_usdt",
            "decision_sha256",
        },
        "结算字段不完整或包含外部资金",
    )
    day = item["day"]
    end = h.clock.times(day)[2]
    check(
        item["previous"] == prev["day"]
        and item["decision_sha256"] == prev["proof"]
        and D(item["opening_usdt"]) == capital
        and not any(prev["approval"]["third"]),
        "独立结算未匹配前一决策、三仓范围或本金",
    )
    tokens = h.ASSETS[:7]
    check(set(item["marks"]) == set(tokens) and set(item["pending"]) <= set(tokens), "工具集合不符")
    prices = [D(item["marks"][s]) for s in tokens]
    check(all(p.is_finite() and p > 0 for p in prices), "估值无效")
    prior = h.clock.times(prev["day"])[2]
    gross = sum(q * (v - old) for (q, _, old, _), v in zip(positions, prices, strict=True))
    fees = D(0)
    seen = set()
    fills = []
    for x in sorted(item["fills"], key=lambda r: (r["time"], r["id"])):
        check(
            set(x) == {"symbol", "time", "id", "side", "qty", "price", "commission"}
            and x["symbol"] in tokens
            and x["side"] in ("BUY", "SELL")
            and prior < x["time"] <= end,
            "成交早于决策或区间不符",
        )
        key = x["symbol"], x["id"]
        check(key not in seen, "重复成交")
        seen.add(key)
        i = tokens.index(x["symbol"])
        old, basis, mark, age = positions[i]
        mass, price, fee = map(D, (x["qty"], x["price"], x["commission"]))
        check(mass > 0 and price > 0 and fee >= 0, "成交量、价格或费用无效")
        dq = mass if x["side"] == "BUY" else -mass
        after = old + dq
        check(old * after >= 0 and after * D(str(h.SIGN[i])) >= 0, "不支持穿仓或未核实换向")
        if abs(after) > abs(old):
            check(prev["approval"]["core"][i] * float(dq) > 0, "前期没有同向开仓许可")
            basis = (abs(old) * basis + mass * price) / abs(after)
            age = age * abs(old) / abs(after)
        elif not after:
            basis = age = D(0)
        positions[i] = (after, basis, mark, age)
        gross += dq * (prices[i] - price)
        fees += fee
        fills.append(dict(x, commissionAsset="USDT"))
    funding = D(item["funding_pnl_usdt"])
    check(funding.is_finite(), "资金费无效")
    net = capital + gross - fees + funding
    check(net > 0 and net.is_finite(), "独立权益耗尽")
    rows = []
    entry = {}
    held = np.zeros(11)
    pending = np.zeros(11)
    ages = []
    for i, s in enumerate(tokens):
        q, basis, _, age = positions[i]
        age = age + 1 if q else D(0)
        positions[i] = q, basis, prices[i], age
        ages.append(float(age))
        held[i] = float(q * prices[i] / net)
        rem = D(item["pending"].get(s, "0"))
        check(rem.is_finite() and rem >= 0, "未平义务无效")
        pending[i] = float(rem / net)
        if q:
            rows.append(dict(symbol=s, markPrice=str(prices[i]), positionAmt=str(q)))
            entry[s] = str(basis)
    raw = {"data": {"account:": {"actualEquity": str(net)}, "positionRisk:": rows}}
    stock = h.stock(raw, prev, dict(fills=fills), dict(entry=entry))
    period = dict(
        day=day,
        previous=prev["day"],
        opening_usdt=format(capital, "f"),
        gross_pnl_usdt=format(gross, "f"),
        costs_usdt=format(fees, "f"),
        funding_pnl_usdt=format(funding, "f"),
    )
    return net, stock, held, pending, ages, period


def decision(out, row, capital, previous):
    digest = sha256(
        h.canonical(
            dict(
                version=ID,
                opening=format(capital, "f"),
                day=row["day"],
                prior=previous,
                market=row["upstream"],
                approval=out["approval"],
            )
        )
    ).hexdigest()
    return dict(
        out,
        inputs=row,
        proof=digest,
        day=row["day"],
        equity=float(capital),
        strategy=ID,
        at=h.clock.times(row["day"])[2],
        offset=0,
    )


def path_for(frame, requested, seed, file=None, expected_hash=None):
    end = frame["day"]
    check(date.fromisoformat(requested) <= date.fromisoformat(end), "入市日期尚无有效共同收盘")
    dates = list(h.clock.model.x.PH.F.schedule(requested, end))
    check(dates and dates[-1] == end, "无有效共同收盘")
    day = dates[0]
    evidence = None
    if len(dates) > 1:
        check(file is not None and expected_hash, "该起点需要同版空仓入市逐日结算证据，不能用历史净值缩放")
        evidence = validated_settlements(file, expected_hash, frame, dates)
        check(evidence["requested"] == requested and D(evidence["seed"]) == D(seed), "独立回放起点不符")
    elif file is not None or expected_hash:
        raise ValueError("零期入市不需要外部结算")
    row = h.sources(day)
    check(
        row["prior"] < requested <= day and row["mark_days"][-2:] == [row["prior"], day], "预热起点不符"
    )
    cash = D(seed)
    out = empty_start(day, cash, row)
    check(out["approval"]["strategy"] == h.reg.ID and out["approval"]["day"] == day, "起始审批不符")
    book = decision(out, row, cash, None)
    periods = []
    if evidence is not None:
        check(evidence["prior"] == row["prior"], "起始衔接不符")
        positions = [(D(0), D(0), D(0), D(0)) for _ in h.ASSETS[:7]]
        for item in evidence["periods"]:
            cash, stock, held, pending, ages, period = settle(book, cash, positions, item)
            current = h.sources(item["day"])
            check("stock" not in current and current["prior"] == book["day"], "独立市场输入不符")
            current["stock"] = stock
            out = native_controller(day)(current, book, held, pending, ages, float(cash))
            book = decision(out, current, cash, book["proof"])
            periods.append(period)
    a = book["approval"]
    weights = {
        s: format(D(str(v)), "f") for s, v in zip(h.ASSETS, a["core"] + a["third"], strict=True)
    }
    active = {x["symbol"] for x in frame["legs"]}
    check(
        all(D(w).is_finite() and (s in active or D(w) == 0) for s, w in weights.items()),
        "新增标的缺少当期规格或标记价",
    )
    return dict(
        strategy=frame["strategy"],
        registration=frame["registration"],
        cost="main",
        initial="flat",
        requested=requested,
        seed=seed,
        effective=day,
        prior=row["prior"],
        warm_through=row["prior"],
        proof=book["proof"],
        periods=periods,
        weights={s: weights[s] for s in active},
    )


def risk_specs(frame, meta, prices):
    limits = {}
    for row in frame["legs"]:
        s = row["symbol"]
        check(s in h.ASSETS[:7], "第三仓未开放，需独立核对")
        i = h.ASSETS.index(s)
        item = meta["specs"][s]
        tiers = np.array(TABLE[i]).T
        check(tiers.ndim == 2 and tiers.shape[1] == 3 and np.isfinite(tiers).all(), "风险分档缺失")
        # No leverage credit pending an instrument-specific margin snapshot.
        spec = dict(
            shock=float(g.SEVERE[i]),
            tiers=tiers.tolist(),
            initial_rate=1.0,
            minimum=item["minimum"],
            minimum_qty=item["minimum_qty"],
        )
        q = prices.get(s, {})
        if q.get("maker") and q.get("book"):
            check(q["side"] in ("BUY", "SELL") and D(q["mark"]) == D(row["mark"]), "价格快照不符")
            spec.update(limit=q["maker"], quote_side=q["side"], book_ms=q["book"]["time"])
        limits[s] = spec
    return limits


def prepare(snapshot, entries, curve=None):
    frame = source.position_frame(snapshot, curve)
    paths = [path_for(frame, *args) for args in entries]
    raw, _, _ = h.rv.snapshot(snapshot, h.rv.account.now())
    inventory = h.rv.guard.verified(raw, h.clock.times(frame["day"])[2], h.rv.account.now())
    q = quote.preview(snapshot)
    check(
        q["receipt"] == frame["receipt"]
        and q["snapshot"] == h.digest(snapshot)
        and q["at"] == frame["as_of_ms"]
        and not q["orders_enabled"],
        "报价与账户来源不符",
    )
    prices = {r["symbol"]: r for r in q["quotes"]}
    cost = h.read_json(h.ROOT / f"cost-{frame['as_of_ms']}.json")
    frame["review"] = dict(paths=paths, limits=risk_specs(frame, cost, prices))
    for s, limits in frame["review"]["limits"].items():
        limits["pending_open_usdt"] = format(inventory[s].pending_value, "f")
    return frame


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="只读同步组合检阅输入，不调用交易接口")
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--start")
    parser.add_argument("--initial")
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--replay-sha256")
    args = parser.parse_args()
    check(
        bool(args.start) == bool(args.initial)
        and bool(args.replay) == bool(args.replay_sha256)
        and (not args.replay or args.start),
        "日期、本金和路径摘要不成对",
    )
    entries = [(args.start, args.initial, args.replay, args.replay_sha256)] if args.start else []
    with reserve(maximum=1, startup_mib=600, per_process_mib=650):
        print(source.publish(args.snapshot, builder=lambda p, _: prepare(p, entries)))
