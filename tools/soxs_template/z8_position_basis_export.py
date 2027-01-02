"""Publish a user-bound, read-only position sizing projection to local QuantSaaS.

No keys, transaction history, or broker order IDs enter the projection. No order,
transfer, registry write or strategy-state mutation is supported.
"""
import argparse
from decimal import Decimal as D
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from . import z8_ms275e_handoff as h
from .z8_official_review import verify

VERSION = "position-basis@1.0.0"
DEST = h.ROOT.parent / "position-basis"
PROFILE = Path("config.agent.binance.yaml")


def net_curve(day, registration, previous, verified=None):
    # The current close is a valid zero-period starting point even when the
    # preceding path is unavailable. No return before this point is assumed.
    if verified is None:
        return [dict(day=day, previous=previous, nav="1")]
    h.check(verified["strategy"] == h.reg.ID and verified["registration"] == registration
            and verified["cost"] == "main" and verified["clock"] == h.clock.CLOCK
            and verified["type"] == "strategy_net_unit_value"
            and verified["flow_neutral"] is True and verified["net_of_costs"] is True,
            "仅允许同版本、同成本的独立策略单位净值")
    rows = verified["closes"]
    h.check(0 < len(rows) <= 20000 and rows[-1]["day"] == day,
            "策略净值未覆盖最新共同日")
    prior = rows[0]["previous"]
    cal = list(h.clock.model.x.PH.F.schedule(prior, day))
    h.check([prior] + [r["day"] for r in rows] == cal, "净值缺少共同收盘或含重复日期")
    for row in rows:
        h.check(set(row) == {"day", "previous", "nav"} and row["previous"] == prior
                and isinstance(row["nav"], str) and D(row["nav"]).is_finite()
                and D(row["nav"]) > 0, "净值错误或前态不连续")
        prior = row["day"]
    return rows


def position_frame(path, curve=None):
    status = verify()
    h.check(status["strategy"] == h.reg.ID and status["receipts_current"]
            and status["orders_enabled"] is False, "当前版本或独立收据未核实")
    current, receipt = h.receipts()
    h.check(current and receipt == status["account_ledger"]["checksum"], "检阅期间收据变化")
    day = current["day"]
    raw, snap, _ = h.rv.snapshot(path, h.rv.account.now())
    h.check(raw["decisionDay"] == day and raw["end"] >= current["at"], "实仓与收盘不符")
    legs = h.rv.guard.verified(raw, h.clock.times(day)[2], h.rv.account.now())
    cost = h.read_json(h.rv.local(h.ROOT / f"cost-{raw['end']}.json"))
    h.check(cost["snapshot"] == h.digest(snap), "合约规格与实仓不符")
    h.check(all(not v.signed_position and not v.orders for s, v in legs.items()
                if s not in h.ASSETS), "未归属账户义务")
    approval = current["approval"]
    weights = approval["core"] + approval["third"]
    output = []
    for symbol, w in zip(h.ASSETS, weights, strict=True):
        leg = legs[symbol]
        if not w and not leg.signed_position and not leg.orders:
            continue
        h.check(symbol in raw["marks"] and symbol in cost["specs"], "缺少合约标记价或步长")
        h.check(not (leg.opening and leg.reducing), "双向在途须单独核对")
        pending = (leg.opening-leg.reducing)*leg.direction
        output.append(dict(symbol=symbol, weight=format(D(str(w)), "f"),
                           step=cost["specs"][symbol]["step"], mark=str(raw["marks"][symbol][0]),
                           held=str(leg.signed_position), pending=str(pending)))
    account = raw["data"]["account:"]
    h.rv.snapshot(path, h.rv.account.now())
    return dict(version=VERSION, strategy=h.reg.ID, registration=status["registration"],
                receipt=receipt, day=day, as_of_ms=raw["end"], actual_equity=account["actualEquity"],
                available_usdt=account["totalAvailableBalance"], legs=output,
                curve=net_curve(day, status["registration"], current["inputs"]["prior"], curve))


def local_owner():
    # Match the local login with the connected Agent. The bridge never sends
    # exchange credentials to SaaS and never exports the local profile.
    import yaml
    profile = yaml.safe_load(os.path.expandvars(PROFILE.read_text(encoding="utf-8-sig")))
    def call(method, route, data=None, token=None):
        client = http.client.HTTPConnection("127.0.0.1", 8080, timeout=6)
        try:
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            client.request(method, "/api/v1"+route, None if data is None else canonical(data), headers)
            response=client.getresponse()
            h.check(response.status == 200, "本机身份或 Agent 绑定未核实")
            return json.loads(response.read(65536))
        finally:
            client.close()
    session = call("POST", "/auth/login", {k:profile[k] for k in ("email", "password")})
    owner = int(session["user"]["id"])
    bindings=set()
    for key in ("manual-um","manual-soxs"):
        try:
            bindings.add(int(call("GET", "/"+key+"/account", token=session["token"])["account_uid"]))
        except ValueError:
            continue
    h.check(owner>0 and len(bindings)==1 and min(bindings)>0, "账户绑定缺失或不唯一")
    return owner,bindings.pop()


def publish(path, curve=None, *, builder=position_frame):
    h.rv.selected()
    owner, uid = local_owner()
    frame = builder(path, curve)
    h.check(local_owner() == (owner,uid), "同步期间账户变化")
    h.rv.snapshot(path,h.rv.account.now())
    out = DEST / f"{owner}-{uid}.json"
    DEST.mkdir(exist_ok=True,parents=True)
    with h.catalog_lock(DEST):
        if out.exists():
            prior = h.read_json(out)["frame"]
            h.check(frame["as_of_ms"] >= prior["as_of_ms"], "拒绝旧快照覆盖")
        atomic_write(out, canonical(dict(owner=owner,account=uid,frame=frame)))
    return frame["day"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description="仅向本机已绑定账户同步只读试算输入")
    p.add_argument("snapshot",type=Path)
    p.add_argument("--curve",type=Path)
    p.add_argument("--curve-sha256")
    destination=p.add_mutually_exclusive_group(required=True)
    destination.add_argument("--local",action="store_true",help="用同一计算内核做本地只读试算")
    destination.add_argument("--publish",action="store_true",help="只同步到本机已登录的 QuantSaaS")
    p.add_argument("--start",help="纽约入市日期")
    p.add_argument("--initial",help="初始 USDT")
    args=p.parse_args()
    h.check(bool(args.curve)==bool(args.curve_sha256),"净值证据和摘要须同时提供")
    curve=None
    if args.curve:
        payload=args.curve.read_bytes()
        h.check(sha256(payload).hexdigest()==args.curve_sha256,"策略净值摘要不符")
        curve=json.loads(payload)
    if args.local:
        import subprocess
        selection = dict(mode="unified")
        if args.start or args.initial:
            h.check(args.start and args.initial, "入市日期和初始资金必须同时提供")
            selection = dict(mode="dated", start_date=args.start, initial_usdt=args.initial)
        request = canonical(dict(selection=selection, frame=position_frame(args.snapshot, curve)))
        result = subprocess.run(["go","run","./cmd/positionbasis"], input=request, stdout=subprocess.PIPE)
        if result.returncode:
            raise SystemExit(result.returncode)
        print(result.stdout.decode("utf-8"))
    else:
        h.check(not args.start and not args.initial,"网页模式请在账户持仓页选择资金基准")
        print(publish(args.snapshot,curve))
