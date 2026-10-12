#!/usr/bin/env python3
"""Matched SPY comparison and fee stress for already generated research events.

Ex-post attribution only, NOT strategy alpha or independent out-of-sample proof.
Does not change original-MD signals, parameters, or execution permissions.
"""
import csv
import datetime as dt
import hashlib
import json
import pathlib
import statistics
import sys

import daily_report

ROOT=pathlib.Path(__file__).resolve().parent
BENCHMARK="SPY"
RESEARCH_COST_BPS=(5,15,30)

def _mean(values):
    return round(statistics.mean(values),8) if values else None

def enrich(events,spy_by_date):
    enriched=[]
    missing_dates=0
    for event in events:
        if event.get("actual_trade") or event.get("direction") not in ("LONG","SHORT"):
            raise ValueError("MARKET_RELATIVE_GATE_FAILED: invalid historical nontrading event")
        direction=1 if event["direction"]=="LONG" else -1
        entry=spy_by_date.get(event["entry_date"])
        for horizon,record in event["horizons"].items():
            end=spy_by_date.get(record["exit_date"])
            if not entry or not end:
                missing_dates+=1
                continue
            entry_open=float(entry["open"])
            end_close=float(end["close"])
            if entry_open<=0 or end_close<=0:
                raise ValueError("MARKET_RELATIVE_GATE_FAILED: invalid benchmark OHLCV")
            baseline_gross=(end_close/entry_open-1)*direction
            candidate_gross=float(record["gross_return"])
            candidate_net=float(record["net_return"])
            enriched.append({
                "symbol":event["symbol"],"strategy_id":event["strategy_id"],
                "signal_index":event["signal_index"],"signal_date":event["signal_date"],
                "entry_date":event["entry_date"],"horizon":int(horizon),
                "direction":event["direction"],"actual_trade":False,
                "baseline":"SPY","hypothetical_benchmark_signed_gross":round(baseline_gross,8),
                "research_candidate_gross":candidate_gross,
                "research_candidate_net":candidate_net,
                "net_minus_spy_gross":round(candidate_net-baseline_gross,8),
                "gross_minus_spy_gross":round(candidate_gross-baseline_gross,8)
            })
    return enriched,missing_dates

def summarize(rows, horizon, cutoff_date=None, exclude_spy=False):
    subset=[x for x in rows if x["horizon"]==horizon]
    if cutoff_date:
        subset=[x for x in subset if x["signal_date"]>=cutoff_date]
    if exclude_spy:
        subset=[x for x in subset if x["symbol"]!=BENCHMARK]
    ordered=sorted(subset,key=lambda x:(x["symbol"],x["strategy_id"],x["signal_index"]))
    selected=[]
    block={}
    for item in ordered:
        tag=(item["symbol"],item["strategy_id"])
        if item["signal_index"]<=block.get(tag,-1):
            continue
        block[tag]=item["signal_index"]+horizon
        selected.append(item)
    return {
        "matched_event_count":len(subset),
        "nonoverlap_matched_event_count":len(selected),
        "mean_gross_minus_spy_gross":_mean([x["gross_minus_spy_gross"] for x in subset]),
        "mean_net_minus_spy_gross":_mean([x["net_minus_spy_gross"] for x in subset]),
        "nonoverlap_mean_net_minus_spy_gross":_mean([x["net_minus_spy_gross"] for x in selected]),
        "benchmark_signed_gross_mean":_mean([x["hypothetical_benchmark_signed_gross"] for x in subset]),
        "net_fee_stress":{
            str(bps):_mean([x["research_candidate_gross"]-2*bps/10000 for x in subset])
            for bps in RESEARCH_COST_BPS
        },
        "net_minus_spy_gross_fee_stress":{
            str(bps):_mean([x["gross_minus_spy_gross"]-2*bps/10000 for x in subset])
            for bps in RESEARCH_COST_BPS
        }
    }

def run(root=ROOT):
    out=root/"output"
    if not (out/"historical_event_study.json").is_file():
        raise ValueError("MARKET_RELATIVE_GATE_FAILED: historical study missing")
    current=daily_report.inspect_data(out)
    original=json.loads((out/"historical_event_study.json").read_text(encoding="utf-8"))
    if original.get("status")!="PASS_RESEARCH_ONLY" or original.get("orders_enabled") is not False:
        raise ValueError("MARKET_RELATIVE_GATE_FAILED: source research study failed or trading enabled")
    if original.get("date")!=current["date"]:
        raise ValueError("MARKET_RELATIVE_GATE_FAILED: mismatch with latest trading date")
    raw=(root/"supplemental_assumptions_v1.json").read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if original.get("assumption_sha256")!=digest:
        raise ValueError("MARKET_RELATIVE_GATE_FAILED: research assumption version mismatch")
    events=json.loads((out/"historical_event_study_events.json").read_text(encoding="utf-8"))
    if len(events)!=original["research_candidate_events"]:
        raise ValueError("MARKET_RELATIVE_GATE_FAILED: event audit count mismatch")
    with (out/(BENCHMARK+".csv")).open(newline="",encoding="utf-8") as fh:
        reader=csv.DictReader(fh)
        benchmark={x["date"]:x for x in reader}
    comparisons,missing=enrich(events,benchmark)
    ids={x["strategy_id"]:x["strategy_name"] for x in []}
    registry=daily_report.read_json(root/"strategy_registry.json")
    names={x["id"]:x["name"] for x in registry["strategies"]}
    cutoff=original.get("chronological_slice_begin")
    metrics={}
    for sid,name in names.items():
        rows=[x for x in comparisons if x["strategy_id"]==sid]
        metrics[sid]={
            "strategy_name":name,
            "whole_history":{str(h):summarize(rows,h) for h in (1,5,10,20)},
            "non_benchmark_stock_only":{str(h):summarize(rows,h,exclude_spy=True) for h in (1,5,10,20)},
            "late_slice_not_independent_oos":{str(h):summarize(rows,h,cutoff_date=cutoff) for h in (1,5,10,20)}
        }
    result={
        "status":"PASS_EXPLORATORY_NOT_ALPHA",
        "generated_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
        "date":current["date"],"benchmark":"SPY",
        "assumption_sha256":digest,
        "study_type":"MATCHED_DATE_DIRECTION_ADJUSTED_SPY_COMPARISON",
        "entry":"each candidate's next completed session open, vs SPY same session open",
        "exit":"candidate's fixed horizon close, vs SPY corresponding date close",
        "cost_scenarios_bps_each_side":list(RESEARCH_COST_BPS),
        "cost_sensitivity_source":"研究新增假设（分析压力测试；不属于原始MD规则）",
        "benchmark_relative_definition":"candidate net event return minus matched direction-adjusted SPY gross return",
        "missing_benchmark_horizons":missing,
        "matched_event_horizon_pairs":len(comparisons),
        "original_event_count":len(events),
        "late_slice_independent_oos":False,
        "portfolio_backtest":False,
        "alpha_claim_allowed":False,
        "orders_enabled":False,
        "limitations":[
            "Relative returns are matched descriptive differences, not statistically validated alpha or causal estimates.",
            "SPY events benchmark themselves and mechanically show cost drag; excluding SPY sensitivity also provided.",
            "Repeated and correlated stock/strategy candidates inflate raw event counts.",
            "Fixed 18-symbol survival-selected universe; benchmark composition may not match sectors, size or beta.",
            "Fixed 1/5/10/20 day exits are research constructs and do not reproduce original trade lifecycle.",
            "Fees of 5/15/30 bp per side are invented stress-test assumptions; no modeled short borrow costs or impact.",
            "Source OHLCV is split-adjusted but dividend cash flows are not captured.",
            "Later chronological slice was not a sealed untouched out-of-sample evaluation."
        ],
        "strategies":metrics
    }
    (out/"market_relative_study.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"market_relative_events.json").write_text(json.dumps(comparisons,ensure_ascii=False,indent=2),encoding="utf-8")
    fmt=lambda n:("样本不足" if n is None else format(n*100,".2f")+"%")
    lines=["# 十大策略研究候选｜SPY同期对照 v1.0","",
        "**仅研究诊断：同期SPY对照差额不是独立样本外Alpha，也不是可实现交易收益。**","",
        "- 对照：相同入场日、相同退出日、与候选相同多空方向的SPY收益。",
        "- 口径：候选扣双边假设成本之后的收益，减去SPY同期方向调整后毛收益。",
        "- 成本压力情景（每边）：5/15/30bp（全部【新增研究假设】）。",
        "- 原始MD不修改；信号参数SHA256："+digest,
        "- 匹配事件×期限数量："+str(len(comparisons))+"；缺失SPY对照："+str(missing),
        "- **不能宣称已证明Alpha；不能自动交易。**","",
        "## 20交易日对照（18只观察池）","",
        "| 策略 | 完整事件数 | 非重叠事件数 | 事件20日净收益减SPY同期毛收益 | 非重叠对照差额 | 排除SPY后的对照差额 |",
        "|---|---:|---:|---:|---:|---:|"]
    for sid,item in metrics.items():
        x=item["whole_history"]["20"]
        y=item["non_benchmark_stock_only"]["20"]
        lines.append("| "+item["strategy_name"]+" | "+str(x["matched_event_count"])+" | "+
            str(x["nonoverlap_matched_event_count"])+" | "+fmt(x["mean_net_minus_spy_gross"])+" | "+
            fmt(x["nonoverlap_mean_net_minus_spy_gross"])+" | "+fmt(y["mean_net_minus_spy_gross"])+" |")
    lines.extend(["","## 解读边界",""])
    lines.extend(["- "+x for x in result["limitations"]])
    lines.extend(["","**当前结论：该结果仅供研究下一轮筛选，不能作为交易系统部署通过的证据。**",""])
    (out/"market_relative_study.md").write_text("\n".join(lines),encoding="utf-8")
    print("MARKET_RELATIVE_STUDY "+json.dumps({"status":result["status"],"matched_horizon_pairs":len(comparisons),"missing_pairs":missing,"orders_enabled":False}),flush=True)
    return result

if __name__=="__main__":
    try:run()
    except Exception as e:
        print("MARKET_RELATIVE_STUDY_FAILED "+type(e).__name__+": "+str(e),file=sys.stderr,flush=True)
        sys.exit(2)
