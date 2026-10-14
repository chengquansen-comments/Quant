#!/usr/bin/env python3
"""Five-session recent-MATURITY window, five-session forward event study.

Research-proxy follow-through only, NOT original strategy portfolio backtest,
independent OOS, executed fills, P&L, CAGR, or max drawdown. On every full
NYSE session, evaluate only signals whose entire five-day outcome was known
by that close. Same fixed Oct-12-2026 survivor cohort/assistant assumptions.
"""
import datetime as dt
import hashlib
import json
import pathlib
import statistics
import sys
from collections import defaultdict

import exchange_calendars as xc
import daily_report
import history_daily_incremental as incremental
import supplemental_research

ROOT=pathlib.Path(__file__).resolve().parent
HOLD_SESSIONS=5
MATURE_SESSIONS=5
MIN_HISTORY=220
COLUMNS=("date","open","high","low","close","volume")


def study_dates(market_session):
    dates=xc.get_calendar("XNYS").sessions_in_range(
        (dt.date.fromisoformat(market_session)-dt.timedelta(days=45)).isoformat(),
        market_session).strftime("%Y-%m-%d").tolist()
    if not dates or dates[-1]!=market_session or len(dates)<10:
        raise ValueError("WEEK_STUDY_GATE: unavailable completed NYSE sessions")
    exits=dates[-MATURE_SESSIONS:]
    first=dates.index(exits[0])
    pairs=[(dates[i-HOLD_SESSIONS], dates[i],
            dates[i-HOLD_SESSIONS+1:i+1]) for i in range(first,first+MATURE_SESSIONS)]
    return pairs


def evaluate_recent(state, registry, config, market_session, evaluator=None):
    evaluator=evaluator or supplemental_research.evaluate_all
    pairs=study_dates(market_session)
    fee=float(config["metadata"]["cost_bps_each_side"])/10000
    if not 0<=fee<=0.02:
        raise ValueError("WEEK_STUDY_GATE: invalid assumed transaction costs")
    strategy_ids={s["id"] for s in registry["strategies"]}
    if len(strategy_ids)!=10:
        raise ValueError("WEEK_STUDY_GATE: expected ten original strategies")
    events=[]
    covered=set()
    unavailable={"missing_signal_bar":0,"insufficient_signal_history":0,
                 "missing_mature_outcome":0}
    # Each symbol is screened at each *historical signal close* with no
    # observed bars newer than that close passed to the strategy engine.
    for shard in state.values():
        for asset in shard["selection"]:
            symbol=asset["symbol"]
            rows=shard["data"][symbol]
            dates={row[0]:i for i,row in enumerate(rows)}
            for signal,exit_date,required_dates in pairs:
                i=dates.get(signal)
                if i is None:
                    unavailable["missing_signal_bar"]+=1
                    continue
                if i+1<MIN_HISTORY:
                    unavailable["insufficient_signal_history"]+=1
                    continue
                if any(day not in dates for day in required_dates):
                    unavailable["missing_mature_outcome"]+=1
                    continue
                if any(dates[day]!=i+offset for offset,day in enumerate(required_dates,1)):
                    unavailable["missing_mature_outcome"]+=1
                    continue
                first=rows[i+1]
                final=rows[dates[exit_date]]
                if first[1]<=0 or final[4]<=0:
                    unavailable["missing_mature_outcome"]+=1
                    continue
                covered.add((asset["asset_id"],signal))
                bars=[dict(zip(COLUMNS,row)) for row in rows[:i+1]]
                decisions=evaluator(registry,bars,config)
                if len(decisions)!=10:
                    raise ValueError("WEEK_STUDY_GATE: missing original strategy decisions")
                for candidate in decisions:
                    if candidate.get("confirmed_trade_signal") is not False or candidate.get("orders_enabled") is not False:
                        raise ValueError("WEEK_STUDY_GATE: trade-enabled candidate")
                    if not candidate["research_candidate"]:
                        continue
                    sid=candidate["strategy_id"]
                    direction=candidate["direction"]
                    if sid not in strategy_ids or direction not in ("LONG","SHORT"):
                        raise ValueError("WEEK_STUDY_GATE: invalid strategy/direction")
                    gross=(final[4]/first[1]-1)*(1 if direction=="LONG" else -1)
                    events.append({"asset_id":asset["asset_id"],"symbol":symbol,
                        "strategy_id":sid,"direction":direction,
                        "signal_date":signal,"entry_date":required_dates[0],
                        "exit_date":exit_date,"entry_open":first[1],
                        "exit_close":final[4],
                        "gross_return":round(gross,8),
                        "net_return":round(gross-2*fee,8),
                        "research_only":True,"actual_trade":False})
    selected={}
    # Signals on adjacent days for the SAME symbol/strategy are correlated.
    # One earliest event within the five-session signal window is counted in
    # the headline metrics; raw overlapping event counts are also disclosed.
    for x in sorted(events,key=lambda e:(e["signal_date"],e["asset_id"],e["strategy_id"])):
        selected.setdefault((x["asset_id"],x["strategy_id"]),x)
    grouped=defaultdict(list)
    raw_counts={k:0 for k in strategy_ids}
    for x in events:raw_counts[x["strategy_id"]]+=1
    for x in selected.values():grouped[x["strategy_id"]].append(x["net_return"])
    def summarize(values):
        if not values:
            return {"sample_count":0,"mean_net_return":None,"median_net_return":None,
                    "win_rate_net_positive":None,"worst_net_return":None}
        return {"sample_count":len(values),
                "mean_net_return":round(statistics.mean(values),8),
                "median_net_return":round(statistics.median(values),8),
                "win_rate_net_positive":round(sum(v>0 for v in values)/len(values),8),
                "worst_net_return":round(min(values),8)}
    per_strategy={}
    for spec in registry["strategies"]:
        sid=spec["id"]
        per_strategy[sid]={"strategy_name":spec["name"],
            "raw_overlapping_events":raw_counts[sid],**summarize(grouped[sid])}
    meta={"status":"PASS_RETROSPECTIVE_FIVE_SESSION_EVENT_STUDY",
        "market_session":market_session,
        "signal_window_first":pairs[0][0],
        "signal_window_last":pairs[-1][0],
        "maturity_window_first":pairs[0][1],
        "maturity_window_last":pairs[-1][1],
        "holding_trading_sessions":HOLD_SESSIONS,
        "matured_exit_sessions":MATURE_SESSIONS,
        "cohort_type":"FROZEN_2026_10_12_CURRENT_ACTIVE_MIXED_US_EQUITY",
        "input_shards":len(state),"covered_symbol_signal_days":len(covered),
        "raw_events":len(events),"nonoverlap_events":len(selected),
        "excluded_symbol_days":unavailable,
        "cost_bps_each_side":round(fee*10000,4),
        "return_definition":"next_session_observed_open_to_fifth_session_close_minus_two_sided_assumed_costs",
        "portfolio_backtest":False,"has_stateful_exit_or_stop":False,
        "drawdown_available":False,
        "historical_membership_pit":False,"independent_forward_oos":False,
        "orders_enabled":False,"alpha_verified":False,
        "per_strategy":per_strategy}
    return meta,events


def render(result):
    pct=lambda v:("—" if v is None else f"{100*v:+.2f}%")
    pwin=lambda v:("—" if v is None else f"{100*v:.1f}%")
    lines=["### 近一周已成熟的5日持有事件成绩（历史研究，非实盘回测）","",
        "- 研究信号日："+result["signal_window_first"]+" 至 "+result["signal_window_last"]+
        "；收益到期日："+result["maturity_window_first"]+" 至 "+result["maturity_window_last"]+"（美股最近5个完整交易日）。",
        "- 指标：当日收盘形成研究候选 → 下一交易日开盘价作为假设入场 → 第5个交易日收盘作为假设退出；单边费用"+
        str(result["cost_bps_each_side"])+"bp；同一标的同一策略窗口内重复信号仅保留最早一次。",
        "- 不是策略原文完整回测；固定2026-10-12存活资产池、部分技术代理指标且无历史退市成分；不是独立OOS、不能推断实盘交易、最大回撤或Alpha。",
        "**注意：下表为未经指数校准的绝对事件收益。策略真正的收益市场基准是同期SPY（标普500 ETF）或QQQ（纳斯达克100 ETF）；只有与每笔事件同日期匹配指数开盘/收盘后才能计算超额收益，不得把零收益或旧参数组当作市场基线。**","",
        "| 策略 | 去重事件数 | 5日平均净收益 | 净胜率 | 中位净收益 | 最差单次净收益 |",
        "|---|---:|---:|---:|---:|---:|"]
    for x in result["per_strategy"].values():
        lines.append("| "+x["strategy_name"]+" | "+str(x["sample_count"])+" | "+
            pct(x["mean_net_return"])+" | "+pwin(x["win_rate_net_positive"])+" | "+
            pct(x["median_net_return"])+" | "+pct(x["worst_net_return"])+" |")
    lines.extend(["","- 候选记录共"+str(result["raw_events"])+"个，去重后"+
        str(result["nonoverlap_events"])+"个；**平均事件收益不是组合收益率**，无法据此计算资金最大回撤。",""])
    return "\n".join(lines)


def run(root=ROOT):
    folder=root/"output"/"incremental"
    audit=json.loads((folder/"mixed_daily_audit.json").read_text(encoding="utf-8"))
    if (audit.get("complete_asset_universe") is not True or
        audit.get("observed_shard_count")!=64 or
        audit.get("orders_enabled") is not False or
        audit.get("registered_independent_oos") is not False):
        raise ValueError("WEEK_STUDY_GATE: require full 64-shard nontrade cohort")
    state,baseline,cohort=incremental.load_bases(root)
    if len(state)!=64 or audit["cohort_sha256"]!=cohort:
        raise ValueError("WEEK_STUDY_GATE: different frozen cohort")
    incremental.replay(state,baseline,incremental.load_delta_archives(root,cohort))
    raw_config=(root/"supplemental_assumptions_v1.json").read_bytes()
    config=json.loads(raw_config)
    if config.get("status")!="UNVALIDATED_NO_LIVE_ORDERS":
        raise ValueError("WEEK_STUDY_GATE: unfrozen assumptions")
    registry=daily_report.read_json(root/"strategy_registry.json")
    if daily_report.inspect_source(registry,root)["status"]!="PRIMARY_SOURCE_MAPPED":
        raise ValueError("WEEK_STUDY_GATE: source MD missing")
    result,events=evaluate_recent(state,registry,config,audit["market_session"])
    result["source_cohort_sha256"]=cohort
    result["frozen_engine_sha256"]=audit["model_engine_sha256"]
    result["assumptions_sha256"]=hashlib.sha256(raw_config).hexdigest()
    output=folder/"recent_week_event_study.json"
    output.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    (folder/"recent_week_event_events.json").write_text(
        json.dumps(events,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    (folder/"recent_week_event_study.md").write_text(render(result),encoding="utf-8")
    print("US_RECENT_WEEK_STUDY "+json.dumps({k:result[k] for k in (
        "status","market_session","input_shards","covered_symbol_signal_days",
        "raw_events","nonoverlap_events","signal_window_first","maturity_window_last",
        "orders_enabled")}),flush=True)
    return result


if __name__=="__main__":
    try:run()
    except Exception as exc:
        print("US_RECENT_WEEK_STUDY_FAILED "+type(exc).__name__+": "+str(exc),
              file=sys.stderr,flush=True)
        sys.exit(2)
