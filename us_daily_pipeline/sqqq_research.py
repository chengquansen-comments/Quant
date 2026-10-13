#!/usr/bin/env python3
"""SQQQ v1.0: strictly source-gated, PRICE-ONLY static short research.

Independent of SOXS frozen models; no orders, API calls, or alternate prices.
The results exclude cash distributions payable by short sellers and cannot
be interpreted as an executable economic backtest.
"""
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "output" / "sqqq"
SYMBOLS = ("SQQQ", "QQQ")
SCHEMA = ("date", "open", "high", "low", "close", "volume")
WEIGHTS = (0.0, 0.2, 0.4, 0.5, 0.6, 0.8, 1.0)
SCENARIOS = ((0, 0), (15, 5), (30, 15))  # trade bps per notional, annual borrow percent
EVENTS = {"COVID_2020": ("2020-02-01", "2020-06-30"),
          "TECH_2022": ("2022-01-01", "2022-12-31"),
          "YEAR_2025": ("2025-01-01", "2025-12-31"),
          "YEAR_2026": ("2026-01-01", "2026-12-31")}


def read_verified(root, min_sessions=252):
    """Reuse the *same* Alpaca SIP collector output. Block all provenance gaps."""
    root = Path(root)
    audit = json.loads((root / "alpaca_audit.json").read_text(encoding="utf-8"))
    if (audit.get("status") != "PASS" or audit.get("provider") != "alpaca"
            or audit.get("feed") != "sip" or audit.get("adjustment") != "split"
            or audit.get("failures")):
        raise ValueError("REQUIRE_ALPACA_SIP_SPLIT_PASS")
    items = audit.get("symbols", [])
    if len(items) != 2 or {x["symbol"] for x in items} != set(SYMBOLS):
        raise ValueError("REQUIRE_EXACT_SQQQ_QQQ")
    by_symbol = {}
    raw_hash = {}
    for item in items:
        symbol = item["symbol"]
        path = root / (symbol + ".csv")
        raw_hash[symbol] = hashlib.sha256(path.read_bytes()).hexdigest()
        with path.open(newline="", encoding="utf-8") as fh:
            rd = csv.DictReader(fh)
            if tuple(rd.fieldnames or ()) != SCHEMA:
                raise ValueError("BAD_COLLECTOR_SCHEMA:" + symbol)
            rows, last = [], None
            for record in rd:
                day = dt.date.fromisoformat(record["date"])
                if last is not None and day <= last:
                    raise ValueError("DUPLICATE_OR_UNSORTED:" + symbol)
                last = day
                o, h, l, c, v = (float(record[f]) for f in SCHEMA[1:])
                if not all(math.isfinite(x) for x in (o, h, l, c, v)) or not (
                        0 < l <= min(o, c) <= max(o, c) <= h and v >= 0):
                    raise ValueError("BAD_OHLCV:" + symbol)
                rows.append({"date": day, "open": o, "close": c})
        if len(rows) != item["bars"] or not rows or rows[-1]["date"].isoformat() != item["date"]:
            raise ValueError("SOURCE_AUDIT_COUNT_OR_LAST_DATE:" + symbol)
        if abs(rows[-1]["close"] - float(item["close"])) > 1e-6:
            raise ValueError("SOURCE_AUDIT_LAST_CLOSE:" + symbol)
        by_symbol[symbol] = rows
    days = [r["date"] for r in by_symbol["SQQQ"]]
    if len(days) < min_sessions:
        raise ValueError("INSUFFICIENT_HISTORY")
    if days != [r["date"] for r in by_symbol["QQQ"]]:
        raise ValueError("MISMATCHED_SOURCE_SESSIONS")
    if days[-1] > dt.date.fromisoformat(audit["latest_complete_ny"]):
        raise ValueError("INCOMPLETE_US_SESSION")
    import exchange_calendars as xc
    expected = [x.date() for x in xc.get_calendar("XNYS").sessions_in_range(
        days[0].isoformat(), days[-1].isoformat())]
    if days != expected:
        raise ValueError("GAP_OR_NON_EXCHANGE_SESSION")
    aligned = [{"date": day, "SQQQ": by_symbol["SQQQ"][i]["open"],
                "QQQ": by_symbol["QQQ"][i]["open"],
                "SQQQ_close": by_symbol["SQQQ"][i]["close"],
                "QQQ_close": by_symbol["QQQ"][i]["close"]} for i, day in enumerate(days)]
    return aligned, {"provider": "Alpaca", "feed": "sip", "adjustment": "split",
                     "price_field": "open", "symbols": list(SYMBOLS),
                     "first": days[0].isoformat(), "last": days[-1].isoformat(),
                     "sessions": len(days), "raw_sha256": raw_hash,
                     "collector_generated_utc": audit.get("generated_utc")}


def metric_summary(path):
    """Daily marked equity; drawdowns are measured against peak since inception."""
    n = len(path)
    equity = [p[1] for p in path]
    start, end = path[0][0], path[-1][0]
    years = (end - start).days / 365.25
    peak, drawdowns = 0.0, []
    for v in equity:
        peak = max(peak, v)
        drawdowns.append(v / peak - 1 if peak else -1.0)
    daily = [equity[i] / equity[i - 1] - 1 for i in range(1, n) if equity[i - 1] > 0]
    vol = statistics.stdev(daily) * math.sqrt(252) if len(daily) > 1 else None
    cagr = (equity[-1] ** (1 / years) - 1) if equity[-1] > 0 and years > 0 else -1.0
    mdd = min(drawdowns)
    tail = sorted(drawdowns)[:max(1, math.ceil(0.05 * len(drawdowns)))]
    worst5 = min((equity[i] / equity[i - 5] - 1) if equity[i - 5] > 0 else -1
                 for i in range(5, n)) if n >= 6 else None
    return {"start": start.isoformat(), "end": end.isoformat(), "sessions": n,
            "terminal_wealth": round(equity[-1], 8),
            "total_return": round(equity[-1] - 1, 8),
            "cagr": round(cagr, 8), "mdd": round(mdd, 8),
            "calmar": round(cagr / abs(mdd), 8) if mdd < 0 else None,
            "realized_vol_annual": round(vol, 8) if vol is not None else None,
            "cdar95": round(statistics.mean(tail), 8),
            "worst_5session_return": round(worst5, 8) if worst5 is not None else None}


def replay(bars, weight, trade_bps=0, borrow_annual_pct=0):
    """Target short notional / current equity at each open; pay open turnover fees.

    The prior close is available before open; here weight is STATIC, so no
    future signal is consumed. Final open liquidates the short position.
    """
    if (not 0 <= weight <= 1 or trade_bps < 0 or borrow_annual_pct < 0):
        raise ValueError("BAD_EXPLORATORY_ASSUMPTION")
    equity, shares, cost, borrow = 1.0, 0.0, 0.0, 0.0
    path = [(bars[0]["date"], equity)]
    for i in range(len(bars) - 1):
        first, second = bars[i], bars[i + 1]
        px, nxt = first["SQQQ"], second["SQQQ"]
        desired_notional = weight * equity
        turnover = abs(desired_notional - shares * px)
        fee = turnover * trade_bps / 10000
        equity -= fee
        cost += fee
        shares = desired_notional / px
        carry = desired_notional * (borrow_annual_pct / 100) * (
            second["date"] - first["date"]).days / 365.25
        borrow += carry
        equity += shares * (px - nxt) - carry
        if equity <= 0:
            path.extend((b["date"], 0.0) for b in bars[i + 1:])
            return path, {"ruin": True, "transaction_cost_paid": cost,
                          "borrow_cost_paid": borrow}
        path.append((second["date"], equity))
    fee = abs(shares * bars[-1]["SQQQ"]) * trade_bps / 10000
    cost += fee
    equity = max(0.0, equity - fee)
    path[-1] = (bars[-1]["date"], equity)
    return path, {"ruin": equity <= 0, "transaction_cost_paid": cost,
                  "borrow_cost_paid": borrow}


def event_diagnostics(path):
    result = {}
    for label, (s, e) in EVENTS.items():
        a, b = dt.date.fromisoformat(s), dt.date.fromisoformat(e)
        segment = [(day, value) for day, value in path if a <= day <= b]
        if len(segment) < 5 or segment[0][1] <= 0:
            result[label] = None
            continue
        first = segment[0][1]
        rebased = [(d, v / first) for d, v in segment]
        m = metric_summary(rebased)
        result[label] = {"start": m["start"], "end": m["end"],
                         "period_return": m["total_return"], "period_mdd": m["mdd"]}
    return result


def daily_objective_diagnostics(bars):
    """Price-based decomposition, NOT an ETF tracking-error or volatility alpha proof."""
    observed = synthetic = qqq_log = 0.0
    pairs = len(bars) - 1
    for i in range(pairs):
        rq = bars[i + 1]["QQQ"] / bars[i]["QQQ"] - 1
        rs = bars[i + 1]["SQQQ"] / bars[i]["SQQQ"] - 1
        if 1 - 3 * rq <= 0:
            return {"status": "BLOCKED_SYNTHETIC_DAILY_RETURN_INVALID"}
        observed += math.log1p(rs)
        synthetic += math.log1p(-3 * rq)
        qqq_log += math.log1p(rq)
    return {"status": "EXPLORATORY_PRICE_ONLY",
            "observed_sqqq_log_price_change": round(observed, 8),
            "synthetic_minus3x_qqq_open_to_open_log_change": round(synthetic, 8),
            "observed_minus_synthetic_log_residual": round(observed - synthetic, 8),
            "synthetic_path_drag_vs_minus3x_qqq_log": round(synthetic + 3 * qqq_log, 8),
            "warning": "QQQ is a dividend-paying ETF proxy, not NDX total return; "
                       "open-to-open return is not exact NAV daily-target timing. "
                       "Residual includes distributions, execution basis and tracking."}


def research(root=INPUT, min_sessions=252):
    bars, source = read_verified(root, min_sessions=min_sessions)
    results = []
    for bps, borrow_pct in SCENARIOS:
        for weight in WEIGHTS:
            path, accounting = replay(bars, weight, bps, borrow_pct)
            metrics = metric_summary(path)
            results.append({"static_short_weight": weight,
                            "trade_cost_bps_per_notional": bps,
                            "borrow_rate_annual_pct": borrow_pct,
                            **metrics, **accounting,
                            "event_diagnostics": event_diagnostics(path)})
    return {"schema": "SQQQ_price_only_baseline_v1.0", "status": "PASS_PRICE_ONLY_RESEARCH",
            "source": source, "objective_diagnostics": daily_objective_diagnostics(bars),
            "benchmark": {"QQQ_buy_hold_open_to_open_total_return": round(
                bars[-1]["QQQ"] / bars[0]["QQQ"] - 1, 8)},
            "backtests": results, "hypotheses_confirmed": False,
            "economic_performance_verified": False, "alpha_claim_allowed": False,
            "dividend_cashflows": "MISSING_SHORT_SELLER_DISTRIBUTION_LIABILITY",
            "stock_borrow_availability": "UNVERIFIED_HISTORICAL",
            "short_proceeds_rebate": "NOT_MODELED",
            "corporate_actions": "SPLITS_ONLY_DIVIDENDS_NOT_INCLUDED",
            "strategy_signals": "NONE_STATIC_EXPOSURE_ONLY",
            "automatic_orders_enabled": False,
            "limitations": ["No distribution liability on short SQQQ; these are non-executable price-only proxies.",
                            "Borrow fee and turnover costs are illustrative fixed research assumptions.",
                            "Short locate, changing borrow rates, margin calls and broker financing are not modeled.",
                            "SQQQ seeks a -3x *daily* index target, not cumulative -3x returns.",
                            "The same date range is retrospective, not sealed walk-forward out-of-sample."]}


def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--input-dir", type=Path, default=INPUT)
    p.add_argument("--min-sessions", type=int, default=252)
    args = p.parse_args()
    out = args.input_dir / "sqqq_price_only_research.json"
    try:
        result = research(args.input_dir, args.min_sessions)
    except Exception as exc:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"schema": "SQQQ_price_only_baseline_v1.0",
             "status": "BLOCKED", "reason_type": type(exc).__name__,
             "reason": str(exc), "automatic_orders_enabled": False}, indent=2) + "\n")
        raise
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "last": result["source"]["last"],
           "scenarios": len(result["backtests"]), "alpha": False,
           "orders": False}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
