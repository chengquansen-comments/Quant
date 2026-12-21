"""Frozen, offline inventory-feedback diagnostics. Run from the Quant project root."""
from collections import Counter
from datetime import date
import hashlib
import json
from pathlib import Path

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market.jm8_v11 import write_frozen
from tools.soxs_template import backtest_catalog as catalog
from tools.soxs_template import z6_control_run_r1 as semi
from tools.soxs_template import z7_metal_second_r1 as metal

RUN = catalog.ROOT / "fh-k-marginal_20261222"
LABEL = "FH-K-MARGINAL"
VERSION = "1.0.0"
SEED = 20261222
REPEATS = 399
COSTS = {"main": (0.001, 0.03), "stress": (0.003, 0.08)}
SPREAD = metal.key("relative", 2, 50)
OFF = metal.root2.with_name("z7-gold-off_20261222")
SHORT_DATA = semi.root.with_name("z6-single92_20261220")
SOURCES = (metal.panel, metal.first.root, metal.root2, OFF, SHORT_DATA, semi.root)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(folder):
    fingerprint = semi.verify(folder)
    binding = folder.parent.with_name("backtest_catalog") / folder.name / "backtest_record.json"
    record = json.loads(binding.read_bytes())
    for name in ["protocol.json", "results.json"]:
        assert record["artifacts_sha256"][name] == sha(folder / name)
    return fingerprint


def prices():
    full, opens, closes, _, _ = metal.first.source["sip"]
    days, short, short_open, *_ = semi.pack("main", "all", "S")
    assert days == full[-len(days):]
    assert days[0] == "2017-01-03" and days[-1] == "2026-12-10"
    assert days[-1301:] == metal.first.ds
    cl = np.column_stack([np.array(closes[-len(days):]), short])
    op = np.column_stack([np.array(opens[-len(days):]), short_open])
    assert np.isfinite(cl).all() and np.isfinite(op).all() and min(cl.min(), op.min()) > 0
    r = np.vstack([np.zeros(3), cl[1:] / cl[:-1] - 1])
    x = np.column_stack([r[:, 0], r[:, 1], r[:, 0] - r[:, 1], -r[:, 2] / 3])
    return days, cl, op, x


def register(days, x):
    split = days.index("2021-10-06")
    support = {}
    for j, asset in enumerate(["GLD", "SLV", "GLD-SLV", "SOXS-short/3"]):
        for part, idx in [
            ("pre", np.arange(1, split - 6, 5)),
            ("review", np.arange(split, len(days) - 6, 5)),
        ]:
            support[asset + "/" + part] = {
                str(sign): dict(Counter(days[i][:4] for i in idx if sign*x[i, j] > 0))
                for sign in (1, -1)
            }
    inputs = {folder.name: verify(folder) for folder in SOURCES}
    events = json.loads((semi.root / "protocol.json").read_bytes())["parameters"]["events"]
    assert events == metal.first.spans
    assert COSTS == {c: semi.fill(c, "S", "normal") for c in COSTS}
    assert all(metal.first.u.COST[c] == COSTS[c][0] for c in COSTS)
    protocol = dict(
        strategy_id=LABEL, strategy_version=VERSION,
        baseline=[semi.global4, semi.ten, "Z7.18-off-K0@0.1.0"],
        controls=[semi.dynamic, SPREAD, "Z3.73-20@0.1.0", "G1.09.57"],
        variants=["FH-K-DIRECTION@1.0.0", "FH-K-SIZE@1.0.0",
                  "FH-K-ROTATION-PLACEBO@1.0.0", "FH-K-RAW@1.0.0"],
        capital={"short_unit": 1, "third_sleeve_ledger": 100000, "sensitivity": "one marginal unit"},
        data_visibility={"type": "consumed_development_only", "parents": inputs,
                         "raw_market_verified_by": "z7_metal_input.history; z6-single92/market.npz",
                         "scope": "fixed local ETF prices, no private data, no live or new market requests"},
        windows={"train": [days[0], days[split-1]], "historical_review": [days[split], days[-1]]},
        costs=COSTS, execution="Daily close t, trade next regular open to open t+6. One extra session delay is diagnostic. Fixed known dates and existing Z6 and Z7 local ledgers. No order capability.",
        parameters={
            "asset_order": ["GLD","SLV","GLD-SLV","SOXS-short/3"],
            "support_by_year": support, "side": "sign of close simple return or of the two-leg difference, SOXS sign reversed and scaled by 3, zero excluded",
            "cashflow": "per previous signal-close dollar. Y=open(t+6)-open(t+1) divided by C_t, subtract second leg for spread. SOXS = minus price change/3 minus signed close-mark borrow proxy/3. Round trip C=fee*(entry+exit)/signal_close, sum both legs or divide by 3. Incremental add/reduce derivative, excludes crossing through zero.",
            "primary": "One trade impulse with q=-k*z. z=x minus signed within-side training mean, clipped to training max |z|. Max |q|=0.025 spread, 0.05 others. Secondary raw q=-k*x and direction-only q=-k*mean(x). Solve sample mean log(1+qY-|q|C) over both half-lines by concavity. Zero when marginal net utility is nonpositive in both directions. No calibrated leverage advice.",
            "clock": "First non-overlapping t indices 1 for train, split for review, step 5, last exit inside each window. Secondary stagger offsets 1..4 not pooled. Delay uses the identical valid subset for both clocks, no refit.",
            "test": "On the historical review window, eight centered series x two directions under stress. Circular moving block bootstrap common indices (10 five-session slots, 4999 draws, simultaneous max-t lower bound at 95%, descriptive). Diagnostic gain = per unit traded after proxy costs. One-sided positive lower bound AND positive frozen train-sign net review under both costs needed for follow-up. Sensitivity: five offsets, one further execution day, best block removed.",
            "path": "Replay frozen Z7.14 vs exact Z7.18 using existing engine. Replace nonzero spreads by sign times mean absolute capped K2 move from all pre-split dates, excluding zero. Rotate the observed capped sizes within 13 frozen spans x main asset x sign x eligible dates, preserve order inside each rotated group. Ex-post falsification only. Evaluate all paths after costs. Exact daily log difference, primary/secondary and total exposure, fees; short ledger Z6.117 vs Z6.93 and Z6.97 split price and costs.",
            "seed": SEED,"rotations": REPEATS, "events": events,
            "stop": "One fit and one historical evaluation per specified cell, no tuning, no new investment candidate. All finite differences, costs and support reported. No automatic promotion.",
        },
        scoring="Conditional sizing information beyond direction and beyond state/budget. Report negative, insufficient, clipped, zero and positive results. Existing overlapping studies count as consumed.",
        orders_enabled=False,
    )
    write_frozen(RUN / "protocol.json", protocol)
    return protocol


def forward_cashflows(days, cl, op, j, idx, costs, lag=1):
    """Cash flow per dollar at t close. Labels begin only at an executable open."""
    entering = idx + lag
    leaving = entering + 5
    assert leaving.max() < len(days)
    rate, borrow = costs
    pnl = (op[leaving] - op[entering]) / cl[idx]
    fee = rate * (op[leaving] + op[entering]) / cl[idx]
    if j < 2:
        return pnl[:, j], fee[:, j]
    if j == 2:
        return pnl[:, 0] - pnl[:, 1], fee[:, 0] + fee[:, 1]
    gaps = np.diff(np.array(days, dtype="datetime64[D]")).astype(float)
    carry = sum(cl[entering + i, 2] * gaps[entering + i] for i in range(5))
    return -(pnl[:, 2] + borrow * carry / (365 * cl[idx, 2])) / 3, fee[:, 2] / 3


def optimum(z, y, charge, cap):
    """Exact one-dimensional log-utility maximizer on a fixed, feasible local interval."""
    if len(z) == 0 or np.max(np.abs(z)) == 0:
        return 0.0, "unidentified"
    limit = cap / np.max(np.abs(z))
    for direction in (1, -1):
        cash = -direction*z*y - np.abs(z)*charge
        if cash.mean() <= 0:
            continue
        def derivative(k):
            growth = 1 + k*cash
            return -np.inf if np.min(growth) <= 0 else np.mean(cash / growth)
        if derivative(limit) >= 0:
            return direction*limit, "bound"
        lo, hi = 0.0, limit
        for _ in range(60):
            middle = (lo+hi)/2
            if derivative(middle) > 0:
                lo = middle
            else:
                hi = middle
        return direction*(lo+hi)/2, "interior"
    return 0.0, "no_trade"


def contribution(k, z, y, fee):
    delta = -k*z
    cash = delta*y - np.abs(delta)*fee
    assert np.all(1+cash > 0)
    return np.log1p(cash)


def bps_per_unit(flow, size):
    return float(1e4 * np.sum(flow) / np.sum(np.abs(size))) if np.any(size) else None


def centered_test(inputs, protocol):
    days, cl, op, x = inputs
    start = days.index("2021-10-06")
    train = np.arange(1, start-6, 5)
    test = np.arange(start, len(days)-6, 5)
    assert days[train[-1]+6] < days[test[0]] and np.all(np.diff(test) >= 5)
    rng = np.random.default_rng(SEED)
    starts = rng.integers(0,len(test),size=(4999,(len(test)+9)//10))
    block_indices = ((starts[:,:,None]+np.arange(10))%len(test)).reshape(len(starts),-1)[:,:len(test)]
    output, inference = [], []
    for j, asset in enumerate(protocol["parameters"]["asset_order"]):
        cap = .025 if j == 2 else .05
        for side in (1,-1):
            selected = train[side*x[train,j] > 0]
            centre = x[selected,j].mean()
            assert len(selected) >= 30
            for style in ["raw","direction","centered"]:
                def transform(u):
                    if style == "direction":
                        return np.full_like(u,centre)
                    return u-centre if style=="centered" else u
                z0 = transform(x[selected,j])
                envelope = np.max(np.abs(z0))
                for cost, fees in COSTS.items():
                    y0, c0 = forward_cashflows(days,cl,op,j,selected,fees)
                    k, state = optimum(z0,y0,c0,cap)
                    def evaluate(indices, lag=1):
                        hit = side*x[indices,j] > 0
                        m = indices[hit]
                        z = np.clip(transform(x[m,j]),-envelope,envelope)
                        y, fee = forward_cashflows(days,cl,op,j,m,fees,lag)
                        d = contribution(k,z,y,fee)
                        return hit,z,y,fee,d

                    hit,z,y,fee,d = evaluate(test)
                    block_sums = [d[(test[hit]-start)//50 == v].sum()
                                  for v in np.unique((test[hit]-start)//50)]
                    delayed = test[test+7 < len(days)]
                    offsets = [float(evaluate(np.arange(start+h,len(days)-6,5))[-1].sum())
                               for h in range(5)]
                    raw = x[test[hit], j]
                    amp = np.abs(raw)
                    signed = -side*y
                    gross = float(amp@signed/amp.sum())
                    level = float(signed.mean())
                    cov = float((amp-amp.mean())@signed/amp.sum())
                    assert abs(level+cov-gross) < 1e-12
                    row = dict(
                        asset=asset, side="up" if side>0 else "down", model=style, cost=cost,
                        train_n=len(selected), review_n=len(d), train_mean=centre,
                        envelope=envelope, trained_k=k, solution=state,
                        pre_log=float(contribution(k,z0,y0,c0).sum()),
                        review_log=float(d.sum()), best_50_session_block_removed=float(d.sum()-max(block_sums)),
                        chronological_subperiods=[float(d[np.array([days[i][:4]==year for i in test[hit]])].sum())
                            for year in sorted({days[i][:4] for i in test[hit]})],
                        original_common=float(evaluate(delayed)[-1].sum()),
                        delay1=float(evaluate(delayed,2)[-1].sum()),
                        offset_log=offsets, positive_offsets=sum(v>0 for v in offsets),
                        total_abs_command=float(abs(k*z).sum()), avg_abs_command=float(abs(k*z).mean()),
                        clipped_observations=int(np.sum(abs(transform(raw))>envelope)),
                        raw_contrarian_edge_bp=1e4*gross, same_side_direction_bp=1e4*level,
                        excess_size_bp=1e4*cov, cost_bp=bps_per_unit(abs(z)*fee,z),
                        gross_positive_k_bp=bps_per_unit(-z*y,z),
                    )
                    output.append(row)
                    if style=="centered" and cost=="stress":
                        for direction in (1,-1):
                            flow = np.zeros(len(test))
                            volume = np.zeros(len(test))
                            flow[hit] = -direction*z*y - abs(z)*fee
                            volume[hit] = abs(z)
                            estimates = 1e4*flow[block_indices].sum(1)/volume[block_indices].sum(1)
                            point = bps_per_unit(flow,volume)
                            inference.append((row,direction,point,estimates))

    # One common circular draw for all markets and both directions retains cross-series dependence.
    observed = np.array([entry[2] for entry in inference])
    draws = np.column_stack([entry[3] for entry in inference])
    scale = draws.std(axis=0, ddof=1)
    assert len(observed)==16 and np.min(scale)>0
    maxima = ((draws-observed)/scale).max(axis=1)
    critical = float(np.quantile(maxima,.95))
    for col,(row,direction,point,estimates) in enumerate(inference):
        name = "positive" if direction==1 else "negative"
        row[name+"_k"] = dict(net_bp=point,boot_se_bp=scale[col],
                               simultaneous_lower_bp=point-critical*scale[col],
                               unadjusted_interval_bp=np.quantile(estimates,[.025,.975]).tolist())
    return dict(train_mature_through=days[train[-1]+6],review_first_signal=days[test[0]],
                review_last_exit=days[test[-1]+6],review_nonoverlap_slots=len(test),
                bootstrap_max_t=critical,rows=output)


def path_metrics(nav, dates):
    years = (date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days/365.25
    r = np.diff(nav)/nav[:-1]
    draw = 1-nav/np.maximum.accumulate(nav)
    cagr = np.expm1(np.log(nav[-1]/nav[0])/years)
    return dict(cagr=float(cagr), max_drawdown=float(draw.max()), terminal=float(nav[-1]/nav[0]),
                calmar=float(cagr/draw.max()), left5_mean=float(np.sort(r)[:int(np.ceil(.05*len(r)))].mean()))


def log_weights(a,b):
    left, right = np.diff(a)/a[:-1], np.diff(b)/b[:-1]
    diff = np.log1p(left)-np.log1p(right)
    mult = np.divide(diff, left-right, out=1/(1+right), where=abs(left-right)>1e-9)
    return mult, diff


def compare_z6(cost, days):
    """Read settled ledgers only. Decompose the return gap without altering order generation."""
    folder = semi.root
    which = [semi.global4,semi.ten,semi.dynamic]
    traces = {k:[] for k in which}
    for r in semi.read(folder/(cost+"_ledger.csv")):
        if r["key"] in traces:
            traces[r["key"]].append(r)
    fields = ["nav","overnight","price_pnl","fee","borrow","fund","K","pnl","gross","decision","state"]
    audit = {}
    arrays = {}
    for key, tape in traces.items():
        assert [r["signal"] for r in tape]==days[:-1] and [r["execution"] for r in tape]==days[1:]
        a = {name:np.asarray([float(r[name]) for r in tape]) for name in fields}
        a["nav"] = np.r_[1.,a["nav"]]
        np.testing.assert_allclose(a["nav"],semi.path(cost,key)[:,0],rtol=1e-11)
        a["intraday"] = a["price_pnl"]-a["overnight"]
        a["expenses"] = -a["fee"]-a["borrow"]+a["fund"]
        np.testing.assert_allclose(np.diff(a["nav"])/a["nav"][:-1],a["price_pnl"]+a["expenses"],atol=1e-12)
        arrays[key] = a
        audit[key] = path_metrics(a["nav"],days)
    a = arrays[semi.dynamic]
    reasons = np.array([r["reason"] for r in traces[semi.dynamic]])
    # Condition on today's actual inventory and queue. A nonbinding soft threshold
    # with a nonzero price P&L is the only locally differentiable K response.
    movable = (reasons=="k") & (abs(a["pnl"])>1e-12)
    authority = dict(sessions=len(reasons),price_responsive=int(movable.sum()),
                     reasons=dict(Counter(reasons.tolist())),by_side={})
    for sign,name in [(1,"profit"),(-1,"loss")]:
        mask = sign*a["pnl"]>1e-12
        authority["by_side"][name] = dict(nonzero=int(mask.sum()),
            responsive=int((movable & mask).sum()),
            median_local_abs_weight_per_k=float(np.median(abs(a["pnl"][movable & mask]))))
    pairs = []
    for key in which[:2]:
        b = arrays[key]
        multiplier,diff = log_weights(a["nav"],b["nav"])
        legs = {name:float(multiplier@(a[name]-b[name])) for name in ["overnight","intraday","expenses"]}
        assert abs(sum(legs.values())-diff.sum())<1e-9
        pairs.append(dict(baseline=key,net_log=float(diff.sum()),parts=legs))
    return dict(cost=cost,profiles=audit,authority=authority,pairs=pairs)


def metal_attribution(x, a, b, states):
    mult, gain = log_weights(a["nav"], b["nav"])
    op,cl = np.asarray(x.op),np.asarray(x.close)
    def inventory(s):
        before = s["positions"][:-1]
        after = s["positions"][1:]*(s["nav"][1:]/s["nav"][:-1])[:,None]*cl[:-1]/cl[1:]
        return before, after, s["fee"][1:]/s["nav"][:-1]
    pre,post,fee = inventory(a)
    pre0,post0,fee0 = inventory(b)
    parts = {}
    for name,dw,r,principal in [
        ("overnight",pre-pre0,op[1:]/cl[:-1]-1,np.r_[0,states[:-2]]),
        ("intraday",post-post0,(cl[1:]-op[1:])/cl[:-1],states[:-1]),
    ]:
        j = (principal==1).astype(int)
        primary = r[np.arange(len(r)),j]
        shift = dw[np.arange(len(r)),1-j]
        relative = r[np.arange(len(r)),1-j]-primary
        parts[name+"_swap"] = mult*shift*relative
        parts[name+"_budget"] = mult*dw.sum(1)*primary
    parts["fee"] = mult*(fee0-fee)
    delta = sum(parts.values())-gain
    assert np.max(abs(delta))<1e-11
    return dict(log_gain=float(gain.sum()),components={k:float(v.sum()) for k,v in parts.items()},
                max_abs_identity_error=float(np.max(abs(delta))))


def metal_replay(cost, days, x, label):
    ctx = metal.first.ctx[cost]
    plan, budget = metal.plans(cost,SPREAD,"sip")
    index = len(days)-len(ctx.ds)
    assert index>0 and budget==.5
    spread = x[index:,2]
    state = np.array([q[0] for q in plan])
    raw = np.clip(2*spread,-.025,.025)
    train = x[1:index,2]
    amplitude = float(np.mean(np.minimum(abs(2*train[train!=0]),.025)))
    constant = np.sign(spread)*amplitude
    plan0 = [(s,w,g,0.) for s,w,g,k in plan]
    def replay(move,lag=1):
        k = np.divide(move,spread,out=np.zeros_like(spread),where=spread!=0)
        q = [(s,w,g,float(a)) for (s,w,g,_),a in zip(plan,k)]
        return metal.direct.blend(ctx,q,budget,lag=lag)
    zero = metal.direct.blend(ctx,plan0,budget)
    full = metal.direct.blend(ctx,plan,budget)
    np.testing.assert_allclose(replay(raw)["nav"], full["nav"],rtol=1e-10)
    snapshot = np.load(metal.root2/(cost+".npz"))["data"][:,list(metal.spec).index(SPREAD)]
    np.testing.assert_allclose(snapshot[:,0],full["nav"],rtol=1e-10)
    official = [r for r in semi.read(OFF/"tests.csv") if r["cost"]==cost and r["mode"]=="normal"]
    for name,y in [("K0",zero),("K2",full)]:
        check = next(r for r in official if r["key"]==name)
        np.testing.assert_allclose(y["nav"][-1],float(check["ending"]),rtol=1e-11)
    direction = replay(constant)
    intervals = metal.first.spans
    eligible = (state<2) & (state==np.roll(state,1)) & (np.roll(ctx.room,1)>0) & (ctx.room>0) & (spread!=0)
    eligible[[0,-1]]=False
    clusters = []
    for lo,hi in intervals:
        for principal in (0,1):
            for sign in (1,-1):
                subset = np.arange(lo,hi)
                loc = subset[eligible[subset] & (state[subset]==principal) & (sign*spread[subset]>0)]
                if len(loc)>1:
                    clusters.append(loc)
    rng = np.random.default_rng(SEED)
    point = float(np.log(full["nav"][-1]/zero["nav"][-1]))
    placebo = []
    for _ in range(REPEATS):
        rotated = raw.copy()
        for loc in clusters:
            rotated[loc]=np.roll(raw[loc],int(rng.integers(len(loc))))
        assert np.array_equal(np.sign(rotated),np.sign(raw))
        np.testing.assert_array_equal(np.sort(rotated),np.sort(raw))
        curve = replay(rotated)
        placebo.append(float(np.log(curve["nav"][-1]/zero["nav"][-1])))
    segments=[]
    for lo,hi in intervals:
        def diff(a,b):
            return float(np.log(a["nav"][hi]/b["nav"][hi])-np.log(a["nav"][lo]/b["nav"][lo]))
        segments.append(dict(first=ctx.ds[lo],last=ctx.ds[hi],total=diff(full,zero),
                             size=diff(full,direction),direction=diff(direction,zero)))
    np.testing.assert_allclose(sum(r["total"] for r in segments),point,atol=1e-12)
    def describe(a):
        return {**path_metrics(a["nav"],ctx.ds),
                "calendar_dd":float(np.max(1-a["calendar"]/np.maximum.accumulate(a["calendar"]))),
                "mean_metal":float(a["exposure"].mean()),"annual_turn":float(a["turn"].sum()*365.25/ctx.ix[-1])}
    paths = {"K0":zero,"K2":full,"direction":direction}
    late = {"K0":metal.direct.blend(ctx,plan0,budget,lag=2),
            "K2":metal.direct.blend(ctx,plan,budget,lag=2),"direction":replay(constant,lag=2)}
    return dict(cost=cost,constant_step=amplitude,paths={name:describe(v) for name,v in paths.items()},
                delayed={name:describe(v) for name,v in late.items()},
                full_vs_zero=metal_attribution(ctx,full,zero,state),
                full_vs_direction=metal_attribution(ctx,full,direction,state),segments=segments,
                count=int(eligible.sum()),capped=int(sum(eligible & (abs(raw)>=.025))),
                rotated_days=int(sum(map(len,clusters))),permutations=placebo,
                placebo_quantiles=np.quantile(placebo,[.025,.5,.975]).tolist(),
                fraction_at_least_observed=float((1+sum(v>=point for v in placebo))/(1+REPEATS)))


def save(name,data):
    raw = json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2).encode("utf-8")+b"\n"
    filename = RUN / name
    if filename.exists():
        assert raw == filename.read_bytes(), name
    else:
        atomic_write(filename,raw)


def run():
    metal.prepare()
    inputs = prices()
    RUN.mkdir(exist_ok=True)
    with catalog.catalog_lock(RUN):
        protocol = register(inputs[0],inputs[3])
        if (RUN/"results.json").exists():
            print("Existing run validated",verify(RUN))
            return
        results = centered_test(inputs,protocol)
        save("impulses.json",results)
        for cost in COSTS:
            save("semi-"+cost+".json",compare_z6(cost,metal.first.ds))
            save("metal-"+cost+".json",metal_replay(cost,inputs[0],inputs[3],SPREAD))
        semi.finish(RUN,dict(view="development_diagnostics",scope="4 market signals; 2 sides; 2 cost scenarios; no selection",
                             bootstrap_trials=4999,placebos_per_cost=REPEATS),code=sha(Path(__file__)))
        print("Verified",verify(RUN))


if __name__=="__main__":
    run()
