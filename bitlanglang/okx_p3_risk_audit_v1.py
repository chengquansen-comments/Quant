#!/usr/bin/env python3
"""P3 original-MD risk geometry audit on *closed* OKX swap candles; NO TRADES.

Never treat historical next-bar open as a price available for real execution:
the next bar must close before this read-only audit trusts its open/mark open.
Use only pre-existing 90 closed UTC daily swap bars to find two independently
confirmed 2-left/2-right historic swing-high resistances. Strictly audit the
original strategy's fixed buffer .75%, maximum 5x leverage, 10% risk budget
and average 3R; no automatic paper/live fills, orders or position management.
"""
from __future__ import annotations
import datetime as dt
import math

FIVE_MS = 300_000
DAY_MS = 86_400_000
STOP_BUFFER = .0075  # original 0.5%-1% interval; frozen old baseline .75%
MARK_TRADE_MAX_DIFF = .0075  # frozen original historical P2 research proxy
RISK_BUDGET_FRACTION = .10
MAX_LEVERAGE = 5.
MIN_AVERAGE_R = 3.
COST_BPS_ASSUMPTION = 20.  # two-sided P2 historical assumption, NOT verified OKX fees
VERSION = "okx-p3-risk-geometry-v1.0"

class RiskDataError(ValueError):
    pass

def _finite_positive(v):
    return type(v) in (int,float) and math.isfinite(v) and v>0

def validate_closed_swap_daily(rows,expected_day):
    """Require exact last 90 complete UTC dates, no synthetic/incomplete bars."""
    if not isinstance(rows,list) or len(rows)!=90:
        raise RiskDataError("NEEDS_EXACT_90_CLOSED_SWAP_DAILY_BARS")
    end=int(dt.datetime.combine(dt.date.fromisoformat(str(expected_day)),
                                dt.time(),dt.timezone.utc).timestamp()*1000)
    for idx,r in enumerate(rows):
        if r.get("t")!=end-(89-idx)*DAY_MS:
            raise RiskDataError("SWAP_DAILY_MISSING_STALE_OR_FUTURE_BAR")
        if not all(_finite_positive(r.get(k)) for k in ("o","h","l","c")) or (
                type(r.get("v")) not in (int,float) or
                not math.isfinite(r["v"]) or r["v"]<0):
            raise RiskDataError("INVALID_SWAP_DAILY_OHLCV")
        if not r["l"]<=min(r["o"],r["c"])<=max(r["o"],r["c"])<=r["h"]:
            raise RiskDataError("INVALID_SWAP_DAILY_OHLC")
    return rows

def confirmed_resistances(rows,entry):
    """Frozen historical old.targets() algorithm on same-contract swap OHLC.

    2 left + 2 right CLOSED days. Last candidate index len(rows)-3.
    Highest historical prices are sorted nearest above entry; return all so
    the audit can state why fewer than two valid levels existed.
    """
    if not _finite_positive(entry):
        raise RiskDataError("BAD_TRADE_REFERENCE_ENTRY")
    candidates={}
    for i in range(2,len(rows)-2):
        h=rows[i]["h"]
        if (h>max(rows[i-1]["h"],rows[i-2]["h"]) and
                h>=max(rows[i+1]["h"],rows[i+2]["h"]) and
                h>entry*1.002):
            candidates[round(h,10)]=rows[i]["t"]
    return sorted(((h,candidates[h]) for h in candidates),key=lambda x:x[0])

def audit(symbol,inst,trade_confirm7,trade_next,mark_next,daily,day):
    """Pure *retrospective* reference plan, no assumed live execution.

    Seven CLOSED confirmation candles, then one separate *closed* successor.
    Never use the confirmation bar's close as entry or an unclosed successor.
    """
    common={"version":VERSION,"symbol":symbol,"native_swap_id":inst,
            "status":"REJECTED", "research_only":True,
            "actual_order_fill_verified":False,"eligible_for_trade":False,
            "mark_stop_order_placed":False,
            "risk_evidence_source":"OKX_NATIVE_SAME_SWAP_5M_TRADE_MARK_AND_90_CLOSED_SWAP_UTC_DAILY"}
    def reject(reason,**kw):
        return dict(common,rejection_reason=reason,**kw)
    if not isinstance(symbol,str) or not symbol.endswith("USDT") or (
            not isinstance(inst,str) or not inst.endswith("-USDT-SWAP") or
            inst.replace("-","")!=symbol+"SWAP"):
        return reject("SWAP_CONTRACT_ID_MISMATCH")
    if not isinstance(trade_confirm7,list) or len(trade_confirm7)!=7:
        return reject("NO_7_CONFIRMED_5M_BARS")
    bars=trade_confirm7+[trade_next]
    if any(not isinstance(x,dict) or type(x.get("t")) is not int for x in bars):
        return reject("INVALID_5M_TIMESTAMPS")
    if any(bars[i+1]["t"]-bars[i]["t"]!=FIVE_MS for i in range(7)):
        return reject("NEXT_BAR_NOT_SEPARATE_CONTIGUOUS_CLOSED_BAR")
    if not isinstance(mark_next,dict) or mark_next.get("t")!=trade_next["t"]:
        return reject("NEXT_BAR_TRADE_MARK_TIMESTAMP_MISMATCH")
    if not all(_finite_positive(x.get(k)) for x in (trade_next,mark_next)
               for k in ("o","h","l","c")):
        return reject("NEXT_BAR_TRADE_MARK_OHLC_INVALID")
    for r in (trade_next,mark_next):
        if not r["l"]<=min(r["o"],r["c"])<=max(r["o"],r["c"])<=r["h"]:
            return reject("NEXT_BAR_TRADE_MARK_OHLC_INVALID")
    try:
        validate_closed_swap_daily(daily,day)
    except (ValueError,KeyError,TypeError) as exc:
        return reject("SWAP_DAILY_HISTORY_INVALID",detail=str(exc)[:150])
    daily_end_ms=int(dt.datetime.combine(dt.date.fromisoformat(str(day))+
                           dt.timedelta(days=1),dt.time(),
                           dt.timezone.utc).timestamp()*1000)
    if not daily_end_ms <= trade_next["t"] < daily_end_ms+DAY_MS:
        return reject("SWAP_DAILY_NOT_PRE_ENTRY_FULL_DAY_OR_NEXT_5M_WRONG_DAY")
    low=trade_confirm7[2]["l"]
    if not all(_finite_positive(x["l"]) for x in trade_confirm7):
        return reject("INVALID_CONFIRMATION_LOWS")
    if (low>min(trade_confirm7[0]["l"],trade_confirm7[1]["l"]) or
            not all(trade_confirm7[i]["l"]>=low for i in (3,4,5)) or
            not (trade_confirm7[6]["c"]>trade_confirm7[6]["o"] and
                 trade_confirm7[6]["c"]>trade_confirm7[5]["h"])):
        return reject("FROZEN_ORIGINAL_5M_TURN_SEQUENCE_FAILED")
    entry=trade_next["o"]
    mark=mark_next["o"]
    diff=abs(mark/entry-1)
    stop=low*(1-STOP_BUFFER)
    if diff>MARK_TRADE_MAX_DIFF:
        return reject("NEXT_BAR_MARK_TRADE_REFERENCE_DIFF_OVER_0_75PCT",
                      next_closed_bar_open=entry,next_closed_bar_mark_open=mark,
                      mark_trade_diff_pct=round(diff*100,6))
    if mark_next["l"]<=stop:
        return reject("NEXT_CLOSED_BAR_MARK_ALREADY_HIT_REFERENCE_STOP",
                      mark_bar_low=mark_next["l"],mark_stop_reference=stop)
    distance=(entry-stop)/entry
    if not 0.002<=distance<=.10:
        return reject("STOP_DISTANCE_OUTSIDE_FROZEN_RESEARCH_RANGE",
                      next_closed_bar_open=entry,turn_low=low,stop=stop,
                      stop_distance_pct=round(distance*100,6))
    # No price/return "fill" exists at the audit timestamp: all next-bar data
    # were only verifiable once that next bar finished. Margin is descriptive.
    leverage=min(MAX_LEVERAGE,RISK_BUDGET_FRACTION/distance)
    resistances=confirmed_resistances(daily,entry)
    if len(resistances)<2:
        return reject("INSUFFICIENT_TWO_CONFIRMED_SWAP_RESISTANCES",
                      confirmed_resistance_count=len(resistances),
                      next_closed_bar_open=entry,turn_low=low,stop=stop)
    options=[]
    for i,(first,ts1) in enumerate(resistances):
        for second,ts2 in resistances[i+1:]:
            if second/first-1<.01:
                continue
            r1=(first-entry)/(entry-stop)
            r2=(second-entry)/(entry-stop)
            if (r1+r2)/2>=MIN_AVERAGE_R:
                options.append((first,second,ts1,ts2,r1,r2))
                break
        if options:break
    if not options:
        return reject("TWO_LEVEL_AVERAGE_REWARD_RISK_BELOW_3",
                      confirmed_resistance_count=len(resistances),
                      next_closed_bar_open=entry,stop=stop)
    tp1,tp2,t1,t2,r1,r2=options[0]
    return {**common,"status":"HISTORICAL_RISK_GEOMETRY_PASS_NOT_EXECUTABLE",
            "rejection_reason":None,
            "confirmation_closed_at_ms":trade_confirm7[-1]["t"]+FIVE_MS,
            "next_bar_open_ms":trade_next["t"],
            "next_bar_was_closed_before_risk_audit":True,
            "next_closed_bar_open_reference":entry,
            "next_closed_bar_mark_open_reference":mark,
            "mark_trade_diff_pct":round(diff*100,6),
            "turn_low":low,"mark_trigger_stop_reference":round(stop,12),
            "stop_buffer_pct":STOP_BUFFER*100,
            "risk_distance_pct":round(100*distance,6),
            "research_leverage_cap":round(leverage,6),
            "risk_budget_pct_of_isolated_margin":RISK_BUDGET_FRACTION*100,
            "tp1_swap_confirmed_resistance":tp1,
            "tp2_swap_confirmed_resistance":tp2,
            "tp1_swing_high_utc_ms":t1,"tp2_swing_high_utc_ms":t2,
            "r1":round(r1,6),"r2":round(r2,6),
            "average_gross_r":round((r1+r2)/2,6),
            "tp1_position_fraction":.5,
            "remaining_stop_after_tp1":"BREAKEVEN_IF_POSITION_ACTUALLY_EXISTS",
            "cost_bps_two_side_research_assumption":COST_BPS_ASSUMPTION,
            "research_notional_maximum":"UNDEFINED_NO_ACCOUNT_OR_ORDERBOOK",
            "actual_funding_margin_liquidation_not_verified":True}
