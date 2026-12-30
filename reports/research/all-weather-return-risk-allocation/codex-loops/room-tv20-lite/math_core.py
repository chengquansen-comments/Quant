"""上游底仓的纯数学函数，继承冻结的数值次序。"""
from datetime import date
import numpy as np

SYMBOLS = ("SPY", "TLT", "IEF", "GLD", "DBC", "QQQ", "BIL")
GROUP = np.array([0, 1, 1, 2, 3])  # 目标资金约束合并两种期限的国债
STOCK = [0, 5]
EPS = 2e-9
RULES = {
    "lookback": 210,
    "shrink": 0.25,
    "momentum_skip": 21,
    "tilt": 0.4375,
    "max_gold_shift": 0.05,
    "strength": 126,
    "volatility": 63,
    "maximum_bonus": 0.1,
    "ma": [20, 120],
    "commodity_haircut": 0.5,
    "capital_caps": [0.65, 0.65, 0.3, 0.3],
    "equity_floor_for_limit": 0.55,
    "reserve_scale": 0.95,
    "strategic_stock": [0.4, 0.6],
}


def returns(prices):
    """开头的 0 只作对齐，不进入首个估计窗口。"""
    return np.vstack([np.zeros_like(prices[0]), prices[1:] / prices[:-1] - 1])


def shadow_portfolio(opens, closes, month_close):
    """信号股票组每月等资金重置，隔夜收益归旧持仓，盘中收益归新持仓。"""
    equity = np.ones(len(opens))
    shares = 0.5 / closes[0, STOCK]
    for t in range(1, len(opens)):
        if month_close[t - 1]:
            value = shares @ opens[t, STOCK]
            shares = value * 0.5 / opens[t, STOCK]
        equity[t] = shares @ closes[t, STOCK]
    return np.column_stack((equity, closes[:, 1:5]))


def commodity_guard(prices, windows):
    """均线相等时沿用前态，首次具备完整历史前不触发。"""
    fast, slow = windows
    guard = np.zeros(len(prices), dtype=bool)
    for t in range(slow - 1, len(prices)):
        level = prices[t - fast + 1 : t + 1].mean() - prices[t - slow + 1 : t + 1].mean()
        guard[t] = level < 0 if level else guard[t - 1]
    return guard


def covariance(history, shrink):
    sample = np.cov(history, rowvar=False, ddof=1)
    return (1 - shrink) * sample + shrink * np.diag(np.diag(sample))


def euler(weights, cov):
    raw = weights * (cov @ weights)
    return raw / raw.sum()


def risk_budget(cov, budget):
    """迭代求解每个正权重，使 w_i (Σw)_i / (wᵀΣw) 接近指定预算。"""
    diagonal = np.diag(cov)
    if min(budget) <= 0 or min(diagonal) <= 0 or not np.isclose(sum(budget), 1):
        raise ValueError("预算或方差无效")
    w = np.sqrt(budget / diagonal)
    for _ in range(250):
        for j in range(len(w)):
            other = cov[j] @ w - diagonal[j] * w[j]
            root = np.sqrt(other * other + 4 * diagonal[j] * budget[j])
            w[j] = 2 * budget[j] / (root + other) if other >= 0 else (root - other) / (2 * diagonal[j])
        if abs(euler(w, cov) - budget).max() < 1e-10:
            return w / w.sum()
    raise ArithmeticError("风险预算求解未收敛")


def cap(w, limits):
    """已触及上限的组固定，其余资金按未受限各组原比例重新分配。"""
    gross = np.bincount(GROUP, weights=w)
    taken = np.zeros(len(limits))
    free = np.ones(len(limits), dtype=bool)
    while free.any():
        tentative = gross[free] * (1 - taken.sum()) / gross[free].sum()
        hit = np.flatnonzero(free)[tentative > limits[free]]
        if not len(hit):
            taken[free] = tentative
            break
        taken[hit] = limits[hit]
        free[hit] = False
    return w * (taken / gross)[GROUP]


def rank(x):
    return np.argsort(np.argsort(-x, kind="stable"), kind="stable") + 1


def candidate(stock_budget, covariance5, trend, strong, settings):
    """依次执行风险平价、资金动量、长债转黄金、强势增配和股票组分拆。"""
    limits = np.array(settings["capital_caps"])
    budget = np.r_[stock_budget, (1 - stock_budget) * np.array([3, 2, 5, 5]) / 15]
    initial = cap(risk_budget(covariance5, budget), limits)
    tilted = cap(initial * (1 + settings["tilt"] * trend), limits)
    after = tilted.copy()
    move = min(settings["max_gold_shift"], after[1], max(0.0, limits[2] - after[3]))
    after[1] -= move
    after[3] += move
    w = after.copy()
    free = w[~strong].sum()
    bonus = np.zeros_like(w)
    if strong.any() and free > 0.0:
        bonus[strong] = min(settings["maximum_bonus"], free) / strong.sum()
        for group in np.unique(GROUP[strong]):
            chosen = GROUP == group
            space = max(0.0, limits[group] - w[chosen].sum())
            bonus[chosen] *= min(1.0, space / bonus[chosen].sum())
        w[~strong] *= 1.0 - bonus.sum() / free
        w += bonus
    q = 0.5 if stock_budget == settings["strategic_stock"][0] else 1.0
    assets = np.r_[(1 - q) * w[0], w[1:], q * w[0]]
    return assets


def protected(raw, guard, haircut):
    w = raw.copy()
    if guard:
        w[4] *= 1 - haircut
    bil = 1.0 - w.sum()
    if bil < -1e-10:
        raise ValueError("目标权重合计超过资金")
    return np.r_[w, max(0.0, bil)]


def signal(t, sleeve_prices, sleeve_returns, market_returns, guard, settings):
    """月末决策。t 当日收盘为可读取的最后时点。"""
    window = settings["lookback"]
    if t < window:
        raise ValueError("未完成预热")
    view = slice(t - window + 1, t + 1)
    c5 = covariance(sleeve_returns[view], settings["shrink"])
    c7 = covariance(market_returns[view], settings["shrink"]) * 252
    trend = np.sign(np.log(sleeve_prices[t - settings["momentum_skip"]] / sleeve_prices[t - window]))
    n = settings["strength"]
    excess = (
        np.log(sleeve_prices[t] / sleeve_prices[t - n])
        - np.log1p(market_returns[t - n + 1 : t + 1, 6]).sum()
    )
    vol = sleeve_returns[t - settings["volatility"] + 1 : t + 1].std(axis=0, ddof=1) * np.sqrt(252)
    strong = (excess > 0) & (rank(excess) <= 2) & (rank(vol) <= 2)
    if guard:
        strong[4] = False
    options = [candidate(b, c5, trend, strong, settings) for b in settings["strategic_stock"]]

    def evaluate(raw):
        y = protected(raw, guard, settings["commodity_haircut"])
        rc = euler(y, c7)
        return rc[STOCK].sum() / rc[:-1].sum(), y, rc

    # 先按未留储备的常规档确定股票风险上限，再检查预留 5% 是否可行。
    ref = evaluate(options[0])[0]
    limit = max(settings["equity_floor_for_limit"], ref)
    scale = settings["reserve_scale"]
    if evaluate(options[0] * scale)[0] > limit + EPS:
        scale = 1.0
    a = evaluate(options[1] * scale)[0]
    state = int(a <= limit + EPS)
    return options[state] * scale, limit


def settle(shares, cash, requested, opening, cost):
    """先卖后买，净划入或划出短债按同样单边费率收费。"""
    change = requested - shares
    sold = np.maximum(-change, 0.0)
    wanted = np.maximum(change, 0.0)
    sale = float(sold @ opening)
    buy = float(wanted @ opening)
    # 买入额高于卖出额时，换入风险资产与卖出短债各收一次手续费。
    ceiling = (cash + sale) / (1 + 2 * cost) if cash >= 2 * cost * sale else cash + sale * (1 - 2 * cost)
    ratio = min(1.0, max(0.0, ceiling) / buy) if buy else 1.0
    buy *= ratio
    turnover = sale + buy + abs(sale - buy)
    fees = turnover * cost
    return shares - sold + wanted * ratio, max(0.0, cash + sale - buy - fees), turnover, fees


def risk_metrics(dates, ret, rf):
    years = ((date.fromisoformat(dates[-1]) - date.fromisoformat(dates[0])).days + 1) / 365.2425
    v = np.r_[1.0, np.cumprod(1.0 + ret)]
    dd = 1 - v / np.maximum.accumulate(v)
    e = ret - rf
    downside = np.sqrt(np.mean(np.minimum(e, 0.0) ** 2))
    ann = np.expm1(np.log1p(ret).sum() / years)
    deepest = np.argmax(dd)
    peak = np.argmax(v[: deepest + 1])
    recovered = np.flatnonzero(v[deepest:] >= v[peak])
    return dict(
        first=dates[0],
        last=dates[-1],
        days=len(ret),
        return_total=v[-1] - 1,
        cagr=ann,
        volatility=np.std(ret, ddof=1) * np.sqrt(252),
        max_drawdown=dd.max(),
        sortino=e.mean() * np.sqrt(252) / downside,
        calmar=ann / dd.max() if dd.max() > 0 else None,
        sharpe=e.mean() * np.sqrt(252) / np.std(e, ddof=1),
        daily_es95=-np.sort(ret)[: int(np.ceil(0.05 * len(ret)))].mean(),
        peak_date=dates[peak - 1] if peak else "期初",
        trough_date=dates[deepest - 1] if deepest else "期初",
        recovered_date=dates[deepest + recovered[0] - 1] if len(recovered) else "未恢复",
    )
