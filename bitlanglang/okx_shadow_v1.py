#!/usr/bin/env python3
"""Bitlanglang OKX-only shadow snapshot v0.1; READ ONLY, NO PAPER ORDERS.

Native OKX spot USDT universe -> TWO fully closed UTC daily bars -> frozen
historical_pit_universe_v1.reconstruct() top-10 -> 90 exact closed daily bars
for BTC and ORIGINAL top-10 -> frozen three research leader proxies.

Also validates SAME-VENUE BTC USDT perpetual 5m trade + Mark candle freshness
and realized funding history. It never calls Binance and NEVER touches its
HALTED ledger. It does NOT reconstruct the 30-day chronological watchlist,
so ALL results are observations, not executable P2/P8 signals.
"""
from __future__ import annotations
import argparse,concurrent.futures,datetime as dt,hashlib,json,math,pathlib,threading,time,urllib.error,urllib.parse,urllib.request
import historical_pit_universe_v1 as pit
import original_md_diagnostics as original_md
import okx_buy_point_states_v1 as buy_states
import public_venue_probe as probe

BASE="https://www.okx.com"
DAY_MS=86400000
FIVE_MS=300000
MAX_WORKERS=6
MAX_SYMBOLS=1000
# 31 closed UTC ranking days (day-30..day), each requiring 90 past bars.
# The newest, still-open daily candle may occupy one OKX API slot.
ACTIVE_WATCHLIST_HISTORY_LIMIT=121
UTC=dt.timezone.utc
VERSION="bitlanglang-okx-shadow-v0.1"

class OKXSourceError(ValueError):pass

class RequestPacer:
    def __init__(self,interval=0.14):
        self.lock=threading.Lock()
        self.interval=interval
        self.next_at=0.0
    def wait(self):
        with self.lock:
            now=time.monotonic()
            wait=max(0.,self.next_at-now)
            if wait:time.sleep(wait)
            self.next_at=time.monotonic()+self.interval

def request_json(url,timeout=20,retries=3):
    last=None
    for attempt in range(retries):
        try:
            return probe.get_json(url,timeout=timeout)
        except urllib.error.HTTPError as exc:
            last=exc
            if exc.code in (401,403,404,451):break
            if exc.code!=429 and exc.code<500:break
        except (urllib.error.URLError,TimeoutError,OSError,ValueError) as exc:
            last=exc
            if isinstance(exc,ValueError):break
        if attempt<retries-1:time.sleep(attempt+1)
    raise OKXSourceError("OKX_PUBLIC_FETCH_FAILED "+url.split("?")[0]+" "+type(last).__name__+": "+str(last)[:130])

def valid_id(value,suffix):
    if not isinstance(value,str) or not value.endswith(suffix):raise OKXSourceError("UNSAFE_OKX_INSTID")
    raw=value[:-len(suffix)]
    if not raw or len(raw)>50 or any(c.isspace() or c in "/\\?#%" or ord(c)<33 for c in raw):
        raise OKXSourceError("UNSAFE_OKX_INSTID")
    return raw

def native_symbol(value,swap=False):
    base=valid_id(value,"-USDT-SWAP" if swap else "-USDT")
    return base+"USDT"

def parse_spot_universe(payload):
    rows=probe.okx_data(payload)
    symbols={}
    listings={}
    for row in rows:
        if row.get("instType")!="SPOT" or row.get("quoteCcy")!="USDT" or row.get("state")!="live":
            continue
        inst=row["instId"]; sym=native_symbol(inst)
        if row.get("baseCcy") and row["baseCcy"]+"-USDT"!=inst:
            raise OKXSourceError("OKX_SPOT_BASE_SYMBOL_MISMATCH_"+sym)
        if sym in symbols:raise OKXSourceError("SPOT_NATIVE_ID_COLLISION_"+sym)
        symbols[sym]=inst
        stamp=row.get("listTime")
        listings[sym]=int(stamp) if stamp not in ("",None) else None
    if len(symbols)<80 or len(symbols)>MAX_SYMBOLS or "BTCUSDT" not in symbols:
        raise OKXSourceError("OKX_USDT_SPOT_UNIVERSE_INVALID")
    return symbols,listings

def parse_swap_universe(payload):
    result={}
    for row in probe.okx_data(payload):
        if row.get("instType")!="SWAP" or row.get("settleCcy")!="USDT" or row.get("state")!="live":
            continue
        inst=row["instId"];sym=native_symbol(inst,swap=True)
        if sym in result:raise OKXSourceError("OKX_USDT_SWAP_ID_COLLISION")
        result[sym]=inst
    if "BTCUSDT" not in result:raise OKXSourceError("OKX_BTC_USDT_SWAP_MISSING")
    return result

def decode_candles(payload,step,mark=False,server_ms=None):
    """Exclude OKX still-open bars. Mark-price candles carry no trade volume."""
    data=probe.okx_data(payload)
    result={}
    for raw in data:
        confirm_index=5 if mark else 8
        if not isinstance(raw,list) or len(raw)<=confirm_index:
            raise OKXSourceError("OKX_CANDLE_SCHEMA_MISMATCH")
        ts=int(raw[0])
        if ts%step:raise OKXSourceError("OKX_CANDLE_UTC_ALIGNMENT")
        o,h,l,c=map(float,raw[1:5])
        volume=0.0 if mark else float(raw[5])
        if (not all(math.isfinite(x) for x in (o,h,l,c,volume))
            or not 0<l<=min(o,c)<=max(o,c)<=h or volume<0):
            raise OKXSourceError("OKX_CANDLE_OHLC_INVALID")
        if str(raw[confirm_index]) not in ("0","1"):
            raise OKXSourceError("OKX_UNKNOWN_CANDLE_CONFIRM_FLAG")
        if str(raw[confirm_index])!="1":continue
        if server_ms is not None and ts+step>server_ms:
            raise OKXSourceError("OKX_CANDLE_FROM_FUTURE "+
                ("MARK" if mark else "TRADE")+
                " open="+str(ts)+" period_ms="+str(step)+" anchor_ms="+str(server_ms))
        if ts in result:raise OKXSourceError("OKX_DUPLICATE_CLOSED_CANDLE")
        result[ts]={"t":ts,"o":o,"h":h,"l":l,"c":c,"v":volume}
    return result

def compact_provenance(data):
    evidence=[{"t":ts,"c":row["c"],"v":row["v"]} for ts,row in sorted(data.items())]
    serialized=json.dumps(evidence,separators=(",",":"),sort_keys=True,ensure_ascii=False)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

class OKXShadow:
    def __init__(self,fetch=request_json,pace=None):
        self.fetch=fetch
        self.pace=RequestPacer() if pace is None else pace
    def get(self,path,**params):
        if self.pace:self.pace.wait()
        url=BASE+path
        if params:url+="?"+urllib.parse.urlencode(params)
        payload=self.fetch(url)
        return payload
    def server_ms(self):
        row=probe.okx_data(self.get("/api/v5/public/time"))
        timestamp=int(row[0]["ts"])
        if timestamp<=0:raise OKXSourceError("OKX_CLOCK_INVALID")
        return timestamp
    def instruments(self):
        sp=self.get("/api/v5/public/instruments",instType="SPOT")
        sw=self.get("/api/v5/public/instruments",instType="SWAP")
        return (*parse_spot_universe(sp),parse_swap_universe(sw))
    def daily(self,inst,limit,server_ms):
        payload=self.get("/api/v5/market/candles",instId=inst,bar="1Dutc",limit=limit)
        return decode_candles(payload,DAY_MS,server_ms=server_ms)
    def futures_five(self,inst,server_ms):
        trade=decode_candles(
            self.get("/api/v5/market/candles",instId=inst,bar="5m",limit=12),
            FIVE_MS,server_ms=server_ms)
        mark=decode_candles(
            self.get("/api/v5/market/mark-price-candles",instId=inst,bar="5m",limit=12),
            FIVE_MS,mark=True,server_ms=server_ms)
        close_boundary=(server_ms//FIVE_MS)*FIVE_MS
        last=close_boundary-FIVE_MS
        common=sorted(set(trade)&set(mark))
        if (last not in trade or last not in mark or not common
            or any(t not in mark for t in trade if t<=last)):
            raise OKXSourceError("OKX_5M_TRADE_MARK_GAP_OR_STALE")
        return {"latest_closed_bar_ms":last,"aligned_bars":len(common),
                "btc_trade_last_close":trade[last]["c"],
                "btc_mark_last_close":mark[last]["c"]}
    def funding(self,inst,server_ms):
        records=probe.okx_data(self.get(
            "/api/v5/public/funding-rate-history",instId=inst,limit=10))
        settlements=set()
        for item in records:
            ts=int(item["fundingTime"])
            rate=float(item["realizedRate"])
            if ts>server_ms or ts in settlements or not math.isfinite(rate) or abs(rate)>.20:
                raise OKXSourceError("OKX_FUNDING_SETTLEMENT_INVALID")
            settlements.add(ts)
        if not settlements:raise OKXSourceError("OKX_NO_ACTUAL_FUNDING")
        return {"settled_records":len(settlements),
                "last_settlement_ms":max(settlements)}

def classify_market_season(btc90,spot_daily,day):
    """Always evaluate independent market season, never infer from leader qualification.

    Research-only four-season mapping (thresholds are explicit research
    proxies, NOT claimed to be numerical rules from original strategy MD).
    BTC's frozen btc_wave() determines spring/summer breakout eligibility.
    Cross-sectional same-day breadth and persistence differentiate seasons.
    If data cannot support classification, fail closed instead of saying
    'season unknown' while treating it as a negative trade signal.
    """
    if btc90 is None or len(btc90)!=90:
        raise OKXSourceError("BTC_90D_REQUIRED_FOR_MARKET_SEASON")
    stamp=pit.dayts(day)
    if btc90[-1]["t"]!=stamp:raise OKXSourceError("BTC_SEASON_TIMESTAMP_MISMATCH")
    wave,wave_idx=pit.btc_wave(btc90)
    btc_last=btc90[-1]["c"]
    sma20=sum(x["c"] for x in btc90[-20:])/20
    btc7_pct=100*(btc_last/btc90[-8]["c"]-1)
    btc30_pct=100*(btc_last/btc90[-31]["c"]-1)
    btc20_peak=max(x["h"] for x in btc90[-20:])
    drawdown20_pct=100*(btc_last/btc20_peak-1)
    changes=[]
    follow_through=[]
    for sym,bars in spot_daily.items():
        if sym in ("BTCUSDT","ETHUSDT"):continue
        a=bars.get(stamp);b=bars.get(stamp-DAY_MS)
        if a and b and b["c"]>0:
            changes.append(100*(a["c"]/b["c"]-1))
            prev=bars.get(stamp-2*DAY_MS)
            if prev and prev["c"]>0:
                follow_through.append((a["c"]>b["c"]) and (b["c"]>prev["c"]))
    if len(changes)<80 or len(follow_through)<80:
        raise OKXSourceError("OKX_SEASON_BREADTH_INCOMPLETE")
    n=len(changes)
    breadth_up=sum(x>0 for x in changes)/n
    breadth_strong=sum(x>=3 for x in changes)/n
    breadth_down=sum(x<0 for x in changes)/n
    two_day_follow=sum(follow_through)/len(follow_through)
    # Four-season qualitative mapping; thresholds must remain visible and
    # are not presented as frozen source rules.
    if wave and btc7_pct>0 and breadth_up>=.55 and two_day_follow>=.30:
        season="SUMMER"
    elif wave and btc7_pct>0:
        season="SPRING"
    elif btc_last<sma20 and btc7_pct<0 and breadth_down>=.55:
        season="WINTER"
    else:
        season="AUTUMN"
    return {
        "season":season,
        "season_zh":{"SPRING":"春","SUMMER":"夏","AUTUMN":"秋","WINTER":"冬"}[season],
        "status":"RESEARCH_PROXY_OBSERVED",
        "strategy_original_season_certified":False,
        "rule_provenance":"research_explicit_four_season_proxy_not_original_md_thresholds",
        "btc_original_wave_proxy_active":wave,
        "btc_wave_last_breakout_day_utc":(
            dt.datetime.fromtimestamp(btc90[wave_idx]["t"]/1000,UTC).date().isoformat()
            if wave_idx is not None else None),
        "btc_close":btc_last,
        "btc_sma20":round(sma20,8),
        "btc_return_7d_pct":round(btc7_pct,3),
        "btc_return_30d_pct":round(btc30_pct,3),
        "btc_drawdown_from_20d_high_pct":round(drawdown20_pct,3),
        "spot_alts_with_closed_2d":n,
        "spot_alts_with_closed_3d":len(follow_through),
        "alt_1d_up_fraction":round(breadth_up,4),
        "alt_1d_gain_ge_3pct_fraction":round(breadth_strong,4),
        "alt_1d_down_fraction":round(breadth_down,4),
        "alt_two_consecutive_up_days_fraction":round(two_day_follow,4),
        "explicit_research_thresholds":{
            "summer_breadth_up_min":0.55,
            "summer_two_day_follow_min":0.30,
            "winter_breadth_down_min":0.55,
            "btc_breakout":"frozen_historical_pit_universe_v1.btc_wave",
            "winter_btc_below_sma20":True,
        },
        "season_alone_is_trade_signal":False,
    }


def replay_active_spot_watchlist(dates,day):
    """Chronological P2 research replay on CURRENTLY live OKX spot pairs only.

    Pairs delisted before today's snapshot are missing: NOT full PIT history.
    The earliest accepted watchlist admission has an age of exactly 30 days.
    No simulated trades, orders or production admission.
    """
    start=day-dt.timedelta(days=pit.WATCHLIST_TTL_DAYS)
    if pit.last_k(dates.get("BTCUSDT",{}),start,90) is None:
        return {"status":"INSUFFICIENT_HISTORY","reason":"BTC_120_CLOSED_UTC_DAYS_REQUIRED",
                "complete":False,"replayed_utc_days":0,"daily_replay":[],
                "latest_watchlist":[],"historical_full_universe_pit_certified":False,
                "current_live_spot_survivorship_bias":True,
                "eligible_to_auto_trade":False}
    pool={}
    daily=[]
    for i in range(pit.WATCHLIST_TTL_DAYS,-1,-1):
        observed=day-dt.timedelta(days=i)
        snap=pit.reconstruct(dates,observed)
        pool=pit.evolve_watchlist(dates,snap,observed,pool)
        daily.append({
            "date_utc":str(observed),
            "rankable_closed_two_day_alts":snap["universe_observed_24h"],
            "original_top10":[r["symbol"] for r in snap["original_market_top10"]],
            "qualified_symbols":snap["qualified_symbols"],
            "watchlist_symbols":[r["symbol"] for r in snap["watchlist"]],
            "watchlist_removals":snap["watchlist_removals"]})
    return {"status":"ACTIVE_SPOT_ONLY_RESEARCH_REPLAY",
            "complete":True,
            "start_date_utc":str(start),"end_date_utc":str(day),
            "replayed_utc_days":len(daily),"daily_replay":daily,
            "latest_watchlist":[dict(x) for x in snap["watchlist"]],
            "historical_full_universe_pit_certified":False,
            "current_live_spot_survivorship_bias":True,
            "watchlist_ttl_days_research_proxy":pit.WATCHLIST_TTL_DAYS,
            "source_scope":"OKX_PAIRS_STILL_LIVE_AT_SNAPSHOT_ONLY",
            "eligible_to_auto_trade":False}

def independent_three_hard_gates(dates, day, symbol, btc90):
    """Evaluate three independent historical leader proxies at THIS closed UTC day.

    This is separate from both market-season permission and original Top10
    admission history. Previously admitted watchlist members are rechecked
    without requiring them to still be on today's Top10.
    """
    alt90=pit.last_k(dates.get(symbol,{}),day,90)
    if alt90 is None or btc90 is None:
        return {"hard1":"INSUFFICIENT","hard2":"INSUFFICIENT",
                "hard3":"INSUFFICIENT","all_three":False,
                "reason":"less_than_90_continuous_aligned_closed_days"}
    frozen=pit.hard_gates(alt90,btc90)
    wave=original_md.first_wave_participation(alt90,btc90)
    one=bool(frozen["hard1_good_daily_structure"])
    two=bool(wave["passed"])
    three=bool(frozen["hard3_relative_strength"])
    return {
        "hard1":"PASS" if one else "FAIL",
        "hard2":"PASS" if two else "FAIL",
        "hard3":"PASS" if three else "FAIL",
        "all_three":one and two and three,
        "hard2_evidence":wave,
        "hard1_box":frozen["hard1_box_evidence"],
        "hard1_overhead":frozen["hard1_overhead_evidence"],
        "hard3_btc_down_days":frozen["hard3_btc_down_days"],
        "hard3_median_relative_pct":frozen["hard3_median_relative_pct"],
        "frozen_p2_market_permission":frozen["market_spring_summer_proxy"],
        "frozen_p2_full_admission":frozen["qualified_research_proxy"],
        "research_proxy_not_human_confirmation":True}

def load_daily_snapshot(client,server_ms,workers=MAX_WORKERS):
    if workers<1 or workers>MAX_WORKERS:raise ValueError("OKX_WORKER_BOUND")
    day=(dt.datetime.fromtimestamp(server_ms/1000,UTC).date()-dt.timedelta(days=1))
    stamp=pit.dayts(day)
    symbols,listings,swaps=client.instruments()
    dates={}
    failures=[]
    def load_one(item):
        sym,inst=item
        bars=client.daily(inst,ACTIVE_WATCHLIST_HISTORY_LIMIT,server_ms)
        # A newly listed symbol is allowed to have no historical data for D;
        # older live symbols are not allowed to produce stale partial ranking.
        if stamp not in bars and listings[sym] is not None and listings[sym]>=stamp+DAY_MS:
            return sym,{}
        if stamp not in bars:raise OKXSourceError("ACTIVE_SPOT_LAST_CLOSED_DAY_MISSING")
        return sym,bars
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        pending={pool.submit(load_one,item):item[0] for item in symbols.items()}
        for future in concurrent.futures.as_completed(pending):
            symbol=pending[future]
            try:
                sym,bars=future.result()
                dates[sym]=bars
            except Exception as exc:
                failures.append({"symbol":symbol,"reason":str(exc)[:140]})
    if failures:
        raise OKXSourceError("OKX_FULL_SPOT_DAILY_INCOMPLETE count="+str(len(failures))
                            +" sample="+str(failures[:5]))
    quick=pit.reconstruct(dates,day)
    top=quick["original_market_top10"]
    if len(top)!=10:raise OKXSourceError("OKX_TOP10_NOT_COMPLETE")
    wanted={"BTCUSDT","ETHUSDT"}|{x["symbol"] for x in top}
    complete90={}
    for symbol in sorted(wanted):
        # All active spot pairs were already fetched; avoid duplicate requests.
        bars=dates[symbol]
        if stamp not in bars:raise OKXSourceError("OKX_90D_LAST_CLOSED_BAR_ABSENT_"+symbol)
        complete90[symbol]=pit.last_k(bars,day,90) is not None
    full=pit.reconstruct(dates,day)
    btc90=pit.last_k(dates["BTCUSDT"],day,90)
    eth90=pit.last_k(dates["ETHUSDT"],day,90)
    season=classify_market_season(btc90,dates,day)
    season_original=original_md.market_season(btc90,eth90)
    active_watchlist=replay_active_spot_watchlist(dates,day)
    independent={x["symbol"]:independent_three_hard_gates(dates,day,x["symbol"],btc90)
                 for x in top}
    # Strict order: market season -> per-symbol independent hard1/2/3 ->
    # only then may the separate 5m workflow call OKX 5m endpoints.
    # An earlier admission never grandfather-passes today's hard gates.
    watchlist_current=[]
    for item in active_watchlist.get("latest_watchlist",[]):
        sym=item["symbol"]
        gates=independent.get(sym)
        if gates is None:
            gates=independent_three_hard_gates(dates,day,sym,btc90)
        item["latest_three_hard_gates"]=gates
        item["latest_three_hard_gates_day_utc"]=str(day)
        watchlist_current.append({"symbol":sym,
                                  "all_three":gates["all_three"],
                                  "hard1":gates["hard1"],
                                  "hard2":gates["hard2"],
                                  "hard3":gates["hard3"]})
    buy_points={}
    for item in active_watchlist.get("latest_watchlist",[]):
        sym=item["symbol"]
        try:
            buy_points[sym]=buy_states.evaluate(sym,item,dates,day)
        except (ValueError,KeyError,TypeError,ZeroDivisionError) as exc:
            # Fail closed per-symbol; never turn missing structure evidence into
            # a daily candidate or silently approve a trade.
            buy_points[sym]={
                "symbol":sym,"day_utc":str(day),
                "status":"DATA_INSUFFICIENT_FAIL_CLOSED",
                "reason":type(exc).__name__+": "+str(exc)[:130],
                "research_candidate_types":[],
                "confirmed_original_md_buy_point":False,
                "eligible_for_order":False}
    eligible_5m=[x["symbol"] for x in watchlist_current
                 if season_original["new_long_permission"] and x["all_three"]]
    five_minute_preconditions={
        "status":"GATE_READY" if eligible_5m else "SKIP_5M",
        "date_utc":str(day),
        "market_season_permission":season_original["new_long_permission"],
        "independent_three_hard_gates_on_latest_closed_day":watchlist_current,
        "eligible_symbols":eligible_5m,
        "eligible_symbol_count":len(eligible_5m),
        "research_proxy_not_original_md_numerical_rules":True,
        "no_order_without_three_daily_buy_setups":True}
    if [x["symbol"] for x in full["original_market_top10"]]!=[x["symbol"] for x in top]:
        raise OKXSourceError("OKX_ORIGINAL_PIT_TOP10_PARITY_FAILED")
    live_instruments={k:swaps.get(k) for k in wanted}
    universe_hash=hashlib.sha256(
        ("\n".join(sorted(symbols))+"\n").encode("utf-8")).hexdigest()
    verified=sorted(sym for sym,items in dates.items() if stamp in items
                    and stamp-DAY_MS in items and sym not in ("BTCUSDT","ETHUSDT"))
    return {"date_utc":str(day),"utc_asof":full["as_of_utc"],
            "market":"OKX_NATIVE_ONLY",
            "market_season":season,
            "market_season_original_md":season_original,
            "spot_usdt_symbols":len(symbols),
            "swap_usdt_symbols":len(swaps),
            "rankable_closed_two_day_alts":len(verified),
            "spot_universe_sha256":universe_hash,
            "btc_90d_complete":complete90["BTCUSDT"],
            "eth_90d_complete":complete90["ETHUSDT"],
            "top10":[{"rank":x["rank"],"symbol":x["symbol"],
                      "native_spot_id":symbols[x["symbol"]],
                      "native_usdt_swap_id":swaps.get(x["symbol"]),
                      "day_change_pct":x["pct_utc_24h_close_to_close"],
                      "history_90d_complete":complete90[x["symbol"]],
                      "gate_research":x["leader_gate"],
                      "hard_gates_independent":independent[x["symbol"]],
                      "eligible_for_shadow_trade":False} for x in full["original_market_top10"]],
            "active_spot_watchlist_30d":active_watchlist,
            "five_minute_preconditions":five_minute_preconditions,
            "three_buy_points_research":buy_points,
             "historical_30d_watchlist_warmup_complete":False,
            "past_delisted_spot_universe_coverage_complete":False,
            "p2_native_okx_shadow_tradable":False}

def snapshot(client=None):
    client=client or OKXShadow()
    daily_anchor=client.server_ms()
    current_ms=int(dt.datetime.now(UTC).timestamp()*1000)
    if abs(daily_anchor-current_ms)>5*60*1000:
        raise OKXSourceError("OKX_SERVER_CLOCK_DIVERGENCE_GT_5_MIN")
    report=load_daily_snapshot(client,daily_anchor)
    # Hundreds of spot calls can cross one or more 5m boundaries. NEVER use
    # the old daily scan clock to judge new realtime SWAP candles as 'future'.
    realtime_anchor=client.server_ms()
    if realtime_anchor<daily_anchor or abs(realtime_anchor-int(dt.datetime.now(UTC).timestamp()*1000))>5*60*1000:
        raise OKXSourceError("OKX_REALTIME_ANCHOR_INVALID")
    if (dt.datetime.fromtimestamp(daily_anchor/1000,UTC).date()
        !=dt.datetime.fromtimestamp(realtime_anchor/1000,UTC).date()):
        raise OKXSourceError("OKX_UTC_DAY_ROLLOVER_DURING_SNAPSHOT_RETRY")
    # This DAILY observer must never bypass the independent 5m gate.
    # Historical bug: it unconditionally fetched BTC swap 5m Trade + Mark
    # even when no altcoin passed season AND all three latest daily gates.
    # Keep funding (a separate, non-5m data source) independently available.
    eligible=report["five_minute_preconditions"]["eligible_symbols"]
    _,_,swap=client.instruments()
    if eligible:
        five=client.futures_five(swap["BTCUSDT"],realtime_anchor)
        five["status"]="BTC_REFERENCE_ONLY_WHEN_ALT_5M_GATE_READY"
        five_minute_api_requests=2
    else:
        five={"status":"SKIPPED_NO_ELIGIBLE_ALT",
              "aligned_bars":0,
              "skip_reason":"MARKET_SEASON_OR_THREE_HARD_GATES_NOT_PASSED",
              "five_minute_data_fetch_started":False,
              "exchange_api_requests_during_5m_fetch":0}
        five_minute_api_requests=0
    funding=client.funding(swap["BTCUSDT"],realtime_anchor)
    return {"version":VERSION,"status":"OKX_SHADOW_RESEARCH_ONLY",
            "source":"OKX_SPOT_AND_USDT_SWAP_PUBLIC_API_ONLY",
            "daily_scan_anchor_ms":daily_anchor,
            "realtime_scan_anchor_ms":realtime_anchor,
            "observed_at_utc":dt.datetime.fromtimestamp(realtime_anchor/1000,UTC).isoformat(),
            "native_data":report,
            "btc_swap_5m_and_mark":five,
            "five_minute_fetch_started":bool(eligible),
            "daily_snapshot_5m_market_api_requests":five_minute_api_requests,
            "five_minute_fetch_gate":"SEASON_AND_ALL_THREE_LATEST_CLOSED_DAILY_GATES",
            "btc_swap_realized_funding":funding,
            "okx_perpetual_actual_position":None,
            "shadow_trade_count":0,
            "binance_paper_ledger_touched":False,
            "cross_exchange_data_mixed":False,
            "watchlist_chronological_history_complete":False,
            "p2_p8_parity_certified":False,
            "permitted_real_order":False,
            "eligible_to_auto_trade":False,
            "jurisdictional_eligibility_unverified":True}

def markdown(result):
    import okx_original_md_daily as original_daily
    return original_daily.render(result)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out-dir",default="bitlanglang/okx_shadow_evidence")
    args=parser.parse_args()
    dest=pathlib.Path(args.out_dir);dest.mkdir(parents=True,exist_ok=True)
    try:
        result=snapshot()
        passed=True
    except Exception as exc:
        result={"version":VERSION,"status":"FAIL_CLOSED",
                "error":type(exc).__name__+": "+str(exc)[:350],
                "eligible_to_auto_trade":False,"binance_paper_ledger_touched":False,
                "permitted_real_order":False}
        passed=False
    (dest/"okx_shadow.json").write_text(json.dumps(
        result,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+"\n",encoding="utf8")
    (dest/"okx_shadow.md").write_text(markdown(result),encoding="utf8")
    print("OKX_SHADOW_"+result["status"],result.get("error",""))
    raise SystemExit(0 if passed else 3)

if __name__=="__main__":main()
