"""PR10-TV20-LITE@1.0.0。仅需七资产价格。运行 python -B replay.py。"""
import argparse
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

import math_core as core
import monthly
import p07c

ROOT = Path(__file__).resolve().parent
SY = list(core.SYMBOLS)
FEE = {"regular": 10, "low": 5, "high": 20, "shares": 10, "weight": 10}


def inputs(path):
    p = pd.read_csv(path, float_precision="round_trip")
    days = p.date.to_numpy()
    if not len(days) or not (days[1:] > days[:-1]).all():
        raise ValueError("交易日历缺失、重复或乱序")
    op, cl = (
        np.ascontiguousarray(p[[side + "_" + x for x in SY]].values, dtype=float)
        for side in ("open", "close")
    )
    if not np.isfinite(op + cl).all() or min(op.min(), cl.min()) <= 0:
        raise ValueError("缺少有效的正数报价")
    month = days.astype("U7")
    marks = np.flatnonzero(month[1:] != month[:-1])
    marks = marks[days[marks + 1] >= "2008-06-02"]
    if len(marks) == 0 or marks[0] < 252 or days[marks[0] + 1] != "2008-06-02":
        raise ValueError("需要完整预热及冻结起点")
    return days, (
        op,
        cl,
        core.commodity_guard(cl[:, 4], core.RULES["ma"]),
        marks,
        np.r_[month[1:] != month[:-1], True],
    )


def execute(market, plan, mode="regular", fixed=None, defer=False, detail=False):
    """冻结收盘股数，按下一开盘先卖后买，剩余资金按 BIL 总回报结算。"""
    op, cl, guard, marks, _ = market
    delay = 2 if mode in ("shares", "weight") else 1
    start = marks[0] + 1
    u = held = np.zeros(6)
    cash = nav = 1.0e5
    prior = np.zeros(6, bool)
    pending = {}
    deferred = {}
    orders = []
    rebalance = set(marks)
    values = np.empty(len(cl) - start)
    ledger = np.empty((len(values), 17)) if detail else None
    for t in range(start - 1, len(cl)):
        if t >= start:
            last = nav
            opening = op[t, :6]
            change = op[t, 6] / cl[t - 1, 6]
            overnight = cash * (change - 1.0)
            cash = cash * change if defer else cash + overnight
            if detail:
                pnl = u * (opening - cl[t - 1, :6])
                gross = fee = 0.0
            if t in pending:
                signal, kind, w, req = pending.pop(t)
                if mode == "weight":
                    req = last * w / cl[t - 1, :6]
                if kind == "guard":
                    with_dbc = u.copy()
                    with_dbc[4] = req[4]
                    req = with_dbc
                elif mode == "shares":
                    req = fixed[signal]
                new, cash, gross, fee = core.settle(u, cash, req, opening, FEE[mode] / 10000)
                if detail:
                    flow = (new - u) * opening
                    orders.append(
                        [mode, signal, t, kind, int(kind == "month"), gross, fee, *flow, -flow.sum(), *req]
                    )
                u = new
            change = cl[t, 6] / op[t, 6]
            carry = cash * (change - 1.0)
            cash = cash * change if defer else cash + carry
            amt = u * cl[t, :6]
            # 延卖影子的股数与正常扣费净值沿用各自原运算次序。
            nav = u @ cl[t, :6] + cash if defer else amt.sum() + cash
            values[t - start] = nav
            held = amt / nav
            if cash < 0 or u.min() < 0 or nav <= 0:
                raise ArithmeticError("不可行的库存或资金")
            if detail:
                pnl += u * (cl[t, :6] - opening)
                if abs(nav - last - pnl.sum() - overnight - carry + fee) > 1e-7:
                    raise ArithmeticError("资金未对平")
                ledger[t - start] = [nav, fee, gross / last, *held, cash / nav, *pnl, overnight + carry]
        if t + delay >= len(cl):
            continue
        if t in plan:
            item = plan[t]
            if defer:
                item, prior = monthly.deferred(item, held, prior, guard[t])
                deferred[t] = item
            w, raw = item[0][:6], item[1]
            req = nav * w / cl[t, :6]
            if fixed is not None and mode == "regular":
                fixed[t] = req.copy()
            pending[t + delay] = (t, "month" if t in rebalance else "event", w, req)
        elif raw > 0 and guard[t] != guard[t - 1]:
            w = held.copy()
            if guard[t]:
                w[4] = min(w[4], raw * 0.5)
            else:
                w[4] += max(0.0, min(raw - w[4], 0.30 - w[4], cash / nav))
            req = u.copy()
            req[4] = nav * w[4] / cl[t, 4]
            pending[t + delay] = (t, "guard", w, req)
    return values / np.r_[1.0e5, values[:-1]] - 1, deferred, ledger, orders


def annual(days, market, books):
    marks = market[3]
    samples = days[marks[0] + 1 :]
    year = samples.astype("U4").astype(int)
    streams = {(k, m): execute(market, v, m)[0] for k, v in books.items() for m in ("regular", "high")}
    chosen = {}
    training = []
    for y in np.unique(year):
        winner, top = "FIRST", 0.0
        if y >= 2014:
            ix = (year >= y - 5) & (year < y)
            span = samples[ix]
            years = ((date.fromisoformat(span[-1]) - date.fromisoformat(span[0])).days + 1) / 365.2425

            def stats(k, m):
                r = streams[k, m][ix]
                nav = np.r_[1.0, np.cumprod(1.0 + r)]
                return (
                    np.expm1(np.log1p(r).sum() / years),
                    (1 - nav / np.maximum.accumulate(nav)).max(),
                    -np.sort(r)[: int(np.ceil(0.05 * len(r)))].mean(),
                )

            hurdles = {m: stats("FIRST", m)[0] for m in ("regular", "high")}
            for k in monthly.MENU[1:]:
                eligible = True
                gain = []
                for m in ("regular", "high"):
                    cagr, dd, es = stats(k, m)
                    eligible &= dd <= 0.1524 and es <= 0.0125856
                    gain.append(cagr - hurdles[m])
                training.append([y, k, int(eligible), min(gain)])
                if eligible and min(gain) > top:
                    winner, top = k, min(gain)
        chosen[y] = winner
    walk = {t: books[chosen[int(days[t + 1][:4])]][t] for t in marks}
    return walk, chosen, training


def plan(days, market):
    op, cl, guard, marks, _ = market
    books = monthly.templates(market)
    walk, chosen, training = annual(days, market, books)
    shadow = execute(market, walk, defer=True)[1]
    daily = execute(market, shadow)[0]
    raw = {}
    for t, (w, dbc, limit, _) in shadow.items():
        x = w[:6].copy()
        x[4] = dbc
        raw[t] = (x, limit)
    r = core.returns(cl)

    def cov(t):
        return core.covariance(r[t - 209 : t + 1], 0.25) * 252

    orders = {}
    states = []
    for t, old, new, scale, clear, vol, target in p07c.signals(daily, raw, guard, cov):
        states.append([t, old, new, scale, clear, vol])
        if target is not None:
            orders[t] = target
    return orders, states, daily, shadow, walk, chosen, training, books


def report(days, market):
    """生成核验用矩阵。收益、成本、延迟和持仓都来自计算结果。"""
    goals, signals, shadow_returns, shadow, walk, chosen, training, books = plan(days, market)
    _, cl, _, marks, _ = market
    start = marks[0] + 1
    dates = days[start:]
    rf = cl[start:, 6] / cl[start - 1 : -1, 6] - 1
    spy = cl[start:, 0] / cl[start - 1 : -1, 0] - 1
    out = {}
    out["annual"] = pd.DataFrame(chosen.items(), columns=["year", "selected"])
    out["training"] = pd.DataFrame(training, columns=["year", "template", "eligible", "score"])
    out["upstream"] = pd.DataFrame(
        [
            [key, days[t], *q[0], q[1], q[2]]
            for key, targets in dict(**books, WALK=walk, L02c=shadow).items()
            for t, q in targets.items()
        ],
        columns=["key", "signal", *SY, "raw_DBC", "limit"],
    )
    states = pd.DataFrame(
        signals, columns=["decision", "old_level", "new_level", "scale", "pending", "sigma20"]
    )
    states["decision"] = days[states.decision.to_numpy()]
    states["closed_return"] = np.r_[np.nan, shadow_returns[:-1]]
    out["states"] = states
    monthly_days = set(marks)
    targets = []
    for t, old, new, scale, _, _ in signals:
        if t in goals:
            w, dbc, limit, cov = goals[t]
            var = w * (cov @ w)
            targets.append(
                [
                    days[t],
                    days[t + 1],
                    int(t in monthly_days),
                    scale,
                    *w,
                    dbc,
                    p07c.stock_rc(w, cov),
                    limit,
                    np.sqrt(var.sum()),
                    *(var / var.sum()),
                ]
            )
    out["targets"] = pd.DataFrame(
        targets,
        columns=[
            "signal",
            "execution",
            "monthly",
            "scale",
            *SY,
            "raw_DBC",
            "stock_rc",
            "limit",
            "vol",
            *["rc_" + s for s in SY],
        ],
    )
    fixed = {}
    trades = []
    scores = []
    series = {"date": dates, "L02c_regular": shadow_returns}
    for mode, fee in FEE.items():
        r, _, ledger, tx = execute(market, goals, mode, fixed, detail=True)
        trades += tx
        series[mode] = r
        if mode == "regular":
            out["ledger"] = pd.DataFrame(
                ledger, columns=["nav", "fee", "turnover", *SY, *["pnl_" + s for s in SY]]
            ).assign(date=dates)
        for label, mask in [("full", dates >= "2008"), ("since2014", dates >= "2014")]:
            if not mask.any():
                continue
            d = dates[mask]
            years = ((date.fromisoformat(d[-1]) - date.fromisoformat(d[0])).days + 1) / 365.2425
            score = core.risk_metrics(d, r[mask], rf[mask])
            scores.append(
                dict(
                    mode=mode,
                    bps=fee,
                    window=label,
                    **score,
                    stock=ledger[mask, 3].mean() + ledger[mask, 8].mean(),
                    **dict(zip(SY, ledger[mask, 3:10].mean(0))),
                    turnover=ledger[mask, 2].sum() / years,
                    fee=ledger[mask, 1].sum(),
                    beta=np.cov(r[mask], spy[mask])[0, 1] / np.var(spy[mask], ddof=1)
                )
            )
    out["returns"] = pd.DataFrame(series)
    orders = pd.DataFrame(
        trades,
        columns=[
            "mode",
            "signal",
            "execution",
            "kind",
            "monthly",
            "turnover_usd",
            "fee",
            *SY,
            *["req_" + s for s in SY[:6]],
        ],
    )
    for col in ("signal", "execution"):
        orders[col] = days[orders[col].to_numpy()]
    out["orders"] = orders
    out["metrics"] = pd.DataFrame(scores)
    return out


def main():
    cli = argparse.ArgumentParser(description="复算 PR10-07-TV。默认只读取原始七资产复权面板。")
    cli.add_argument("--prices", type=Path, default=ROOT / "etf_prices.csv")
    cli.add_argument("--out", type=Path, default=ROOT / "replay")
    args = cli.parse_args()
    results = report(*inputs(args.prices))
    args.out.mkdir(parents=True, exist_ok=True)
    for name, frame in results.items():
        frame.to_csv(args.out / (name + ".csv"), encoding="utf-8-sig", index=False)
    print(
        results["metrics"]
        .query("window=='full'")[["mode", "cagr", "max_drawdown", "sortino", "calmar", "sharpe"]]
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
