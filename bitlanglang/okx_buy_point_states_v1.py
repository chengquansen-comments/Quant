#!/usr/bin/env python3
"""Bitlanglang P1: as-of closed-day buy-point lifecycle, NO TRADE.

This module separates literal Original-MD conditions from frozen P2/P4
research proxies. It never fetches future data, opens orders, changes existing
frozen historical models or grants a 5m gate. BUY2/BUY3 subjectivity remains
explicit even when a research candidate exists.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import math

import historical_pit_universe_v1 as pit
import p4_pullback_events as p4

DAY_MS = 86_400_000
VERSION = "okx-buy-point-states-v1.0"
BUY1_BREAKOUT_VOLUME = 3.0  # ORIGINAL MD: >= 3x 7 preceding closed days
BUY1_BOX_DAYS = 14         # ORIGINAL MD: at least two weeks consolidation
BUY1_RETEST_BAND = .03     # ORIGINAL MD: 3% box-top retest vicinity
# The following research approximations are NOT original-MD entry rules.
BUY3_BOX_LOOKBACK_PROXY = 20
BUY3_TEST_NEAR_HIGH_PROXY = .03
BUY3_MIN_TEST_SEPARATION_PROXY = 2

class BuyPointDataError(ValueError):
    pass

def day_of(ts):
    return dt.datetime.fromtimestamp(ts / 1000, dt.timezone.utc).date().isoformat()

def event_id(*components):
    return hashlib.sha256("|".join(map(str, components)).encode("utf8")).hexdigest()[:16]

def validate_history(bars, day):
    if not isinstance(bars, list) or len(bars) < 90:
        raise BuyPointDataError("NEEDS_90_CONSECUTIVE_CLOSED_DAILY_BARS")
    target = pit.dayts(dt.date.fromisoformat(str(day)))
    if bars[-1]["t"] != target:
        raise BuyPointDataError("FUTURE_OR_STALE_DAILY_BARS")
    for i, b in enumerate(bars):
        if b["t"] > target or (i and b["t"] - bars[i-1]["t"] != DAY_MS):
            raise BuyPointDataError("GAPPED_OR_FUTURE_DAILY_BARS")
        p = [b[k] for k in ("o","h","l","c","v")]
        if not all(isinstance(x,(int,float)) and math.isfinite(x) for x in p):
            raise BuyPointDataError("INVALID_DAILY_PRICE_OR_VOLUME")
        if not (0 < b["l"] <= min(b["o"],b["c"]) <= max(b["o"],b["c"]) <= b["h"]
                and b["v"] >= 0):
            raise BuyPointDataError("INCONSISTENT_DAILY_OHLCV")
    return bars

def result(name, state, reason, **evidence):
    return {"buy_point":name, "state":state, "reason":reason,
            "evidence":evidence, "confirmed_original_md":False,
            "eligible_for_trade":False}

def admission_anchor(dates, day, item):
    """Read the box/breakout evidence as of admission, not today's revised box.

    Admission provenance is at most 30 days old. 121 closed days are enough to
    obtain the admission-day 90-day window. A missing admission box fails closed.
    """
    symbol = item["symbol"]
    admission = dt.date.fromisoformat(item["admission_day"])
    if admission > day:
        raise BuyPointDataError("FUTURE_ADMISSION")
    if (day - admission).days > pit.WATCHLIST_TTL_DAYS:
        raise BuyPointDataError("WATCHLIST_ADMISSION_EXPIRED")
    at_admit = pit.last_k(dates.get(symbol,{}), admission, 90)
    if at_admit is None:
        raise BuyPointDataError("NO_90D_HISTORY_AT_ADMISSION")
    bx = pit.box_source(at_admit)
    if bx is None:
        raise BuyPointDataError("HISTORICAL_ADMISSION_BREAKOUT_MISSING")
    if (abs(bx["box_high"] / item["admission_box_high"] - 1) > 1e-8 or
            abs(bx["box_low"] / item["admission_box_low"] - 1) > 1e-8):
        raise BuyPointDataError("HISTORIC_ADMISSION_BOX_CHANGED")
    if item.get("admission_as_of_utc") != dt.datetime.combine(
            admission + dt.timedelta(days=1), dt.time(), dt.timezone.utc).isoformat():
        raise BuyPointDataError("HISTORIC_ADMISSION_AS_OF_MISMATCH")
    breakout = bx["breakout_day_utc"]
    if breakout > item["admission_day"]:
        raise BuyPointDataError("FUTURE_BREAKOUT")
    return bx

def buy1(bars, item, anchor):
    name = "BUY1_LAUNCH_RETEST"
    high, low = anchor["box_high"], anchor["box_low"]
    launch = anchor["breakout_day_utc"]
    launch_i = next((i for i,b in enumerate(bars) if day_of(b["t"])==launch),None)
    if launch_i is None or launch_i < BUY1_BOX_DAYS:
        return result(name,"INSUFFICIENT_EVIDENCE","admission_breakout_not_in_90day_window",
                      breakout_day=launch)
    b=bars[launch_i]
    before=bars[launch_i-7:launch_i]
    base=sum(x["v"] for x in before)/7
    if base<=0:
        return result(name,"INSUFFICIENT_EVIDENCE","missing_positive_prior_7d_volume",
                      breakout_day=launch)
    ratio=b["v"]/base
    shared={"breakout_day":launch,"admission_day":item["admission_day"],
            "box_high":high,"box_low":low,
            "breakout_volume_ratio_7d":round(ratio,6),
            "volume_requirement_from_original_md":">=3x",
            "retouch_band_pct_original_md":3}
    if b["c"]<=high or ratio < BUY1_BREAKOUT_VOLUME:
        return result(name,"NOT_QUALIFIED","original_md_3x_breakout_not_verified",**shared)
    if launch_i==len(bars)-1:
        return result(name,"WAITING","launch_not_a_retest_no_chasing",**shared)
    retest=None
    for i in range(launch_i+1,len(bars)):
        cur=bars[i]
        # Box-floor close loss invalidates this first launch, not necessarily a
        # future wholly new independent breakout.
        if cur["c"]<low:
            return result(name,"INVALIDATED","closed_below_historical_box_floor",
                          invalidated_day=day_of(cur["t"]),**shared)
        touched = cur["l"] <= high*(1+BUY1_RETEST_BAND)
        if not touched:
            continue
        if retest is None:
            retest={"first_retest_day":day_of(cur["t"]),"low_at_first_retest":cur["l"],
                    "fell_inside_box":cur["l"]<high}
        # A daily rising-close after touching support is a PROXY for holding;
        # the Original MD calls for actual stabilization plus 5m confirmation.
        hold=(cur["c"]>=high*(1-BUY1_RETEST_BAND) and
              cur["c"]>bars[i-1]["c"])
        if i==len(bars)-1 and hold:
            return result(name,"RESEARCH_CANDIDATE",
                          "retest_in_3pct_band_and_daily_uptick_proxy_wait_5m",
                          **shared,**retest,verification="requires_5m_and_stabilization")
    if retest is None:
        return result(name,"WAITING","await_first_retest",**shared)
    return result(name,"WAITING","retest_seen_but_latest_daily_stabilization_not_confirmed",
                  **shared,**retest)

def buy2(bars, item, anchor):
    name="BUY2_FIRST_SECOND_PULLBACK"
    breakout=anchor["breakout_day_utc"]
    event, diag = p4.classify_daily(item["symbol"],item["admission_day"],
                                    breakout,bars,day=day_of(bars[-1]["t"]))
    evidence={"breakout_day":breakout,
              "method":"P4_EVENT_RESEARCH_PROXY_NOT_ORIGINAL_MD",
              "proxy_thresholds":{"episode_start_drawdown_pct":3,
                  "recovery_distance_pct":2,"maximum_candidate_depth_pct":15},
              "P5_two_close_structural_filter_was_historically_rejected":True,
              "episode_number":event.episode_number if event else diag.get("episodes_seen"),
              "episode_id":event.event_id if event else None,
              "episode_start_day":event.start_day if event else None,
              "diagnosis":diag["reason"],
              "transition_tail":diag.get("transition_tail",[])}
    if diag["reason"]=="third_or_later_pullback_forbidden" or (
            event and event.episode_number >= 3):
        return result(name,"FORBIDDEN","third_or_later_small_pullback_by_original_md",
                      **evidence)
    if event and diag["reason"]=="ready":
        return result(name,"RESEARCH_CANDIDATE",
                      "first_or_second_pullback_proxy_requires_structural_validation_and_5m",
                      **evidence)
    if diag["reason"] in ("pullback_too_deep_or_below_minimum",):
        return result(name,"NEEDS_STRUCTURE_REVIEW",
                      "depth_proxy_cannot_distinguish_large_divergence_from_small_pullback",
                      **evidence)
    return result(name,"WAITING",diag["reason"],**evidence)

def buy3(bars, item, anchor):
    """Chronological 20d P2-like two failed upper tests, then lower-third hold.

    20d, near-top 3% and >=2-bars separation are research proxies. 'Large
    divergence/new box' cannot be objectively certified from this alone.
    """
    name="BUY3_SECOND_WAVE_BOX"
    n=BUY3_BOX_LOOKBACK_PROXY
    window=bars[-n:]
    if len(window)<n or day_of(window[0]["t"])<=anchor["breakout_day_utc"]:
        return result(name,"WAITING","post_launch_new_box_not_yet_observable",
                      launch=anchor["breakout_day_utc"],observed_window_days=len(window))
    earlier=bars[-(n+1):-1]
    # Freeze the observed box BEFORE today's candidate candle. Today must
    # not define its own new floor/ceiling, or manufacture a 'bottom third'.
    if len(earlier)!=n:
        return result(name,"WAITING","insufficient_prior_closed_box_sessions")
    floor=min(x["l"] for x in earlier)
    ceiling=max(x["h"] for x in earlier)
    if not 0<floor<ceiling:
        return result(name,"INSUFFICIENT_EVIDENCE","degenerate_box")
    tests=[]
    for k in range(1,n-1):
        bar=earlier[k]
        if (bar["h"]>=ceiling*(1-BUY3_TEST_NEAR_HIGH_PROXY) and
                bar["h"]>=earlier[k-1]["h"] and bar["h"]>=earlier[k+1]["h"]):
            if not tests or k-tests[-1]>=BUY3_MIN_TEST_SEPARATION_PROXY:
                tests.append(k)
    ev={"prior_box_start":day_of(earlier[0]["t"]),
        "prior_box_end":day_of(earlier[-1]["t"]),
        "box_floor":floor,"box_ceiling":ceiling,"upper_tests":[day_of(earlier[i]["t"]) for i in tests],
        "last_close":bars[-1]["c"],
        "research_proxies":{"box_lookback_days":n,"upper_test_nearness_pct":3,
                            "separation_sessions":2},
        "large_divergence_and_new_box_human_semantics_not_verified":True}
    if len(tests)<2:
        return result(name,"WAITING","two_distinct_failed_upper_tests_not_proven",**ev)
    # At least one fully closed session after the last test, before retest.
    if tests[-1]>=n-2:
        return result(name,"WAITING","second_upper_test_too_recent",**ev)
    current=bars[-1]
    lower_third_ceiling=floor+(ceiling-floor)/3
    if current["l"]<floor:
        return result(name,"INVALIDATED","box_floor_broken",**ev)
    if not floor<=current["c"]<=lower_third_ceiling:
        return result(name,"WAITING","not_in_lower_third_of_prior_box",**ev)
    if current["c"]<=bars[-2]["c"]:
        return result(name,"WAITING","lower_third_seen_without_daily_uptick_proxy",**ev)
    return result(name,"RESEARCH_CANDIDATE",
                  "two_proxy_upper_tests_lower_third_uptick_requires_large_divergence_review_and_5m",
                  **ev)

def evaluate(symbol,item,dates,day):
    """P1 new read-only sidecar result. Existing P2 gate never mutated."""
    day=dt.date.fromisoformat(str(day))
    if item["symbol"]!=symbol:
        raise BuyPointDataError("WATCHLIST_SYMBOL_MISMATCH")
    history=pit.last_k(dates.get(symbol,{}),day,90)
    if history is None:
        raise BuyPointDataError("MISSING_COMPLETE_90D_HISTORY")
    validate_history(history,day)
    anchor=admission_anchor(dates,day,item)
    states=[buy1(history,item,anchor),buy2(history,item,anchor),
            buy3(history,item,anchor)]
    return {"version":VERSION,"symbol":symbol,"day_utc":str(day),
            "admission_day":item["admission_day"],
            "admission_rank":item["rank_at_admission"],
            "historically_frozen_box":anchor,
            "states":states,
            "research_candidate_types":[x["buy_point"] for x in states
                                         if x["state"]=="RESEARCH_CANDIDATE"],
            "confirmed_original_md_buy_point":False,
            "eligible_for_order":False,
            "requires_season_and_all_three_hard_gates_for_5m":True,
            "original_md_numeric_proxies_not_approved_for_live":True}
