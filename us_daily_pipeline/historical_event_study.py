#!/usr/bin/env python3
"""Historical event study for assistant-supplemented ten-strategy RESEARCH candidates.

Not a trading backtest: no portfolio equity, position lifecycle, fill simulation,
CAGR or drawdown. Simulates next-session open to fixed-horizon close purely for
signal follow-through. All rules are frozen before each observed signal and each
input row ends at signal time. Results are exploratory/in-sample.
"""
import collections
import datetime as dt
import hashlib
import json
import pathlib
import statistics
import sys

import supplemental_research
import strategy_engine
import daily_report

ROOT=pathlib.Path(__file__).resolve().parent
OUT=ROOT/"output"
HORIZONS=(1,5,10,20)
HISTORY_MIN=220
EVENT_MARKET_STATUS="NOT_VALIDATED_FOR_TRADING"

def study_symbol(symbol,bars,registry,config,horizons=HORIZONS):
    if not bars:
        return [],{}
    signals=[]
    excluded={"insufficient_history":min(HISTORY_MIN,len(bars)),
              "no_future_entry":0,"incomplete_horizon_events":0}
    fee_each_side=float(config["metadata"]["cost_bps_each_side"])/10000
    if not 0<=fee_each_side<=0.02:
        raise ValueError("STUDY_GATE_FAILED: implausible research cost")
    for i in range(HISTORY_MIN,len(bars)-1):
        observed=bars[:i+1]
        decisions=supplemental_research.evaluate_all(registry,observed,config)
        for decision in decisions:
            if not decision["research_candidate"]:
                continue
            direction=decision["direction"]
            if direction not in ("LONG","SHORT"):
                raise ValueError("STUDY_GATE_FAILED: candidate without direction")
            if decision["confirmed_trade_signal"] or decision["orders_enabled"]:
                raise ValueError("STUDY_GATE_FAILED: executable trading signal")
            next_open=bars[i+1]["open"]
            if next_open<=0:
                excluded["no_future_entry"]+=1
                continue
            completed={}
            for horizon in horizons:
                exit_index=i+horizon
                if exit_index>=len(bars):
                    excluded["incomplete_horizon_events"]+=1
                    continue
                exit_close=bars[exit_index]["close"]
                gross=(exit_close/next_open-1)*(1 if direction=="LONG" else -1)
                net=gross-2*fee_each_side
                completed[str(horizon)]={
                    "exit_date":bars[exit_index]["date"],
                    "gross_return":round(gross,8),
                    "net_return":round(net,8),
                    "fully_observed":True
                }
            signals.append({
                "strategy_id":decision["strategy_id"],"symbol":symbol,
                "signal_date":bars[i]["date"],"signal_index":i,
                "direction":direction,"status":decision["status"],
                "parameter_tag":"新增假设","actual_trade":False,
                "missing_required_evidence":decision["missing_required_evidence"],
                "entry_date":bars[i+1]["date"],"hypothetical_entry_open":next_open,
                "horizons":completed
            })
    return signals,excluded

def _summary(events,horizon,cutoff_date=None):
    """Count one event per symbol/strategy/nonoverlapping horizon as sensitivity."""
    key=str(horizon)
    eligible=[x for x in events if key in x["horizons"]]
    if cutoff_date is not None:
        eligible=[x for x in eligible if x["signal_date"]>=cutoff_date]
    vals=[x["horizons"][key]["net_return"] for x in eligible]
    deduped=[]
    blocked_until={}
    for x in sorted(eligible,key=lambda z:(z["symbol"],z["strategy_id"],z["signal_index"])):
        tag=(x["symbol"],x["strategy_id"])
        if x["signal_index"]<=blocked_until.get(tag,-1):
            continue
        deduped.append(x)
        blocked_until[tag]=x["signal_index"]+horizon
    vals_non=[x["horizons"][key]["net_return"] for x in deduped]
    return {"event_count":len(vals),
            "nonoverlap_event_count":len(vals_non),
            "average_net_return":round(statistics.mean(vals),8) if vals else None,
            "median_net_return":round(statistics.median(vals),8) if vals else None,
            "positive_fraction":round(sum(v>0 for v in vals)/len(vals),8) if vals else None,
            "nonoverlap_average_net_return":round(statistics.mean(vals_non),8) if vals_non else None,
            "nonoverlap_positive_fraction":round(sum(v>0 for v in vals_non)/len(vals_non),8) if vals_non else None,
            "worst_net_return":round(min(vals),8) if vals else None}

def run(root=ROOT):
    out=root/"output"
    data=daily_report.inspect_data(out)
    registry=daily_report.read_json(root/"strategy_registry.json")
    source=daily_report.inspect_source(registry,root)
    if source["status"]!="PRIMARY_SOURCE_MAPPED":
        raise ValueError("STUDY_GATE_FAILED: original strategy source not mapped")
    raw=(root/"supplemental_assumptions_v1.json").read_bytes()
    config=json.loads(raw)
    if config.get("status")!="UNVALIDATED_NO_LIVE_ORDERS":
        raise ValueError("STUDY_GATE_FAILED: unauthorized config status")
    names={x["id"]:x["name"] for x in registry["strategies"]}
    symbols=[x["symbol"] for x in data["symbols"]]
    bars_by_symbol={s:strategy_engine.load_bars(out/(s+".csv")) for s in symbols}
    all_events=[]
    by_symbol={}
    for symbol,bars in bars_by_symbol.items():
        events,excluded=study_symbol(symbol,bars,registry,config)
        all_events.extend(events)
        by_symbol[symbol]={"historical_bars":len(bars),"events":len(events),
                           "last_date":bars[-1]["date"],"exclusions":excluded}
        print("RESEARCH_STUDY_SYMBOL "+json.dumps({"symbol":symbol,"events":len(events)}),flush=True)
    dates=sorted(set(x["date"] for bars in bars_by_symbol.values() for x in bars))
    # Chronological segment for diagnostics ONLY: not independent OOS, as the
    # hypothesis and the chosen configuration were formed after these dates.
    cutoff=dates[int(len(dates)*0.7)] if dates else None
    results={}
    for sid in names:
        events=[x for x in all_events if x["strategy_id"]==sid]
        results[sid]={"strategy_name":names[sid],"candidate_events":len(events),
                      "full_sample":{str(h):_summary(events,h) for h in HORIZONS},
                      "late_chronological_slice_not_independent_oos":{
                          str(h):_summary(events,h,cutoff) for h in HORIZONS}}
    summary={
        "status":"PASS_RESEARCH_ONLY",
        "generated_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
        "source_sha256":source["sha256"],
        "assumption_version":config["parameter_set_version"],
        "assumption_sha256":hashlib.sha256(raw).hexdigest(),
        "source_type":"Alpaca SIP split-adjusted daily OHLCV",
        "date":data["date"],"latest_bar_count":data["symbol_count"],
        "cost_bps_each_side":config["metadata"]["cost_bps_each_side"],
        "horizons_trading_days":list(HORIZONS),
        "signal_knowledge_time":"completed US session close",
        "study_entry":"next trading day's observed opening price (hypothetical only)",
        "study_exit":"close of horizon-th trading session after signal",
        "research_candidate_events":len(all_events),
        "chronological_slice_begin":cutoff,
        "backtest_type":"FIXED_HORIZON_FORWARD_EVENT_STUDY_NOT_STRATEGY_PORTFOLIO",
        "holdout_independent":False,
        "has_true_execution_simulation":False,
        "returns_are_realized_trades":False,
        "actual_trade_count":0,
        "orders_enabled":False,
        "limitations":[
            "All parameter settings are assistant-supplemented research assumptions, not optimized or approved.",
            "No survivorship-free universe: fixed 18 symbols only.",
            "Several original strategies require unavailable fundamental/holdings/order-flow/manual evidence.",
            "No stateful position allocation, stops, portfolio equity, margin, bid/ask or market impact.",
            "Same stock across strategies and time generates correlated and overlapping event samples.",
            "Chronological late slice is not a genuinely untouched or pre-registered out-of-sample validation.",
            "Next opening price is an observed future reference, not a guaranteed executable fill.",
            "Costs are assumed, not measured; split-only adjustment does not include cash dividends.",
        ],
        "per_symbol":by_symbol,"strategies":results
    }
    out.mkdir(parents=True,exist_ok=True)
    (out/"historical_event_study.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding="utf-8")
    (out/"historical_event_study_events.json").write_text(json.dumps(all_events,indent=2,ensure_ascii=False),encoding="utf-8")
    lines=["# 十大策略研究候选｜历史后验表现 v1.0","",
        "**这是固定持有期事件研究，不是原始策略完整回测、可成交交易或独立样本外收益。**","",
        "- 行情源：Alpaca SIP，18只固定标的（以真实采集数量为准）",
        "- 原始MD指纹："+source["sha256"],
        "- 参数版本："+config["parameter_set_version"],
        "- 参数指纹："+hashlib.sha256(raw).hexdigest(),
        "- 成本假设：单边"+str(config["metadata"]["cost_bps_each_side"])+"bp",
        "- 总候选事件："+str(len(all_events)),
        "- 研究建仓参考：信号生成后**下一交易日开盘价**；研究退出参考：持有1/5/10/20交易日后的收盘价。",
        "- 历史后30%时间片起点："+str(cutoff)+"；**并非独立OOS**。",
        "- 本研究实盘成交数：0；自动交易：关闭。","",
        "## 完整历史事件表现（扣除双边假设成本）","",
        "| 策略 | 20日事件数 | 20日非重叠样本 | 20日平均净收益 | 20日非重叠平均净收益 | 后段20日平均净收益 |",
        "|---|---:|---:|---:|---:|---:|"]
    for sid,item in results.items():
        a=item["full_sample"]["20"]
        b=item["late_chronological_slice_not_independent_oos"]["20"]
        fmt=lambda x:("样本不足" if x is None else format(x*100,".2f")+"%")
        lines.append("| "+item["strategy_name"]+" | "+str(a["event_count"])+" | "+
            str(a["nonoverlap_event_count"])+" | "+fmt(a["average_net_return"])+" | "+
            fmt(a["nonoverlap_average_net_return"])+" | "+fmt(b["average_net_return"])+" |")
    lines.extend(["","## 研究限制",""])
    lines.extend(["- "+x for x in summary["limitations"]])
    lines.extend(["","禁止将上述事件后收益称作完整策略收益、Alpha、CAGR、最大回撤或实盘收益。",""])
    (out/"historical_event_study.md").write_text("\n".join(lines),encoding="utf-8")
    print("RESEARCH_STUDY "+json.dumps({"status":summary["status"],"events":len(all_events),"symbols":len(symbols),"orders_enabled":False},ensure_ascii=False),flush=True)
    return summary

if __name__=="__main__":
    try:run()
    except Exception as exc:
        print("RESEARCH_STUDY_FAILED "+type(exc).__name__+": "+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)
