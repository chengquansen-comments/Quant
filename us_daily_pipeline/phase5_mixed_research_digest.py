#!/usr/bin/env python3
"""Phase5 single coherent mixed-asset research digest: verified coverage and gaps.

Consumes the already evaluated frozen-source ten-strategy daily audit, not
a second potentially stale broad market scan. Never ranks research proxies
by invented expected returns or claims that missing historical shards are
no-signal securities. Archives the exact dated report as an Actions artifact.
"""
import collections
import json
import pathlib
import sys

import history_shard_batch as history
import daily_report

ROOT=pathlib.Path(__file__).resolve().parent
FROZEN_EXPECTED=13203

def build(root=ROOT, folder=None, check_reference=True):
    folder=folder or root/"output"/"incremental"
    audit=json.loads((folder/"mixed_daily_audit.json").read_text(encoding="utf-8"))
    items=json.loads((folder/"mixed_daily_candidates.json").read_text(encoding="utf-8"))
    excluded=json.loads((folder/"mixed_daily_exclusions.json").read_text(encoding="utf-8"))
    registry=daily_report.read_json(root/"strategy_registry.json")
    strategies=registry["strategies"]
    known={x["id"]:x["name"] for x in strategies}
    if len(known)!=10 or len(strategies)!=10:
        raise ValueError("P5_DIGEST_GATE: exactly ten original strategies required")
    if audit.get("probe_only") is not False or audit.get("orders_enabled") is not False:
        raise ValueError("P5_DIGEST_GATE: probe or execution result is not publishable")
    if audit.get("registered_independent_oos") is not False or audit.get("original_universe_is_historical_PIT") is not False:
        raise ValueError("P5_DIGEST_GATE: invalid PIT/OOS research claim")
    if audit.get("source_bar_adjustment")!="split" or audit.get("status") not in (
        "ALREADY_SEALED","PASS_PARTIAL_MIXED_COHORT_DAILY_REFRESH"):
        raise ValueError("P5_DIGEST_GATE: wrong data adjustment / source state")
    if check_reference:
        frozen,origin,sha=history.load_frozen_cohort(root)
        if audit["cohort_sha256"]!=sha:
            raise ValueError("P5_DIGEST_GATE: original frozen cohort SHA mismatch")
    session=audit["market_session"]
    if not isinstance(session,str) or len(session)!=10:
        raise ValueError("P5_DIGEST_GATE: missing market session")
    included=audit["selected_assets"]
    screened=audit["current_session_screened_assets"]
    if (not isinstance(included,int) or included<0 or included>FROZEN_EXPECTED
        or not isinstance(screened,int) or screened>included or screened<0):
        raise ValueError("P5_DIGEST_GATE: asset coverage outside frozen cohort")
    if len(excluded)+screened!=included:
        raise ValueError("P5_DIGEST_GATE: eligible vs excluded identity accounting")
    if len(items)!=audit["research_candidate_count"]:
        raise ValueError("P5_DIGEST_GATE: missing candidate records")
    if len(audit["observed_shards"])!=audit["observed_shard_count"]:
        raise ValueError("P5_DIGEST_GATE: missing shard IDs")
    if len(set(audit["observed_shards"]))!=len(audit["observed_shards"]):
        raise ValueError("P5_DIGEST_GATE: duplicate shard")
    if not 0<audit["observed_shard_count"]<=64:
        raise ValueError("P5_DIGEST_GATE: no history shards")
    exclusions=set()
    for x in excluded:
        symbol=x.get("symbol")
        if not symbol or symbol in exclusions:
            raise ValueError("P5_DIGEST_GATE: malformed or duplicate exclusion")
        exclusions.add(symbol)
        if x.get("reason") not in ("INSUFFICIENT_BARS","NO_CURRENT_SESSION_BAR"):
            raise ValueError("P5_DIGEST_GATE: untracked exclusion reason")
    symbols={}
    actual=collections.Counter()
    pairs=set()
    for item in items:
        symbol=item.get("symbol")
        strategy=item.get("strategy_id")
        key=(item.get("asset_id"),strategy)
        if not symbol or strategy not in known or key in pairs:
            raise ValueError("P5_DIGEST_GATE: invalid or duplicate strategy candidate")
        pairs.add(key)
        if item.get("market_session")!=session or item.get("symbol") in exclusions:
            raise ValueError("P5_DIGEST_GATE: stale-date or excluded candidate")
        if (item.get("research_candidate") is not True or
            item.get("confirmed_trade_signal") is not False or
            item.get("orders_enabled") is not False or
            item.get("historical_pit_unbiased") is not False or
            item.get("independent_oos") is not False):
            raise ValueError("P5_DIGEST_GATE: unsupported trade/alpha claim")
        old=symbols.setdefault(symbol,item["asset_id"])
        if old!=item["asset_id"]:
            raise ValueError("P5_DIGEST_GATE: inconsistent asset identity")
        actual[strategy]+=1
    for sid in known:
        if audit["per_strategy"].get(sid)!=actual[sid]:
            raise ValueError("P5_DIGEST_GATE: candidate counts disagree with research engine")
    if len(symbols)>screened:
        raise ValueError("P5_DIGEST_GATE: more candidate assets than actually screened")
    complete=(audit["observed_shard_count"]==64 and included==FROZEN_EXPECTED)
    if audit["complete_asset_universe"]!=complete:
        raise ValueError("P5_DIGEST_GATE: incorrect full market coverage flag")
    missing_shards=sorted(set(range(64))-set(audit["observed_shards"]))
    gaps=collections.Counter(x["reason"] for x in excluded)
    result={
        "schema_version":"1.0",
        "status":"PASS_FROZEN_COHORT_DAILY_COVERAGE" if complete
                 else "PASS_PARTIAL_COHORT_DAILY_COVERAGE",
        "market_session":session,
        "source_frozen_cohort_observation_date":"2026-10-12",
        "original_frozen_cohort_sha256":audit["cohort_sha256"],
        "locked_model_sha256":audit["model_engine_sha256"],
        "frozen_eligible_assets":FROZEN_EXPECTED,
        "archived_shards":audit["observed_shard_count"],
        "missing_shard_ids":missing_shards,
        "not_yet_in_historical_shards":FROZEN_EXPECTED-included,
        "history_shard_assets":included,
        "screened_same_session_assets":screened,
        "excluded_in_existing_shards":len(excluded),
        "exclusion_by_reason":dict(gaps),
        "research_candidate_rows":len(items),
        "distinct_research_candidate_assets":len(symbols),
        "screened_pct_of_frozen_cohort":round(100*screened/FROZEN_EXPECTED,2),
        "archived_pct_of_frozen_cohort":round(100*included/FROZEN_EXPECTED,2),
        "per_strategy":{sid:actual[sid] for sid in known},
        "data_adjustment":"split",
        "historical_membership_survivorship_free":False,
        "independently_forward_oos_validated":False,
        "no_orders_or_confirmed_trade_signals":True,
        "security_types_not_partitioned":True,
    }
    if included+result["not_yet_in_historical_shards"]!=FROZEN_EXPECTED:
        raise ValueError("P5_DIGEST_GATE: unexplained frozen cohort gaps")
    (folder/"phase5_mixed_research_summary.json").write_text(
        json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=[
       "# 十套策略｜单一混合美股资产池每日研究覆盖报告",
       "",
       "**以下全部是研究候选，非交易指令、非独立样本外、非历史无幸存者偏差。**",
       "",
       "- 最新完整美股交易日："+session,
       "- 冻结资产队列：13,203条（观察自2026-10-12，不追溯构造退市成分）",
       "- 已归档历史分片："+str(audit["observed_shard_count"])+"/64",
       "- 尚未归档分片："+str(len(missing_shards)),
       "- 尚未进入历史分片资产："+str(result["not_yet_in_historical_shards"]),
       "- 已归档资产："+str(included),
       "- 今日确有日K且满足研究历史的资产："+str(screened),
       "- 这些资产占冻结资产池："+str(result["screened_pct_of_frozen_cohort"])+"%",
       "- 已归档但历史不足："+str(gaps["INSUFFICIENT_BARS"]),
       "- 已归档但今日无日K："+str(gaps["NO_CURRENT_SESSION_BAR"]),
       "- 十策略研究候选条数："+str(len(items)),
       "- 命中的不同资产："+str(len(symbols)),
       "- 研究规则：冻结十套策略及原有88项标记参数，不按股票/ETF/加密相关美股证券分池。",
       "",
       "## 逐策略候选数量",
       "",
       "| 原始策略 | 候选条数 |",
       "|---|---:|",
    ]
    for sid,name in known.items():
        lines.append("| "+name+" | "+str(actual[sid])+" |")
    lines+=["","## 部分研究候选（按策略ID、股票代码排序，**不是预测收益排名**）",
           "","| 代码 | 策略 | 方向 | 待验证信息 |",
           "|---|---|---|---|"]
    for x in sorted(items,key=lambda a:(a["strategy_id"],a["symbol"]))[:80]:
        missing="；".join(str(t) for t in x.get("missing_required_evidence",[]))
        missing=missing.replace("|","/").replace("\n"," ")[:130] or "研究假设尚待独立样本外验证"
        lines.append("| "+x["symbol"]+" | "+known[x["strategy_id"]]+" | "+
                     str(x["direction"])+" | "+missing+" |")
    if not items:
        lines.append("| 暂无 | — | — | 不等于未归档资产没有机会 |")
    # An independently generated retrospective event panel is optional for
    # historical fixtures but mandatory in the production Phase4 workflow.
    # Never substitute present-day screen counts as one-week performance.
    week_file=folder/"recent_week_event_study.json"
    if week_file.is_file():
        import recent_week_event_study as week_study
        week=json.loads(week_file.read_text(encoding="utf-8"))
        if (week.get("market_session")!=session or
            week.get("input_shards")!=audit["observed_shard_count"] or
            week.get("status")!="PASS_RETROSPECTIVE_FIVE_SESSION_EVENT_STUDY" or
            week.get("portfolio_backtest") is not False or
            week.get("independent_forward_oos") is not False or
            week.get("orders_enabled") is not False or
            week.get("alpha_verified") is not False or
            set(week.get("per_strategy",{}))!=set(known)):
            raise ValueError("P5_DIGEST_GATE: unsourced or misrepresented weekly outcomes")
        lines+=["",week_study.render(week)]
    benchmark_file=folder/"market_benchmark_walkforward_v3.json"
    if benchmark_file.is_file():
        import market_benchmark_walkforward_v3 as market_benchmark
        benchmark=json.loads(benchmark_file.read_text(encoding="utf-8"))
        if (benchmark.get("status")!="PASS_SPY_QQQ_SAME_WINDOW_MARKET_BENCHMARK_STUDY" or
            benchmark.get("market_session")!=session or
            benchmark.get("primary_market_baseline")!="SPY" or
            benchmark.get("robustness_market_baseline")!="QQQ" or
            benchmark.get("promoted_to_daily_filter")!=0 or
            benchmark.get("orders_enabled") is not False or
            benchmark.get("alpha_verified") is not False):
            raise ValueError("P5_DIGEST_GATE: benchmark research provenance invalid")
        lines+=["",market_benchmark.render(benchmark)]
    else:
        lines+=["","## 同期市场收益基准（SPY / QQQ）","",
            "**状态：BLOCKED_MARKET_BENCHMARK_EVIDENCE_NOT_IN_THIS_RUN。**",
            "策略收益必须与同一假设入场、退出日期的SPY（标普500 ETF）和QQQ（纳斯达克100 ETF）比较。",
            "原始参数组只用来度量调参增益，零收益不是市场基准；本任务未提供经匹配验证的指数数据，不能报告超额收益。",
            "近期五日事件表只有未经市场基准校准的绝对收益；不能以此认定Alpha，也不能根据它升级阈值。",""]
    size_file=folder/"size_filter_audit.json"
    if size_file.is_file():
        size=json.loads(size_file.read_text(encoding="utf-8"))
        if (size.get("market_session")!=session or
            size.get("original_candidates")!=len(items) or
            size.get("orders_enabled") is not False or
            size.get("original_research_unchanged") is not True):
            raise ValueError("P5_DIGEST_GATE: size filter provenance mismatch")
        size_md=(folder/"size_filter_report.md").read_text(encoding="utf-8")
        lines+=["",size_md]
    lines+=["","## 研究安全边界","",
        "- 未归档的资产不能计入“无信号”；仅有历史但缺当日价格的资产单独列出。",
        "- 不将盘后未复权raw日K与split调整历史混合；数据修订保留可追溯归档。",
        "- 早期退市资产的历史时点成分尚缺失，回测不具备历史无幸存者偏差保证。",
        "- 上表不是盈亏概率排序，未提供期望收益、可成交回测结论或实盘下单能力。",
        ""]
    (folder/"phase5_mixed_research_report.md").write_text(
        "\n".join(lines),encoding="utf-8")
    print("US_PHASE5_MIXED_DIGEST "+json.dumps({key:result[key] for key in (
        "status","market_session","archived_shards","history_shard_assets",
        "screened_same_session_assets","not_yet_in_historical_shards",
        "research_candidate_rows","distinct_research_candidate_assets")},ensure_ascii=False),flush=True)
    return result

if __name__=="__main__":
    try:build()
    except Exception as exc:
        print("US_PHASE5_MIXED_DIGEST_FAILED "+type(exc).__name__+":"+str(exc),
              file=sys.stderr,flush=True)
        sys.exit(2)
