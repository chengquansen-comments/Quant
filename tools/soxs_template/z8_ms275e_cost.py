"""Local exchange cost audit. Only public contract info and signed GET requests."""
from decimal import Decimal as D
from pathlib import Path
import argparse
from .z8_ms275e_inputs import rv,reg,day_now,check,read_json,digest,write_frozen
from . import z3_shadow84 as market


def bind_cost(path):
    day = day_now()
    raw, p, ap = rv.snapshot(path, rv.account.now())
    act = read_json(ap)
    dst = rv.HOME/f"cost-{raw['end']}.json"
    if dst.exists():
        check(read_json(dst)['snapshot']==digest(p),"来源变化")
        return dst
    api = rv.guard.source
    client = api.snap.pm.ReadOnlyPM()
    client.offset = act["server_offset"]
    positions = api.synced_get(client, "/papi/v1/um/positionRisk")
    check(isinstance(positions,list), "仓位成本未核")
    current = {r["symbol"]:r for r in positions if D(r["positionAmt"])}
    actual = {r["symbol"]:r for r in raw["data"]["positionRisk:"]}
    check(set(current)==set(actual), "仓位已变化")
    costs = {}
    for s,t in current.items():
        check(t["positionSide"]=="BOTH" and D(t["positionAmt"])==D(actual[s]["positionAmt"])
              and t["updateTime"]==actual[s]["updateTime"] and D(t["entryPrice"])>0, "持仓发生变化")
        costs[s] = t["entryPrice"]
    market.proxy()
    specs={}
    for r in market.public("exchangeInfo")["symbols"]:
        s=r["symbol"]
        if s in rv.account.ASSETS[:11] and r["status"]=="TRADING" and r["marginAsset"]=="USDT" and "GTX" in r["timeInForce"]:
            f={k["filterType"]:k for k in r["filters"]}
            specs[s]=dict(tick=f["PRICE_FILTER"]["tickSize"],step=f["LOT_SIZE"]["stepSize"],
                          minimum=f["MIN_NOTIONAL"]["notional"],minimum_qty=f["LOT_SIZE"]["minQty"])
    check(set(actual)<=set(specs), "未核实持仓工具")
    rv.snapshot(path,rv.account.now())
    write_frozen(dst,dict(snapshot=digest(p),asof=raw["end"],entry=costs,specs=specs,
                          day=day,orders_enabled=False,checked=rv.account.now()))
    return dst


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("path",type=Path)
    print(bind_cost(ap.parse_args().path))
