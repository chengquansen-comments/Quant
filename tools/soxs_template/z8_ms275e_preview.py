"""MS275E isolated Maker preview. Reads only. No order creation or changes."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal as D
from pathlib import Path
import argparse
import json

from . import z8_ms275e_handoff as h, z3_shadow84 as market, z3_execution_v18 as ref
from .z8_ms185em_preview import depth
from .z8_official_review import verify
from .manual_crypto_expiry import crypto_expiry


def preview_expiry(sleeve, proposed_ms, model_expiry):
    if sleeve == "crypto":
        return crypto_expiry(proposed_ms).isoformat(timespec="minutes")
    return model_expiry


def preview(path):
    status=verify()
    h.check(status["strategy"]==h.reg.ID and status["receipts_current"], "未核实本版账户衔接")
    b,checksum=h.receipts()
    h.check(checksum==status["account_ledger"]["checksum"] and b["approval"]["submission_approved"] is False,
            "检阅版本或权限不符")
    day=b["day"]
    qty=h.net(path,b)
    raw,p,_=h.rv.snapshot(path,h.rv.account.now())
    cost=h.read_json(h.ROOT/f"cost-{raw['end']}.json")
    legs=h.rv.guard.verified(raw,h.clock.times(day)[2],h.rv.account.now())
    eq=D(raw["data"]["account:"]["actualEquity"])
    prior=b["initial_at_adoption"]
    if prior is not None:
        prev=prior["intention"]
    else:
        old=h.BOOK/(b["inputs"]["prior"]+".json")
        h.check(h.digest(old)==b["parent"],"缺独立相邻状态")
        prev=h.read_json(old)["body"]["approval"]["core"]
    targets=dict(weights=b["approval"]["core"],prior=prev)
    market.proxy()
    proposed_ms=market.now()
    specs={s["symbol"]:{f["filterType"]:f for f in s["filters"]}for s in market.public("exchangeInfo")["symbols"]
           if s["status"]=="TRADING" and s["marginAsset"]=="USDT" and "GTX" in s["timeInForce"]}
    def prepare(i):
        s=h.ASSETS[i];q=D(qty[s])
        if not q:return None
        pos=legs[s].signed_position
        lot=specs[s]["LOT_SIZE"];tick=specs[s]["PRICE_FILTER"]["tickSize"]
        h.check(D(lot["stepSize"])==D(cost["specs"][s]["step"]) and D(tick)==D(cost["specs"][s]["tick"])
                and abs(q)%D(lot["stepSize"])==0 and abs(q)<=D(lot["maxQty"]), "合约精度已变")
        side="BUY" if q>0 else "SELL"
        order=dict(symbol=s,quantity=str(abs(q)),side=side,signal_date=day,
                   reduce_only=q*pos<0,position_quantity=str(pos))
        base=market.q.advise(order,proposed_ms,specs)
        category,rate=market.grade(s,side,order["reduce_only"],targets)
        out=dict(**order,mark=str(raw["marks"][s][0]),tick=tick,lot=lot["stepSize"],rate=str(rate),
                 target=str(D(str(targets["weights"][i]))*eq),
                 after=str(pos+(legs[s].opening-legs[s].reducing)*legs[s].direction+q),
                 model_expires=base.get("expires"),advisory=base["status"],
                 expires=preview_expiry(base["sleeve"],proposed_ms,base.get("expires"))
                         if base.get("planned_limit") else None)
        if not base.get("planned_limit") or "低于" in base["status"]:return out
        if i<4 and side=="BUY":
            category={"first":"首次建仓","raise":"主动加仓","drift":"漂移补仓"}[b["approval"]["crypto_buy_class"][i]]
        ctx=dict(category=category,minimum=specs[s].get("MIN_NOTIONAL",{}).get("notional","0"))
        if category=="首次建仓":
            distance=min(D(".02"),max(D(".001"),D(str(base["three_session_volatility"]))*D(".30")))
            ctx["slow_limit"]=str(market.q.limit_for(side,D(base["anchor"]),D(tick),distance))
        return dict(out,limit=base["planned_limit"],context=ctx)
    with ThreadPoolExecutor(3) as pool:
        rows=list(filter(None,pool.map(prepare,range(7))))
    offset=market.clock_offset() if rows else 0
    def quote(o):
        if not o.get("limit"):return o
        d=depth(o["symbol"],D(o["tick"]),offset)
        if not d:return dict(o,book_valid=False)
        book=dict(symbol=o["symbol"],bidPrice=d["bid"],askPrice=d["ask"],time=d["timestamp"])
        pair=market.pair(o,book,d["seen"])
        value=h.rv.account.apply345(dict(pair,**ref.price(pair,o["context"])),targets)
        return dict(o,book=book,maker=value["j01"],usdt=value["j01_usdt"])
    with ThreadPoolExecutor(4) as pool:rows=list(pool.map(quote,rows))
    h.rv.snapshot(path,h.rv.account.now())
    h.rv.selected()
    result=dict(strategy=h.ID,day=day,snapshot=h.digest(p),at=raw["end"],equity=str(eq),
                net=qty,receipt=checksum,quotes=rows,preview_only=True,orders_enabled=False)
    h.write_frozen(h.BOOK/f"reference-{market.now()}.json",result)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("path",type=Path)
    print(json.dumps(preview(parser.parse_args().path),ensure_ascii=False))
