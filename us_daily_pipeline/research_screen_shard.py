#!/usr/bin/env python3
"""Ten frozen research screens on a MIXED Alpaca asset-history shard.

Not a historical constituent universe or pre-registered time-OOS. Screens
are proxy candidates only. Original MD and assumption file are unchanged.
"""
import gzip
import hashlib
import json
import pathlib
import sys
from collections import Counter

import daily_report
import supplemental_research

ROOT=pathlib.Path(__file__).resolve().parent
COLS=("date","open","high","low","close","volume")

def load_archive(folder):
    audit=json.loads((folder/"history_shard_audit.json").read_text(encoding="utf-8"))
    name=audit["archive"]
    if pathlib.Path(name).name!=name or not name.endswith(".json.gz"):
        raise ValueError("SHARD_SCREEN_GATE: unsafe archive name")
    raw=gzip.decompress((folder/name).read_bytes())
    actual=hashlib.sha256(raw).hexdigest()
    if actual!=audit["sha256"]:
        raise ValueError("SHARD_SCREEN_GATE: history provenance mismatch")
    pack=json.loads(raw)
    if pack["shard_id"]!=audit["shard_id"] or pack["shard_count"]!=audit["shard_count"]:
        raise ValueError("SHARD_SCREEN_GATE: shard identity mismatch")
    if pack.get("historic_constituent_PIT_verified") is not False or pack.get("orders_enabled") is not False:
        raise ValueError("SHARD_SCREEN_GATE: invalid safety claim")
    if pack["collection_trace"]["feed"]!="sip" or pack["collection_trace"]["adjustment"]!="split":
        raise ValueError("SHARD_SCREEN_GATE: unsupported bar provenance")
    if audit["selected"]!=len(pack["selection"]):
        raise ValueError("SHARD_SCREEN_GATE: symbol count mismatch")
    return audit,pack

def decode_bars(rows):
    if not isinstance(rows,list):raise ValueError("SHARD_SCREEN_GATE: invalid rows")
    bars=[]
    prior=""
    for row in rows:
        if not isinstance(row,list) or len(row)!=6:
            raise ValueError("SHARD_SCREEN_GATE: expected six bar columns")
        bar=dict(zip(COLS,row))
        if not isinstance(bar["date"],str) or bar["date"]<=prior:
            raise ValueError("SHARD_SCREEN_GATE: duplicate or unsorted date")
        if not (0<float(bar["low"])<=min(bar["open"],bar["close"])<=
                max(bar["open"],bar["close"])<=bar["high"] and bar["volume"]>=0):
            raise ValueError("SHARD_SCREEN_GATE: bad OHLCV")
        prior=bar["date"]
        bars.append(bar)
    return bars

def evaluate(pack,registry,config):
    selected=pack["selection"]
    symbol_set={x["symbol"] for x in selected}
    if len(symbol_set)!=len(selected) or symbol_set!=set(pack["data"]):
        raise ValueError("SHARD_SCREEN_GATE: data vs selection conflict")
    cutoff=pack["collection_trace"]["latest_complete_ny"]
    results=[]
    failure=[]
    stats=Counter()
    for asset in selected:
        symbol=asset["symbol"]
        source_outcome=pack["outcomes"][symbol]
        bars=decode_bars(pack["data"][symbol])
        if len(bars)!=source_outcome["bars"]:
            raise ValueError("SHARD_SCREEN_GATE: bar count changed")
        if source_outcome["status"]!="PASS":
            failure.append({"symbol":symbol,"asset_id":asset["asset_id"],
                            "reason":source_outcome["status"]})
            stats[source_outcome["status"]]+=1
            continue
        if len(bars)<220 or bars[-1]["date"]>cutoff:
            raise ValueError("SHARD_SCREEN_GATE: insufficient or future bars labeled PASS")
        # Historical eligibility is NOT the same as a new signal today:
        # a halted or thinly traded asset with its last quote on an earlier
        # market day must never be included in the current-date signal count.
        if bars[-1]["date"]!=cutoff:
            failure.append({"symbol":symbol,"asset_id":asset["asset_id"],
                            "reason":"NO_BAR_ON_LATEST_COMPLETE_SESSION",
                            "last_observed_session":bars[-1]["date"]})
            stats["NO_BAR_ON_LATEST_COMPLETE_SESSION"]+=1
            continue
        decisions=supplemental_research.evaluate_all(registry,bars,config)
        if len(decisions)!=10:raise ValueError("SHARD_SCREEN_GATE: exactly ten strategies required")
        for result in decisions:
            if result.get("orders_enabled") or result.get("confirmed_trade_signal"):
                raise ValueError("SHARD_SCREEN_GATE: live orders forbidden")
            if result["research_candidate"]:
                results.append({"symbol":symbol,"asset_id":asset["asset_id"],
                    "latest_complete_session":bars[-1]["date"],
                    "strategy_id":result["strategy_id"],
                    "status":result["status"],"direction":result["direction"],
                    "missing_required_evidence":result["missing_required_evidence"],
                    "evidence":result["evidence"],
                    "research_candidate":True,"confirmed_trade_signal":False,
                    "orders_enabled":False,
                    "cohort_kind":"CURRENT_ALPACA_MIXED_US_EQUITY_RETROSPECTIVE",
                    "independent_oos":False})
                stats[result["strategy_id"]]+=1
        stats["screened"]+=1
    return results,failure,dict(stats)

def run(root=ROOT,folder=None):
    folder=folder or root/"output"/"history_shard"
    audit,pack=load_archive(folder)
    registry=daily_report.read_json(root/"strategy_registry.json")
    source=daily_report.inspect_source(registry,root)
    if source["status"]!="PRIMARY_SOURCE_MAPPED":
        raise ValueError("SHARD_SCREEN_GATE: original MD not mapped")
    raw=(root/"supplemental_assumptions_v1.json").read_bytes()
    assumptions=json.loads(raw)
    if assumptions.get("status")!="UNVALIDATED_NO_LIVE_ORDERS" or assumptions.get("purpose")!="research_only":
        raise ValueError("SHARD_SCREEN_GATE: assumption execution permission changed")
    results,excluded,counts=evaluate(pack,registry,assumptions)
    stats={"status":"RESEARCH_SCREEN_PASS","source":source["status"],
       "strategy_model_version":assumptions["parameter_set_version"],
       "assumption_sha256":hashlib.sha256(raw).hexdigest(),
       "history_archive_sha256":audit["sha256"],"shard_id":pack["shard_id"],
       "shard_count":pack["shard_count"],
       "eligible_all":pack["eligible_all"],
       "shard_eligible":pack["eligible_in_shard"],
       "selected":len(pack["selection"]),
       "historically_usable_assets":sum(x["status"]=="PASS" for x in pack["outcomes"].values()),
       "same_session_screened_assets":counts.get("screened",0),
       "excluded_history_or_no_current_bar":len(excluded),
       "no_latest_completed_bar":counts.get("NO_BAR_ON_LATEST_COMPLETE_SESSION",0),
       "research_candidates":len(results),
       "per_strategy":{x["id"]:counts.get(x["id"],0) for x in registry["strategies"]},
       "source_universe_point_in_time_historical":False,
       "data_feed":"Alpaca SIP split adjusted","mixed_asset_pool":True,
       "oos_verified":False,"orders_enabled":False,
       "cohort_capped":bool(pack["capped"])}
    if stats["same_session_screened_assets"]+stats["excluded_history_or_no_current_bar"]!=len(pack["selection"]):
        raise ValueError("SHARD_SCREEN_GATE: coverage accounting failed")
    (folder/"shard_research_candidates.json").write_text(
        json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    (folder/"shard_research_exclusions.json").write_text(
        json.dumps(excluded,ensure_ascii=False,indent=2),encoding="utf-8")
    (folder/"shard_screen_audit.json").write_text(
        json.dumps(stats,ensure_ascii=False,indent=2),encoding="utf-8")
    names={x["id"]:x["name"] for x in registry["strategies"]}
    lines=["# 美股十大策略｜混合资产池历史分片筛选","","**研究候选、非交易指令、非历史无偏、非独立样本外。**","",
           "- 总初筛资产："+str(stats["eligible_all"]),
           "- 分片："+str(stats["shard_id"])+"/"+str(stats["shard_count"]),
           "- 历史至少220日且最近有日K："+str(stats["historically_usable_assets"])+"/"+str(stats["selected"]),
           "- 最新完整交易日有日K、实际执行筛选："+str(stats["same_session_screened_assets"]),
           "- 只有历史但最新交易日没有日K："+str(stats["no_latest_completed_bar"]),
           "- 研究候选："+str(len(results)),"",
           "| 策略 | 研究候选数量 |","|---|---:|"]
    for sid,count in stats["per_strategy"].items():
        lines.append("| "+names[sid]+" | "+str(count)+" |")
    lines+=["","## 候选标的（最多列示60条）","",
            "| 标的 | 策略 | 方向 | 完整行情日期 | 未验证证据 |",
            "|---|---|---|---|---|"]
    for x in results[:60]:
        missing="、".join(x["missing_required_evidence"]) or "仅研究阈值命中、未回测确认"
        lines.append("| "+x["symbol"]+" | "+names[x["strategy_id"]]+" | "+
                str(x["direction"])+" | "+x["latest_complete_session"]+" | "+missing+" |")
    if not results:lines.append("| 无 | — | — | — | 分片本次无候选，不代表整个市场无机会 |")
    lines+=["","## 来源与风险","",
        "- 原始MD及88项参数完全复用冻结的现有研究系统，不按资产类型拆分。",
        "- 分片历史价格来自**今日可选资产清单的历史K线**，不是历史无幸存者偏差上市资产群体。",
        "- 原文定性条件如机构持仓、订单流和威科夫结构仍可能缺失，只能视为技术代理。",
        "- 十套策略均不下单；任何研究候选不能描述为已经盈利或经独立样本外验证。",""]
    (folder/"shard_research_report.md").write_text("\n".join(lines),encoding="utf-8")
    print("SHARD_RESEARCH "+json.dumps({k:stats[k] for k in
          ("status","selected","historically_usable_assets","same_session_screened_assets",
           "no_latest_completed_bar","research_candidates","orders_enabled")},ensure_ascii=False),flush=True)
    return stats

if __name__=="__main__":
    try:run()
    except Exception as exc:
        print("SHARD_RESEARCH_FAILED "+type(exc).__name__+":"+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)
