"""Fractional-share, self-financing daily replay. No brokerage or data access."""
from dataclasses import dataclass
from datetime import date
import numpy as np

from .soxx_open_support import rank, week_ends


@dataclass(frozen=True)
class Rule:
    horizon: int
    slots: int
    leverage: float
    vehicle: str = 'leaders'
    trend: bool = True
    delay: int = 0
    fill: str = 'all'


def plans(p, start, stop, rule, exclude=None, skip=None):
    """Map the scheduled open to the signal as known at the previous close."""
    events = {}
    stage = 0
    last = []
    for i in week_ends(p.days):
        trade = i + 1 + rule.delay
        if i < start or trade > stop:
            continue
        gain, leaders = rank(p, i, rule.horizon)
        leaders = [j for j in leaders if p.symbols[j] != exclude]
        positive = gain > 0 or not rule.trend
        stage = min(3, stage+1) if positive else max(0, stage-1)
        weights = np.zeros(len(p.symbols))
        if positive:
            last = leaders[:rule.slots]
        else:
            # Never add a new name while reducing risk.
            last = [j for j in last if p.members[i, j]]
        budget = rule.leverage * stage/3
        weights[last] = budget/rule.slots
        if rule.vehicle == 'sector':
            weights[0] = weights.sum()
            weights[1:] = 0
        elif rule.vehicle == 'pool':
            whole = np.flatnonzero(p.members[i] & np.isfinite(p.closes[i]))
            amount = weights.sum()
            weights[:] = 0
            if len(whole):
                weights[whole] = amount / len(whole)
        elif rule.vehicle == 'passive':
            weights[:] = 0
            weights[0] = rule.leverage
            positive = True
        if skip and skip[0] <= p.days[trade] <= skip[1]:
            # Revert the selection to the sector control during this period.
            weights[0] = weights.sum()
            weights[1:] = 0
        events[trade] = (i, stage, positive, weights)
    return events


def execute(value, target, nav, cap, fee, mode):
    """Sells release budget only when filled. Cap purchases including trading fees."""
    sales = np.maximum(0., value-target)
    asks = np.maximum(0., target-value)
    if mode in ('half', 'blocked'):
        sales *= .5 if mode == 'half' else 0.
    if mode == 'half':
        asks *= .5
    # For a buy-first arrival the sell leg cannot yet finance the buy.
    credit = 0. if mode == 'buy_first' else sales.sum()
    room = cap*(nav-fee*credit) - (value.sum()-credit)
    available = max(0., room / (1 + fee*cap))
    fills = asks*min(1., available/max(1e-15, asks.sum()))
    trades = fills-sales
    return trades, float(fee*np.abs(trades).sum()), float((asks-fills).sum())


def replay(p, first, end, rule, cost, *, seed=100000., exclude=None, skip=None):
    lo, hi = p.days.index(first), p.days.index(end)
    events = plans(p, lo, hi, rule, exclude, skip)
    cash, equity = seed, seed
    fee, apr = cost
    cap = 1. if rule.leverage <= 1 else 1.70
    q = np.zeros(len(p.symbols))
    days = list(p.days[lo:hi+1])
    rows, orders = [], []
    exposure = [0.]
    nav = [seed]
    pnl = np.zeros_like(q)
    previous = 0.
    for k in range(lo+1, hi+1):
        prev, day = p.days[k-1], p.days[k]
        mark = p.closes[k-1]
        op, cl = p.opens[k], p.closes[k]
        held = q > 0
        inventory = np.stack([mark, op, cl])[:, held]
        if not np.isfinite(inventory).all() or np.any(inventory <= 0):
            raise ValueError(f'Unpriced inventory on {day}')
        opened = np.where(held, q*op, 0.)
        prior = np.where(held, q*mark, 0.)
        gap = opened-prior
        elapsed = (date.fromisoformat(day)-date.fromisoformat(prev)).days
        interest = max(-cash, 0.)*apr*elapsed/365
        cash -= interest
        before = cash + opened.sum()
        if before <= 0:
            raise ValueError(f'Insolvent open {day}')
        target = opened.copy()
        reason, stage, signal = '', None, None
        if k in events:
            i, stage, positive, w = events[k]
            reason, signal = 'weekly', p.days[i]
            # Size the planned order before the open, with no knowledge of the gap.
            if not np.isfinite(p.closes[i, w > 0]).all():
                raise ValueError(f'Unpriced signal on {signal}')
            shares = np.divide(w*nav[i-lo], p.closes[i], out=np.zeros_like(q), where=w > 0)
            if not np.isfinite(op[shares > 0]).all() or (op[shares > 0] <= 0).any():
                raise ValueError(f'Unpriced entry on {day}')
            target = np.where(shares > 0, shares*op, 0.)
            if not positive:
                target = np.minimum(target, opened)
        # Newly disclosed removals take precedence over weekly orders.
        removed = ~p.members[k-1].copy()
        removed[0] = False
        if np.any(((target > 0) | held) & removed):
            reason += '+removed'
            target[removed] = 0
        # Precommitted daily open constraint, never used for stock selection.
        risk = max(previous, opened.sum()/before)
        if risk > cap + 1e-10:
            reason += '+cap'
            reduction = min(rule.leverage/risk, (cap*before/opened.sum()-cap*fee)/(1-cap*fee))
            target = np.minimum(target, opened*max(0., reduction))
        trades, charge, clipped = execute(opened, target, before, cap, fee, rule.fill)
        after = opened + trades
        cash -= trades.sum()+charge
        q = np.divide(after, op, out=np.zeros_like(q), where=after > 0)
        if not np.isfinite(cl[q > 0]).all() or (cl[q > 0] <= 0).any():
            raise ValueError(f'Unpriced close on {day}')
        closing = np.where(q > 0, q*cl, 0.)
        # Repeated 50% exits can leave an unrepresentable fraction of equity.
        # Write off at the last valid close, with no proceeds or assumed fill.
        dust = (closing > 0.) & (closing < np.spacing(nav[-1]))
        writeoff = float(closing[dust].sum())
        closing[dust] = 0.
        q[dust] = 0.
        change = gap + closing-after
        pnl += change
        equity = cash + closing.sum()
        err = equity-nav[-1] - (change.sum()-interest-charge)
        if abs(err) > 1e-9*nav[-1] or equity <= 0 or np.min(q) < 0:
            raise ValueError(f'Ledger mismatch or non-positive NAV on {day}')
        previous = closing.sum()/equity
        ratio = after.sum()/(before-charge)
        # Scenario only: correlated gap and maintenance on shocked inventory.
        def cushion(gross):
            return 1. - gross*(.30 + .30*.70)
        rows.append(dict(day=day, nav=equity, cash=cash, gross=previous,
            open_gross=ratio, peak_name=closing.max()/equity,
            turn=np.abs(trades).sum()/nav[-1], fee=charge, interest=interest,
            clipped=clipped, pre_gross=opened.sum()/before,
            guard=min(cushion(previous), cushion(ratio), cushion(opened.sum()/before)),
            pnl=change.sum(), writeoff=writeoff, error=err))
        if reason:
            def sparse(v):
                return {p.symbols[j]:float(v[j]) for j in np.flatnonzero(v)}
            orders.append(dict(day=day, signal=signal or prev, stage=stage, reason=reason,
                target=sparse(target), filled=sparse(trades), remaining=sparse(target-after),
                close_weights=sparse(closing/equity), cost=charge))
        exposure.append(previous)
        nav.append(equity)
    return dict(days=days, nav=np.array(nav), gross=np.array(exposure), rows=rows,
                orders=orders, pnl={s:v for s,v in zip(p.symbols,pnl) if v})
