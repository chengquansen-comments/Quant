"""Conditional SOXX attribution on the frozen J01 common-close book.

J01 retains the original core shares, 351 multipliers and cash reservations.
Other sleeves retain realized P&L per unit of beginning equity. A change to
the semiconductor sleeve cannot release new principal or change past fills.
Individual-stock collateral, joint liquidation and executable orders are out
of scope for this conditional attribution.
"""
from __future__ import annotations

import csv
import hashlib
import json
from functools import lru_cache
from pathlib import Path

import numpy as np


BASELINE = "Z8.J01-vote-style25@0.1.0"
METHOD = "SOXX-J01-frozen-attribution@0.1.0"
ROOT = Path(__file__).resolve().parents[2] / "data/local/soxs_template/research"
J01 = "z8-jmix195_20261225"
SLEEVES = "z3-sleeves-verified_20261219"
# Original published research receipts (also cross-bound by the JV study).
RECEIPTS = {
    J01: "3853b6c557d102dc2c430b86c5a7cb66c4a82051e5bb782fdc1aba7ade6289c7",
    SLEEVES: "e2aa3c17ab6aac0c4d3adef9190c1e3db5b15cc0c0f3124e957df4f91eff1cfd",
}
COSTS = {"main": .001, "stress": .003}
CAPITAL = 100_000.
CORE_SCALE = 1.05


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _verify(root, label, receipt):
    folder = root / label
    binding = root.parent / "backtest_catalog" / label / "backtest_record.json"
    record = json.loads(binding.read_bytes())["artifacts_sha256"]
    protocol = _sha(folder / "protocol.json")
    results = _sha(folder / "results.json")
    _require(record["results.json"] == results == receipt, f"{label} results digest")
    data = json.loads((folder / "results.json").read_bytes())
    _require(record["protocol.json"] == protocol == data["protocol_sha256"],
             f"{label} protocol digest")
    for name, sha in data["artifacts_sha256"].items():
        _require(_sha(folder / name) == sha, f"{label} {name} digest")
    return {"protocol": protocol, "results": results, "artifacts": data["artifacts_sha256"]}


def evidence():
    """Verify both receipts, catalog bindings, protocols and every bound artifact."""
    refs = {k: _verify(ROOT, k, v) for k, v in RECEIPTS.items()}
    return dict(method=METHOD, baseline=BASELINE, receipts=refs, capital=CAPITAL,
                core_scale=CORE_SCALE, fees=COSTS.copy(), clock="common_close",
                policy="沿用 J01 原本金份额、351 倍率和预留，固定其他仓已实现损益率，只重算半导体及调拨费。")


def _rows(name):
    with (ROOT / J01 / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _same(a, b):
    np.testing.assert_allclose(a, b, rtol=1e-11, atol=1e-9)


@lru_cache(maxsize=2)
def _source(cost):
    evidence()
    original = json.loads((ROOT / SLEEVES / "ledger.json").read_bytes())[cost]
    days = original["dates"]
    share = np.asarray(original["shares"], float)
    _same(share.sum(axis=1), 1.)
    _require(np.min(share) >= 0., "invalid J01 principal")
    sleeve_return = np.asarray(original["returns"], float)[:, 1]
    selected = [i for i, row in enumerate(_rows("metrics.csv"))
                if (row["key"], row["cost"], row["scenario"]) == (BASELINE, cost, "normal")]
    _require(len(selected) == 1, "ambiguous J01 reference")
    idx = selected[0]
    with np.load(ROOT / J01 / "paths.npz", allow_pickle=False) as paths:
        _require(paths["dates"].tolist() == days, "J01 calendar")
        nav, gross, legs = (paths[k][idx] for k in ("nav", "gross", "legs"))
    with np.load(ROOT / J01 / f"{cost}_targets.npz", allow_pickle=False) as targets:
        _require(targets["dates"].tolist() == days, "J01 target calendar")
        w = targets["targets"][targets["keys"].tolist().index("dyn25")]
    # J01 ledger labels intervals by *decision* day. nav and gross are the NEXT close.
    rows = [row for row in _rows("ledger.csv")
            if row["key"] == BASELINE and row["cost"] == cost]
    _require([r["day"] for r in rows] == days[:-1], "J01 interval calendar")

    def col(k):
        return np.asarray([float(r[k]) for r in rows])

    _same(nav[0], CAPITAL)
    _same(nav[:-1], col("equity"))
    _same(nav[1:], col("nav"))
    _same(gross[1:], col("gross"))
    _same(legs, np.column_stack([col(name) for name in ("crypto", "v7", "third")]))
    _same(legs.sum(axis=1), np.diff(nav))
    reserve = col("reserve")
    _same(nav[:-1] * reserve, col("locked"))
    _same(nav[:-1] * (1. - reserve), col("principal"))
    _require(np.all(reserve + 1e-10 >= col("prior")), "unreleased third sleeve")
    scale = (1. - reserve) * col("vratio")
    core = CORE_SCALE * share[:-1, 1]
    budget = core * scale
    _same(sleeve_return * budget * nav[:-1], legs[:, 1])
    # Hybrid J01 carries the previous decision's synthetic V7 notional at par.
    # The first opening observation in that source contains crypto only.
    base = np.abs(w[:-1, 4:]).sum(axis=1)
    step = np.abs(np.diff(np.r_[1., scale]))
    _same(step * base, col("resize"))
    old_fee = col("resize") * COSTS[cost]
    held = np.r_[0., base * scale * nav[:-1] / nav[1:]]
    _require(np.min(gross - held) >= -1e-10, "negative remaining gross")
    # J01 debits the V7 resize in the third column. Separate it before replacement.
    rates = legs / nav[:-1, None]
    rates[:, 2] += old_fee
    return dict(days=days, nav=nav, gross=gross, held=held, rates=rates, reserve=reserve,
                core=core, step=step, budget=budget, old_fee=old_fee)


def _compound(rates, semi, fee, budget, reserve, other_gross, held):
    r = rates.copy()
    r[:, 1] = semi
    r[:, 2] -= fee
    factors = 1. + r.sum(axis=1)
    _require(np.all(factors > 0.), "non-positive conditional equity")
    nav = CAPITAL * np.r_[1., np.cumprod(factors)]
    legs = r * nav[:-1, None]
    _same(np.diff(nav), legs.sum(axis=1))
    # End marks are reporting outputs. No closing inventory is used for a prior decision.
    other = other_gross.copy()
    other[1:] /= factors
    return dict(nav=nav, gross=other + held, legs=legs, reserve=reserve.copy(),
                resize_fee=fee * nav[:-1], budget=budget.copy(), semi_gross=held.copy())


def compare(days, net, gross, cost):
    """Rebase both paths to 100k at the first input close. No pre-window P&L.

    net[i] spans days[i] to days[i+1], net of internal trading and financing.
    gross[i] is marked stock notional divided by sleeve equity on days[i].
    legs columns are crypto, semiconductor, third (including the single outer
    resize fee, also disclosed in resize_fee). All monetary values use USDT.
    """
    days = [str(d) for d in days]
    net, gross = np.asarray(net, float), np.asarray(gross, float)
    n = len(days)
    _require(cost in COSTS, "invalid cost")
    _require(n >= 2 and net.shape == (n-1,) and gross.shape == (n,), "invalid shape")
    _require(np.isfinite(net).all() and np.min(net) > -1., "invalid sleeve returns")
    _require(np.isfinite(gross).all() and np.min(gross) >= 0., "invalid sleeve exposure")
    s = _source(cost)
    start = s["days"].index(days[0])
    mark = slice(start, start+n)
    interval = slice(start, start+n-1)
    _require(s["days"][mark] == days, "missing or nonconsecutive J01 close")
    rates, reserve, budget = (s[k][interval] for k in ("rates", "reserve", "budget"))
    old_nav = s["nav"][mark]
    # Preserve dollar exposures of the other sleeves per unit *opening* equity.
    other = s["gross"][mark] - s["held"][mark]
    other[1:] *= old_nav[1:] / old_nav[:-1]

    def path(semi, fee, held):
        return _compound(rates, semi, fee, budget, reserve, other, held)

    baseline = path(rates[:, 1], s["old_fee"][interval], s["held"][mark])
    _same(baseline["nav"], CAPITAL * old_nav / old_nav[0])
    _same(baseline["gross"], s["gross"][mark])
    cash = path(np.zeros(n-1), np.zeros(n-1), np.zeros(n))
    # Same resizing convention as J01. The separate sleeve series already
    # includes stock execution and financing. No second fee on that turnover.
    fee = s["step"][interval] * s["core"][interval] * gross[:-1] * COSTS[cost]
    semi = budget * net
    first = s["budget"][start-1] if start else budget[0]
    held = np.r_[first * gross[0], budget * gross[1:] * (1. + net)]
    candidate = path(semi, fee, np.zeros(n))
    held[1:] *= candidate["nav"][:-1] / candidate["nav"][1:]
    candidate["gross"] += held
    candidate["semi_gross"] = held
    return dict(days=days, baseline=baseline, candidate=candidate, cash=cash,
                diagnostics=dict(method=METHOD, cost=cost, full_execution=False,
                                 collateral_verified=False, return_count=n-1,
                                 reserve_max=float(reserve.max()), budget_max=float(budget.max())))
