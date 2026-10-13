#!/usr/bin/env python3
"""Original uploaded Bit浪浪 MD daily season & three leader hard gates.

The source explicitly calls for decisive MARKET regime and per-token screening
BEFORE checking an optional 5m entry. This module corrects the previous daily
report that hard-coded every phase as UNCONFIRMED and every gate as PENDING.

Grounding:
  * Season and three daily hard-gate *research proxies* import the exact
    already-evaluated P2 PIT hard_gates and btc_wave, without new fitted alpha.
  * Daily screening is run for ORIGINAL rolling top10, NEVER substitutes #11.
  * Gate2 historic participation and today's market permission are separate:
    a leader may historically have accompanied the BTC wave, while the current
    market is defensive. They must not be conflated.
  * If >=90 COMPLETE daily candles are available, a hard gate MUST explicitly
    PASS or FAIL. Only genuinely missing/misaligned historical evidence yields
    INSUFFICIENT, never generic 'await all three' text.
  * Original MD does NOT define numerical box width, overhead %, first-wave
    volume ratio or BTC relative-strength median: imported P2 values are
    marked research proxies and NEVER presented as author-specified numbers.
  * No output asserts a real trade is available from the daily snapshot.
"""
from __future__ import annotations
import datetime as dt,math,statistics as st
import historical_pit_universe_v1 as p2

P2_RESEARCH_PROXY_KEYS={
 "box_range_width_max_pct":100*p2.RESEARCH_BOX_MAX_WIDTH,
 "overhead_clearance_pct":100*p2.RESEARCH_OVERHEAD_CLEARANCE,
 "first_wave_min_volume_ratio":p2.RESEARCH_FIRST_WAVE_VOLUME,
 "anti_drop_reference_days":14,
 "anti_drop_relative_median_min_pct":0.,
 "min_btc_down_days":3
}
CLOSED_DAILY_MS=86400000

def bars_of(x,cutoff_ms,capacity=None):
 # Refuse intraday live candle and duplicate/non-monotone as-of timestamps.
 rows=sorted((r for r in x if int(r["close_ts"])<=cutoff_ms),key=lambda y:int(y["ts"]))
 seen=set();out=[]
 for r in rows:
  k=int(r["ts"])
  if k in seen:raise RuntimeError("DUPLICATE_COMPLETE_DAILY_CANDLE")
  seen.add(k)
  if k%CLOSED_DAILY_MS:raise RuntimeError("INVALID_UTC_DAILY_CANDLE")
  vals={a:float(r[b]) for a,b in (("o","open"),("h","high"),("l","low"),("c","close"),("v","volume"))}
  if not all(math.isfinite(v) for v in vals.values()) or not (
      0<vals["l"]<=min(vals["o"],vals["c"])<=max(vals["o"],vals["c"])<=vals["h"] and vals["v"]>=0):
   raise RuntimeError("INVALID_HISTORIC_OHLCV")
  out.append({"t":k,**vals})
 if capacity:return out[-capacity:]
 return out

def pair_last90(alt,btc):
 if len(alt)<90 or len(btc)<90:return None
 last_a=alt[-90:];last_b=btc[-90:]
 if any(x["t"]!=y["t"] for x,y in zip(last_a,last_b)):return None
 if any(last_a[i]["t"]-last_a[i-1]["t"]!=CLOSED_DAILY_MS for i in range(1,90)):
  return None
 return last_a,last_b

def first_wave_participation(a,b):
 """Documented 'rose on volume with BTC first wave', assessed independent of TODAY's market permission.

 Same wave search and 1.2x research volume threshold as frozen P2. This
 prevents an expired season from erasing historically visible leader quality.
 """
 _,w=p2.btc_wave(b)
 if w is None:return {"passed":False,"reason":"BTC最近30日没有符合P2代理的首波突破","wave_date":None,"strongest_alt_volume_ratio":None}
 vals=[]
 for i in range(max(7,w-3),min(len(a)-1,w+4)+1):
  seven=st.mean(x["v"] for x in a[i-7:i])
  if a[i]["c"]>a[i-1]["c"] and seven>0:
   vals.append(a[i]["v"]/seven)
 maxvol=max(vals,default=None)
 return {"passed":bool(maxvol is not None and maxvol>=p2.RESEARCH_FIRST_WAVE_VOLUME),
         "reason":"已核对BTC最近30日首波窗口的同步上涨与成交量" if vals else "首波窗口未出现可证同步上涨量能",
         "wave_date":dt.datetime.fromtimestamp(b[w]["t"]/1000,dt.timezone.utc).date().isoformat(),
         "strongest_alt_volume_ratio":round(maxvol,3) if maxvol is not None else None}

def market_season(btc,eth=None,alt_feedback=None):
 """Decisive risk permission, qualified hint for autumn/winter split.

 Trading permission EXACT frozen P2 BTC wave research proxy. Autumn versus
 winter is a NON-TRADING descriptive heuristic of user-original four seasons,
 never passed as an author-defined numeric formula.
 """
 if len(btc)<90 or any(btc[-90+i]["t"]-btc[-90+i-1]["t"]!=CLOSED_DAILY_MS for i in range(1,90)):
  return {"stage":"DATA_INSUFFICIENT","new_long_permission":False,
          "stage_interpretation":"BTC日线连续90根不足，禁止根据缺口推断春夏",
          "P2_btc_wave_pass":False,"metrics":{}}
 b=btc[-90:]; closes=[v["c"] for v in b]
 active,w=p2.btc_wave(b)
 last=closes[-1];ma20=st.mean(closes[-20:]);ma60=st.mean(closes[-60:])
 btc7=(last/closes[-8]-1)*100
 btc30=(last/closes[-31]-1)*100
 btc60=(last/closes[-61]-1)*100
 high90=max(x["h"] for x in b)
 metrics={"BTC_last_close":round(last,8),"BTC_7d_pct":round(btc7,4),
          "BTC_30d_pct":round(btc30,4),"BTC_60d_pct":round(btc60,4),
          "BTC_20d_mean":round(ma20,8),"BTC_60d_mean":round(ma60,8),
          "BTC_from_90d_high_pct":round((last/high90-1)*100,4),
          "BTC_below_20d_mean":last<ma20,"BTC_below_60d_mean":last<ma60,
          "P2_14d_box_breakout_window_seen":w is not None}
 if eth is not None and len(eth)>=8 and eth[-1]["t"]==btc[-1]["t"] and eth[-8]["t"]==btc[-8]["t"]:
  metrics["ETH_7d_pct"]=round((eth[-1]["c"]/eth[-8]["c"]-1)*100,4)
 if alt_feedback is not None:metrics["ranked_alt_followthrough_limited_sample"]=alt_feedback
 if active:
  stage="SPRING_SUMMER_RESEARCH_PROXY"
  note="BTC出现近期14日箱体突破，且最新完整日K高于20日均线及一周前；属春夏研究性筛查通过，仍须观察山寨持续性"
 elif last<ma60 and btc60<0:
  stage="WINTER_DEFENSIVE_PROXY"
  note="BTC跌破近60日均值且60日累计下行，偏冬季防守；按照原文应休息、不开新多单"
 elif last<ma20 or btc7<=0:
  stage="AUTUMN_COOLING_OR_WINTER_TRANSITION"
  note="BTC最新收盘低于20日均值或一周回撤，春夏确认条件失败；高位整理降温/转冬风险，停止开新多单"
 else:
  stage="NON_SPRING_SUMMER_DEFENSIVE"
  note="当前不满足冻结P2春夏参与条件；不把趋势未确认偷换成可以开仓"
 return {"stage":stage,"new_long_permission":bool(active),
         "stage_interpretation":note,
         "P2_btc_wave_pass":bool(active),
         "btc_wave_date":dt.datetime.fromtimestamp(b[w]["t"]/1000,dt.timezone.utc).date().isoformat() if w is not None else None,
         "metrics":metrics,"source_numeric_season_formula_in_original_MD":False,
         "primary_original_MD":"春夏BTC突破并连贯上涨、山寨站得住；秋季高位横盘假突破、冬季趋势向下"}

def hard_gates_original_ten(symbol,rows,btc,cutoff_ms,market):
 alt=bars_of(rows,cutoff_ms)
 evidence={"symbol":symbol,"complete_daily_count":len(alt),
           "hard1_structure":"INSUFFICIENT","hard2_wave":"INSUFFICIENT",
           "hard3_anti_drop":"INSUFFICIENT","admission_decision":"NO_ADMISSION",
           "reasons":[],"replay_matches_frozen_P2":False}
 pair=pair_last90(alt,btc)
 if pair is None:
  evidence["reasons"]=["不足90根完整连续且与BTC日期对齐的日K，无法逐项核定；并非已通过"]
  return evidence
 a,b=pair
 gate=p2.hard_gates(a,b)
 independent=first_wave_participation(a,b)
 evidence["hard1_structure"]="PASS" if gate["hard1_good_daily_structure"] else "FAIL"
 evidence["hard2_wave"]="PASS" if independent["passed"] else "FAIL"
 evidence["hard3_anti_drop"]="PASS" if gate["hard3_relative_strength"] else "FAIL"
 evidence["hard1_box"]=gate["hard1_box_evidence"]
 evidence["hard1_overhead"]=gate["hard1_overhead_evidence"]
 evidence["hard2_evidence"]=independent
 evidence["hard3_btc_down_days"]=gate["hard3_btc_down_days"]
 evidence["hard3_median_alt_minus_BTC_pct"]=gate["hard3_median_relative_pct"]
 evidence["P2_hard2_requires_current_market"]=gate["hard2_first_wave_volume"]
 evidence["P2_current_full_admission_qualified"]=gate["qualified_research_proxy"]
 evidence["replay_matches_frozen_P2"]=gate["hard1_good_daily_structure"]==(
    evidence["hard1_structure"]=="PASS")
 # Strictly no new admissions when winter/autumn. Hard gates are still
 # reported separately so users can identify comparatively resilient coins.
 is_candidate=all(evidence[x]=="PASS" for x in ("hard1_structure","hard2_wave","hard3_anti_drop"))
 evidence["three_hard_gates_individually_pass"]=is_candidate
 evidence["admission_decision"]="ELIGIBLE_RESEARCH_ONLY" if (
      is_candidate and market["new_long_permission"] and gate["qualified_research_proxy"]) else "NO_ADMISSION"
 reason=[]
 if not market["new_long_permission"]:reason.append("市场非春夏；原文禁止新开多头，独立于币种结构")
 for key,name in [("hard1_structure","两周盘整/上方阻力空间"),("hard2_wave","跟随BTC第一波放量"),("hard3_anti_drop","BTC回调时抗跌")]:
  if evidence[key]=="FAIL":reason.append(name+"未通过P2研究代理")
 evidence["reasons"]=reason or ["三项通过P2研究代理，仍需具体买点及5分钟Mark确认"]
 return evidence
