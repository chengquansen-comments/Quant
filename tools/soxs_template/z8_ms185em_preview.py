"""Read-only reduction preview. No order client or automation hooks."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal as D
from pathlib import Path
import argparse
import json
import requests

from . import z8_ms185em_handoff as h, z3_shadow84 as market
from .z8_ms185em_inputs import selected


def depth(symbol, tick, offset):
    for _ in range(4):
        try:
            stamp = market.now()
            res = requests.get("https://fapi.binance.com/fapi/v1/depth",
                               params={"symbol": symbol, "limit": 5, "_": stamp}, timeout=4)
            res.raise_for_status()
            book = res.json()
            seen = market.now() + offset
            bid, ask = D(book["bids"][0][0]), D(book["asks"][0][0])
            when = min(int(book["T"]), int(book["E"]))
            if (0 < bid < ask and bid % tick == ask % tick == 0
                    and 0 <= seen - when <= 2000 and seen >= int(book["E"])):
                return dict(bid=str(bid), ask=str(ask), seen=seen, timestamp=when)
        except (requests.RequestException, KeyError, IndexError, ValueError, ArithmeticError):
            continue
    return None


def preview(path):
    day = selected()
    b, link = h.receipts()
    h.check(b and b["day"] == day and not any(h.rv.BOOK.glob("*.json")),
            "缺当前独立接管收据或存在其他账本")
    h.check(not any(b["approval"]["third"]), "第三仓调整需另核")
    net = h.net(path, b)
    raw, p, _ = h.rv.snapshot(path, h.rv.account.now())
    legs = h.rv.guard.verified(raw, h.clock.times(day)[2], h.rv.account.now())
    equity = D(raw["data"]["account:"]["actualEquity"])
    market.proxy()
    specs = {s["symbol"]: {v["filterType"]: v for v in s["filters"]}
             for s in market.public("exchangeInfo")["symbols"]
             if s["status"] == "TRADING" and s["marginAsset"] == "USDT"
             and "GTX" in s["timeInForce"]
             and s["contractType"] in ("PERPETUAL", "TRADIFI_PERPETUAL")}
    current = market.now()
    def prepare(pair):
        i, sym = pair
        w = D(str(b["approval"]["core"][i]))
        pos = legs[sym].signed_position
        delta = D(net[sym])
        if not delta:
            return None
        h.check(delta * pos < 0 and abs(delta) <= abs(pos), "仅预览减仓")
        filters = specs[sym]
        step = D(filters["LOT_SIZE"]["stepSize"])
        tick = D(filters["PRICE_FILTER"]["tickSize"])
        mark = D(str(raw["marks"][sym][0]))
        h.check(legs[sym].need(equity * w / mark, step) == delta
                and abs(delta) >= D(filters["LOT_SIZE"]["minQty"])
                and abs(delta) <= D(filters["LOT_SIZE"]["maxQty"]), "数量或步长变化")
        order = dict(symbol=sym, side="BUY" if delta > 0 else "SELL", quantity=str(abs(delta)),
                     signal_date=day, reduce_only=True)
        result = market.q.advise(order, current, specs)
        return dict(**order, mark=str(mark), tick=str(tick), step=str(step), target=str(w * equity),
                    position=str(pos), after=str(pos + delta), delta=str(delta),
                    base_limit=result.get("planned_limit"), advisory=result["status"],
                    opening=result.get("opening_plan", {}).get("reference_limit"),
                    expires=result.get("expires"))

    with ThreadPoolExecutor(4) as pool:
        rows = list(filter(None, pool.map(prepare, enumerate(h.ASSETS[:7]))))
    offset = market.clock_offset()

    def quote(row):
        book = depth(row["symbol"], D(row["tick"]), offset)
        if book is None:
            return dict(row, book=None, maker=None, notional=None)
        edge = D(book["bid"] if row["side"] == "BUY" else book["ask"])
        base = D(row["base_limit"]) if row["base_limit"] else None
        # The missed scheduled quote is historical. No reprice or order is sent.
        price = None if base is None else (
            min(base, edge) if row["side"] == "BUY" else max(base, edge))
        amount = D(row["quantity"])
        return dict(row, book=book, edge=str(edge), edge_amount=str(amount * edge),
                    maker=str(price) if price else None, notional=str(price * amount) if price else None)

    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(quote, rows))
    h.rv.snapshot(p, h.rv.account.now())
    h.check(h.resolve()["strategy"] == h.reg.ID, "检阅过程中版本变化")
    result = dict(strategy=h.ID, day=day, snapshot=h.digest(p), receipt=link, at=raw["end"],
                  equity=str(equity), orders_enabled=False, scheduled_order=False,
                  preview_only=True, quotes=rows)
    h.write_frozen(h.BOOK / f"reference-{market.now()}.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    print(json.dumps(preview(parser.parse_args().path), ensure_ascii=False))
