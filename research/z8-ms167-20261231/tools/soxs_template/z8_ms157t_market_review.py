"""MS157T market-only replay using the registered 1.075 variant. No account data."""
import inspect
from unittest.mock import patch
import numpy as np
from . import z8_ms157t_official as reg, z8_ms157t_review as review, z8_mtk_solo as solo
from . import (
    z8_msv_ledger_r1 as base,
    z8_msz_semi as direct,
    z8_msy_math as math0,
    z3_dual_inputs as z,
)
from .z8_jlr96_official import check, read_json, write_frozen, digest
from . import z6_native_modules as mod
from pathlib import Path


def calculate(day):
    check(__debug__ and day == review.clock.latest(review.account.now()), "未到决策点或非最新日")
    target = review.HOME / "market" / f"semi-{day}.json"
    target.parent.mkdir(exist_ok=True, parents=True)
    receipt = digest(review.clock.HOME / (day + ".json"))
    if target.exists():
        saved = read_json(target)
        check(saved["source"] == receipt and saved["strategy"] == reg.ID, "时钟变更")
        return saved
    b = mod.bundle_cache()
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
    record = dict(
        strategy=reg.ID,
        day=day,
        source=receipt,
        direction=list(view[day]),
        previous=list(view[days[-2]]),
    )

    def outer(*args):
        levels = sv.setgear(*args)
        prior = 1.0
        for d in days[days.index("2021-10-06") :]:
            orig = levels[d]
            levels[d] = reg.gear(orig, prior)
            if d == day:
                record.update(
                    semi_base=float(orig),
                    prior_base=float(prior),
                    semi_used=float(levels[d]),
                )
            prior = orig
        return levels

    fn = sv.bind(r.oldfn, vector=lambda policy: lambda *args: view, setgear=outer)
    ns = vars(sv.old).copy()
    exec(
        inspect.getsource(sv.old.extract).replace(
            "len(rows)==2499", "len(rows)==len(a.history)"
        ),
        ns,
    )

    def observe(sample, layout):
        check(
            layout == (("short", "SOXX"), ("short", "SMH"), ("long", "SMH")), "三本顺序不对"
        )
        record[cost] = dict(closed=sample[2][day]["closed"])
        return ns["extract"](sample, layout)

    with patch.object(sv.old, "extract", observe):
        for cost in ["main", "stress"]:
            v = fn((cost, "SV44-live", "normal", None))
            start = days.index("2021-10-06")
            x = v["x"][start:]
            e = v["exp"][start:]
            orig = solo.sleeve(solo.staged, cost, "157T")
            for key, values in [("x", x), ("e", e)]:
                np.testing.assert_allclose(
                    values[:1301], orig[key], atol=1e-10, rtol=1e-10
                )
            record[cost].update(
                matched=1301,
                exposure=e[-1].tolist(),
                prior=e[-2].tolist(),
                brake=float(math0.slope_brake(x[:, 0], False, True)[-1]),
            )
    write_frozen(target, record)
    return record


if __name__ == "__main__":
    reg.identity()
    v = review.status()
    check(v["asof"] == v["upstream"], "上游日期不符")
    print(calculate(v["asof"]))
