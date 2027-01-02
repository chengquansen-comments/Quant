"""Offline MS275E input adapter. The SaaS registry executes every phase."""
import sys
import json
from decimal import Decimal as D
import numpy as np
from . import z8_ms275e_handoff as h
from . import z8_ms275e_native_review as native
from .z8_ms275e_pipe import Session, tojson


def emit(**kwargs):
    print(json.dumps(kwargs, default=tojson, allow_nan=False, separators=(",", ":")), flush=True)


class Stream(Session):
    def __init__(self, mode, init):
        h.check(mode == "review", "mode")
        self.mode = mode
        self.count = 0
        emit(Init=init)

    def __exit__(self, *exc):
        return False

    def exchange(self, payload):
        emit(Event=payload)
        return json.loads(sys.stdin.readline())


def verify(m):
    row = m["Row"]
    day = row["day"]
    s = m["Session"]
    h.check((day, row["prior"], h.clock.times(day)[0]) == (s["Day"], s["Previous"], s["CloseMS"]), "clock")
    h.check(not set(row).intersection(("stock", "approval", "weights", "target")), "market")
    np.testing.assert_allclose(row["request"][:4], np.asarray(row["signal"]["base"])*1.075, rtol=0, atol=1e-11)
    z = row["signal"]
    points = z["direction"]
    days = [str(h.date.fromisoformat(d)-h.timedelta(days=1))
            if d < h.clock.FIRST and h.clock.times(d)[0] < h.clock.times(d)[1] else d
            for d in row["mark_days"][-64:]]
    h.check(len(points) == 64 and [r[0] for r in points] == days, "direction")
    h.check(abs(sum(v*w for _, v, w in points[:-1])/max(sum(w for _, v, w in points[:-1]), 1e-12)-z["centre"]) < 1e-10, "centre")
    return row


def weights(y):
    a = y["approval"]
    h.check(not any(a["third"]) and a["submission_approved"] is False and a["strategy"] == h.reg.ID, "permission")
    return {s: format(D(str(v)), "f") for s, v in zip(h.ASSETS[:7], a["core"], strict=True)}


def calculate(req):
    row = verify(req["Market"])
    a, prev = req["Account"], req["Previous"]
    s = a["Scope"]
    h.check(s["Registration"] == h.REGISTRATION and s["Strategy"] == h.reg.ID, "version")
    h.check(prev is None or (prev["scope"] == s and a["From"] <= prev["at"] < a["AsOf"]), "scope or coverage")
    if prev:
        h.check(prev["inputs"]["signal"]["direction"][1:] == row["signal"]["direction"][:-1], "direction continuity")
    data = {v["Symbol"]: v for v in a["Positions"]}
    h.check(set(data) == set(h.ASSETS[:7]), "basket")
    eq = float(a["Equity"])
    held, pend, age = np.zeros(11), np.zeros(11), []
    entry, risks = {}, []
    for i, sym in enumerate(h.ASSETS[:7]):
        x = data[sym]
        amt, mark = float(x["Held"]), float(x["Mark"])
        if amt:
            risks.append(dict(symbol=sym, positionAmt=x["Held"], markPrice=x["Mark"]))
            entry[sym] = x["Entry"]
        held[i] = amt * mark / eq
        h.check(held[i]*h.SIGN[i] >= 0 and (amt != 0 or x["Age"] == 0), "position")
        pend[i] = abs(float(a["Pending"][sym])) * mark / eq
        age.append(x["Age"])
    raw = {"data": {"account:": {"actualEquity": a["Equity"]}, "positionRisk:": risks}}
    fills = [dict(time=f["MS"], id=f["ID"], symbol=f["Symbol"], qty=f["Qty"], side=f["Side"],
                  price=f["Price"], commission=f["Fee"], commissionAsset="USDT") for f in a["Fills"] or []]
    row["stock"] = h.stock(raw, prev, dict(fills=fills), dict(entry=entry))
    y = h.shared(native.calculate, Session=Stream)(row, prev, held, pend, age, eq)
    state = dict(y, day=row["day"], strategy=h.ID, inputs=row, equity=eq, at=a["AsOf"], offset=0, scope=s)
    return dict(Day=row["day"], State=state, Weights=weights(y))


def replay(req):
    from . import z8_portfolio_review_inputs as replay_inputs
    from hashlib import sha256
    sel, end, data = req["Selection"], req["End"], req["Intervals"]
    start = sel["start_date"]
    days = list(h.clock.model.x.PH.F.schedule(start, end))
    h.check(days and [x["Market"]["Session"]["Day"] for x in data] == days, "missing settlement")
    controller = h.shared(replay_inputs.native_controller(days[0]), Session=Stream)
    first = h.shared(replay_inputs.empty_start, native_controller=lambda _: controller)
    cash = D(sel["initial_usdt"])
    positions = [(D(0),)*4 for _ in range(7)]
    seen = set()
    periods = []
    audit = []
    prior = None
    for interval, day in zip(data, days, strict=True):
        row = verify(interval["Market"])
        cut = h.clock.times(day)[2]
        marks = interval["Marks"]
        h.check(interval["AsOf"] == cut and interval["Complete"] and set(marks) == set(h.ASSETS[:7])
                and all(D(v).is_finite() and D(v)>0 for v in marks.values()), "incomplete close")
        if not prior:
            h.check(not interval["Fills"] and D(interval["Funding"]) == 0, "flat start")
            before = row["prior"]
            out = first(day, cash, row)
            old_proof = None
        else:
            fills = []
            remaining = [D(str(w))*cash/D(prev_marks[sym])-positions[i][0]
                         for i,(sym,w) in enumerate(zip(h.ASSETS[:7],prior["approval"]["core"],strict=True))]
            for x in sorted(interval["Fills"] or [], key=lambda f: (f["MS"],f["ID"])):
                sym = x["Symbol"]
                i = h.ASSETS[:7].index(sym)
                key = (sym, x["ID"])
                h.check(key not in seen and x["ID"] and x["Order"], "duplicate or missing trade")
                seen.add(key)
                delta = D(x["Qty"]) * (1 if x["Side"] == "BUY" else -1)
                h.check(delta*remaining[i] > 0 and abs(delta)<=abs(remaining[i]), "outside prior quantity")
                remaining[i] -= delta
                fills.append(dict(symbol=sym,id=x["ID"],side=x["Side"],time=x["MS"],
                                  qty=x["Qty"],price=x["Price"],commission=x["Fee"]))
            old_proof = prior["proof"]
            item = dict(day=day, previous=prior["day"], opening_usdt=str(cash), marks=marks,
                        fills=fills, pending={}, funding_pnl_usdt=interval["Funding"], decision_sha256=old_proof)
            cash, stock, held, pending, ages, period = replay_inputs.settle(prior, cash, positions, item)
            row["stock"] = stock
            out = controller(row, prior, held, pending, ages, float(cash))
            periods.append(period)
        prior = replay_inputs.decision(out, row, cash, old_proof)
        prev_marks = marks
        audit.append(dict(day=day, proof=prior["proof"], equity=str(cash), inventory=[str(p[0]) for p in positions],
                          weights=weights(out)))
    proof = sha256(h.canonical(dict(intervals=data, trace=audit, selection=sel))).hexdigest()
    return dict(registration=h.REGISTRATION, strategy=h.reg.ID, requested=start, seed=sel["initial_usdt"],
                effective=days[0], prior=before, warm_through=before, initial="flat", cost="main",
                proof=proof, weights=weights(out), periods=periods)


if __name__ == "__main__":
    for line in sys.stdin:
        try:
            req = json.loads(line)
            if "Latest" in req:
                from pathlib import Path
                role = json.loads(Path("runbooks/official-portfolio-review.json").read_bytes())
                h.check(role["registration"] == h.REGISTRATION and role["strategy"] == h.reg.ID, "official")
                emit(Result=h.clock.latest(req["Latest"]))
            elif "NextClose" in req:
                from datetime import datetime, timezone, timedelta
                ms = req["NextClose"]
                d = datetime.fromtimestamp(ms / 1000, timezone.utc).date()
                sessions = h.clock.model.x.PH.F.schedule(str(d), str(d+timedelta(days=15)))
                emit(Result=min(close for _, close in sessions.values() if close > ms))
            elif "Intervals" in req:
                emit(Result=replay(req))
            else:
                emit(Result=calculate(req))
        except Exception as exc:
            emit(Error=type(exc).__name__)
