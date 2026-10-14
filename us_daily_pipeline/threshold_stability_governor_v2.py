#!/usr/bin/env python3
"""v2.0 stability champion governance for frozen US 10 strategy research.

Does not optimize in holdout: holdout is a frozen, safety-only promotion veto.
Neither retrospective grid metrics nor this program can activate settings
without prospective OOS and historical PIT cap coverage. Approved baseline is
always $5 / $10M turnover / $1B published EOD common-stock market cap.
"""
import datetime as dt
import hashlib
import json
import math
import pathlib
import sys

ROOT=pathlib.Path(__file__).resolve().parent
VERSION="us_threshold_stability_governor_v2.0"
BASELINE={"min_price_usd":5.0,"min_adv20_usd":10_000_000,
          "min_common_stock_market_cap_usd":1_000_000_000,
          "robustness_market_cap_usd":2_000_000_000}
MIN_COUNTS={"train":100,"validation":50,"holdout":100}
MIN_WEEK_COUNTS={"train":4,"validation":2,"holdout":3}
MIN_HOLDOUT_RETENTION=0.6
MIN_HOLDOUT_MEAN_ADVANTAGE=0.002
MAX_TAIL10_DETERIORATION=0.002
MIN_POSITIVE_HOLDOUT_WEEKS=2

def _finite(v):
    return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)

def _metric(x,key):
    val=x.get(key)
    if val is None:return None
    if not _finite(val):raise ValueError("GOVERNOR_GATE: nonfinite "+key)
    return val

def _check_period(x):
    if not isinstance(x,dict) or not isinstance(x.get("n"),int) or x["n"]<0:
        raise ValueError("GOVERNOR_GATE: invalid period")
    for field in ("mean","median","win","tail10","stress_mean_30bps_each_side"):
        v=_metric(x,field)
        if x["n"]>0 and v is None:
            raise ValueError("GOVERNOR_GATE: missing "+field)
        if x["n"]==0 and v is not None:
            raise ValueError("GOVERNOR_GATE: unsourced non-null "+field)
    if x["n"]>0 and not (0<=x["win"]<=1):
        raise ValueError("GOVERNOR_GATE: impossible win rate")
    if x["n"]>0 and abs((x["mean"]-0.003)-x["stress_mean_30bps_each_side"])>1e-6:
        raise ValueError("GOVERNOR_GATE: incorrect cost stress")
    if (not isinstance(x.get("n_weeks"),int) or
        not isinstance(x.get("weeks_positive"),int) or
        not 0<=x["weeks_positive"]<=x["n_weeks"]):
        raise ValueError("GOVERNOR_GATE: invalid weekly frequency")

def _evaluate_provisional(s):
    source=s["recommended"]
    training=s["chosen_training"]
    validation=s["chosen_validation"]
    holdout=s["chosen_holdout"]
    base_validation=s["validation_baseline"]
    base_holdout=s["holdout_baseline"]
    proposal_is_different=(source["price_min"]!=BASELINE["min_price_usd"] or
                           source["adv20_min"]!=BASELINE["min_adv20_usd"])
    checks={
      "has_challenger":proposal_is_different,
      "meets_sample_floor":(training["n"]>=MIN_COUNTS["train"] and
        validation["n"]>=MIN_COUNTS["validation"] and
        holdout["n"]>=MIN_COUNTS["holdout"]),
      "weeks_present":(training["n_weeks"]>=MIN_WEEK_COUNTS["train"] and
        validation["n_weeks"]>=MIN_WEEK_COUNTS["validation"] and
        holdout["n_weeks"]>=MIN_WEEK_COUNTS["holdout"]),
      "holdout_retention":(base_holdout["n"]>0 and
        holdout["n"]>=MIN_HOLDOUT_RETENTION*base_holdout["n"]),
      "positive_validation":validation["mean"] is not None and validation["mean"]>0,
      "positive_holdout":holdout["mean"] is not None and holdout["mean"]>0,
      "positive_holdout_median":holdout["median"] is not None and holdout["median"]>0,
      "cost_stress_survived":holdout["stress_mean_30bps_each_side"] is not None and
        holdout["stress_mean_30bps_each_side"]>0,
      "cross_week_replicated":holdout["weeks_positive"]>=MIN_POSITIVE_HOLDOUT_WEEKS,
      "holdout_mean_advantage":(holdout["mean"] is not None and
        base_holdout["mean"] is not None and
        holdout["mean"]>=base_holdout["mean"]+MIN_HOLDOUT_MEAN_ADVANTAGE),
      "holdout_tail_not_worse":(holdout["tail10"] is not None and
        base_holdout["tail10"] is not None and
        holdout["tail10"]>=base_holdout["tail10"]-MAX_TAIL10_DETERIORATION),
    }
    return checks

def _label(baseline):
    tr,val,ho=(baseline[x] for x in ("training_baseline","validation_baseline","holdout_baseline"))
    if tr["n"]<100 or val["n"]<50 or ho["n"]<100:
        return "LOW_SAMPLE_MORE_FORWARD_DATA_NEEDED"
    if ho["mean"] is not None and ho["mean"]>0 and ho["weeks_positive"]>=2 and val["mean"]>0:
        return "WATCH_BUT_UNPROVEN_NO_MARKET_CAP_PIT"
    if (val["mean"] is not None and ho["mean"] is not None and
        val["mean"]<=0 and ho["mean"]<=0):
        return "NEGATIVE_IN_VALIDATION_AND_HOLDOUT"
    return "MIXED_UNSTABLE_PERIOD_RESULTS"

def judge(report):
    if (report.get("status")!="PASS_PURGED_CHRONOLOGICAL_PRICE_ADV_RESEARCH" or
        report.get("input_shards")!=64 or report.get("signal_sessions")!=60 or
        report.get("weeks")!=12 or report.get("hypotheses_per_strategy")!=9 or
        report.get("source_partition_sha256") is None or
        len(report.get("source_partition_sha256",{}))!=16):
        raise ValueError("GOVERNOR_GATE: missing source-audited 16-part study")
    for field,value in {
        "training_weeks":[0,1,2,3,4],"purge_weeks":[5,8],
        "validation_weeks":[6,7],"holdout_weeks":[9,10,11],
        "historical_market_cap_pit_available":False,
        "cap_threshold_1b_or_2b_backtest":False,
        "selected_thresholds_not_activated":True,
        "independent_forward_oos":False,
        "orders_enabled":False,"alpha_verified":False
    }.items():
        if report.get(field)!=value:
            raise ValueError("GOVERNOR_GATE: invalid source research limit: "+field)
    strategies=report.get("strategies")
    if not isinstance(strategies,dict) or len(strategies)!=10:
        raise ValueError("GOVERNOR_GATE: incorrect number of strategies")
    out={}
    for sid,s in sorted(strategies.items()):
        for period in ("training_baseline","validation_baseline","holdout_baseline",
            "chosen_training","chosen_validation","chosen_holdout"):
            _check_period(s[period])
        proposal=s["recommended"]
        if proposal.get("price_min") not in (5.0,10.0,20.0) or \
           proposal.get("adv20_min") not in (10_000_000,20_000_000,50_000_000):
            raise ValueError("GOVERNOR_GATE: proposal not in preregistered grid")
        if s.get("explored_hypotheses")!=9:
            raise ValueError("GOVERNOR_GATE: proposal without 9 source variants")
        checks=_evaluate_provisional(s)
        # No selection conditioned on holdout: report only safety veto.
        would_pass_retrospective_safety=all(checks.values())
        # Invariant: promotion requires independent prospective OOS and PIT
        # market cap; both false in the underlying experiment.
        out[sid]={
          "name":s["strategy_name"],
          "current_threshold":{
             "min_price_usd":BASELINE["min_price_usd"],
             "min_adv20_usd":BASELINE["min_adv20_usd"]},
          "shadow_challenger":proposal if checks["has_challenger"] else None,
          "evidence_status":"RESEARCH_ONLY_NOT_ALPHAVERIFIED",
          "forward_promotable":False,
          "retrospective_safety_checks":checks,
          "retrospective_safety_pass":would_pass_retrospective_safety,
          "failed_checks":[k for k,v in checks.items() if not v],
          "stability_label":_label(s),
          "validation_sample":s["chosen_validation"]["n"],
          "holdout_sample":s["chosen_holdout"]["n"],
          "holdout_positive_weeks":s["chosen_holdout"]["weeks_positive"],
          "holdout_week_count":s["chosen_holdout"]["n_weeks"],
          "holdout_mean":s["chosen_holdout"]["mean"],
          "holdout_baseline_mean":s["holdout_baseline"]["mean"],
          "holdout_tail10":s["chosen_holdout"]["tail10"],
          "holdout_baseline_tail10":s["holdout_baseline"]["tail10"],
          "selection_status":s["selection_status"]}
    return {"status":"PASS_NO_UNVALIDATED_THRESHOLD_PROMOTION",
       "version":VERSION,"market_session":report["market_session"],
       "source_research_version":report["version"],
       "frozen_market_cap_threshold_usd":BASELINE["min_common_stock_market_cap_usd"],
       "market_cap_robustness_threshold_usd":BASELINE["robustness_market_cap_usd"],
       "market_cap_pit_backtest_available":False,
       "market_cap_candidate_threshold_chosen_using_history":False,
       "holdout_was_not_used_to_choose_challenger":True,
       "original_strategy_rules_unchanged":True,
       "source_strategy_parameters_unchanged":True,
       "daily_observation_policy_unmodified":True,
       "independent_forward_oos":False,"alpha_verified":False,
       "orders_enabled":False,"candidate_strategies":10,
       "shadow_challengers":sum(s["shadow_challenger"] is not None for s in out.values()),
       "historically_supported_challengers":sum(s["retrospective_safety_pass"] for s in out.values()),
       "production_parameter_promotions":0,
       "gate_requirements":{
          "minimum_event_counts":MIN_COUNTS,
          "minimum_distinct_weeks":MIN_WEEK_COUNTS,
          "holdout_minimum_event_retention":MIN_HOLDOUT_RETENTION,
          "holdout_mean_advantage_minimum":MIN_HOLDOUT_MEAN_ADVANTAGE,
          "left_tail_worsening_allowance_max":MAX_TAIL10_DETERIORATION,
          "minimum_positive_holdout_weeks":MIN_POSITIVE_HOLDOUT_WEEKS,
          "absolute_validation_and_holdout_mean_positive":True,
          "absolute_holdout_median_positive":True,
          "cost_stress_per_side_30bps_must_stay_positive":True,
          "future_prospective_pit_validation_required":True
       },
       "active_default_size_liquidity_policy":BASELINE,
       "strategies":out}

def render(g):
    pct=lambda v:"—" if v is None else f"{v*100:+.2f}%"
    lines=["# 美股十大策略｜稳定性冠军治理报告 v2.0","",
        f"**样本成熟日：{g['market_session']}。结论：{g['status']}。**",
        "本轮已实测12个成熟周、10套策略×9个价格与成交额组合。所用历史资产池是2026-10-12仍活跃股票池；市值历史时点证据缺失。",
        "**历史版本提示：v2仅按绝对净收益和原参数组评价稳定性，并未使用同期SPY或QQQ，不能作为市场超额收益或新阈值的冠军依据。应以后续经验证的v3同期指数基准结果为准。**",
        "**所有正式准入阈值保持：普通股总市值≥10亿美元、股价≥5美元、20日平均成交额≥1,000万美元；20亿美元作为市值对照。**",
        "训练中收益改善的参数只作为挑战者；验证与留出未证明能获得稳定正收益。绝不把已观察的留出结果再次用于调参择优。",
        "**市值门槛本轮未回测；本轮仅对股价与成交额作历史代理研究。**",
        "",
        "| 策略 | 正式股价/成交额 | 影子挑战者 | 留出事件 | 留出平均净收益 | 最差10%事件平均收益 | 留出正收益周 | 稳定性 |",
        "|---|---|---|---:|---:|---:|---:|---|"]
    for s in g["strategies"].values():
        z=s["shadow_challenger"]
        candidate="无" if z is None else f"\${z['price_min']:g}/\${z['adv20_min']//1_000_000}M"
        lines.append("| "+s["name"]+" | $5/$10M | "+candidate+" | "+
            str(s["holdout_sample"])+" | "+pct(s["holdout_mean"])+
            " | "+pct(s["holdout_tail10"])+" | "+
            str(s["holdout_positive_weeks"])+"/"+str(s["holdout_week_count"])+
            " | "+s["stability_label"]+" |")
    lines+=["",f"- 历史稳定性门槛全部通过的挑战者：**{g['historically_supported_challengers']}**；正式参数晋升：**0**。",
           "- 稳定性硬门槛：训练≥100事件、验证≥50事件、留出≥100事件，样本不能因过滤骤减；留出至少2/3个周平均收益为正；验证及留出平均收益、留出中位数及30bp/边成本压力后的均值全部为正；左尾不能比基线恶化超过20bp，留出均值相对基线改善至少20bp。",
           "- 此类研究最主要的局限：3周留出期不足以证明Alpha；不同股票在同一市场周有共同风险，不能简单把数千条事件视作独立样本。没有PIT市值数据，无法确认真正B组收益。",
           "- 下一步：先采集、保存可靠历史时点市值及证券类型（PIT），再做逐周前滚验证；同时建立真实未来信号成熟追踪。任何通过的挑战者仍要经过独立未来OOS才考虑变更正式阈值。",
           "- 自动交易关闭；十策略原始规则、已有辅助假设参数与市值日常筛选均未修改。",""]
    return "\n".join(lines)

def run(root=ROOT):
    folder=root/"output"/"threshold_study"
    source=folder/"threshold_walkforward.json"
    raw=source.read_bytes()
    report=json.loads(raw)
    result=judge(report)
    result["source_study_sha256"]=hashlib.sha256(raw).hexdigest()
    result["data_source_action_run_id"]=38410022442 if result["market_session"]=="2026-10-12" else None
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"threshold_governance_v2.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    (folder/"threshold_governance_v2.md").write_text(render(result),encoding="utf-8")
    print("US_THRESHOLD_STABILITY_GOVERNOR "+json.dumps({
       "status":result["status"],"shadow_challengers":result["shadow_challengers"],
       "supported":result["historically_supported_challengers"],
       "promoted":result["production_parameter_promotions"],"orders_enabled":False}),flush=True)
    return result

if __name__=="__main__":
    run()
