#!/usr/bin/env python3
"""P4: freeze a chronological identity for each original-MD small-pullback event.

Pure daily closed-candle classifier. It NEVER uses future K lines. It retains
the P2 3%-under-running-peak and 2%-recovery *research* proxies without
optimizing on 2024/2026 losses; <=15% decline remains an unchanged old proxy.

An event starts at the first closed candle >=3% below the preceding running
high since the HISTORICALLY CONFIRMED breakout anchor. It ends only after
closed price recovers >=98% of its frozen reference peak. Such episodes are
numbered 1,2,3,... even if the admission occurs later than the breakout.
An episode can produce at most ONE eligible BUY2 signal; episode #3+ never
produces BUY2. Signal must also pass all ORIGINAL P2 buy2 prerequisites.

This is NOT a claim to objectively reproduce the trader's discretionary
first/second small disagreements; every 3%,2%,15% is an engineering proxy.
"""
from __future__ import annotations
import dataclasses,datetime as dt,hashlib,math

START_DRAWDOWN=.03  # preexisting P2 buy2 research threshold, not original MD
RECOVERY_DISTANCE=.02 # preexisting P2 research threshold, not original MD
MAX_SIGNAL_DRAWDOWN=.15 # preexisting P2 buy2 research threshold, not original MD

def utc_day(t):
 return dt.datetime.fromtimestamp(t/1000,dt.timezone.utc).date().isoformat()

@dataclasses.dataclass(frozen=True)
class Episode:
 symbol:str
 admission_day:str
 breakout_day:str
 episode_number:int
 start_day:str
 event_id:str
 reference_peak:float
 signal_drawdown:float
 candidate_day:str

def classify_daily(symbol,admission_day,breakout_day,history,day=None):
 """Reconstruct active pullback episode using only supplied closed historical bars.

 Snapshot may end earlier than the entire historic research period; no stored
 future candle is looked up. All dates must be consecutive, prices finite.
 """
 if not history:return None,{"reason":"no_hist"}
 last_day=utc_day(history[-1]["t"])
 if day is not None and last_day!=str(day):
  raise ValueError("FUTURE_OR_STALE_DAILY_BAR")
 if breakout_day>last_day or admission_day>last_day:
  raise ValueError("FUTURE_ADMISSION_OR_BREAKOUT")
 if breakout_day>admission_day:raise ValueError("BREAKOUT_AFTER_ADMISSION")
 before=[x for x in history if utc_day(x["t"])>=breakout_day]
 if not before or utc_day(before[0]["t"])!=breakout_day:
  return None,{"reason":"breakout_anchor_not_in_90day_history"}
 if any(y["t"]-x["t"]!=86400000 for x,y in zip(before,before[1:])):
  raise ValueError("GAPPED_DAILY_PULLBACK_EVENTS")
 for b in before:
  if not all(math.isfinite(b[k]) and b[k]>0 for k in ("h","l","c")) or not b["l"]<=b["c"]<=b["h"]:
   raise ValueError("BAD_DAILY_PRICE")

 peak=before[0]["h"]
 episode=0
 active=None
 states=[]
 for i in range(1,len(before)):
  b=before[i]
  cur=utc_day(b["t"])
  if active is not None:
   ref=active["peak"]
   if b["c"]>=ref*(1-RECOVERY_DISTANCE):
    states.append({"date":cur,"event_id":active["id"],"action":"RECOVERED","episode":episode})
    active=None
    peak=max(peak,b["h"])
   else:
    states.append({"date":cur,"event_id":active["id"],"action":"ONGOING","episode":episode})
  if active is None:
   peak=max(peak,b["h"])
   dd=1-b["c"]/peak
   if dd>=START_DRAWDOWN:
    episode+=1
    start=cur
    stable="|".join((symbol,str(admission_day),str(breakout_day),str(episode),start))
    event_id=hashlib.sha256(stable.encode()).hexdigest()[:16]
    active={"id":event_id,"start":start,"peak":peak}
    states.append({"date":cur,"event_id":event_id,"action":"ENTER_DRAWDOWN","episode":episode})
 # Stable per-event identity, not per-day signal: must remain unchanged
 # throughout a drawdown no matter how many days it stays underwater.
 if active is None:
  return None,{"reason":"no_active_small_pullback","episodes_seen":episode,"transition_tail":states[-5:]}
 last=before[-1]
 dd=1-last["c"]/active["peak"]
 if last_day<admission_day:
  raise ValueError("BEFORE_ADMISSION")
 if not (START_DRAWDOWN<=dd<=MAX_SIGNAL_DRAWDOWN):
  reason="pullback_too_deep_or_below_minimum"
 elif episode>2:
  reason="third_or_later_pullback_forbidden"
 elif len(before)<2 or last["c"]<=before[-2]["c"]:
  reason="no_daily_uptick_yet"
 else:reason="ready"
 event=Episode(symbol,str(admission_day),str(breakout_day),episode,
               active["start"],active["id"],active["peak"],round(dd,9),last_day)
 return event,{"reason":reason,"episodes_seen":episode,
               "in_event":True,"event_start":active["start"],"event_id":active["id"],
               "drawdown_pct":round(dd*100,5),"transition_tail":states[-5:]}

def verify_signal(event,diag,admission_day,signal_day,consumed):
 """Consume an eligible event exactly once, independent of future 5m entry."""
 if event is None:
  return False,diag.get("reason","no_active_event")
 if event.admission_day!=admission_day or event.candidate_day!=signal_day:
  raise ValueError("MISMATCHED_EVENT_AS_OF")
 if diag["reason"]!="ready":
  return False,diag["reason"]
 if event.episode_number>2:
  return False,"third_or_later_pullback_forbidden"
 if event.event_id in consumed:
  return False,"same_pullback_event_already_signaled"
 consumed.add(event.event_id)
 return True,"first_and_only_historically_eligible_signal"
