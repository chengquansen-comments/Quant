#!/usr/bin/env python3
"""Pre-registered prospective evidence, never an in-sample result renamed OOS.

Only signal dates >= frozen eligibility date, using source/strategy config whose
Git blob identity was committed BEFORE those dates. Outcomes are only reported
after their horizon has elapsed. Replaying as-of bars is an approximation;
daily input snapshots are archived separately for audit.
"""
import datetime as dt
import hashlib
import json
import pathlib
import statistics
import sys

import daily_report
import historical_event_study
import strategy_engine
import supplemental_research

ROOT=pathlib.Path(__file__).resolve().parent
MAX_EVENTS=1000000

# Frozen independently of the mutable JSON protocol. Changing any of these
# requires publishing a different version/protocol rather than relabeling
# historical data as prospective out-of-sample.
FROZEN_PROTOCOL_ID="ten_systems_future_only_2026_10_14_v1"
FROZEN_START_DATE="2026-10-14"
FROZEN_COHORT=(
    "SPY","QQQ","IWM","SMH","IGV","NVDA","MSFT","AAPL","AMZN","META",
    "GOOGL","AVGO","TSLA","MU","TSM","ESTC","GCT","XOM")
FROZEN_INPUT_BLOBS={
    "source/top_10_trading_systems.md":"3e3c7286ca69b58cae9675e850c6dd52c3ecff13",
    "strategy_registry.json":"eb8b6b94b27a4d42ed4afd5e93862640986c5503",
    "supplemental_assumptions_v1.json":"a880b013a1bb150d44950e6ba8643f0f1883635c",
    "supplemental_research.py":"d25d9b50de493e62c8f8fe19567625607d1f031b"
}

def blob_sha(path):
    payload=path.read_bytes()
    return hashlib.sha1(b"blob "+str(len(payload)).encode()+b"\0"+payload).hexdigest()

def verify_lock(root,protocol):
    if protocol.get("protocol_id")!=FROZEN_PROTOCOL_ID or protocol.get("first_eligible_signal_session")!=FROZEN_START_DATE:
        raise ValueError("OOS_GATE_FAILED: registered identity or start date mutated")
    if tuple(protocol.get("locked_symbols",[]))!=FROZEN_COHORT:
        raise ValueError("OOS_GATE_FAILED: pre-registered cohort changed")
    if {x.get("path"):x.get("git_blob_sha") for x in protocol.get("source_documents",[])}!=FROZEN_INPUT_BLOBS:
        raise ValueError("OOS_GATE_FAILED: pre-registered rule blob list changed")
    if protocol.get("minimum_prospective_sessions",0)<120 or protocol.get("minimum_matured_nonoverlap_per_strategy",0)<30:
        raise ValueError("OOS_GATE_FAILED: weakened sample threshold")
    if protocol.get("primary_horizon_days")!=20:
        raise ValueError("OOS_GATE_FAILED: changed primary horizon")
    if protocol.get("approval_rule")!="NEVER_AUTO_APPROVE_OR_TRADE":
        raise ValueError("OOS_GATE_FAILED: approval rule changed")
    if protocol.get("allow_retrospective_oos") is not False or protocol.get("backfill_pre_registration") is not False:
        raise ValueError("OOS_GATE_FAILED: retrospective events forbidden")
    dt.date.fromisoformat(protocol["first_eligible_signal_session"])
    checks={}
    for item in protocol["source_documents"]:
        rel=pathlib.PurePosixPath(item["path"])
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("OOS_GATE_FAILED: unsafe input")
        path=root/rel
        if not path.is_file():
            raise ValueError("OOS_GATE_FAILED: missing locked file "+str(rel))
        actual=blob_sha(path)
        if actual!=item["git_blob_sha"]:
            raise ValueError("OOS_GATE_FAILED: modified locked model or rule "+str(rel))
        checks[str(rel)]=actual
    symbols=protocol.get("locked_symbols",[])
    if len(symbols)!=len(set(symbols)) or len(symbols)!=18 or "SPY" not in symbols:
        raise ValueError("OOS_GATE_FAILED: pre-registered cohort changed")
    return checks

def prospective_events(bars_by_symbol,registry,config,protocol):
    from_date=protocol["first_eligible_signal_session"]
    if int(config["metadata"]["cost_bps_each_side"])!=protocol["cost_bps_each_side"]:
        raise ValueError("OOS_GATE_FAILED: cost assumptions mutated")
    futures=[]
    awaiting=0
    signals_created=0
    for symbol in protocol["locked_symbols"]:
        bars=bars_by_symbol[symbol]
        for i in range(220,len(bars)):
            if bars[i]["date"]<from_date:
                continue
            # Use only prices known through signal-session close.
            signals=supplemental_research.evaluate_all(registry,bars[:i+1],config)
            for signal in signals:
                if signal.get("orders_enabled") or signal.get("confirmed_trade_signal"):
                    raise ValueError("OOS_GATE_FAILED: live execution forbidden")
                if not signal["research_candidate"]:
                    continue
                signals_created+=1
                start=(symbol,signal["strategy_id"],bars[i]["date"],signal["direction"])
                identifier=hashlib.sha256("|".join(start).encode()).hexdigest()
                entry={"event_id":identifier,"symbol":symbol,"strategy_id":signal["strategy_id"],
                       "direction":signal["direction"],"signal_date":bars[i]["date"],
                       "signal_index":i,"signal_evidence":signal["evidence"],
                       "missing_required_evidence":signal["missing_required_evidence"],
                       "expected_next_open":False,"actual_trade":False,
                       "research_candidate":True,"matured":{},
                       "status":"PENDING_HORIZON_MATURITY"}
                if i+1>=len(bars):
                    awaiting+=1
                    futures.append(entry)
                    continue
                next_open=bars[i+1]["open"]
                entry["entry_date"]=bars[i+1]["date"]
                entry["hypothetical_entry_open"]=next_open
                for horizon in protocol["outcome_horizons_trading_days"]:
                    exit_idx=i+horizon
                    if exit_idx>=len(bars):
                        continue
                    close=bars[exit_idx]["close"]
                    direction=1 if signal["direction"]=="LONG" else -1
                    gross=(close/next_open-1)*direction
                    net=gross-2*protocol["cost_bps_each_side"]/10000
                    entry["matured"][str(horizon)]={
                        "exit_date":bars[exit_idx]["date"],
                        "gross_return":round(gross,8),
                        "net_return":round(net,8)}
                entry["status"]="PARTIALLY_MATURED" if entry["matured"] else "PENDING_HORIZON_MATURITY"
                if str(max(protocol["outcome_horizons_trading_days"])) in entry["matured"]:
                    entry["status"]="ALL_HORIZONS_MATURED"
                futures.append(entry)
    if len(futures)>MAX_EVENTS:
        raise ValueError("OOS_GATE_FAILED: event count exceeded")
    return futures,{"newly_recordable_signals":signals_created,"pending_next_open":awaiting}

def summarize(events,bars_by_symbol,protocol):
    benchmark={x["date"]:x for x in bars_by_symbol["SPY"]}
    horizons=protocol["outcome_horizons_trading_days"]
    all_metrics={}
    for horizon in horizons:
        key=str(horizon)
        relevant=[x for x in events if key in x["matured"]]
        benchmark_matched=[]
        missed=0
        for x in relevant:
            entry=benchmark.get(x["entry_date"])
            exitrow=benchmark.get(x["matured"][key]["exit_date"])
            if not entry or not exitrow:
                missed+=1
                continue
            baseline=(exitrow["close"]/entry["open"]-1)*(1 if x["direction"]=="LONG" else -1)
            excess=x["matured"][key]["net_return"]-baseline
            benchmark_matched.append(dict(x,relative=excess))
        sample={}
        for spec_id in sorted(set(x["strategy_id"] for x in events)):
            arr=sorted([x for x in benchmark_matched if x["strategy_id"]==spec_id],
                       key=lambda x:(x["symbol"],x["signal_index"]))
            last_idx={}
            nonoverlap=[]
            for x in arr:
                symbol=x["symbol"]
                if x["signal_index"]<=last_idx.get(symbol,-1):
                    continue
                nonoverlap.append(x)
                last_idx[symbol]=x["signal_index"]+horizon
            sample[spec_id]={
                "matured_matched_events":len(arr),
                "nonoverlap_matured_events":len(nonoverlap),
                "mean_net_minus_spy":round(statistics.mean(x["relative"] for x in arr),8) if arr else None,
                "mean_nonoverlap_net_minus_spy":round(statistics.mean(x["relative"] for x in nonoverlap),8) if nonoverlap else None,
                "minimum_event_gate_passed":len(nonoverlap)>=protocol["minimum_matured_nonoverlap_per_strategy"]
            }
        all_metrics[key]={"matched_count":len(benchmark_matched),
            "unmatched_benchmark_dates":missed,"strategies":sample}
    return all_metrics

def run(root=ROOT):
    out=root/"output"
    protocol=json.loads((root/"prospective_oos_protocol_v1.json").read_text(encoding="utf-8"))
    locked=verify_lock(root,protocol)
    data=daily_report.inspect_data(out)
    symbols={x["symbol"] for x in data["symbols"]}
    if symbols!=set(protocol["locked_symbols"]):
        raise ValueError("OOS_GATE_FAILED: cohort mismatched (missing or extra symbols)")
    registry=json.loads((root/"strategy_registry.json").read_text(encoding="utf-8"))
    source=daily_report.inspect_source(registry,root)
    if source["status"]!="PRIMARY_SOURCE_MAPPED":
        raise ValueError("OOS_GATE_FAILED: source mapping incomplete")
    config=json.loads((root/"supplemental_assumptions_v1.json").read_text(encoding="utf-8"))
    if config.get("purpose")!="research_only" or config.get("status")!="UNVALIDATED_NO_LIVE_ORDERS":
        raise ValueError("OOS_GATE_FAILED: research-only settings mutated")
    bars_by_symbol={symbol:strategy_engine.load_bars(out/(symbol+".csv")) for symbol in protocol["locked_symbols"]}
    dates=sorted({bar["date"] for values in bars_by_symbol.values() for bar in values
                  if bar["date"]>=protocol["first_eligible_signal_session"]})
    events,counts=prospective_events(bars_by_symbol,registry,config,protocol)
    summary=summarize(events,bars_by_symbol,protocol)
    current=data["date"]
    current_pending=[x for x in events if x["signal_date"]==current]
    status=("AWAITING_FIRST_FUTURE_SESSION" if current<protocol["first_eligible_signal_session"]
            else "FORWARD_OBSERVATION_IN_PROGRESS")
    period_complete=len(dates)>=protocol["minimum_prospective_sessions"]
    primary=str(protocol["primary_horizon_days"])
    sufficiently_matured=all(
        metrics["nonoverlap_matured_events"]>=protocol["minimum_matured_nonoverlap_per_strategy"]
        for metrics in summary[primary]["strategies"].values()
    ) if summary[primary]["strategies"] else False
    result={
        "status":status,
        "protocol_id":protocol["protocol_id"],
        "first_eligible_signal_session":protocol["first_eligible_signal_session"],
        "current_full_session":current,
        "registered_cohort":protocol["locked_symbols"],
        "cohort_point_in_time_historical_unbiased":False,
        "locked_input_git_blobs":locked,
        "prospective_completed_sessions":len(dates),
        "future_event_count":len(events),
        "current_date_candidate_count":len(current_pending),
        "pending_next_open_count":counts["pending_next_open"],
        "maturity_by_horizon":summary,
        "review_gate_min_sessions_met":period_complete,
        "review_gate_all_strategies_min_samples_met":sufficiently_matured,
        "independent_oos_estimate_available":bool(period_complete and sufficiently_matured),
        "trading_approval":False,
        "orders_enabled":False,
        "data_revision_risk":"Split adjusted historical bars can be restated; archive each daily observed JSON and compare across runs.",
        "limitations":["Future-only events cannot be backfilled before first_eligible_signal_session.",
            "Fixed 18-symbol cohort is not a survivorship-bias-free historical universe.",
            "Prospective evaluation is only meaningful as daily observations accumulate.",
            "Model and settings are git-blob locked; adjusted historical market data is not immutable.",
            "No bid/ask/borrow/corporate-action payout or real portfolio state.",
            "Passing future sample thresholds does NOT automatically approve live trading."]
    }
    (out/"prospective_oos_audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"prospective_oos_events.json").write_text(json.dumps(events,ensure_ascii=False,indent=2),encoding="utf-8")
    # A current-date audit record can be archived and compared against later replays.
    daily={"protocol_id":protocol["protocol_id"],"date":current,
           "is_eligible":current>=protocol["first_eligible_signal_session"],
           "model_blobs":locked,"observations":current_pending,
           "events_digest":hashlib.sha256(json.dumps(current_pending,sort_keys=True,ensure_ascii=False).encode()).hexdigest()}
    (out/"prospective_daily_journal.json").write_text(json.dumps(daily,ensure_ascii=False,indent=2),encoding="utf-8")
    md=["# 十大策略｜预注册前瞻验证 v1.0","",
        "**只允许从 "+protocol["first_eligible_signal_session"]+" 起统计新信号，历史977事件永不计入OOS。**","",
        "- 当前完整美股交易日："+current,
        "- 预注册协议："+protocol["protocol_id"],
        "- 代码和参数已Git blob锁定："+str(len(locked))+"份",
        "- 前瞻观察日："+str(len(dates))+"/"+str(protocol["minimum_prospective_sessions"]),
        "- 前瞻事件："+str(len(events))+"；今日候选："+str(len(current_pending)),
        "- 预注册最低非重叠20日成熟事件/策略："+str(protocol["minimum_matured_nonoverlap_per_strategy"]),
        "- 当前状态："+status,
        "- 回顾历史无法冒充独立样本外；实时结果不断累积，**自动交易始终关闭**。","",
        "| 策略ID | 已成熟20日事件数 | 非重叠事件数 | SPY同期净超额均值 | 最低样本门禁 |",
        "|---|---:|---:|---:|---|"]
    for spec in registry["strategies"]:
        x=summary[primary]["strategies"].get(spec["id"],{})
        value=x.get("mean_nonoverlap_net_minus_spy")
        md.append("| "+spec["name"]+" | "+str(x.get("matured_matched_events",0))+" | "+
                  str(x.get("nonoverlap_matured_events",0))+" | "+
                  ("待成熟" if value is None else f"{value*100:.2f}%")+" | "+
                  ("达到" if x.get("minimum_event_gate_passed") else "未达到")+" |")
    md.extend(["","## 未解决的样本无偏性","",
       "当前协议预注册锁定18只股票，不包含完整历史退市和成员生效日期；所以仅能称**未来时间样本外**，不能称无幸存者偏差。",
       "未来数据由交易所更新/拆股复权而重算的风险，需比较每日日志工件以验证历史事件输入没有被事后改写。",""])
    (out/"prospective_oos_report.md").write_text("\n".join(md),encoding="utf-8")
    print("PROSPECTIVE_OOS "+json.dumps({"status":status,"forward_sessions":len(dates),
           "future_events":len(events),"oos_ready":result["independent_oos_estimate_available"],
           "orders_enabled":False},ensure_ascii=False),flush=True)
    return result

if __name__=="__main__":
    try:run()
    except Exception as exc:
        print("PROSPECTIVE_OOS_FAILED "+type(exc).__name__+":"+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)
