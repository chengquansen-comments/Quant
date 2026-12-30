"""Read-only market extension for the one-time MS109b takeover. Run in the registered workspace."""
import sys

if __name__ != "__main__":
    raise ImportError("run as a module")
if not __debug__:
    raise RuntimeError("assertions required")
from tools.soxs_template import z8_ms109b_takeover as takeover

if takeover.review.clock.latest(takeover.review.account.now()) != takeover.DAY:
    raise ValueError("仅可在指定收盘窗口重建，历史收据使用 verify")
takeover.reg.identity()
if sys.argv[1:] not in ([], ["--verify-linked"]):
    raise ValueError("unknown argument")
if not sys.argv[1:]:
    from tools.soxs_template import z3_dual_inputs as z, z6_native_modules as mod
    from pathlib import Path
    import inspect, pickle, hashlib

    root = Path("data/local/soxs_template/private/ms109b")
    last = "2026-12-29"
    w = z.weather
    b = mod.bundle_cache()
    print("cache", b["end"], len(b["sample"]), flush=True)
    _, frozen, _ = w.load_active(
        w.low_frequency.ACTIVE, version=w.low_frequency.VERSION
    )
    tape = z.read_json(w.REPORTS / "v5_indicator_20261125_inputs/fresh_5m_marks.json")
    sched = list(
        w.v6.V5.limit.continuous.source.schedule(frozen["as_of"], last).items()
    )
    for (prev, (_, pc)), (day, (opening, closing)) in zip(sched, sched[1:]):
        folder = w.REPORTS / (
            "v7_20261223_close_inputs_recheck1"
            if day == "2026-12-23"
            else "v7_" + day.replace("-", "") + "_close_inputs"
        )
        suffix = z.read_json(folder / "fresh_5m_extension.json")
        assert (suffix["start"], suffix["end"]) == (pc, closing)
        for asset in w.ASSETS:
            tape["assets"][asset].extend(suffix["assets"][asset])
        if day <= b["end"]:
            continue
        assert prev == b["end"]
        for name in ("recent_bounded", "mix_bounded"):
            w.verify_manifest(next((folder / name).glob("*/manifest.json")), day)
        plan = w.v6.BASE.plan
        plan.PRIOR, plan.DAY, plan.COLLECTED = prev, day, folder
        updated = plan.market_extension(b)
        b = plan.native_extension(
            b, updated, z.read_json(folder / "binance_completed_session.json")
        )
        print("extended", b["end"], flush=True)
    assert b["end"] == last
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

    from tools.soxs_template import (
        z8_msv_ledger_r1 as base,
        z8_msz_semi as direct,
        z8_msy_math as math0,
    )
    import numpy as np, inspect, pickle, hashlib, json
    from pathlib import Path
    from unittest.mock import patch

    p = Path("data/local/soxs_template/private/ms109b")
    r = base.source()
    sv = r.sv
    r.setup()
    assert b["end"] == "2026-12-29" and all(
        b["signals"][k] == v for k, v in r.signal.items()
    )
    days = list(b["sample"])
    sv.a.history = days
    sv.a.bundle = b
    sv.a.ids = {day: i for i, day in enumerate(days)}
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
    assert view[days[-1]][0] == "WAIT_CASH"
    fn = sv.bind(r.oldfn, vector=lambda policy: lambda *args: view)
    extract = inspect.getsource(sv.old.extract).replace(
        "len(rows)==2499", "len(rows)==len(a.history)"
    )
    ns = vars(sv.old).copy()
    exec(extract, ns)

    def observe(sample, layout):
        z = ns["extract"](sample, layout)
        print(layout, [sample[2][d]["closed"] for d in days[-2:]], flush=True)
        return z

    with patch.object(sv.old, "extract", observe):
        for c in ("main", "stress"):
            z = fn((c, "SV44-live", "normal", None))
            start = days.index("2021-10-06")
            x = z["x"][start:]
            e = z["exp"][start:]
            ds = days[start:]
            old = np.load(r.inside / (c + "-SV44-live.npz"))
            assert ds[:1301] == old["dates"].tolist()
            for k, v in [("x", x), ("e", e)]:
                print(k, "prefix", abs(old[k] - v[:1301]).max())
                np.testing.assert_allclose(old[k], v[:1301], rtol=1e-10, atol=1e-10)
            brake = math0.slope_brake(x[:, 0], False, True)
            print(c, ds[-1], e[-4:], brake[-4:])
            fnp = p / (c + "-sv44-market-20261229.npz")
            if fnp.exists():
                with np.load(fnp) as existing:
                    for key, values in dict(x=x, e=e, dates=ds, brake=brake).items():
                        np.testing.assert_array_equal(existing[key], values)
            else:
                with fnp.open("xb") as dest:
                    np.savez_compressed(dest, x=x, e=e, dates=ds, brake=brake)

from tools.soxs_template import z8_ms109b_signals as sigs, z8_jf_paper as paper
import inspect, numpy as np, json
from pathlib import Path

p = Path("data/local/soxs_template/private/ms109b")
src = inspect.getsource(sigs.collect).replace("frames[-2:]", "frames[-13:]")
src = src.replace("[r['base'+k]for k in 'BESH']", "[float(r['base'+k])for k in 'BESH']")
src = src.split("    returns=")[0] + "    return current\n"
env = vars(sigs).copy()
exec(src, env)
r = env["collect"]()
assert (
    len(r) == 13
    and r[-2:] == json.loads((p / "signals-2026-12-29.json").read_bytes())["crypto"]
)
ds = [a["day"] for a in r]
vs = inspect.getsource(paper.votes).replace(
    "daily={};hub=",
    """daily={}
    for i,t in enumerate(read_json(du.signal.raw/'ledger.json')[c]['sessions']):
        if t in days:
            vals=np.stack([np.maximum(1e-6,np.std(arr[i-n:i],axis=0,ddof=1))for n in (63,126,252)])
            daily[t]=(vals,[1.-float(next(q['share']for q in full if q['day']==t)),float(next(q['share']for q in full if q['day']==t))][::-1])
    hub=""",
)
ns = dict(vars(paper), full=paper.frames("2026-12-29")["main"])
exec(vs, ns)
inv, votes, shares = ns["votes"]("main", ds)
for a0, b0 in zip((inv, votes, shares), paper.votes("main", ds[-3:])):
    np.testing.assert_allclose(a0[-3:], b0)
for a, z, u in zip(r, votes, shares):
    print(
        a["day"],
        a["upstream_unit_match"],
        np.round(np.array(a["maximum_before_reserve"]) * 1.075, 4),
        np.round(z[::2], 4),
        np.round(u, 5),
    )
    a["shares"] = u.tolist()
    a["votes"] = z[::2].tolist()
sigs.write_frozen(
    p / "daily-source-20261229.json", dict(strategy=sigs.ID, rows=r, scope="input_only")
)

import numpy as np, json, inspect
from pathlib import Path
from tools.soxs_template import (
    z8_mta_run as m,
    z3_dual_bridge as br,
    z3_decision_clock as clock,
)

p = Path("data/local/soxs_template/private/ms109b")
read = lambda f: json.loads(f.read_bytes())
day = "2026-12-29"
b = read(p / "daily-source-20261229.json")["rows"]
src = inspect.getsource(br.run)
src = (
    src[: src.index("    pending=")]
    + src[src.index("    table=") : src.index("        cash=")]
    + """
        if cost=='main':return pair['v7_orders']
"""
)
ns = dict(vars(br), LAST=day, OUT=br.OUT.with_name("z3-dual-inputs_20261230"))
exec(src, ns)
vf = ns["run"]()
print("fund", vf[-1])
sd = np.load(p / "main-sv44-market-20261229.npz")
c = "main"
x = sd["x"]
e = sd["e"]
ds = sd["dates"].tolist()
assert ds[-13:] == [z["day"] for z in b]
model = clock.model
files = sorted((model.HOME / "closes").glob("*.json"))
files = [f for f in files if f.stem < clock.FIRST] + sorted(
    clock.HOME.glob("????-??-??.json")
)
raw = {f.stem: read(f) for f in files if f.stem <= day}
print(list(raw)[-15:])
print("share", np.load(m.m.linked / "paths.npz")["mainshare"][-1], b[0]["shares"][1])
print("last", ds[-2:], e[-2:], sd["brake"][-2:])
print(
    "dates",
    [(d, raw[d]["outputs"]["main"]["permitted"][4:]) for d in ds[-12:] if d in raw],
)

from tools.soxs_template import (
    z8_ms109b_inventory as inv,
    z8_ms109b_review as rev,
    z8_msz_capital as cap,
    z8_cw11_life as life,
)
from datetime import datetime, timezone
import csv

table = {
    (r["day"], r["clock"] == "open"): float(r["target"])
    for r in csv.DictReader(open(m.m.linked / "clock.csv", encoding="utf-8-sig"))
    if r["cost"] == "main"
}
for q in vf:
    t = datetime.fromtimestamp(q["timestamp"] / 1000, timezone.utc)
    if ds[0] <= t.date().isoformat():
        np.testing.assert_allclose(
            table[t.date().isoformat(), t.minute == 30], q["target"], rtol=0, atol=1e-12
        )
qty = 1.0
money = 0.0
position = []
gap = np.r_[0, x[1:, 3] * x[:-1, 7] / x[1:, 7] * (1 - x[1:, 5] / x[1:, 1])]
for i, d in enumerate(ds):
    for op in (True, False):
        if (d, op) in table:
            price = x[i, int(op)]
            u, money, _, _ = m.m.fund(
                qty * price, money, table[d, op], gap[i] if op else x[i, 2], 0.001
            )
            qty = u / price
    position.append(e[i] * qty * x[i, 0] / (qty * x[i, 0] + money))
arr = np.array(position)
pre = m.eng.leg("main", "live")[0]
assert len(pre) == 1301
pp = np.load(m.m.linked / "paths.npz")
ref = arr[:1301] * pp["mainshare"][:, None] * 1.05 * pp["mainratio"]
np.testing.assert_allclose(ref[-40:], pre[-40:, 4:], atol=1.0e-10)
assert all(0 < abs(raw[d]["inputs"]["main"]["position"][4][4]) for d in raw)
alloc = {}
for t in b[-6:]:
    d = t["day"]
    i = ds.index(d)
    assert raw[d]["inputs"]["main"]["share"] == t["shares"]
    g = np.array(raw[d]["outputs"]["main"]["permitted"][4:])
    assert np.all(e[i, 1:] == 0) and np.all(g == 1)
    sv = arr[i] * t["shares"][1] * 1.05 * g
    plan = np.r_[t["maximum_before_reserve"], sv] * 1.075
    alloc[d] = dict(
        request=plan.tolist(),
        brake=float(sd["brake"][i]),
        votes=t["votes"],
        shares=t["shares"],
    )
    print(d, plan, sd["brake"][i])
f = p / "requests-pre-allocation-20261229.json"
if not f.exists():
    rev.write_frozen(
        f,
        dict(
            strategy=rev.ID,
            scope="independent_inputs_only",
            data=alloc,
            orders_enabled=False,
        ),
    )
assert read(f)["data"] == alloc

takeover.inputs()
print("verified")
