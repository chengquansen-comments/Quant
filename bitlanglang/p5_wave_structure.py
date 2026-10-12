#!/usr/bin/env python3
"""P5: stage-aware (not 3% jitter-counting) historical leader impulse classifier.

Semantics grounded in original Bit浪浪 MD:
  * identify leader's actual documented 14-day box breakout, fixed at admission;
  * within the SAME upward impulse, only the first or second small divergence
    may generate BUY2;
  * a new impulse requires recovery plus structural break above the previous
    reference high, CONFIRMED by two CLOSED daily sessions. Partial recoveries
    (old P4's close >=98% of peak) DO NOT create a fresh disagreement;
  * a <=15%-peak shallow retreat is a research proxy for small divergence;
    a deeper correction is a macro-divergence, disqualifying BUY2 until a new
    independently-confirmed historical breakout/admission.
  * no retrospective winner-based parameter tuning, no future candles.

Important: original MD never prescribes 3%, 15% or two daily closes; all are
explicit fixed research proxies. P5 tests their fidelity, not proven alpha.
"""
from __future__ import annotations
import datetime as dt,hashlib,math
from dataclasses import dataclass
from p4_pullback_events import Episode,utc_day,START_DRAWDOWN,MAX_SIGNAL_DRAWDOWN
REQUIRES_FULL_CLOSES_ABOVE_PEAK=2 # research structural confirmation, not MD
MIN_TREND_UPTURN=True # preserve P2 daily uptick prerequisite

def classify_daily(symbol,admission_day,breakout_day,history,day=None):
 if not history:return None,{"reason":"no_historical_close"}
 now=utc_day(history[-1]["t"])
 if day is not None and now!=str(day):raise ValueError("FUTURE_OR_STALE_BAR")
 if breakout_day>admission_day or admission_day>now:raise ValueError("FUTURE_BREAKOUT_OR_ADMISSION")
 bars=[x for x in history if utc_day(x["t"])>=breakout_day]
 if not bars or utc_day(bars[0]["t"])!=breakout_day:
  return None,{"reason":"breakout_anchor_absent_in_90d"}
 if any(y["t"]-x["t"]!=86400000 for x,y in zip(bars,bars[1:])):
  raise ValueError("GAPPED_HISTORY_INVALIDATES_STAGE")
 for b in bars:
  if any(not math.isfinite(b[k]) or b[k]<=0 for k in ("h","l","c","v") if k!="v"):
   raise ValueError("INVALID_OHLCV")
  if not 0<b["l"]<=b["c"]<=b["h"] or b["v"]<0:
   raise ValueError("INCONSISTENT_OHLCV")
 peak=bars[0]["h"]
 phase="ADVANCING"
 episode_no=0
 active=None
 recovered_consecutive=0
 invalidated=False
 changes=[]
 for i in range(1,len(bars)):
  b=bars[i];date=utc_day(b["t"])
  if invalidated:
   phase="LARGE_DIVERGENCE_NOT_BUY2"
   break
  if phase=="ADVANCING":
   peak=max(peak,b["h"])
   dd=1-b["c"]/peak
   if dd>=START_DRAWDOWN:
    episode_no+=1
    key="|".join((symbol,str(admission_day),str(breakout_day),
                  str(episode_no),date,"P5_SAME_IMPULSE"))
    id_=hashlib.sha256(key.encode("utf8")).hexdigest()[:16]
    active={"peak":peak,"start":date,"id":id_}
    phase="PULLBACK"
    recovered_consecutive=0
    changes.append({"date":date,"transition":"pullback_started",
                    "episode_no":episode_no,"id":id_})
  else:
   assert phase=="PULLBACK"
   dd=1-b["c"]/active["peak"]
   if dd>MAX_SIGNAL_DRAWDOWN:
    invalidated=True
    phase="LARGE_DIVERGENCE_NOT_BUY2"
    changes.append({"date":date,"transition":"deep_divergence_invalidated",
                    "episode_no":episode_no})
    break
   if b["c"]>active["peak"]:
    recovered_consecutive+=1
    if recovered_consecutive>=REQUIRES_FULL_CLOSES_ABOVE_PEAK:
     phase="ADVANCING"
     peak=max(peak,b["h"])
     changes.append({"date":date,"transition":"new_impulse_confirmed",
                     "episode_no":episode_no})
     active=None
     recovered_consecutive=0
   else:
    recovered_consecutive=0
 if invalidated:return None,{"reason":"big_divergence_invalidates_buy2",
                               "episodes_seen":episode_no,"transition_tail":changes[-10:],
                               "wave_phase":phase}
 if phase!="PULLBACK" or active is None:
  return None,{"reason":"no_active_small_divergence",
               "episodes_seen":episode_no,"transition_tail":changes[-10:],
               "wave_phase":phase}
 depth=1-bars[-1]["c"]/active["peak"]
 if episode_no>2:why="third_or_later_real_structural_divergence"
 elif not(START_DRAWDOWN<=depth<=MAX_SIGNAL_DRAWDOWN):why="not_currently_small_pullback"
 elif len(bars)<2 or bars[-1]["c"]<=bars[-2]["c"]:why="no_daily_uptick_yet"
 else:why="ready"
 signal=Episode(symbol,str(admission_day),str(breakout_day),
                episode_no,active["start"],active["id"],
                active["peak"],round(depth,9),now)
 return signal,{"reason":why,"episodes_seen":episode_no,
                "wave_phase":phase,"event_id":active["id"],
                "event_start":active["start"],"drawdown_pct":round(100*depth,5),
                "transition_tail":changes[-10:],
                "P5_recovery_structural_rule":"two_consecutive_daily_close_above_frozen_pre_pullback_peak",
                "P5_no_98pct_recovery_rearm":True}
