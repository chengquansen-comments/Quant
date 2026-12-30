"""固定年度模板，逐腿重建保护前的动量反事实；不运行账户、不开新选档。

调用方先 import experiment as a 并运行 a.build()。off 仅将指定腿的正基础
动量置中性、取消其 RV10 资格，其他腿不重排名。full 另在 FIRST 节点禁止
该腿接收转入额，余量暂入 BIL，不递补次名。后续仍按原年度规则计算。
各行单独反事实不能直接相加；未包含执行账户的延卖、库存与成交约束。
"""
from pathlib import Path
import numpy as np
import pandas as pd
import experiment as a


ROOT = Path(__file__).resolve().parent
LEGS = ("EQ", "TLT", "IEF", "GLD", "DBC")
ASSETS = ("SPY", "TLT", "IEF", "GLD", "DBC", "QQQ")
FIELDS = [*ASSETS, "BIL", "raw_DBC", "stock_rc", "limit"]
EQ = [0, 5]


def _fit(w0, w1, inside, rounds):
    if inside(w1):
        return w1
    assert inside(w0)
    lo, hi = 0., 1.
    for _ in range(rounds):
        mid = (lo + hi) / 2.
        if inside(w0 + (w1 - w0) * mid):
            lo = mid
        else:
            hi = mid
    return w0 + (w1 - w0) * lo


def _first(raw, good, chosen, blocked, guard, cov, limit):
    # 复用 parent/experiment.py 的 FIRST 规则；接收资格与顺位独立于原资金量。
    w = raw.copy()
    freed = 0.5 * w[1:5] * (~good[1:5])
    w[1:5] -= freed
    received = 0.
    if chosen is not None and chosen != blocked:
        room = {1: .65-w[1:3].sum(), 2: .65-w[1:3].sum(),
                3: .30-w[3], 4: .30-w[4]}
        if freed.sum() >= 1.e-12 and room[chosen] > 1.e-12:
            received = min(freed.sum(), room[chosen])
            w[chosen] += received

    def inside(x):
        return a.rc(a.st.protected(x, guard, .5), cov) <= limit + 1.e-10
    low = w.copy()
    low[EQ] = 0.
    w = _fit(low, w, inside, 42)
    y = a.st.protected(w, guard, .5)
    return np.r_[y, w[4], a.rc(y, cov), limit], received


def _annual(first, mode, cov, tail_costs, bond_cov):
    # 固定既有年度选择。只实现冻结清单中实际被使用且未带额外 ES 限制的四个结构。
    if mode == "FIRST":
        return first.copy()
    if mode not in ("ADD-TAIL", "PAIR", "V-PAIR", "JOINT"):
        raise ValueError("未登记的年度结构 " + mode)
    w = first[:7].copy()
    raw, limit = first[7], first[9]
    if mode in ("V-PAIR", "JOINT"):
        before = w[1:3].copy()
        var = before @ bond_cov @ before
        half = .5 * before[1]
        z = bond_cov[0, 1] * half
        long = (np.sqrt(z*z + bond_cov[0, 0]*(var - bond_cov[1, 1]*half*half))
                - z) / bond_cov[0, 0]
        left = before.sum() - half - long
        if left > 0.:
            w[1:3] = long, half
            w[6] += left
    spare = max(0., w[6] - (raw - w[4]))
    gold = min(.30-w[3], spare*.5 if mode != "ADD-TAIL" else 0.)
    w[3] += gold
    w[6] -= gold
    current = w[EQ].copy()
    if mode in ("ADD-TAIL", "JOINT"):
        share = tail_costs[0] / tail_costs.sum() if tail_costs.sum() > 0 else .5
    else:
        share = current[1] / current.sum()

    def inside(x):
        return a.rc(x, cov) <= limit + 2.e-10
    if not inside(w):
        base = w.copy()
        base[EQ] -= current
        base[6] += current.sum()
        w = _fit(base, w, inside, 40)
    else:
        inc = np.array([1.-share, share]) * max(0., min(.65-current.sum(), spare-gold))
        trial = w.copy()
        trial[EQ] += inc
        trial[6] -= inc.sum()
        w = _fit(w, trial, inside, 40)
    return np.r_[w, raw, a.rc(w, cov), limit]


def _pre(y):
    raw = y[:6].copy()
    raw[4] = y[7]
    assert raw.min() >= -1.e-9 and raw.sum() <= 1.+1.e-9
    assert raw[EQ].sum() <= .65+1.e-9 and raw[1:3].sum() <= .65+1.e-9
    assert raw[3:5].max() <= .30+1.e-9 and y[8] <= y[9]+2.e-9
    return raw


def compute():
    """每个月、每个风险腿一行。权重为组合比例，差额为原 WALK 减该腿反事实。"""
    if not hasattr(a, "marks"):
        raise RuntimeError("请先完成 experiment.build()")
    assert tuple(a.names[:6]) == ASSETS
    def read(name):
        return pd.read_csv(ROOT / name, float_precision="round_trip")
    anchors = read("anchors.csv")
    refs = read("ref_targets.csv")
    selected = read("annual_choices.csv").set_index("year").selected.to_dict()
    def panel(frame, key):
        g = frame.loc[frame.key == key]
        assert g.signal.tolist() == [a.days[t] for t in a.marks]
        return g[FIELDS].to_numpy()
    full_ref = panel(anchors, "FULL")
    walk_ref = panel(anchors, "WALK")
    first_ref = panel(anchors, "FIRST")
    np.testing.assert_allclose(walk_ref, panel(refs, "WALK"), atol=1.e-11, rtol=0)
    months = np.asarray(a.days, dtype="U7")
    ends = np.r_[months[:-1] != months[1:], True]
    sleeve = a.st.shadow_portfolio(a.op, a.cl, ends)
    sr = a.st.returns(sleeve)
    D = np.eye(7)[[1, 2]] - np.eye(7)[6]
    rows = []
    for i, t in enumerate(a.marks):
        g = a.goals[i]
        limit = a.limit[i]
        mode = selected[a.yearmap[i]]
        guard = bool(a.guard[t])
        r = a.ret[t-209:t+1]
        c = a.st.covariance(r, .25)
        c5 = a.st.covariance(sr[t-209:t+1], .25)
        c_ann = c * 252
        C = D @ c @ D.T
        bad = np.argsort(r @ full_ref[i, :7])[:11]
        costs = np.maximum(0., -(r[bad][:, EQ] - r[bad][:, [6]]).mean(0))
        trend = np.sign(np.log(sleeve[t-21] / sleeve[t-210]))
        excess = np.log(sleeve[t] / sleeve[t-126]) - np.log1p(r[-126:, 6]).sum()
        vol = sr[t-62:t+1].std(0, ddof=1) * np.sqrt(252)
        strong = (excess > 0) & (a.st.rank(excess) <= 2) & (a.st.rank(vol) <= 2)
        if guard:
            strong[4] = False
        mom = np.mean([np.log(a.cl[t] / a.cl[t-n]) for n in (63, 126, 252)], axis=0)
        good = mom > mom[6]
        eligible = [j for j in range(1, 5) if good[j] and not (j == 4 and guard)]
        chosen = max(eligible, key=lambda j: mom[j]) if eligible else None
        def upstream(direction, bonus):
            return a.st.candidate(g["stock_budget"], c5, direction, bonus, a.core.RULES)[0] * g["scale"]
        def downstream(raw, block=None):
            base, received = _first(raw, good, chosen, block, guard, c_ann, limit)
            annual = _annual(base, mode, c, costs, C)
            return _pre(annual), received, base, annual
        raw = upstream(trend, strong)
        walk, received, base, current = downstream(raw)
        np.testing.assert_allclose(base, first_ref[i], atol=1.e-10, rtol=0)
        np.testing.assert_allclose(current, walk_ref[i], atol=1.e-10, rtol=0)
        for j, leg in enumerate(LEGS):
            pos = bool(trend[j] > 0)
            if pos or strong[j]:
                direction, bonus = trend.copy(), strong.copy()
                direction[j] = min(0., direction[j])
                bonus[j] = False
                without = upstream(direction, bonus)
                off, off_received, _, _ = downstream(without)
            else:
                without, off, off_received = raw, walk, received
            full = downstream(without, j)[0] if chosen == j and off_received > 0 else off
            which = EQ if j == 0 else [j]
            row = dict(i=i, signal=a.days[t], leg=leg, template=mode,
                       stock_budget=g["stock_budget"], scale=g["scale"], limit=limit,
                       guard_DBC=int(guard), trend_sign=int(trend[j]), positive_momentum=int(pos),
                       rv10_eligible=int(strong[j]), first_eligible=int(j in eligible),
                       first_selected=int(chosen == j), first_received=received if j == chosen else 0.,
                       off_first_received=off_received if j == chosen else 0.,
                       signed_delta_off=float((walk-off)[which].sum()),
                       signed_delta_full=float((walk-full)[which].sum()),
                       walk_error=float(np.abs(current-walk_ref[i]).max()))
            for label, w in (("walk", walk), ("off", off), ("full", full)):
                row.update({label+"_"+asset: value for asset, value in zip(ASSETS, w)})
            rows.append(row)
    return pd.DataFrame(rows)
