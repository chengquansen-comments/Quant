#!/usr/bin/env python3
"""v1.6 frozen-source retrospective 108-neighbor study of existing 60% rule.

Required unchanged: weekly asymmetric SOXS v1.9 short, no symmetric buyback.
No new QQQ indicators, no unverified macro data, no trading or champion promotion.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import statistics

from sqqq_research import INPUT,read_verified,metric_summary
from sqqq_v12_weekly import full_week_endpoints,simulate
from sqqq_v12_optimize import FOLDS,metrics
from sqqq_v14_leading_risk import risk_flags,make_schedule

SCHEMA="SQQQ_V16_WEEKLY_60_TARGET_NEIGHBORHOOD_RESEARCH"
TARGET=.60
BASE=(-.08,.20,0)
THRESHOLDS=(-.06,-.07,-.08,-.09,-.10,-.12)
CAPS=(.10,.15,.20,.25,.30,.40)
HOLDS=(0,1,2)
MAIN_BORROW=5.
CRITICAL_STRESS=((0.,3.6),(10.,3.6),(5.,30.))
NEIGHBORHOOD=((-.07,.15,0),(-.07,.20,0),(-.07,.25,0),
              (-.08,.15,0),(-.08,.20,0),(-.08,.25,0),
              (-.09,.15,0),(-.09,.20,0),(-.09,.25,0))


def precompute_qqq_week_returns(bars):
    """Reproduces original v1.4 W02_08 exactly, with 200d shared warmup."""
    closes=[x["QQQ_close"] for x in bars]
    features={}
    week_closes=[]
    for i in sorted(full_week_endpoints(bars)):
        day=bars[i]["date"].isoformat()
        if i<199:
            features[day]={"ready":False,"yearline":False,"w02":None}
            continue
        q=closes[i]
        week_closes.append(q)
        r2=q/week_closes[-3]-1 if len(week_closes)>=3 else 0.
        ma200=statistics.fmean(closes[i-199:i+1])
        features[day]={"ready":True,"yearline":q<ma200,"w02":r2,
                        "QQQ_week_close":q,"QQQ_MA200":ma200}
    return features


def schedule(features,trigger,cap,hold):
    if not (-1<=trigger<0 and 0<=cap<TARGET and hold in HOLDS):
        raise ValueError("INVALID_PARAMETER_NEIGHBORHOOD")
    result={}; last=-100000
    for wi,day in enumerate(sorted(features)):
        f=features[day]
        active=f["ready"] and (f["yearline"] or f["w02"] <= trigger)
        if active:last=wi
        on=active or wi-last<=hold
        result[day]={"cap":cap if on else None,"known_at_close":day,
                     "label":"MA200_OR_W02_THRESHOLD" if on else "NONE"}
    return result


def study_case(bars,week_features,trigger,cap,hold,borrow=5.,trade_bps=3.6):
    guard=schedule(week_features,trigger,cap,hold)
    path,audit,ledger,weeks,exp=simulate(bars,target=TARGET,
        borrow_pct=borrow,trade_bps=trade_bps,guard_schedule=guard)
    return {"threshold":trigger,"defense_cap":cap,"extra_hold_weeks":hold,
        "borrow_annual_pct_assumption":borrow,"one_side_bps_assumption":trade_bps,
        "full":metric_summary(path),
        "actual_max_short_exposure":audit["max_actual_short_exposure"],
        "ruin":audit["ruin"],"guard_buyback_orders":audit["guard_reductions"],
        "orders_total":len(ledger),
        "retrospective_test_folds":{name:metrics(path,test_start,test_end)
            for name,train_start,train_end,test_start,test_end in FOLDS}}


def baseline_parity(bars,features):
    """No future data and same W02/MA200 signal as independently verified v1.4."""
    original=risk_flags(bars,full_week_endpoints(bars))
    derived=precompute_qqq_week_returns(bars)
    for day,f in derived.items():
        o=original[day]
        if bool(f["ready"]) != bool(o["ready"]):
            raise ValueError("INDEPENDENT_WARMUP_PARITY_FAILED")
        if f["ready"]:
            if f["yearline"]!=o["yearline"] or (f["w02"]<=-.08)!=o["fast"]["W02_08"]:
                raise ValueError("INDEPENDENT_W02_PRICE_SIGNAL_PARITY_FAILED:"+day)
    a=schedule(features,*BASE)
    b=make_schedule(original,"W02_08",.20,0)
    if {day:x["cap"] for day,x in a.items()}!={day:x["cap"] for day,x in b.items()}:
        raise ValueError("INDEPENDENT_GUARD_SCHEDULE_PARITY_FAILED")
    return {"status":"PASS_EXACT_SIGNAL_PARITY","full_week_checks":len(derived)}


def research_screen(item,benchmark):
    a=item["full"];b=benchmark["full"]
    tests_a=item["retrospective_test_folds"]
    tests_b=benchmark["retrospective_test_folds"]
    checks={
       "not_ruined":not item["ruin"],
       "CAGR_drop_no_more_than_2pp":a["cagr"]>=b["cagr"]-.02,
       "MDD_worsening_no_more_than_3pp":a["mdd"]>=b["mdd"]-.03,
       "Calmar_loss_no_more_than_0p08":a["calmar"] is not None and
           b["calmar"] is not None and a["calmar"]>=b["calmar"]-.08,
       "buybacks_no_more_than_1p5x":item["guard_buyback_orders"]<=1.5*benchmark["guard_buyback_orders"],
       "bear_2022_2023_MDD_loss_no_more_than_3pp":
           tests_a["bear_2022_2023"]["mdd"]>=tests_b["bear_2022_2023"]["mdd"]-.03,
       "recent_2024_2026_Calmar_loss_no_more_than_0p10":
           tests_a["recent_2024_2026"]["calmar"]>=tests_b["recent_2024_2026"]["calmar"]-.10,
    }
    return {"checks":checks,"all_historical_checks_passed":all(checks.values())}


def study(root=INPUT):
    bars,source=read_verified(root,min_sessions=252)
    ft=precompute_qqq_week_returns(bars)
    parity=baseline_parity(bars,ft)
    raw=[study_case(bars,ft,t,c,h) for t in THRESHOLDS
         for c in CAPS for h in HOLDS]
    cases={(x["threshold"],x["defense_cap"],x["extra_hold_weeks"]):x for x in raw}
    baseline=cases[BASE]
    for item in raw:
        item["screen_vs_original_8pct_20pct"]=research_screen(item,baseline)
    sensitivity=[{"params":{"threshold":t,"cap":c,"hold_weeks":h},
                  "cost_scenarios":[study_case(bars,ft,t,c,h,bor,fee)
                                    for bor,fee in CRITICAL_STRESS]}
                  for t,c,h in (BASE,(-.09,.15,0),(-.09,.10,0))]
    local=[cases[key] for key in NEIGHBORHOOD]
    summary={"grid_count":len(raw),
             "screen_passes":sum(x["screen_vs_original_8pct_20pct"]
                                ["all_historical_checks_passed"] for x in raw),
             "nearest_9_count":len(local),
             "nearest_9_passes":sum(x["screen_vs_original_8pct_20pct"]
                                   ["all_historical_checks_passed"] for x in local),
             "pass_by_threshold":{str(t):sum(x["threshold"]==t and
                x["screen_vs_original_8pct_20pct"]["all_historical_checks_passed"]
                for x in raw) for t in THRESHOLDS},
             "pass_by_cap":{str(c):sum(x["defense_cap"]==c and
                x["screen_vs_original_8pct_20pct"]["all_historical_checks_passed"]
                for x in raw) for c in CAPS}}
    return {"schema":SCHEMA,"status":"PASS_RETROSPECTIVE_PRICE_ONLY",
        "source":source,"signal_parity_v14":parity,
        "strategy":{"normal_topup_target":TARGET,
                    "weekly_asymmetric_short_only":True,
                    "QQQ_week_close_next_market_open":True,
                    "SOXS_v19_trend_risk_unchanged":True},
        "grid_parameters":{"thresholds":THRESHOLDS,
                           "caps":CAPS,"extra_hold_weeks":HOLDS},
        "historical_reference":baseline,
        "neighborhood_3_by_3":local,"summary":summary,
        "borrow_cost_and_trade_fee_sensitivity":sensitivity,
        "all_cases":raw,
        "all_dates_already_historically_observed":True,
        "alpha_claim_allowed":False,"economic_performance_verified":False,
        "champion_promoted":False,"automatic_orders_enabled":False,
        "limitations":["Price-only Alpaca SIP split returns omit SQQQ distributions payable by short sellers.",
          "Hypothetical constant borrow costs, no margin/locate/recall.",
          "108 scenario screening uses seen sample; no truly independent OOS.",
          "Higher full-sample Calmar is not authorization to promote any candidate."]}


def write_markdown(r):
    p=lambda x:"NA" if x is None else f"{100*x:.2f}%"
    lines=["# SQQQ v1.6｜60%周度非对称补空：阈值／防守仓位参数邻域稳定性","",
           "**所有收益是Alpaca SIP拆股价格代理，未扣SQQQ空头应付现金分配款；不是可实现收益。**","",
           "- 原先8%/20%是研究领跑参照，不是永远固定的阈值。",
           "- 108组合：6个QQQ双周跌幅触发阈值 × 6个防守仓位 × 3个完成周线的解除防守延迟。",
           "- 保留正常60%仅补空、不因上涨超目标回补，以及SOXS v1.9全部分阶段减仓/恢复规则。",
           "- QQQ周线确认，下一开盘固定股数成交，不偷看未来数据。","",
           "## 原始参照与邻域9组","",
           "| QQQ双周跌幅阈值 | 防守目标 | 额外恢复延后（周） | CAGR代理 | MDD | Calmar | 历史准入 |",
           "|---|---:|---:|---:|---:|---:|---|"]
    for x in r["neighborhood_3_by_3"]:
        lines.append(f"| {p(x['threshold'])} | {p(x['defense_cap'])} | "
            f"{x['extra_hold_weeks']} | {p(x['full']['cagr'])} | "
            f"{p(x['full']['mdd'])} | {x['full']['calmar']:.3f} | "
            f"{'PASS' if x['screen_vs_original_8pct_20pct']['all_historical_checks_passed'] else 'FAIL'} |")
    s=r["summary"]
    lines+=["","## 历史样本稳定性摘要","",
           f"- 108组中满足围绕8%/20%相对稳健筛选的有 **{s['screen_passes']}组**。",
           f"- 3×3近邻满足 **{s['nearest_9_passes']}/{s['nearest_9_count']}组**。",
           "- 这说明原8%/20%不是单点尖峰，但结果全部来自已见历史，不能认定独立验证或新的生产冠军。","",
           "## 0%、10%借券及30bp交易费用敏感性","",
           "| 参数 | 借券0%Calmar | 借券10%Calmar | 单边30bpCalmar |",
           "|---|---:|---:|---:|"]
    for entry in r["borrow_cost_and_trade_fee_sensitivity"]:
        name=str(entry["params"]); cases=entry["cost_scenarios"]
        lines.append(f"| {name} | {cases[0]['full']['calmar']:.3f} | "
                     f"{cases[1]['full']['calmar']:.3f} | "
                     f"{cases[2]['full']['calmar']:.3f} |")
    lines+=["","## 待解决门禁","",
           "- 加入宏观（VIX、信用利差、美债收益率）之前必须用ALFRED历史实时版本及至少两个完整NYSE交易日信息禁运；来源缺失时不执行任何宏观回测。",
           "- 当前GitHub Actions托管Runner派发阻塞与策略代码运行是两件事；离线独立研究不能冒充CI PASS。",
           "- 历史样本观察偏差、空头分配款、借券费用/可借性、保证金、未见前瞻样本仍未解决。",
           "- champion_promoted=false; automatic_orders_enabled=false; alpha_claim_allowed=false.",""]
    return "\n".join(lines)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input-dir",type=Path,default=INPUT)
    root=p.parse_args().input_dir
    root.mkdir(parents=True,exist_ok=True)
    out=root/"sqqq_v16_weekly_neighbor_stability.json"
    try:
        result=study(root)
        out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        (root/"sqqq_v16_weekly_neighbor_stability.md").write_text(
            write_markdown(result),encoding="utf8")
        print(json.dumps({"status":result["status"],
            "cases":result["summary"]["grid_count"],
            "local_pass":result["summary"]["nearest_9_passes"],
            "all_pass":result["summary"]["screen_passes"],
            "orders":False,"champion":False},ensure_ascii=False),flush=True)
    except Exception as e:
        out.write_text(json.dumps({"status":"BLOCKED",
            "failure_type":type(e).__name__,"automatic_orders_enabled":False})+"\n")
        raise


if __name__=="__main__":
    main()
