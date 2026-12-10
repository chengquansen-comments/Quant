"""Replay preregistered cash-budget and fixed-capital research ledgers."""
from dataclasses import dataclass
import math

import numpy as np


@dataclass(frozen=True)
class Path:
    equity: np.ndarray
    cash: np.ndarray
    units: np.ndarray
    nav: np.ndarray
    external: np.ndarray
    trades: list
    pending: dict | None


def replay(dates, close, risk, identifier, mode, rules, every, scenario, omitted=None):
    """Use only the current session's price and risk when scheduling an action."""
    n = len(dates)
    equity, cash_path, units, nav, external = np.zeros((5, n))
    trades = []
    cash = btc = previous_equity = 0.0
    unit_nav = 1.0
    cash_multiplier = (1 + scenario["cash_rate"]) ** (1 / 365.25)
    fee = scenario["fee"]
    delay = scenario["delay"]
    pending = None
    initialized = False
    direction = 0
    count = 0
    for i, price in enumerate(close):
        cash *= cash_multiplier
        mark = btc * price
        marked_equity = cash + mark

        tick = i % every == 0
        deposit = 0.0
        if mode == "dca" and tick:
            deposit = rules["capital_per_period"]
        if mode == "capital" and i == 0:
            deposit = rules["initial_capital"]
        external[i] = deposit
        cash += deposit
        before_trade = cash + mark

        if pending is not None and pending[0] == i:
            _, origin, target, preference, max_change = pending
            pending = None
            if mode == "dca":
                notional = min(cash, target) / (1 + fee)
            else:
                if preference:
                    actual_weight = mark / before_trade
                    allowed = max(0., min(max_change, preference * (target - actual_weight)))
                    target = actual_weight + preference * allowed
                gap = target * before_trade - mark
                notional = gap / (1 + target * fee) if gap >= 0 else gap / (1 - target * fee)
                notional = min(cash / (1 + fee), max(-mark, notional))
                initialized = True
            cost = abs(notional) * fee
            cash_delta = -notional - cost
            units_delta = notional / price
            cash += cash_delta
            btc += units_delta
            if cash < -1e-8 or btc < -1e-10:
                raise ArithmeticError("allocation plan crossed its unlevered cash or unit bounds")
            cash = max(0.0, cash)
            btc = max(0.0, btc)
            trades.append(dict(signal=str(dates[origin]), exec=str(dates[i]), mark=float(price),
                               notional=float(notional), cost=float(cost),
                               units_delta=float(units_delta), cash_delta=float(cash_delta),
                               realized_weight=float(btc * price / (cash + btc * price))))

        current = cash + btc * price
        if previous_equity:
            unit_nav *= marked_equity / previous_equity
        if before_trade:
            unit_nav *= current / before_trade
        equity[i], cash_path[i], units[i], nav[i] = current, cash, btc, unit_nav
        previous_equity = current

        if not tick:
            continue
        if omitted == str(dates[i]):
            direction = count = 0
            continue
        if mode == "dca":
            multiplier = 1.0 if identifier == "D0" else (
                rules["budget_low"] + (rules["budget_high"] - rules["budget_low"]) * (1 - risk[i])
            )
            pending = (i + delay, i, rules["capital_per_period"] * multiplier, 0, 0.)
        elif identifier == "C0-BH":
            if not initialized:
                pending = (i + delay, i, 1., 0, 0.)
        elif identifier == "C1-fixed" or not initialized:
            pending = (i + delay, i, rules["midpoint"], 0, 0.)
        else:
            target = rules["weight_low"] + (rules["weight_high"] - rules["weight_low"]) * (1 - risk[i])
            desired_delta = target - btc * price / current
            new_direction = int(desired_delta > 1e-12) - int(desired_delta < -1e-12)
            count = (count + 1 if direction == new_direction else 1) if new_direction else 0
            direction = new_direction
            if direction:
                step = rules["large_step"] if count >= rules["confirmation_count"] else rules["small_step"]
                pending = (i + delay, i, target, direction, step)
    staged = None if pending is None else dict(
        signal=str(dates[pending[1]]), earliest_execution=str(dates[0] + pending[0]),
        frozen_dollars=float(pending[2]) if mode == "dca" else None,
        frozen_weight=float(pending[2]) if mode == "capital" else None,
        direction=int(pending[3]), max_change=float(pending[4]))
    return Path(equity, cash_path, units, nav, external, trades, staged)


def irr(contributions, end_equity):
    """Cash flows are all contributions until a single ending liquidation value."""
    at = np.flatnonzero(contributions)
    spans = (len(contributions) - 1 - at) / 365.25
    if not np.any(spans > 0) or end_equity <= 0:
        return None
    values = contributions[at]
    lo, hi = -30.0, 30.0

    def future_value(rate):
        return float(np.dot(values, np.exp(np.minimum(700, rate * spans))))

    if not future_value(lo) <= end_equity <= future_value(hi):
        return None
    for _ in range(75):
        mid = (lo + hi) / 2
        if future_value(mid) < end_equity:
            lo = mid
        else:
            hi = mid
    return math.expm1((lo + hi) / 2)


def measures(path, close, scenario, reference):
    e, cash, units, nav, external, trades = (
        path.equity, path.cash, path.units, path.nav, path.external, path.trades
    )
    buy = [t for t in trades if t["notional"] > 0]
    sell = [t for t in trades if t["notional"] < 0]
    cost = sum(t["cost"] for t in trades)
    bought = sum(t["units_delta"] for t in buy)
    buy_in = sum(-t["cash_delta"] for t in buy)
    idle_rate = (1 + reference) ** (1 / 365.25) - (1 + scenario["cash_rate"]) ** (1 / 365.25)
    return dict(
        days=len(close), contributions=float(external.sum()), contribution_events=int(np.count_nonzero(external)),
        ending_btc=float(units[-1]), cumulative_btc_bought=float(bought),
        average_purchase_cost=float(buy_in / bought) if bought else None,
        cash=float(cash[-1]), buy_outlay=float(buy_in),
        sale_proceeds=float(sum(t["cash_delta"] for t in sell)),
        final_equity=float(e[-1]), twr=float(nav[-1] - 1), xirr=irr(external, e[-1]),
        max_drawdown=float(np.max(1 - nav / np.maximum.accumulate(nav))),
        cash_usdt_days=float(cash[:-1].sum()),
        idle_reference_opportunity_cost=float(cash[:-1].sum() * idle_rate),
        cash_carry=float(cash[-1] - external.sum() - sum(t["cash_delta"] for t in trades)),
        mean_exposure=float(np.mean(np.divide(units * close, e, out=np.zeros_like(e), where=e > 0))),
        turnover_usdt=float(sum(abs(t["notional"]) for t in trades)),
        costs=float(cost), trade_count=len(buy) + len(sell),
        buy_events=len(buy), sell_events=len(sell), pending=path.pending)


def windows_for(dates, halvings, first, last):
    start = int(dates.searchsorted(np.datetime64(first)))
    stop = int(dates.searchsorted(np.datetime64(last), side="right"))
    if start >= stop or str(dates[start]) != first or str(dates[stop-1]) != last:
        raise ValueError("allocation input does not span the frozen exchange window")
    change = [int(dates.searchsorted(np.datetime64(h))) for h in halvings if first <= h <= last]
    result = [("full", False, start, stop)]
    bounds = sorted(set((start, *change, stop)))
    for j, (a, b) in enumerate(zip(bounds[:-1], bounds[1:], strict=True), start=1):
        result.append((f"cycle_{j}", a in change and b in change, a, b))
    return result


def pair_events(left, right, terminal_price):
    contribution = {}
    for sign, path in ((1, left), (-1, right)):
        for trade in path.trades:
            origin = trade["signal"]
            effect = terminal_price * trade["units_delta"] + trade["cash_delta"]
            contribution[origin] = contribution.get(origin, 0.) + sign * effect
    return contribution


def pair_metrics(left, right):
    return dict(terminal_delta=left["final_equity"]-right["final_equity"],
                terminal_relative_gain=left["final_equity"]/right["final_equity"]-1,
                extra_drawdown_pp=left["max_drawdown"]-right["max_drawdown"])


def full_series(dates, close, cache):
    paths = {"dates":[str(d) for d in dates],"close":close.tolist()}
    for mode, simulations in cache.items():
        paths[mode] = {
            identifier:dict(equity=path.equity.tolist(), cash=path.cash.tolist(),
                            units=path.units.tolist(), unit_nav=path.nav.tolist(),
                            contributions=path.external.tolist(), trades=path.trades)
            for identifier, path in simulations.items()
        }
    return paths


def evaluate(dates, spot, factors, halvings, config):
    """Produce separately budgeted DCA and initial-capital evidence."""
    if len(dates)!=len(spot) or np.any(np.diff(dates) != np.timedelta64(1,"D")):
        raise ValueError("allocation dates must be a continuous daily UTC index")
    windows = windows_for(dates,halvings,config["first_day"],config["last_day"])
    _, _, first, stop = windows[0]
    asset = spot[first:stop]
    if np.any((~np.isfinite(asset)) | (asset <= 0)):
        raise ValueError("allocation requires complete positive Binance closes across the frozen window")
    risk = dict(factors, drawdown_risk=1-factors["drawdown"], constant=np.full(len(dates),.5))
    rules_by_mode = dict(dca=config["dca"],capital=config["fixed_capital"])
    risk_names = {spec["risk"] for r in rules_by_mode.values() for spec in r["variants"].values()}
    if any(len(risk[key]) != len(dates) or
           np.any((~np.isfinite(risk[key][first:stop])) | (risk[key][first:stop] < 0) | (risk[key][first:stop] > 1))
           for key in risk_names):
        raise ValueError("allocation risk inputs must all have finite coverage in the frozen exchange window")
    every = config["clock"]["decision_every_sessions"]
    reference = config["idle_reference_annual_rate"]
    comparison_baselines = dict(dca="D0",capital="C1-fixed")
    scenarios, paths = {}, {}
    for name, scenario in config["scenarios"].items():
        if not 1 <= scenario["delay"] < every:
            raise ValueError("allocation delay must precede next decision")
        runs = []
        for window, complete, a, b in windows:
            calendar, close = dates[a:b], spot[a:b]
            notice = dict(id=window,start=str(calendar[0]),end=str(calendar[-1]),complete_cycle=complete)
            runs.append(notice)
            window_paths = {}
            for mode, rules in rules_by_mode.items():
                def simulate(identifier, omitted=None):
                    factor = rules["variants"][identifier]["risk"]
                    return replay(calendar,close,risk[factor][a:b],identifier,mode,rules,every,scenario,omitted)

                simulations = {identifier:simulate(identifier) for identifier in rules["variants"]}
                summary = {key:measures(path,close,scenario,reference) for key,path in simulations.items()}
                assert all(np.array_equal(path.external,next(iter(simulations.values())).external)
                           for path in simulations.values())
                notice[mode] = summary
                window_paths[mode] = simulations
                pairs = {(key,comparison_baselines[mode]) for key in summary if key!=comparison_baselines[mode]}
                candidate = rules["advance_candidate"]
                pairs.update((candidate,base) for base in rules["advance_bases"])
                comparisons = {}
                for proposed, base in sorted(pairs):
                    comparison = dict(candidate=proposed,baseline=base,
                                      **pair_metrics(summary[proposed],summary[base]))
                    if name=="main" and window=="full":
                        events = pair_events(simulations[proposed],simulations[base],close[-1])
                        if events and max(map(abs,events.values()))>0.:
                            dominant = max(events,key=lambda event:abs(events[event]))
                            omitted_gain = pair_metrics(measures(simulate(proposed,dominant),close,scenario,reference),
                                                       measures(simulate(base,dominant),close,scenario,reference))
                            share = abs(events[dominant]) / sum(map(abs,events.values()))
                            comparison.update(dominant_event=dominant, dominant_event_value=float(events[dominant]),
                                              contribution_share=float(share), after_omission=omitted_gain)
                    comparisons[f"{proposed}-{base}"] = comparison
                notice[f"{mode}_comparisons"] = comparisons
            if window=="full" and name=="main":
                paths = full_series(calendar,close,window_paths)
        scenarios[name] = dict(settings=scenario,windows=runs)
    return dict(protocol_id=config["id"],scenarios=scenarios,main_full_paths=paths,
                gate=judge(config,scenarios,rules_by_mode))


def judge(config, scenarios, rules_by_mode):
    limits = config["acceptance"]
    full, *cycles = scenarios["main"]["windows"]
    complete = [w for w in cycles if w["complete_cycle"]]
    gate = {"full_exchange_cycles":len(complete)}
    for mode, rules in rules_by_mode.items():
        prefix = f"{mode}_comparisons"
        details = []
        candidate = rules["advance_candidate"]
        for base in rules["advance_bases"]:
            pair = f"{candidate}-{base}"
            result = full[prefix][pair]
            scenario_gains = {name:s["windows"][0][prefix][pair]["terminal_relative_gain"]
                              for name,s in scenarios.items()}
            gains = [w[prefix][pair]["terminal_relative_gain"] for w in complete]
            biggest = max(complete,key=lambda w:w[prefix][pair]["terminal_relative_gain"],default=None)
            remaining = [w for w in complete if w is not biggest]
            # Ratios across independent rounds use an equal-cycle average.
            without_cycle = float(np.mean([w[prefix][pair]["terminal_relative_gain"] for w in remaining])) if remaining else None
            tests = dict(
                terminal_gain=result["terminal_relative_gain"]>=limits["minimum_terminal_relative_gain"],
                drawdown=result["extra_drawdown_pp"]<=limits["maximum_extra_drawdown_pp"],
                cycles=len(complete)>=limits["minimum_complete_exchange_cycles"],
                positive_cycles=bool(gains) and sum(g>0 for g in gains)/len(gains)>=limits["minimum_positive_complete_cycle_fraction"],
                cost_delay_cash=all(v>0 for v in scenario_gains.values()),
                after_largest_event=result.get("after_omission",{}).get("terminal_relative_gain",0)>0,
                after_best_cycle=without_cycle is not None and without_cycle>0)
            details.append(dict(pair=pair,checks=tests,passed=all(tests.values()),
                                scenario_terminal_gains=scenario_gains,complete_cycle_terminal_gains=gains,
                                omitted_cycle=biggest["id"] if biggest else None, without_cycle=without_cycle))
        gate[mode]=dict(candidate=candidate,passed=all(t["passed"] for t in details),comparisons=details)
    return gate
