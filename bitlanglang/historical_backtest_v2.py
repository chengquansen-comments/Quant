#!/usr/bin/env python3
"""Bitlanglang historical research v2: audited BTC-only market regime baseline.

No altcoin winners, no reconstructed historical leaderboard, no intraday strategy.
The baseline is fixed a priori; alternative configurations are sensitivity
checks, NOT parameter selection. Cash accounting and end-of-day timestamp
boundaries are explicit to eliminate look-ahead and accounting mistakes.
"""
import csv
import datetime as dt
import json
import math
import pathlib
import statistics as stats
from historical_backtest_phase1 import fetch, month_iter

ROOT = pathlib.Path(__file__).parent
WARMUP = 60
COST_GRID_BPS = (10, 30, 50)
BREAKOUT_GRID = (10, 14, 20)
MA_GRID = (20, 30)
PARAMS = {"breakout_days": 14, "ma_days": 20, "momentum_days": 7}
START_UTC = "2023-01-01"
END_UTC = "2026-09-30"
RESEARCH_END = "2025-12-31"
HOLDOUT_START = "2026-01-01"
HOLDOUT_END = "2026-09-30"

def valid(bars):
    if len(bars) < 1200:
        raise ValueError("Insufficient genuine historical daily bars")
    for i,b in enumerate(bars):
        if not all(math.isfinite(float(b[k])) and float(b[k])>0 for k in ("open","high","low","close")):
            raise ValueError(f"Invalid price at {b['day']}")
        if not (b["low"] <= min(b["open"],b["close"]) <= max(b["open"],b["close"]) <= b["high"]):
            raise ValueError(f"Invalid OHLC at {b['day']}")
        if i and (dt.date.fromisoformat(b["day"])-dt.date.fromisoformat(bars[i-1]["day"])).days != 1:
            raise ValueError("Missing or duplicated historical day")

def rule(bars, close_idx, p=PARAMS):
    """Only completed close_idx and earlier candles are ever read."""
    n,ma,mom = p["breakout_days"],p["ma_days"],p["momentum_days"]
    if close_idx < max(n,ma-1,mom):
        return False,False
    cur=bars[close_idx]["close"]
    avg=stats.mean(x["close"] for x in bars[close_idx-ma+1:close_idx+1])
    entry=cur>max(x["high"] for x in bars[close_idx-n:close_idx]) and cur>avg and cur>bars[close_idx-mom]["close"]
    exit_=cur<avg or cur<bars[close_idx-mom]["close"]
    return entry,exit_

def calc_stats(curve,trades,first_day,last_day,exposure_days,end_nav):
    first=curve[0]["nav"] if curve else 1.0
    peak=1.0
    maxdd=0.0
    daily=[curve[0]["nav"]-1] if curve else []
    for i,p in enumerate(curve):
        nav=p["nav"]
        peak=max(peak,nav)
        maxdd=min(maxdd,nav/peak-1)
        if i:daily.append(nav/curve[i-1]["nav"]-1)
    pnl=[t["net_return"] for t in trades]
    gains=sum(max(x,0) for x in pnl)
    losses=-sum(min(x,0) for x in pnl)
    chain=0;worst_streak=0
    for x in pnl:
        chain=chain+1 if x<=0 else 0
        worst_streak=max(worst_streak,chain)
    ann=((end_nav**(365/len(curve))-1)*100) if len(curve)>0 and end_nav>0 else None
    sharpe=stats.mean(daily)/stats.stdev(daily)*math.sqrt(365) if len(daily)>2 and stats.stdev(daily)>0 else None
    return {"first_execution_day":first_day,"last_execution_day":last_day,"observed_days":len(curve),
            "completed_trades":len(trades),"end_nav":round(end_nav,6),"return_pct":round((end_nav-1)*100,4),
            "annualized_pct":round(ann,4) if ann is not None else None,
            "max_drawdown_pct":round(maxdd*100,4),
            "win_rate_pct":round(100*sum(x>0 for x in pnl)/len(pnl),3) if pnl else None,
            "profit_factor":round(gains/losses,4) if losses>0 else None,
            "avg_trade_pct":round(100*stats.mean(pnl),4) if pnl else None,
            "worst_trade_pct":round(100*min(pnl),4) if pnl else None,
            "max_consecutive_nonwinning_trades":worst_streak,
            "mean_holding_days":round(stats.mean(t["holding_days"] for t in trades),2) if trades else None,
            "exposure_pct":round(100*exposure_days/len(curve),2) if curve else 0,
            "sharpe_daily_365":round(sharpe,4) if sharpe is not None else None}

def simulate(bars,start,end,cost_bps=10,p=PARAMS):
    """Day t-1 CLOSE decides day t OPEN order. Daily NAV at day t CLOSE.
    Full cash deployment, spot 1x only. Each side pays half assumed roundtrip cost.
    End-of-period open position is liquidated at period-end CLOSE (explicit).
    """
    if cost_bps<0 or cost_bps>=10000:raise ValueError("Invalid roundtrip cost")
    rate=cost_bps/20000.0
    cash=1.0
    qty=0.0
    hold=None
    curve=[]
    trades=[]
    exposure=0
    first_execution=None
    last_execution=None
    for i in range(max(WARMUP,1),len(bars)):
        b=bars[i];day=b["day"]
        if day<start or day>end:continue
        if first_execution is None:first_execution=day
        last_execution=day
        previous=bars[i-1]
        do_entry,do_exit=rule(bars,i-1,p)
        if hold is not None and do_exit:
            gross=qty*b["open"]
            proceeds=gross*(1-rate)
            pnl=proceeds/hold["initial_cash"]-1
            trades.append({"entry_signal_day":hold["signal_day"],"entry_day":hold["entry_day"],"entry_price":hold["entry_price"],
                           "exit_signal_day":previous["day"],"exit_day":day,"exit_price":b["open"],
                           "exit_reason":"EXIT_AT_NEXT_OPEN","holding_days":(dt.date.fromisoformat(day)-dt.date.fromisoformat(hold["entry_day"])).days,
                           "gross_return":b["open"]/hold["entry_price"]-1,"net_return":pnl})
            cash=proceeds;qty=0;hold=None
        elif hold is None and do_entry:
            initial=cash
            qty=cash/(b["open"]*(1+rate))
            hold={"signal_day":previous["day"],"entry_day":day,"entry_price":b["open"],"initial_cash":initial}
            cash=0.0
        if hold is not None:exposure+=1
        nav=cash if hold is None else qty*b["close"]
        curve.append({"day":day,"nav":nav,"in_market":hold is not None})
    if not curve:raise ValueError("No evaluation days")
    # Explicitly close residual position at *last* included day close, never in later OOS.
    if hold is not None:
        final=bars[next(i for i in range(len(bars)-1,-1,-1) if bars[i]["day"]==last_execution)]
        price=final["close"]
        proceeds=qty*price*(1-rate)
        pnl=proceeds/hold["initial_cash"]-1
        trades.append({"entry_signal_day":hold["signal_day"],"entry_day":hold["entry_day"],"entry_price":hold["entry_price"],
                       "exit_signal_day":last_execution,"exit_day":last_execution,"exit_price":price,
                       "exit_reason":"FORCED_PERIOD_CLOSE","holding_days":(dt.date.fromisoformat(last_execution)-dt.date.fromisoformat(hold["entry_day"])).days,
                       "gross_return":price/hold["entry_price"]-1,"net_return":pnl})
        cash=proceeds;qty=0;hold=None
        curve[-1]["nav"]=cash
    result=calc_stats(curve,trades,first_execution,last_execution,exposure,cash)
    result["cost_bps_roundtrip"]=cost_bps
    result["parameters"]=dict(p)
    return result,curve,trades

def buy_hold(bars,start,end,cost_bps=10):
    """Single entry at first evaluation day OPEN and liquidation at final CLOSE."""
    selected=[b for i,b in enumerate(bars) if i>=WARMUP and start<=b["day"]<=end]
    if not selected:raise ValueError("Missing benchmark days")
    fee=cost_bps/20000
    units=1/(selected[0]["open"]*(1+fee))
    curve=[{"day":b["day"],"nav":units*b["close"],"in_market":True} for b in selected]
    endnav=units*selected[-1]["close"]*(1-fee)
    curve[-1]["nav"]=endnav
    out=calc_stats(curve,[{"net_return":endnav-1,"holding_days":len(curve)}],selected[0]["day"],selected[-1]["day"],len(curve),endnav)
    out["benchmark"]="BTC buy and hold; same dates; both-side costs"
    return out

def main():
    bars=[]
    for y,m in month_iter():
        rows=fetch(y,m)
        if not rows:raise RuntimeError(f"Empty official BTC archive {y}-{m}")
        print("ARCHIVE",y,m,len(rows),flush=True)
        bars.extend(rows)
    bars=sorted(bars,key=lambda x:x["day"])
    valid(bars)
    period=[("research_2023_2025",START_UTC,RESEARCH_END),("holdout_2026",HOLDOUT_START,HOLDOUT_END)]
    periods={}
    for name,start,end in period:
        stats_,curve,trades=simulate(bars,start,end,10,PARAMS)
        periods[name]={"strategy":stats_,"buy_hold":buy_hold(bars,start,end,10),
                       "trades":trades,"curve":curve}
    sensitivity=[]
    for breakout in BREAKOUT_GRID:
        for ma in MA_GRID:
            p={"breakout_days":breakout,"ma_days":ma,"momentum_days":7}
            for fee in COST_GRID_BPS:
                a,*_=simulate(bars,START_UTC,RESEARCH_END,fee,p)
                b,*_=simulate(bars,HOLDOUT_START,HOLDOUT_END,fee,p)
                sensitivity.append({"breakout_days":breakout,"ma_days":ma,"roundtrip_bps":fee,
                                    "research_trades":a["completed_trades"],"research_return_pct":a["return_pct"],
                                    "holdout_trades":b["completed_trades"],"holdout_return_pct":b["return_pct"],
                                    "holdout_max_drawdown_pct":b["max_drawdown_pct"]})
    oos=periods["holdout_2026"]["strategy"]
    flags=["BTC-only: does NOT test original altcoin leader buy-point or market breadth rules",
           "Historical daily top-ten membership is unavailable; no ex-post winner substitutions",
           "No futures mark-price intraday stops, 5-minute entry, funding rates or leverage",
           "Costs assumed, not measured from fills: both sides sum to stated bps",
           "2026 is a chronological holdout only: previously viewed by researchers; NOT pristine untouched data",
           "Small holdout trade sample: inference is uncertain",
           "Sensitivity grid is descriptive, not parameter optimization; do not choose winners using 2026 results"]
    audit={"status":"BTC_BASELINE_V2_AUDITED","data":"Binance archived BTCUSDT spot monthly 1d","period_utc":[bars[0]["day"],bars[-1]["day"]],
           "daily_bars":len(bars),"signal_timestamp":"UTC close of day t-1","execution_timestamp":"UTC open of day t",
           "position_marking":"day t close","period_boundary":"forced liquidate last day at close",
           "cash_allocation":"100% 1x spot; no margin","cost_model":"roundtrip bps split equally at entry and exit",
           "baseline_params":PARAMS,"cost_grid_bps":list(COST_GRID_BPS),
           "periods":periods,"sensitivity":sensitivity,"flags":flags,
           "research_quality":{"independent_walk_forward":False,"full_altcoin_strategy_tested":False,
                               "holdout_trades_sufficient_30":oos["completed_trades"]>=30}}
    (ROOT/"historical_backtest_v2.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf8")
    with (ROOT/"historical_backtest_v2_trades.csv").open("w",newline="",encoding="utf8") as f:
        fields=["period","entry_signal_day","entry_day","entry_price","exit_signal_day","exit_day","exit_price","exit_reason","holding_days","gross_return","net_return"]
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for key in periods:
            for trade in periods[key]["trades"]:w.writerow({"period":key,**trade})
    md=["# Bit浪浪历史回测改进版 v2：BTC温度基线审计","","**仅BTC日线趋势基线，不是原策略山寨币完整回测；禁止据此推断原策略收益。**","",
        "数据：Binance BTCUSDT 日K归档，"+str(len(bars))+"根，覆盖 "+bars[0]["day"]+" 至 "+bars[-1]["day"]+"。信号在收盘生成，次日开盘执行；期末当日收盘清算。","","## 核心表现",
        "| 区间 | 方案 | 交易数 | 总收益 | 最大回撤 | 胜率 | 市场暴露 | PF |",
        "|---|---|---:|---:|---:|---:|---:|---:|"]
    for key,title in [("research_2023_2025","2023-2025研究"),("holdout_2026","2026时间留出")]:
        p=periods[key]
        for name,label in [("strategy","BTC趋势基线"),("buy_hold","BTC买入持有")]:
            z=p[name]
            win="—" if z["win_rate_pct"] is None else f"{z['win_rate_pct']:.2f}%"
            pf="—" if z["profit_factor"] is None else str(z["profit_factor"])
            md.append(f"| {title} | {label} | {z['completed_trades']} | {z['return_pct']:+.2f}% | {z['max_drawdown_pct']:.2f}% | {win} | {z['exposure_pct']:.1f}% | {pf} |")
    md+=["","## 稳健性压力测试","预先固定 3种突破窗口 × 2种均线 × 3档往返成本 = 18组；全部列示，不按2026收益挑冠军。","",
         "| 突破天数 | 均线天数 | 往返成本bp | 2023-25收益 | 2026留出收益 | 2026交易数 |",
         "|---:|---:|---:|---:|---:|---:|"]
    for z in sensitivity:
        md.append(f"| {z['breakout_days']} | {z['ma_days']} | {z['roundtrip_bps']} | {z['research_return_pct']:+.2f}% | {z['holdout_return_pct']:+.2f}% | {z['holdout_trades']} |")
    md+=["","## 关键限制与下一阶段",*["- "+x for x in flags],"",
         "**下一阶段必要条件**：重建历史时点的每日滚动24小时涨幅榜（含已下架币种），对上榜候选拉取当时可得日K、5m合约K线与mark，复现三买点、止损触发顺序、手续费/滑点/资金费率，逐笔事件驱动交易后再做walk-forward。"]
    (ROOT/"historical_backtest_v2.md").write_text("\n".join(md)+"\n",encoding="utf8")
    print("BTC_V2_COMPLETE",len(bars),[(key,periods[key]["strategy"]["return_pct"],periods[key]["buy_hold"]["return_pct"]) for key in periods])
if __name__=="__main__":main()
