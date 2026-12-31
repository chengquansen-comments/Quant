"""Extend the registered SV44 price history, never an account or strategy position."""
from pathlib import Path
import inspect
import pickle
from unittest.mock import patch

import numpy as np
from . import z8_ms109b_takeover as first, z3_dual_inputs as z, z8_msv_ledger_r1 as base
from . import z8_msz_semi as direct, z8_msy_math as math0
from .z8_jlr96_official import check, digest, read_json, write_frozen


def inputs(day):
    check(__debug__ and day > first.DAY, "收盘时点异常")
    folder = first.DEST / "market"
    folder.mkdir(exist_ok=True, parents=True)
    target = folder / (day + ".json")
    direction = read_json(first.ROOT / f"direction-{day}.json")
    check(
        direction["strategy"] == first.reg.ID
        and direction["day"] == day
        and direction["source"] == digest(first.review.clock.HOME / (day + ".json")),
        "方向凭证异常",
    )
    if target.exists():
        item = read_json(target)
        check(item["day"] == day and item["source"] == direction["source"], "行情日期不符")
        return item
    source = first.ROOT / "sv44-source-20261229-v1.pickle"
    payload = source.read_bytes()
    check(
        first.sha256(payload).hexdigest()
        == "695e51d52f224094f857c19c3c2d5e43057aabeba0414556f2f28ca1f04a2c33",
        "冻结行情摘要异常",
    )
    b = pickle.loads(payload)
    w = z.weather
    _, frozen, _ = w.load_active(
        w.low_frequency.ACTIVE, version=w.low_frequency.VERSION
    )
    tape = read_json(w.REPORTS / "v5_indicator_20261125_inputs/fresh_5m_marks.json")
    sched = list(w.v6.V5.limit.continuous.source.schedule(frozen["as_of"], day).items())
    for (prev, (_, pc)), (d, (op, cl)) in zip(sched, sched[1:]):
        f = w.REPORTS / (
            "v7_"
            + d.replace("-", "")
            + "_close_inputs"
            + ("_recheck1" if d == "2026-12-23" else "")
        )
        suffix = read_json(f / "fresh_5m_extension.json")
        check((suffix["start"], suffix["end"]) == (pc, cl), "估值窗口不符")
        for asset in w.ASSETS:
            tape["assets"][asset].extend(suffix["assets"][asset])
        if d <= b["end"]:
            continue
        check(prev == b["end"], "半导体时钟断链")
        for name in ("recent_bounded", "mix_bounded"):
            w.verify_manifest(next((f / name).glob("*/manifest.json")), d)
        plan = w.v6.BASE.plan
        with patch.multiple(plan, PRIOR=prev, DAY=d, COLLECTED=f):
            b = plan.native_extension(
                b,
                plan.market_extension(b),
                read_json(f / "binance_completed_session.json"),
            )
    check(b["end"] == day, "数据未齐")
    s = inspect.getsource(w.v6.load_bundle)
    s = (
        s[: s.index("    bundle = V5.load_bundle()")]
        + "    bundle=sealed\n"
        + s[s.index("    calendar = ") :]
    )
    s = s.replace(
        "recent = read_json(root/'v5_indicator_20261125_inputs/fresh_5m_marks.json')",
        "recent=tape",
    ).replace(
        "groups['validation']+groups['latest_three']+examples",
        "groups['validation']+groups['latest_three']+[r for r in rows if r['day']>protocol['data_visibility']['as_of']]+examples",
    )
    ns = dict(vars(w.v6), sealed=b, tape=tape)
    exec(s, ns)
    b = ns["load_bundle"]()
    r = base.source()
    sv = r.sv
    r.setup()
    check(all(b["signals"][k] == v for k, v in r.signal.items()), "前缀不符")
    days = list(b["sample"])
    sv.a.history = days
    sv.a.bundle = b
    sv.a.ids = {d: i for i, d in enumerate(days)}
    sv.prev.shared = dict(
        overlays=sv.old.overlays(b),
        exchange=sv.eng.v6.tail.build_replay(
            b["v6_estimates"], sv.eng.v6.POLICY, b["v6_calendar"]
        ).__globals__["ContinuousQuoteExchange"],
    )
    sig = {d: b["signals"][d] for d in days}
    vc = r.oldfn.__globals__["vector"]

    def select(d):
        return sv.rules["cool" if d >= "2021-10-06" else sv.ref]

    warm = vc(select)(
        "SMH",
        sig,
        lambda d: () if d < "2021-10-06" else ("noRegimeRestore", "noShallow"),
    )
    view = direct.direction(sig, warm, "2021-10-06")
    check(list(view[day]) == direction["last"], "方向状态不符")
    fn = sv.bind(r.oldfn, vector=lambda policy: lambda *args: view)
    extract = inspect.getsource(sv.old.extract).replace(
        "len(rows)==2499", "len(rows)==len(a.history)"
    )
    ns = vars(sv.old).copy()
    exec(extract, ns)
    record = dict(
        day=day,
        source=direction["source"],
        direction=list(view[day]),
        strategy=first.ID,
    )

    def observe(sample, layout):
        check(layout == (("short", "SOXX"), ("short", "SMH"), ("long", "SMH")), "布局异常")
        record[c] = dict(closed=sample[2][day]["closed"])
        return ns["extract"](sample, layout)

    with patch.object(sv.old, "extract", observe):
        for c in ("main", "stress"):
            v = fn((c, "SV44-live", "normal", None))
            start = days.index("2021-10-06")
            x = v["x"][start:]
            e = v["exp"][start:]
            ds = days[start:]
            with np.load(first.ROOT / (c + "-sv44-market-20261229.npz")) as old:
                n = len(old["dates"])
                check(ds[:n] == old["dates"].tolist(), "历史日期不匹配")
                for key, a in [("x", x), ("e", e)]:
                    np.testing.assert_allclose(a[:n], old[key], rtol=1e-10, atol=1e-10)
            brake = math0.slope_brake(x[:, 0], False, True)
            record[c].update(
                matched=n,
                exposure=e[-1].tolist(),
                prior=e[-2].tolist(),
                brake=float(brake[-1]),
            )
    write_frozen(target, record)
    return record


if __name__ == "__main__":
    print(inputs(first.review.clock.latest(first.review.account.now())))
