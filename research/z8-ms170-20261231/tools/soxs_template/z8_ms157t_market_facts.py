"""MS157T common-close signal facts. No orders or portfolio adoption."""
from datetime import date, timedelta
from pathlib import Path
import inspect, json
import numpy as np
from . import (
    z8_ms157t_official as reg,
    z8_ms157t_review as review,
    z8_jf_paper as paper,
    z8_jf_data as jf,
)
from . import (
    z8_mta_run as a,
    z8_msy_next as plan,
    z8_msz_daily as sig,
    z8_reversal_inputs as arc,
    z8_bzw21_opt as alert,
    z8_mte_run as m,
)
from .z8_jlr96_official import read_json, digest, check, write_frozen
from tools.data_center.storage import atomic_write


def crypto(day):
    p = jf.daily_dir(day)
    snap = sorted(arc.snap.parent.glob(day.replace("-", "") + "T*_weights"))[-1]
    code = (
        inspect.getsource(arc.extract).split("    H=model.HYPE")[0]
        + "    return cfg,bars\n"
    )
    code = code.replace("last='2026-12-24'", "last=target_day").replace(
        "kwargs['END']='2026-12-25'", "kwargs['END']=next_day"
    )
    code = code.replace(
        next(
            line for line in code.splitlines() if line.strip().startswith("snap=Path(")
        ),
        "    snap=selected_snapshot",
    )
    ns = dict(
        vars(arc),
        d=p,
        target_day=day,
        next_day=str(date.fromisoformat(day) + timedelta(days=1)),
        selected_snapshot=snap,
    )
    exec(code, ns)
    cfg, bars = ns["extract"]()
    ig = cfg["integrated"]
    tape = cfg["tape"]
    floors = {
        str(t): v
        for t, v in ig.anchors.levels(tape)[ig.sizing.QUANTILE].items()
        if v is not None and np.isfinite(v)
    }
    tape = [[str(d), *v] for d, *v in tape if str(d) <= day]
    members = [
        [[str(d), *v] for d, *v in rows if str(d) <= day]
        for rows in [cfg["daily"][s] for s in a.j.t.assets[:2]] + [bars]
    ]
    state, btc, feed = sig.inputs(tape, floors, members)
    ds, opens = a.h.clocks(False)
    ds = [d for d in sorted(state) if ds[0] <= d <= day]
    check(
        tape[-1][0] == ds[-1] == day and all(r[-1][0] == day for r in members), "行情未齐"
    )
    out = dict(sig.decisions(ds, state, btc, feed, opens, tilt=False, pool="step"))
    for c in ("main", "stress"):
        x = a.j.t.make(c, {d: (v,) for d, v in out.items()}, 982)
        np.testing.assert_array_equal(x, plan.pack(c)["no03B"])
    frames = jf.frames(day)["main"][-2:]
    rows = []
    for r in frames:
        t = r["day"]
        check(t == r["cut"] and t in out, "日切错误")
        rows.append(
            dict(
                day=t,
                mode=state[t]["mode"],
                raw=out[t].tolist(),
                scales=[float(r["scale" + k]) for k in "BESH"],
            )
        )
    return rows


def third(day):
    b = alert.market()
    with np.load(jf.six.OUT / "prices.npz") as z:
        check(z["assets"].tolist()[:4] == list(alert.assets), "月选工具身份不符")
        cl = np.vstack([b.cl[:, :4], z["cl"][:, :4]])
        ds = list(b.days) + z["days"].tolist()
    dates = list(review.clock.model.x.PH.F.schedule(ds[-1], day))[1:]
    target = review.HOME / "market" / "public"
    target.mkdir(exist_ok=True, parents=True)
    import requests, yaml, os

    os.environ["HTTPS_PROXY"] = yaml.safe_load(Path("config.agent.yaml").read_bytes())[
        "data_center"
    ]["proxy"]
    for t in dates:
        values = []
        cal = jf.locally(jf.six.sessions, DAYS=(t,))()
        for symbol in alert.assets:
            file = target / (symbol + "-" + t + ".json")
            for host in ("query1", "query2") * 2:
                try:
                    url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}?period1={jf.stamp(t)-7*86400}&period2={jf.stamp(t)+86400}&interval=1d&events=div%2Csplits"
                    raw = (
                        file.read_bytes()
                        if file.exists()
                        else requests.get(
                            url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10
                        ).content
                    )
                    _, close = jf.locally(jf.six.parse, DAYS=(t,))(
                        symbol + ".json", raw, cal
                    )[t]
                    check(close > 0, "价格无效")
                    if not file.exists():
                        atomic_write(file, raw)
                    values.append(close)
                    break
                except Exception:
                    if file.exists():
                        raise
            else:
                raise ValueError("第三仓行情未齐 " + symbol + " " + t)
        cl = np.vstack([cl, values])
        ds.append(t)
    check(ds[-1] == day and len(ds) == len(cl), "第三仓日期不符")
    log = np.diff(np.log(cl), axis=0)
    z = dict(price=cl[b.lo :])
    for h in (5, 20):
        r = np.lib.stride_tricks.sliding_window_view(log, h, axis=0)[b.lo - h :]
        z["eff" + str(h)] = r.sum(2) / np.maximum(1e-12, abs(r).sum(2))
        z["sd" + str(h)] = r.std(2, ddof=1)
    z["floor5"] = np.lib.stride_tricks.sliding_window_view(cl, 5, axis=0)[
        b.lo - 5 : -1
    ].min(2)
    z["E5"] = (log[b.lo - 1 :] < 0) & (z["sd5"] > z["sd20"]) & (z["eff5"] < z["eff20"])
    guard = alert.risk_series(z, "pause", 5)
    np.testing.assert_array_equal(guard[:1410], alert.states21("pause", 5))
    result = []
    for i in (-2, -1):
        scores = cl[i] / cl[i - np.array([84, 105, 126])] - 1
        votes = [m.z.leader26(x) for x in scores]
        wins = np.array([votes.count(j) for j in range(4)])
        lead = (
            -1
            if votes.count(-1) >= 2
            else m.z.leader26(
                wins + np.where(wins > 0, 1.0e-5 * (np.arange(4) == votes[1]), 0.0)
            )
        )
        result.append(
            dict(
                day=ds[i],
                scores=scores.tolist(),
                votes=votes,
                lead=lead,
                valid=((scores > 0).sum(0) >= 2).tolist(),
                guard=guard[i].tolist(),
            )
        )
    return result


def collect():
    reg.identity()
    day = review.clock.latest(review.account.now())
    check(__debug__ and review.precheck()["outputs"]["main"]["day"] == day, "共同日未齐")
    f = review.HOME / "market" / ("facts-" + day + ".json")
    f.parent.mkdir(exist_ok=True, parents=True)
    upstream = digest(review.clock.HOME / (day + ".json"))
    if f.exists():
        z = read_json(f)
        check(
            z["strategy"] == reg.ID and z["source"] == upstream and z["day"] == day,
            "摘要变化",
        )
        return z
    t = third(day)
    _, v, sh = paper.votes("main", ["2026-12-24", t[0]["day"], day])
    q = crypto(day)
    check([x["day"] for x in q] == [x["day"] for x in t], "两仓时钟不符")
    z = dict(
        day=day,
        source=upstream,
        strategy=reg.ID,
        crypto=q,
        third=t,
        votes=v[-1, ::2].tolist(),
        shares=sh[-1].tolist(),
        orders_enabled=False,
    )
    write_frozen(f, z)
    return z


if __name__ == "__main__":
    print(collect())
