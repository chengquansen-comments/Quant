"""Independent, append-only MS275E adoption. No order submission interface."""
import argparse
from datetime import date, timedelta
import json
from decimal import Decimal as D
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from .z8_ms275e_inputs import (ID, FIRST as DAY, rv, reg, age, shared, REGISTRATION,
                                check, digest, read_json, write_frozen)
from .z8_jlr96_official import canonical,catalog_lock
from .z8_jlr96_review import ASSETS, SIGN
from .z8_ms109b_review import risk_fn
from .z8_official_review import resolve
from .z8_jx43_guard import live_room
from . import z8_ms157t_handoff as common_source, z8_ms185em_handoff as series
from . import z8_ms185em_review as joint, z8_ms185em_kernel as parent
from . import z8_muq_model as rule, z8_mup_compat as sales, z8_mup_model as credit
from . import z8_muf_model as pace, z8_muk_model as transfer, z8_mui_model as floor
from . import z8_msz_capital as cap, z8_bzw31_ticket as ticket

ROOT=rv.HOME
BOOK=ROOT/"takeover-v1"
clock=rv.clock
marks=series.marks


def sources(day):
    row=shared(common_source.sources, rv=rv,ROOT=ROOT,DAY=DAY,ASSETS=ASSETS,clock=clock)(day)
    z=read_json(ROOT/"market"/f"signals-{day}.json")
    check(z["branch"]==ID and z["registration"]==REGISTRATION and z["upstream"]==row["upstream"]
          and z["day"]==day and z["prefix"]==1410 and not z["orders_enabled"],"资金源不符")
    check((z["mark_days"],z["marks"])==marks(day),"净值源不符")
    np.testing.assert_allclose(np.array(row["request"][:4]),np.array(z["base"])*1.075,rtol=0,atol=1e-11)
    return dict(row,mark_days=z["mark_days"],sleeve_marks=z["marks"],energy=z["energy"],
                signal={k:z[k] for k in ("base","demand","centre","vote","direction","diag","prior_fast","panel","ok","eff")})


def stock(raw,prev,activity,cost):
    # Retained inventory is real, but neither its cost nor its presence grants eligibility.
    t={q["symbol"]:q for q in raw["data"]["positionRisk:"]}
    eq=float(raw["data"]["account:"]["actualEquity"])
    qty=np.array([float(t[s]["positionAmt"]) if s in t else 0. for s in ASSETS[:7]])
    price=np.array([float(t[s]["markPrice"]) if s in t else 0. for s in ASSETS[:7]])
    basis=np.array([float(cost["entry"].get(s,0)) for s in ASSETS[:7]])
    check(set(cost["entry"])==set(t) and (basis[qty!=0]>0).all(),"实际成本未核实")
    pnl=qty*(price-basis)
    high=np.maximum(pnl,0.)
    hist=[];flow=[];down=[];used=0.
    if prev is not None:
        last=prev["inputs"]["stock"]
        oldq=np.array(last["qty"]);oldp=np.array(last["price"])
        hist=list(last["returns"]);flow=list(last["credit"]);down=list(last["down"])
        used=prev["memory"]["extra"]["used"]
        ledger=prev["approval"]["core"]
        start=prev["at"]+prev["offset"]
        remaining=oldq.copy();peak=np.array(last["high"])
        pnlflow=price*qty-oldp*oldq
        for tr in sorted(activity["fills"], key=lambda x:(x["time"],x["id"])):
            if tr["time"]<=start or tr["symbol"] not in ASSETS[:7]:continue
            k=ASSETS.index(tr["symbol"])
            q=float(tr["qty"])*(1 if tr["side"]=="BUY" else -1)
            old=remaining[k];remaining[k]+=q
            check(old*remaining[k]>=-1.e-10,"反向仓位另核")
            if abs(remaining[k])<abs(old):peak[k]*=abs(remaining[k]/old)
            pnlflow[k]-=q*float(tr["price"])
            check(tr["commissionAsset"]=="USDT" or float(tr["commission"])==0,"非本币手续费待核")
            pnlflow[k]-=float(tr["commission"])
        np.testing.assert_allclose(remaining,qty,atol=1e-9,rtol=0)
        high=np.maximum(high,peak)
        # Only filled sales corresponding to a previous MS275E reduction may free room.
        mass=oldq[:4]*oldp[:4]/prev["equity"]
        cut=np.minimum(np.maximum(0,mass-np.array(ledger[:4])),
                       np.maximum(0,oldq[:4]-qty[:4])*oldp[:4]/prev["equity"])
        buy=np.maximum(0,qty[:4]-oldq[:4])*oldp[:4]/prev["equity"]
        risk=risk_fn(eq)
        def charge(x):return risk(np.r_[x,np.zeros(3)],0.)
        left=charge(mass-cut)
        flow.append([max(0.,charge(mass)-left),max(0.,charge(mass-cut+buy)-left)])
        hist.append([sum(pnlflow[:4])/prev["equity"],sum(pnlflow[4:])/prev["equity"]])
    hist=hist[-22:];flow=flow[-5:]
    weak=sync_now=0.
    if len(hist)==22:
        a=np.array(hist);rms=np.maximum(1.e-12,np.mean(a[:-1]**2,axis=0)**.5)
        sync_now=min(1.,max(0.,min(-a[-1]/rms)))
        weak=min(1.,max(0.,-a[-5:,1].sum()/(rms[1]*5**.5)))
    down=(down+[float(sync_now)])[-5:]
    sync=max(v*(1-i/5) for i,v in enumerate(reversed(down)))
    limit=credit.transmission(flow,weak,sync,used) if flow else 0.
    return dict(qty=qty.tolist(),price=price.tolist(),basis=basis.tolist(),pnl=pnl.tolist(),
                high=high.tolist(),returns=hist,credit=flow,down=down,transfer_limit=float(limit))


def requests(row,prev,held,eq):
    z=row["signal"]
    centre=z["direction"]
    # The historical short sessions use the last completed UTC20 bar. Starting
    # with the new decision clock even an early close waits for that day's bar.
    def observed(d):
        if d < clock.FIRST and clock.times(d)[0] < clock.times(d)[1]:
            return str(date.fromisoformat(d)-timedelta(days=1))
        return d
    check(len(centre)==64 and [q[0] for q in centre]==[observed(d) for d in row["mark_days"][-64:]],"63期窗口不连续")
    np.testing.assert_allclose(sum(v*w for _,v,w in centre[:-1])/max(sum(w for _,v,w in centre[:-1]),1e-12),z["centre"],atol=1e-12,rtol=0)
    if prev:
        left=prev["inputs"]["signal"]["direction"][1:]
        check([q[0] for q in left]==[q[0] for q in centre[:-1]],"申请时钟变化")
        np.testing.assert_allclose([q[1:] for q in left],[q[1:] for q in centre[:-1]],atol=1e-10,rtol=0)
    m=prev["memory"]["extra"] if prev else {}
    base=np.array(row["request"])[1:4]
    valid=np.array(z["ok"],bool)
    old=np.array(prev["inputs"]["signal"]["base"][1:])>1e-10 if prev else np.zeros(3,bool)
    zero=np.zeros(3)
    eff=np.array(z["eff"])
    strength=rule.features("275E",np.array(z["panel"]),eff)
    signs,fade=rule.factors(eff)
    vote=signs[valid].mean(1).mean()
    check(abs(vote-z["vote"])<1e-10,"广度不符")
    pl=np.array(row["stock"]["pnl"][1:4])/eq
    wood,trend=rule.allocation(base,valid,old,held[1:4],pl,np.array(m.get("trend",zero)),strength)
    raw=np.array(z["base"][1:])
    rival=base*np.divide(z["demand"][1:],raw,out=np.ones_like(raw),where=raw>1.e-10)
    pre,concession=rule.concede(base,rival,wood,valid,held[1:4],np.array(m.get("concede",zero)))
    goal,tilt=rule.tilt(pre,base,vote,z["centre"],m.get("tilt",0.))
    request=np.array(row["request"]);request[1:4]=goal
    soft=request.copy();soft[1:4]=wood
    extra=dict(tilt=tilt,trend=trend.tolist(),concede=concession.tolist(),
               wood=wood.tolist(),pre=pre.tolist(),returned=False,recalled=False)
    return request,soft,extra


def approve(frame,prior,eq,row,prev,extra):
    m=prev["memory"]["extra"] if prev else {}
    st=row["stock"]
    def grant(r,trend,common,carry,held,pend,net,owed,old,deploy,reserve,granted,nominal,eq,stress,free):
        def permit(spec,votes,energy,baseline,space):
            target,features=parent.permit(spec,votes,energy,baseline,space)
            profit=bool(np.any(common[4:]*held[4:]>0.) and sum(st["pnl"][4:])>0.)
            original=pace.pace("231J",baseline,target,energy,space,profit,1.)
            final,detail=transfer.offer("251B",original,energy,space,st["transfer_limit"],m.get("boost",0.),1.,
                                        (common,carry,held,pend,net,owed,reserve,baseline,stress))
            extra.update(boost=float(detail[9]),used=float(detail[10]))
            return final,features
        return shared(parent.grant,permit=permit)(r,trend,common,carry,held,pend,net,owed,old,deploy,reserve,granted,nominal,eq,stress,free)
    close=shared(joint.close,ID=reg.ID,kernel=SimpleNamespace(signals=parent.signals,grant=grant))
    result=close(frame,prior,eq)
    z=row["signal"]
    zero=np.zeros(3)
    held=np.array(frame["held"][1:4]);price=np.array(st["price"][1:4])/eq
    upper=np.array(result["core"][1:4])
    signs,fade=rule.factors(np.array(z["eff"]))
    loss=rule.retreat(held,np.array(st["high"][1:4])/eq,np.array(st["pnl"][1:4])/eq,np.array(z["diag"]),fade)
    repair=np.zeros(3,bool)
    if prev:
        last=prev["inputs"]["stock"]
        repair=(signs[:,0]>0.) & (np.array(st["price"][1:4])>last["price"][1:4]) & (np.array(last["qty"][1:4])>0.)
    protected,discount,lock,_=floor.protect(np.array(z["base"][1:])*1.075,upper,held,price,
        np.array(m.get("discount",zero)),np.array(m.get("lock",zero)),loss,repair,1.)
    prior_fast=np.array(z["prior_fast"]) if prev else zero
    final,sold=sales.release(upper,held,protected,signs[:,0],signs[:,1],prior_fast,np.array(m.get("sold",zero)))
    check(np.all(final>=-1e-12) and np.all(final<=upper+1e-10),"保护越界")
    result["core"][1:4]=final.tolist()
    extra.update(discount=discount.tolist(),lock=lock.tolist(),sold=sold.tolist(),regular=upper.tolist())
    return result


def validate_marks(row, previous):
    days, pairs = row["mark_days"], row["sleeve_marks"]
    check(len(days) == 253 and days == list(clock.model.x.PH.F.schedule(days[0], row["day"]))
          and days[-2:] == [row["prior"], row["day"]], "收盘日期不连续")
    votes, energy = parent.signals(pairs)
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
        check(day == DAY, "首次接管只限已批准共同日")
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
    request,soft,extra = requests(row,prev,held,eq)
    carry = np.r_[held[:4], prior["next_v7"]]
    check(
        request.shape == (7,)
        and np.isfinite(request).all()
        and min(request * SIGN) >= 0,
        "方向异常",
    )
    risk = risk_fn(eq)
    envelope = np.maximum(abs(held[:7]), abs(carry)) + pend[:7]
    room = live_room(envelope * SIGN, 1.0, request, 0.75)
    window, need = cap.demand(window, soft, held[:7], pend[:7], 3)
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
    gaps=transfer.gap(request,held[:7],pend[:7])
    third,recall=transfer.third("251B",third,held[7:],sum(gaps[:4]),sum(gaps[4:]),
                                0. if new else float(state["extra"]["recalled"]),1.)
    extra["recalled"]=bool(sum(recall[1:])>1.e-10)
    passive = max(0.0, ramp - sum(third))
    if refund > 0:
        passive = max(min(0.025, passive), passive - refund)
    passive -= min(passive, max(0.0, sum(third) + passive - 0.5))
    passive -= min(0.05, max(0.0, passive - 0.025))
    release=pace.release("231J",max(0.,passive-.025),pace.gap(request,held[:7],pend[:7]),
                         0. if new else float(state["extra"]["returned"]),1.)
    extra["returned"]=bool(release>1.e-10)
    reserve = float(sum(third) + passive - release)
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
    approval = approve(frame, prior, eq, row, prev, extra)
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
            extra=extra,window=[q.tolist() for q in window],
            claim=need,
            owner=slot,
            last=float(sum(third)),
            ramp=float(ramp),
        ),
    )


def receipts():
    rv.selected()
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
        paths += [ROOT / "market" / f"{k}-{b['day']}.json" for k in ("facts", "semi", "signals")]
        check(b["files"] == {p.relative_to(ROOT).as_posix(): digest(p) for p in paths},
              "收据缺少必需的源文件")
        check(inv["stock"]==b["inputs"]["stock"],"成本路径不一致")
        for name in ["held", "pending"]:
            np.testing.assert_array_equal(np.array(inv[name][:11]) / b["equity"], f[name])
        # Existing immutable receipts retain their original validator. Only the new
        # native format can name an engine. Never infer that format from the date.
        engine = b.get("decision_engine")
        check(engine in (None, "ms275e-native@1.0.0"),"未知组合决策版本")
        from .z8_ms275e_native_review import calculate, compare
        result = (calculate if engine else allocate)(
            b["inputs"], prev, f["held"], f["pending"], f["inventory_age"], b["equity"]
        )
        check(all(canonical(result[k]) == canonical(b[k]) for k in result), "复核差异")
        if not engine:
            compare(calculate(b["inputs"],prev,f["held"],f["pending"],f["inventory_age"],b["equity"]),b)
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
        working=[o for k,rows in snap["data"].items() if k.startswith("openOrders:") for o in rows]
        check(all(o["symbol"]=="SOXSUSDT" and o["side"]=="SELL" and o["timeInForce"]=="GTX"
                  and not rv.guard.reducing_flag(o["reduceOnly"]) for o in working),
              "首次承接仅覆盖经核实的 SOXS 增空在途")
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
    costfile=rv.local(ROOT/f"cost-{end}.json")
    cost=read_json(costfile)
    check(cost["snapshot"]==digest(p) and cost["day"]==day and cost["asof"]==end,"成本来源不符")
    acct = rv.account.inventory(snap)
    acct["stock"]=stock(snap,prev,a,cost)
    check(not any(acct["held"][11:] + acct["pending"][11:]), "存在未归属义务")
    return (
        acct,
        actual,
        [traced[s]["age"] if s in traced else 0.0 for s in ASSETS[:7]],
        a["server_offset"],
        [p, act, file, costfile],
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
    row["stock"]=acct["stock"]
    eq = acct["equity"]
    from .z8_ms275e_native_review import calculate, compare
    result = calculate(
        row,
        prev,
        np.array(acct["held"][:11]) / eq,
        np.array(acct["pending"][:11]) / eq,
        ages,
        eq,
    )
    compare(result,allocate(row,prev,np.array(acct["held"][:11])/eq,
                            np.array(acct["pending"][:11])/eq,ages,eq))
    files.extend([ROOT / "market" / f"{k}-{day}.json" for k in ("facts", "semi", "signals")])
    b = dict(
        strategy=ID,
        decision_engine="ms275e-native@1.0.0",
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
    cost=read_json(rv.local(ROOT/f"cost-{raw['end']}.json"))
    check(cost["snapshot"]==digest(p),"合约规格未核实")
    for i, s in enumerate(ASSETS):
        w = D(str((b["approval"]["core"]+b["approval"]["third"])[i]))
        check(not w or s in raw["marks"], "无标记价")
        price = D(str(raw["marks"][s][0])) if w else D(1)
        if not w and not legs[s].signed_position and not legs[s].orders:
            result[s]="0"
            continue
        step=D(cost["specs"][s]["step"])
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
