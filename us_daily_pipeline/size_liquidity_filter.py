#!/usr/bin/env python3
"""v1.0 screening eligibility overlay; never alters frozen ten-strategy signals.

PIT discipline: supplied capitalization observations must be known as of the
screen date; no inferred cap from price, Alpaca asset catalog, or 2026 market
cap retroactively assigned to previous periods. ETF/ETN/warrants etc. do not
qualify for ordinary-common-stock filter until explicitly classified.
"""
import datetime as dt
import hashlib
import json
import math
import pathlib

ROOT=pathlib.Path(__file__).resolve().parent
POLICY={
 "version":"us_common_stock_size_liquidity_v1.0",
 "primary_min_market_cap_usd":1_000_000_000,
 "stress_min_market_cap_usd":2_000_000_000,
 "hard_exclusion_below_usd":300_000_000,
 "min_avg_dollar_volume_20_usd":10_000_000,
 "min_unadjusted_price_usd":5.0,
 "unverified_security_type":"EXCLUDE_PENDING_CLASSIFICATION",
 "missing_or_stale_cap":"EXCLUDE_PENDING_CAP_EVIDENCE",
 "live_orders":False,
}
VALID_COMMON={"COMMON_STOCK"}
def _positive(v):
    return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and v>0
def assess(symbol,signal_day,rows,security=None,capitalization=None):
    """No asset metadata means 'unverified', NEVER silently admitted."""
    if not rows or rows[-1][0]!=signal_day:
        return {"status":"NO_CURRENT_BAR","pass_b":False,"pass_c":False}
    price=float(rows[-1][4])
    # Historical split-only prices are NOT necessarily today's unadjusted tape;
    # when corporate action may have changed historic scale, explicit price
    # observation is required. On the current screen day the archived adjusted
    # value can be used as a provisional indicator, not an execution price.
    if price<5:
        return {"status":"PRICE_LT_5","pass_b":False,"pass_c":False}
    if len(rows)<20:
        return {"status":"INSUFFICIENT_20_BARS","pass_b":False,"pass_c":False}
    # daily dollar volume proxy; split-adjusted prices times native volumes are
    # indicative only, NOT execution-quality or point-in-time turnover proof.
    adv=sum(float(x[4])*float(x[5]) for x in rows[-20:])/20
    if adv<10_000_000:
        return {"status":"ADV20_LT_10M","pass_b":False,"pass_c":False,"adv20_proxy_usd":round(adv,2)}
    if not isinstance(security,dict) or security.get("security_type") not in VALID_COMMON:
        return {"status":"UNVERIFIED_OR_NONCOMMON_SECURITY","pass_b":False,"pass_c":False,"adv20_proxy_usd":round(adv,2)}
    if not isinstance(capitalization,dict):
        return {"status":"MISSING_PIT_MARKET_CAP","pass_b":False,"pass_c":False,"adv20_proxy_usd":round(adv,2)}
    cap=capitalization.get("market_cap_usd")
    asof=capitalization.get("asof_date")
    observed=capitalization.get("observed_at_utc")
    source=capitalization.get("source")
    if not _positive(cap) or not isinstance(asof,str) or not isinstance(source,str) or not source:
        return {"status":"INVALID_MARKET_CAP_EVIDENCE","pass_b":False,"pass_c":False}
    try:
        sd=dt.date.fromisoformat(signal_day)
        cd=dt.date.fromisoformat(asof)
        obs=dt.datetime.fromisoformat(observed.replace("Z","+00:00"))
        if obs.tzinfo is None:raise ValueError("naive")
    except (ValueError,AttributeError,TypeError):
        return {"status":"INVALID_MARKET_CAP_TIMESTAMP","pass_b":False,"pass_c":False}
    # Strictly require evidence known before the screening day ends NY time;
    # retroactively acquired 2026 data cannot be fed to 2025 signal windows.
    publication=capitalization.get("publication_snapshot_only") is True
    # Publication-time Nasdaq evidence can screen TODAY'S published watchlist,
    # never prove a contemporaneous historical signal or enter the weekly study.
    # It is accepted only when collected between the signal close and the next
    # trading session opening (or at most 20h later on a market holiday).
    if publication:
        import zoneinfo
        ny=obs.astimezone(zoneinfo.ZoneInfo("America/New_York"))
        if cd!=sd or (obs-dt.datetime.combine(sd,dt.time(21,0),tzinfo=dt.timezone.utc)).total_seconds()>22*3600:
            return {"status":"STALE_POSTCLOSE_MARKET_CAP","pass_b":False,"pass_c":False}
        if ny.date()<sd or (ny.date()>sd and ny.time()>=dt.time(9,30)):
            return {"status":"LATE_POSTCLOSE_MARKET_CAP","pass_b":False,"pass_c":False}
    elif cd>sd or (sd-cd).days>7 or obs.date()>sd:
        return {"status":"MISSING_FRESH_PIT_MARKET_CAP","pass_b":False,"pass_c":False}
    if cap<300_000_000:
        status="MARKET_CAP_LT_300M"
    elif cap<1_000_000_000:
        status="MARKET_CAP_LT_1B"
    elif cap<2_000_000_000:
        status="PASS_B_ONLY"
    else:
        status="PASS_B_AND_C"
    return {"status":status,"pass_b":cap>=1_000_000_000,
            "pass_c":cap>=2_000_000_000,
            "publication_snapshot_only":publication,
            "market_cap_usd":cap,"cap_asof_date":asof,
            "adv20_proxy_usd":round(adv,2),"price_split_adjusted":price}

def build(root=ROOT):
    import history_daily_incremental as incremental
    folder=root/"output"/"incremental"
    audit=json.loads((folder/"mixed_daily_audit.json").read_text())
    if audit["observed_shard_count"]!=64 or audit["orders_enabled"] is not False:
        raise ValueError("SIZE_GATE: full 64-shard research-only audit required")
    state,baseline,cohort=incremental.load_bases(root)
    if audit["cohort_sha256"]!=cohort:
        raise ValueError("SIZE_GATE: cohort hash mismatch")
    incremental.replay(state,baseline,incremental.load_delta_archives(root,cohort))
    catalog=root/"size_filter_evidence"/(audit["market_session"]+".json")
    evidence=json.loads(catalog.read_text()) if catalog.exists() else {}
    if evidence and (evidence.get("market_session")!=audit["market_session"] or
                     evidence.get("cohort_sha256")!=cohort):
        raise ValueError("SIZE_GATE: wrong date or cohort capitalization evidence")
    # A late, future-open publication is not valid market-close evidence.
    # Never label an all-excluded result PASS because every publication was
    # collected after the NEXT session had already opened.
    if not evidence or evidence.get("publication_time_snapshot_not_signal_close_pit") is not True:
        raise ValueError("SIZE_GATE: no verified publication-time cap snapshot")
    try:
        import zoneinfo
        observed=dt.datetime.fromisoformat(evidence["retrieved_at_utc"].replace("Z","+00:00"))
        if observed.tzinfo is None:
            raise ValueError("naive timestamp")
        local=observed.astimezone(zoneinfo.ZoneInfo("America/New_York"))
        signal_date=dt.date.fromisoformat(audit["market_session"])
        if (local.date()<signal_date or
            (local.date()>signal_date and local.time()>=dt.time(9,30)) or
            (local.date()-signal_date).days>4 or
            evidence.get("matched_to_frozen_cohort",0)<500 or
            evidence.get("stats",{}).get("cap_with_verified_security_type",0)<500):
            raise ValueError("invalid publication window or cross-source breadth")
    except (ValueError,TypeError,KeyError,AttributeError) as exc:
        raise ValueError("SIZE_GATE: late or insufficient market capitalization evidence") from exc
    security=evidence.get("security_types",{})
    caps=evidence.get("market_caps",{})
    from collections import Counter
    reasons=Counter()
    verdict={}
    for shard in state.values():
        for asset in shard["selection"]:
            sym=asset["symbol"]
            rows=shard["data"][sym]
            if not rows or rows[-1][0]!=audit["market_session"] or len(rows)<220:
                continue
            decision=assess(sym,audit["market_session"],rows,security.get(sym),caps.get(sym))
            verdict[sym]=decision
            reasons[decision["status"]]+=1
    source=json.loads((folder/"mixed_daily_candidates.json").read_text())
    b=[x for x in source if verdict.get(x["symbol"],{}).get("pass_b")]
    c=[x for x in source if verdict.get(x["symbol"],{}).get("pass_c")]
    from collections import Counter as _Counter
    by_b=_Counter(x["strategy_id"] for x in b)
    by_c=_Counter(x["strategy_id"] for x in c)
    result={"status":"PASS_FILTER_APPLIED_WITH_EVIDENCE_GAPS",
            "version":POLICY["version"],"market_session":audit["market_session"],
            "policy":POLICY,"cohort_sha256":cohort,
            "evidence_file_present":catalog.is_file(),
            "evidence_sha256":hashlib.sha256(catalog.read_bytes()).hexdigest() if catalog.is_file() else None,
            "original_candidates":len(source),"screened_assets":len(verdict),
            "b_qualified_asset_count":sum(v["pass_b"] for v in verdict.values()),
            "c_qualified_asset_count":sum(v["pass_c"] for v in verdict.values()),
            "b_qualified_candidate_count":len(b),"c_qualified_candidate_count":len(c),
            "b_by_strategy":dict(by_b),"c_by_strategy":dict(by_c),
            "excluded_or_unverified":dict(reasons),
            "market_cap_pit_backtest_available":False,
            "historical_ab_c_results":"BLOCKED_PIT_CAP_HISTORY_NOT_VERIFIED",
            "orders_enabled":False,"original_research_unchanged":True}
    (folder/"size_filter_audit.json").write_text(json.dumps(result,indent=2,ensure_ascii=False))
    (folder/"size_filter_b_candidates.json").write_text(json.dumps(b,ensure_ascii=False))
    (folder/"size_filter_c_candidates.json").write_text(json.dumps(c,ensure_ascii=False))
    md=["## 普通股市值、成交额及股价过滤（v1.0）","",
        "B正式观察门槛：市值≥10亿美元、20日平均成交额≥1,000万美元、股价≥5美元；",
        "C稳健对照：市值≥20亿美元，其他门槛不变；A原始候选保留供对照。",
        "仅验证普通股。基金、ETF、权证、单位等不混入市值筛选通过名单。",
        "无可靠且当日可知的市值或证券类型时，**不放行**，绝不按零收益、无信号或不达标市值处理。","",
        f"- 原始候选A：{len(source)}；B已核实通过：{len(b)}；C已核实通过：{len(c)}。",
        f"- 有效筛选资产：{len(verdict)}；已核实通过资产B：{result['b_qualified_asset_count']}；C：{result['c_qualified_asset_count']}。",
        "","| 策略 | B组≥10亿通过 | C组≥20亿通过 |","|---|---:|---:|",
        *["| "+spec["name"]+" | "+str(by_b[spec["id"]])+" | "+str(by_c[spec["id"]])+" |"
          for spec in json.loads((root/"strategy_registry.json").read_text())["strategies"]],
        "- 数据缺口："+json.dumps(dict(reasons),ensure_ascii=False,sort_keys=True),
        "- 最近一周B/C市值过滤回测：**BLOCKED**，尚无完整历史时点（PIT）市值，不得使用今天市值筛历史信号。",
        "- 20日成交额使用拆股调整收盘价×原始成交量的研究代理，未证实所有拆股历史的一致性；只作为初筛。",
        "- 冻结原策略候选与前瞻实验不修改；过滤名单为新增独立观察层。",
        ""]
    (folder/"size_filter_report.md").write_text("\n".join(md))
    print("US_SIZE_FILTER "+json.dumps({k:result[k] for k in
          ("status","market_session","original_candidates","b_qualified_candidate_count",
           "c_qualified_candidate_count","historical_ab_c_results")},ensure_ascii=False),flush=True)
    return result

if __name__=="__main__":
    build()
