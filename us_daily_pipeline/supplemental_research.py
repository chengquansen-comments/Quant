#!/usr/bin/env python3
"""Ten independently evaluated, ASSISTANT-SUPPLEMENTED research screens.

The user's original MD is immutable and authoritative for original conditions.
New threshold choices live in supplemental_assumptions_v1.json and are marked
新增假设. All OHLCV-only outputs remain RESEARCH_CANDIDATE, never live orders.
"""
import math
import statistics
import indicators

VERSION="assistant_supplement_v1.0"

def params(config, sid):
    s=config["strategies"][sid]["parameters"]
    return {k:record["value"] for k,record in s.items()}

def _prev(seq,n):
    if len(seq)<=n:return None
    return seq[-n-1:-1]

def _average(seq):
    return sum(seq)/len(seq) if seq else None

def _ratio(volume,n):
    prior=_prev(volume,n)
    mean=_average(prior)
    return volume[-1]/mean if mean and mean>0 else None

def _cross_up(series,other,i):
    return i>0 and all(x is not None for x in (series[i],series[i-1],other[i],other[i-1])) and series[i-1]<=other[i-1] and series[i]>other[i]

def _cross_down(series,other,i):
    return i>0 and all(x is not None for x in (series[i],series[i-1],other[i],other[i-1])) and series[i-1]>=other[i-1] and series[i]<other[i]

def _atr(high,low,close,n):
    """Wilder ATR, first true range observed on first bar."""
    tr=[high[0]-low[0]]
    for i in range(1,len(close)):
        tr.append(max(high[i]-low[i],abs(high[i]-close[i-1]),abs(low[i]-close[i-1])))
    out=[None]*len(close)
    if len(close)<n:return out
    avg=sum(tr[:n])/n
    out[n-1]=avg
    for i in range(n,len(close)):
        avg=(avg*(n-1)+tr[i])/n
        out[i]=avg
    return out

def _pivot_indices(values, left, right, lookback, kind):
    """Pivot is considered only after right-hand confirmation closes."""
    last=len(values)-1
    start=max(left,last-lookback+1)
    end=last-right
    matches=[]
    for i in range(start,end+1):
        if values[i] is None:continue
        neighbors=values[i-left:i]+values[i+1:i+right+1]
        if any(v is None for v in neighbors):continue
        is_pivot=(values[i]>max(neighbors) if kind=="high" else values[i]<min(neighbors))
        if is_pivot:matches.append(i)
    return matches

def _engulfing(bars):
    if len(bars)<2:return False
    prev,today=bars[-2:]
    return (prev["close"]<prev["open"] and today["close"]>today["open"] and
            today["open"]<=prev["close"] and today["close"]>=prev["open"])

def _morning_star(bars):
    if len(bars)<3:return False
    a,b,c=bars[-3:]
    a_body=abs(a["close"]-a["open"])
    b_body=abs(b["close"]-b["open"])
    return (a["close"]<a["open"] and a_body>0 and b_body<=a_body*0.4 and
            c["close"]>c["open"] and c["close"]>(a["open"]+a["close"])/2)

def screen(spec, bars, assumptions):
    """Snapshot of facts observable at the latest completed EOD bar only."""
    sid=spec["id"]
    p=params(assumptions,sid)
    if len(bars)<220:
        return {"strategy_id":sid,"date":bars[-1]["date"] if bars else None,
                "status":"INSUFFICIENT_HISTORY","research_candidate":False,
                "direction":None,"evidence":{},"missing_required_evidence":[],
                "confirmed_trade_signal":False,"orders_enabled":False,
                "parameter_set":VERSION,"parameter_tag":"新增假设"}
    c=[x["close"] for x in bars]
    h=[x["high"] for x in bars]
    l=[x["low"] for x in bars]
    o=[x["open"] for x in bars]
    v=[x["volume"] for x in bars]
    now=bars[-1]
    ev={}
    missing=[]
    candidate=False
    direction=None
    status="NO_RESEARCH_CANDIDATE"

    if sid=="01_sepa":
        look=p["breakout_lookback"]
        pivot=max(h[-look-1:-1])
        vol=_ratio(v,p["volume_lookback"])
        base=h[-p["base_max_bars"]-1:-1]
        base_low=min(l[-p["base_max_bars"]-1:-1])
        base_width=(max(base)-base_low)/base_low if base_low else float("inf")
        e50=indicators.ema(c,50)[-1]
        e200=indicators.ema(c,200)[-1]
        technical=(c[-1]>pivot and (vol or 0)>=p["volume_multiplier"] and
                   base_width<=p["base_max_drawdown"] and c[-1]>e50>e200)
        candidate=technical
        direction="LONG" if candidate else None
        missing=["最近季度营收同比增速","最近季度净利润同比增速及盈利绝对值","最近两期机构持股变化"]
        ev={"close":c[-1],"pivot_prev20":pivot,"volume_ratio_prev50":vol,
            "base_90bar_width":base_width,"ema50":e50,"ema200":e200,
            "technical_pass":technical,
            "research_stop_pct":p["research_stop"],
            "stop_5_to_8_pct_from_original":p["stop_range"]}
        if candidate:status="TECHNICAL_PROXY_ONLY"

    elif sid=="02_price_action":
        n=p["structure_lookback"]
        resistance=max(h[-n-1:-1])
        support=min(l[-n-1:-1])
        vol=_ratio(v,p["volume_lookback"])
        bos=(c[-1]>resistance*(1+p["bos_close_buffer"]))
        sweep=(l[-1]<support*(1-p["sweep_wick_buffer"]) and c[-1]>support and c[-1]>o[-1])
        stop_level=min(l[-6:-1])
        target=max(h[-p["target_lookback"]-1:-1])
        risk=c[-1]-stop_level
        rr=(target-c[-1])/risk if risk>0 else None
        candidate=(bos or sweep) and (vol or 0)>=p["volume_multiplier"] and (rr or 0)>=p["min_reward_risk"]
        direction="LONG" if candidate else None
        missing=["原文所要求的订单流证据（当前仅日K，无逐笔订单流）"]
        ev={"bos":bos,"sweep":sweep,"prior_resistance":resistance,
            "prior_support":support,"prior_60_high_target":target,
            "reference_stop":stop_level,"structural_rr":rr,"volume_ratio_prev20":vol}
        if candidate:status="PRICE_STRUCTURE_PROXY_ONLY"

    elif sid=="03_turtle":
        hi20=max(h[-p["entry_1"]-1:-1])
        hi55=max(h[-p["entry_2"]-1:-1])
        lo10=min(l[-p["exit_1"]-1:-1])
        lo20=min(l[-p["exit_2"]-1:-1])
        touch20=h[-1]>hi20
        touch55=h[-1]>hi55
        exit10=l[-1]<lo10
        exit20=l[-1]<lo20
        candidate=touch20 or touch55
        direction="LONG" if candidate else None
        atr=_atr(h,l,c,p["atr_period"])[-1]
        ev={"turtle20_entry_level":hi20,"turtle55_entry_level":hi55,
            "turtle10_exit_level":lo10,"turtle20_exit_level":lo20,
            "turtle20_touch":touch20,"turtle55_touch":touch55,
            "turtle10_exit_touch":exit10,"turtle20_exit_touch":exit20,
            "atr20":atr,"research_stop_2atr":(c[-1]-p["initial_stop_atr"]*atr if atr else None),
            "same_day_entry_exit_ambiguous":(candidate and (exit10 or exit20))}
        missing=["前一笔20日突破是否盈利（MD未规定过滤法则）",
                 "当日盘中触价与退出先后（仅有日K）"]
        if candidate:status="OHLCV_BREAKOUT_OBSERVATION"

    elif sid=="04_ema":
        e20=indicators.ema(c,20)
        e50=indicators.ema(c,50)
        e100=indicators.ema(c,100)
        e200=indicators.ema(c,200)
        rsi=indicators.rsi_wilder(c,p["rsi_period"])[-1]
        macdline,signal,hist=indicators.macd(c,*p["macd_periods"])
        ribbon=e20[-1]>e50[-1]>e100[-1]>e200[-1]
        trend=e200[-1]>e200[-1-p["ema200_slope_bars"]]
        pullback=l[-1]<=e20[-1]*(1+p["touch_tolerance"]) and c[-1]>e20[-1] and c[-1]>o[-1]
        momentum=p["rsi_min"]<=rsi<=p["rsi_max"] and (hist[-1] or 0)>0
        candidate=ribbon and trend and pullback and momentum
        direction="LONG" if candidate else None
        ev={"ema20":e20[-1],"ema50":e50[-1],"ema100":e100[-1],
            "ema200":e200[-1],"ribbon_up":ribbon,"ema200_rising":trend,
            "pullback_confirmed":pullback,"rsi14":rsi,"macd_hist":hist[-1],
            "research_exit_ema50":e50[-1]}
        if candidate:status="SUPPLEMENTED_PRICE_SIGNAL"

    elif sid=="05_wyckoff":
        look=p["range_bars"]
        priorhigh=max(h[-look-1:-1])
        priorlow=min(l[-look-1:-1])
        width=(priorhigh-priorlow)/priorlow if priorlow else float("inf")
        spring_support=min(l[-p["spring_window"]-1:-1])
        vol=_ratio(v,p["volume_lookback"])
        spring=(l[-1]<spring_support*(1-p["spring_break_buffer"]) and
                c[-1]>spring_support and c[-1]>o[-1] and
                (vol or 0)>=p["spring_volume_multiplier"] and width<=p["range_max_width"])
        jac=(c[-1]>priorhigh and (vol or 0)>=p["jac_volume_multiplier"] and width<=p["range_max_width"])
        candidate=spring or jac
        direction="LONG" if candidate else None
        missing=["威科夫四阶段供需结构人工验证","Spring或JAC的市场背景及吸筹证据"]
        ev={"spring_proxy":spring,"jac_proxy":jac,"range_60_width":width,
            "prior_60_high":priorhigh,"prior_60_low":priorlow,
            "prior_40_support":spring_support,"volume_ratio_prev20":vol}
        if candidate:status="WYCKOFF_PRICE_PROXY_ONLY"

    elif sid=="06_macd_divergence":
        m,s,history=indicators.macd(c,*p["macd_periods"])
        left,right,window=p["pivot_left"],p["pivot_right"],p["pivot_lookback"]
        bull,bear=False,False
        piv_l=_pivot_indices(l,left,right,window,"low")
        piv_h=_pivot_indices(h,left,right,window,"high")
        if len(piv_l)>=2:
            a,b=piv_l[-2:]
            bull=(p["min_pivot_gap"]<=b-a<=p["max_pivot_gap"] and
                  l[b]<l[a]*(1-p["price_new_extreme_buffer"]) and m[b]>m[a])
        if len(piv_h)>=2:
            a,b=piv_h[-2:]
            bear=(p["min_pivot_gap"]<=b-a<=p["max_pivot_gap"] and
                  h[b]>h[a]*(1+p["price_new_extreme_buffer"]) and m[b]<m[a])
        crosses_up=[i for i in range(max(1,len(c)-p["double_cross_lookback"]),len(c)) if _cross_up(m,s,i)]
        crosses_down=[i for i in range(max(1,len(c)-p["double_cross_lookback"]),len(c)) if _cross_down(m,s,i)]
        nearzero=abs(m[-1])<=c[-1]*p["near_zero_close_pct"]
        bull_confirm=(len(crosses_up)>=2 and crosses_up[-1]>=len(c)-1-p["recent_cross_bars"] and
                      nearzero and c[-1]>max(h[-p["structure_lookback"]-1:-1]))
        bear_confirm=(len(crosses_down)>=2 and crosses_down[-1]>=len(c)-1-p["recent_cross_bars"] and
                      nearzero and c[-1]<min(l[-p["structure_lookback"]-1:-1]))
        candidate=(bull and bull_confirm) or (bear and bear_confirm)
        direction="LONG" if bull and bull_confirm else ("SHORT" if bear and bear_confirm else None)
        ev={"bullish_divergence_confirmed_pivot":bull,"bearish_divergence_confirmed_pivot":bear,
            "bullish_double_cross":bull_confirm,"bearish_double_cross":bear_confirm,
            "macd":m[-1],"macd_signal":s[-1],"near_zero":nearzero,
            "confirmed_pivots_right_delay_bars":right}
        if candidate:status="SUPPLEMENTED_STRUCTURE_SIGNAL"

    elif sid=="07_bollinger_squeeze":
        period=p["bb_period"]
        bb=indicators.bollinger(c,period,p["bb_deviations"])
        widths=[None if b[1] is None or b[1]==0 else (b[2]-b[0])/b[1] for b in bb]
        historical=widths[-p["width_rank_lookback"]-2:-2]
        previous=widths[-2]
        if len(historical)!=p["width_rank_lookback"] or any(x is None for x in historical) or previous is None:
            status="INSUFFICIENT_HISTORY"
        else:
            rank=sum(x<=previous for x in historical)/len(historical)
            squeezed=rank<=p["width_rank_threshold"]
            vol=_ratio(v,p["volume_lookback"])
            up=c[-1]>bb[-2][2]
            down=c[-1]<bb[-2][0]
            candidate=squeezed and (up or down) and (vol or 0)>=p["volume_multiplier"]
            direction="LONG" if candidate and up else ("SHORT" if candidate and down else None)
            ev={"prior_bandwidth":previous,"previous_bandwidth_quantile":rank,
                "prior_upper_band":bb[-2][2],"prior_lower_band":bb[-2][0],
                "squeezed":squeezed,"volume_ratio_prev20":vol,
                "upper_breakout":up,"lower_breakout":down}
            if candidate:status="SUPPLEMENTED_SQUEEZE_SIGNAL"

    elif sid=="08_fibonacci":
        look=p["swing_lookback"]
        start=len(c)-1-look
        high_idx=max(range(start,len(c)-1),key=lambda i:h[i])
        low_idx=min(range(start,len(c)-1),key=lambda i:l[i])
        swing_hi=h[high_idx]
        swing_lo=l[low_idx]
        trend_sma=indicators.sma(c,p["trend_sma"])[-1]
        trend=(low_idx<high_idx and c[-1]>trend_sma and
               (len(c)-1-high_idx)<=p["high_recency_bars"])
        levels={str(r):swing_hi-(swing_hi-swing_lo)*r for r in p["retracement_ratios"]}
        matched=[key for key,value in levels.items() if abs(c[-1]-value)<=swing_hi*p["level_tolerance"]]
        pattern=_engulfing(bars) or _morning_star(bars)
        candidate=trend and bool(matched) and pattern
        direction="LONG" if candidate else None
        ev={"swing_60_low":swing_lo,"swing_60_high":swing_hi,
            "low_before_high":low_idx<high_idx,"swing_levels":levels,
            "matched_retracement_levels":matched,"reversal_candle":pattern,"trend_confirmed":trend}
        if candidate:status="SUPPLEMENTED_FIBONACCI_SIGNAL"

    elif sid=="09_macd_rsi":
        rsi=indicators.rsi_wilder(c,p["rsi_period"])
        m,s,_=indicators.macd(c,*p["macd_periods"])
        size=p["confirmation_bars"]
        prior_rsi=rsi[-2]
        exited_oversold=prior_rsi is not None and prior_rsi<=p["oversold"] and rsi[-1]>p["oversold"]
        exited_overbought=prior_rsi is not None and prior_rsi>=p["overbought"] and rsi[-1]<p["overbought"]
        recent_up=any(_cross_up(m,s,i) for i in range(len(c)-size-1,len(c)))
        recent_down=any(_cross_down(m,s,i) for i in range(len(c)-size-1,len(c)))
        candidate=(exited_oversold and recent_up) or (exited_overbought and recent_down)
        direction="LONG" if exited_oversold and recent_up else ("SHORT" if exited_overbought and recent_down else None)
        ev={"rsi14_prev":prior_rsi,"rsi14":rsi[-1],"macd":m[-1],
            "signal":s[-1],"exited_oversold":exited_oversold,
            "exited_overbought":exited_overbought,
            "macd_bull_cross_recent":recent_up,"macd_bear_cross_recent":recent_down}
        if candidate:status="SUPPLEMENTED_MOMENTUM_SIGNAL"

    elif sid=="10_mean_reversion":
        n=p["mean_period"]
        prior=c[-n-1:-1]
        mean=statistics.mean(prior)
        std=statistics.pstdev(prior)
        z=(c[-1]-mean)/std if std>0 else None
        hi=max(h[-p["range_window"]-1:-1])
        lo=min(l[-p["range_window"]-1:-1])
        width=(hi-lo)/lo if lo else float("inf")
        e=indicators.ema(c,p["ema_slope_period"])
        slope=e[-1]/e[-1-p["ema_slope_lookback"]]-1
        regime=width<=p["max_range_width"] and abs(slope)<=p["ema_slope_abs_max"]
        candidate=regime and z is not None and z<=-p["deviation_sigma"]
        direction="LONG" if candidate else None
        atr=_atr(h,l,c,p["atr_period"])[-1]
        ev={"prior_mean20":mean,"prior_sigma20":std,"zscore":z,
            "range_60_width":width,"ema50_slope_20":slope,"ranging":regime,
            "research_stop_atr":(c[-1]-p["initial_stop_atr"]*atr if atr else None),
            "grid_candidate_prices":{str(level):mean+level*std for level in p["grid_levels_sigma"]},
            "grid_stop_price":mean+p["grid_stop_sigma"]*std,
            "research_exit_at_prior_mean":mean,
            "research_total_position_cap":p["position_cap"],
            "allow_martingale":p["allow_martingale"]}
        if candidate:status="SUPPLEMENTED_MEAN_REVERSION_SIGNAL"

    else:
        raise ValueError("unknown strategy id: "+sid)
    return {"strategy_id":sid,"date":now["date"],"status":status,
            "research_candidate":bool(candidate),"direction":direction,
            "evidence":ev,"missing_required_evidence":missing,
            "confirmed_trade_signal":False,"orders_enabled":False,
            "parameter_set":VERSION,"parameter_tag":"新增假设",
            "original_section":spec.get("source_section"),
            "not_original":"所有新增筛选阈值均来自单独配置，未经历史样本外检验"}

def evaluate_all(registry,bars,assumptions):
    if assumptions.get("parameter_set_version")!=VERSION:
        raise ValueError("ASSUMPTION_VERSION_MISMATCH")
    if assumptions.get("purpose")!="research_only":
        raise ValueError("PRODUCTION_UNAUTHORIZED")
    if set(assumptions["strategies"])!={x["id"] for x in registry["strategies"]}:
        raise ValueError("TEN_STRATEGY_CONFIG_MISMATCH")
    for sid,entry in assumptions["strategies"].items():
        for key,value in entry["parameters"].items():
            if value.get("tag") not in ("原文明确","原文示例","新增假设"):
                raise ValueError("UNTAGGED_ASSUMPTION "+sid+"."+key)
    return [screen(spec,bars,assumptions) for spec in registry["strategies"]]
