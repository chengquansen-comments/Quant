"""从总回报价格重建年度结构和延后卖出的月末目标，无策略结果输入。"""
import numpy as np
import math_core as core
from p07c import stock_rc, EQUITY, fit

# 原次序兼作得分相等时的优先级，不以历史上是否入选为由删减。
MENU = ("FIRST", "V-PAIR", "H-PAIR", "ADD-TAIL", "PAIR", "JOINT", "GUARD", "JOINT-G", "HEDGE-G")


def first(x, prices, cov, limit, guard):
    """防御资产减出的资金优先给得分最高的一只合格资产。"""
    momentum = np.mean([np.log(prices[-1] / prices[-1 - n]) for n in (63, 126, 252)], axis=0)
    good = momentum > momentum[-1]
    free = 0.5 * x[1:5] * (~good[1:5])
    w = x.copy()
    w[1:5] -= free
    eligible = [j for j in range(1, 5) if good[j] and not (j == 4 and guard)]
    if eligible:
        j = max(eligible, key=lambda i: momentum[i])
        space = 0.65 - w[1:3].sum() if j < 3 else 0.30 - w[j]
        if space > 1e-12 and free.sum() >= 1e-12:
            w[j] += min(free.sum(), space)
    low = w.copy()
    low[EQUITY] = 0.0

    def target(k):
        return core.protected(low + k * (w - low), guard, 0.5)

    k = fit(lambda v: stock_rc(target(v), cov) <= limit + 1e-10, 42)
    return core.protected(w, guard, 0.5) if k == 1 else target(k)


def choices(initial, raw_dbc, history, limit):
    """同一防御底仓上的原八个可选结构。FULL 仅用于确定尾部日期。"""
    c = core.covariance(history, 0.25)
    b = initial[1:3]
    d = np.eye(7)[[1, 2]] - np.eye(7)[6]
    bonds = d @ c @ d.T
    hedge = (history[np.argsort(history[:, 0])[:21]] @ d.T).mean(0)
    half = 0.5 * b[1]
    z = bonds[0, 1] * half
    long = (np.sqrt(z * z + bonds[0, 0] * (b @ bonds @ b - bonds[1, 1] * half * half)) - z) / bonds[0, 0]
    release = b.sum() - half - long
    reserve = raw_dbc - initial[4]
    current = initial[EQUITY]
    mix = current / current.sum()
    available = max(0.0, min(initial[-1] - reserve, 0.65 - current[0] - current[1]))
    jump = np.zeros(7)
    jump[EQUITY] = mix * available
    jump[-1] = -available
    full = initial.copy()
    if available > 1e-10:
        alpha = fit(lambda v: stock_rc(initial + jump * v, c * 252) <= limit + 2e-10, 37)
        order = mix * (available * alpha)
        full[EQUITY] += order
        full[-1] -= order.sum()
    bad = np.argsort(history @ full)[:11]
    loss = np.maximum(0, -(history[bad][:, EQUITY] - history[bad][:, [6]]).mean(0))
    tail = loss[0] / loss.sum() if loss.sum() > 0 else 0.5

    def ok(w):
        return stock_rc(w, c) <= limit + 2e-10

    def es(w):
        v = history @ w
        return -np.partition(v, 10)[:11].mean()

    basket = {"FIRST": initial}
    for name in MENU[1:]:
        w = initial.copy()
        compress = name in ("V-PAIR", "JOINT", "JOINT-G")
        if name in ("H-PAIR", "HEDGE-G"):
            compress = hedge.min() > 0 and hedge @ [long, half] >= hedge @ b
        if compress and release > 0:
            w[1:3] = long, half
            w[6] += release
        spare = max(0.0, w[6] - reserve)
        gold = 0.0 if name in ("GUARD", "ADD-TAIL") else min(0.30 - w[3], 0.5 * spare)
        w[3] += gold
        w[6] -= gold

        def shifted(delta):
            q = w.copy()
            q[EQUITY] += delta
            q[6] -= delta.sum()
            return q

        if not ok(w):
            start, stop = shifted(-current), w
        else:
            amount = max(0.0, min(0.65 - current.sum(), spare - gold))
            q = tail if name in ("ADD-TAIL", "JOINT", "JOINT-G", "HEDGE-G") else mix[1]
            start, stop = w, shifted(np.array([1.0 - q, q]) * amount)
        k = fit(lambda v: ok(start + v * (stop - start)))
        final = start + k * (stop - start)
        if name in ("GUARD", "JOINT-G", "HEDGE-G") and es(final) > 0.0125856:
            k = fit(lambda v: es(initial + v * (final - initial)) <= 0.0125856)
            final = initial + k * (final - initial)
            if not ok(final):
                final = initial.copy()
        basket[name] = final
    return basket


def templates(market):
    opens, close, guard, marks, ends = market
    proxy = core.shadow_portfolio(opens, close, ends)
    sr = core.returns(proxy)
    ret = core.returns(close)
    books = {name: {} for name in MENU}
    for t in marks:
        x, limit = core.signal(t, proxy, sr, ret, guard[t], core.RULES)
        history = ret[t - 209 : t + 1]
        cov = core.covariance(history, 0.25) * 252
        w = first(x, close[t - 252 : t + 1], cov, limit, guard[t])
        raw = w[4] * (2 if guard[t] else 1)
        for name, y in choices(w, raw, history, limit).items():
            books[name][t] = (y, raw, limit, cov)
    return books


def deferred(target, held, prior, guard):
    """只延期非商品卖单的一半，连续两个月不能对同一腿重复延期。"""
    w, raw, limit, cov = target
    base = w[:6].copy()
    base[4] = raw
    add = (held - base).clip(min=0) * (~prior) * 0.5
    buys = (base - held).clip(min=0)
    add[4] = buys[4] = 0.0
    free = max(0.0, 1.0 - base.sum())
    if add.sum() > free + buys.sum():
        add = add / add.sum() * (free + buys.sum())
    fund = buys / buys.sum() * max(0.0, add.sum() - free) if buys.sum() > 0 else buys
    q = np.maximum(base + add - fund, 0.0)
    for group, cap in zip(([0, 5], [1, 2], [3], [4]), core.RULES["capital_caps"]):
        if q[group].sum() > cap:
            q[group] *= cap / q[group].sum()

    def scaled(k):
        y = q.copy()
        y[EQUITY] *= k
        return core.protected(y, guard, 0.5)

    scale = fit(lambda v: stock_rc(scaled(v), cov) <= limit + 1.0e-10)
    final = scaled(scale)
    return (final, raw, limit, cov), (final[:6] > base + 1e-9) & (add > 0)
