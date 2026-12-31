"""Rebuild inventory age for a checked MS157T snapshot, with no order interface."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal as D
from pathlib import Path
from . import z8_ms157t_official as reg, z8_ms157t_review as rv


def from_flat(events, amount, cuts):
    check = reg.check
    age = 0.0
    qty = D(0)
    check(events and len(set(e[1] for e in events)) == len(events), "重复成交或空记录")
    for stamp, ident, mass in reversed(events):
        check(stamp >= cuts[0], "仓龄超出已核对窗口")
        delta = D(mass)
        nxt = qty + delta
        check(nxt != 0 and qty * nxt >= 0, "持仓方向需要另核")
        if abs(nxt) > abs(qty):
            age = (
                float(abs(qty)) * age + float(abs(delta)) * sum(y > stamp for y in cuts)
            ) / float(abs(nxt))
        qty = nxt
    check(qty == D(amount), "成交数量不符")
    return dict(age=age, qty=str(qty), events=events)


def trace(path):
    reg.identity()
    raw, p, f = rv.snapshot(path, rv.account.now())
    api = rv.guard.source
    client = api.snap.pm.ReadOnlyPM()
    t = rv.account.now()
    client.offset = (
        api.synced_get(client, "/api/v3/time")["serverTime"]
        - (rv.account.now() + t) // 2
    )
    reg.check(abs(client.offset) < 30000, "交易所时钟未核实")
    day = raw["decisionDay"]
    cal = rv.clock.model.x.PH.F.schedule("2026-06-01", day)
    cuts = [rv.clock.times(d)[2] for d in cal]

    def audit(row):
        sym = row["symbol"]
        qty = D(row["positionAmt"])
        end = raw["end"] + client.offset
        events = []
        for _ in range(28):
            start = end - 6 * 86400000
            data = api.synced_get(
                client,
                "/papi/v1/um/userTrades",
                dict(symbol=sym, startTime=start, endTime=end, limit=500),
            )
            reg.check(isinstance(data, list) and len(data) < 500, "成交记录需分页")
            for line in sorted(data, key=lambda x: (x["time"], x["id"]), reverse=True):
                delta = D(line["qty"]) * (1 if line["side"] == "BUY" else -1)
                reg.check(
                    line["positionSide"] == "BOTH"
                    and line["symbol"] == sym
                    and line["side"] in ("BUY", "SELL"),
                    "方向不符",
                )
                events.append((line["time"], line["id"], str(delta)))
                old = qty - delta
                if not old:
                    return sym, from_flat(events, row["positionAmt"], cuts)
                reg.check(old * qty > 0, "存在穿越零持仓交易，需另核")
                qty = old
            end = start - 1
        raise ValueError("缺空仓锚")

    with ThreadPoolExecutor(3) as pool:
        data = dict(pool.map(audit, raw["data"]["positionRisk:"]))
    rv.snapshot(path, rv.account.now())
    reg.write_frozen(
        rv.HOME / f"fills-from-flat-{raw['end']}.json",
        dict(strategy=reg.ID, snapshot=reg.digest(p), rows=data),
    )
    return {s: (v["age"], len(v["events"])) for s, v in data.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    print(trace(parser.parse_args().path))
