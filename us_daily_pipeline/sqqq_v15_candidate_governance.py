#!/usr/bin/env python3
"""v1.5: predeclared stress gates for SQQQ 60% weekly research frontrunners.

No selection of production champion; price-only backtests, exposed history.
All scenarios share the EXACT same weekly asymmetric SOXS-v1.9 engine.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from sqqq_research import INPUT, read_verified, metric_summary
from sqqq_v12_weekly import simulate
from sqqq_v12_optimize import FOLDS, metrics
from sqqq_v14_leading_risk import (TARGET, risk_flags, make_schedule,
                                   full_week_endpoints)

VERSION="SQQQ_v1.5_price_only_candidate_governance"
CANDIDATES={
    "REFERENCE_MA200_20":(None,.20,0),
    "CHALLENGER_MA100_20":("MA100",.20,0),
    "CHALLENGER_W02_LOSS8_20":("W02_08",.20,0),
    "CHALLENGER_WEEKLOSS3_HOLD2_30":("W01_03",.30,2),
}
# Assumptions are *not* broker evidence.
BORROW_STRESS=(0.,5.,10.)
TRADE_STRESS=(3.6,15.,30.)
LAG_STRESS=(0,1)
CREDIT_SIGNAL_USED=False


def shift_one_completed_week(schedule):
    """Delayed robustness test: prior COMPLETED week's signal, not an actual fill."""
    dates=sorted(schedule)
    new={}
    for i,date in enumerate(dates):
        if i==0:
            new[date]={"cap":None,"label":"WARMUP_NO_PREVIOUS_WEEK",
                       "known_at_close":date}
        else:
            past=schedule[dates[i-1]]
            new[date]={**past,"known_at_close":dates[i-1],
                       "label":"LAG1_"+past["label"]}
    return new


def run_case(bars,flags,definition,borrow=5.,trade_bps=3.6,lag=0):
    fast,cap,hold=definition
    schedule=make_schedule(flags,fast,cap,hold)
    if lag:
        if lag!=1:raise ValueError("UNSUPPORTED_LAG")
        schedule=shift_one_completed_week(schedule)
    path,audit,ledger,weeks,exposure=simulate(
        bars,target=TARGET,borrow_pct=borrow,
        trade_bps=trade_bps,guard_schedule=schedule)
    return {"borrow_annual_pct":borrow,"trade_oneway_bps":trade_bps,"lag_weeks":lag,
            "full":metric_summary(path),"audit":audit,
            "guard_reductions":audit["guard_reductions"],
            "total_trade_count":len(ledger),
            "folds":{name:{"train":metrics(path,tr0,tr1),
                           "test":metrics(path,te0,te1)}
                     for name,tr0,tr1,te0,te1 in FOLDS}}


def delta(one,base):
    return {metric:(round(one[metric]-base[metric],8)
                    if one[metric] is not None and base[metric] is not None
                    else None)
            for metric in ("cagr","mdd","calmar","cdar95","realized_vol_annual")}


def pass_gates(cases):
    """Risk-governance thresholds are FIXED, not dynamically chosen champions."""
    ref=cases["REFERENCE_MA200_20"]["reference"]
    result={}
    for name,bundle in cases.items():
        if name=="REFERENCE_MA200_20":continue
        sample=bundle["reference"]
        folds={}
        for fold,group in sample["folds"].items():
            test=group["test"]
            control=ref["folds"][fold]["test"]
            folds[fold]={"candidate":test,"control":control,
                "calmar_delta":round(test["calmar"]-control["calmar"],8)
                       if test and control and test["calmar"] is not None
                       and control["calmar"] is not None else None,
                "mdd_delta":round(test["mdd"]-control["mdd"],8)
                       if test and control else None}
        control=ref["full"]
        c=sample["full"]
        trade_ratio=(sample["guard_reductions"]/
                    max(1,ref["guard_reductions"]))
        step_checks={
            "full_mdd_improvement_at_least_7pp":c["mdd"]-control["mdd"]>=.07,
            "full_calmar_improvement_at_least_0p10":
                c["calmar"] is not None and control["calmar"] is not None
                and c["calmar"]-control["calmar"]>=.10,
            "full_cagr_no_more_than_2pp_worse":c["cagr"]-control["cagr"]>=-.02,
            "no_history_ruin":not sample["audit"]["ruin"],
            "guard_cover_count_at_most_140pct_baseline":trade_ratio<=1.40,
            "no_recent_2024_26_calmar_regression_gt_0p05":
                folds["recent_2024_2026"]["calmar_delta"] is not None
                and folds["recent_2024_2026"]["calmar_delta"]>=-.05,
            "no_2022_23_mdd_regression_gt_2pp":
                folds["bear_2022_2023"]["mdd_delta"] is not None
                and folds["bear_2022_2023"]["mdd_delta"]>=-.02
        }
        result[name]={"tests":step_checks,"passed_all_historical_gates":all(step_checks.values()),
                      "delta_full":delta(c,control),
                      "historical_test_fold_comparisons":folds,
                      "guard_cover_ratio":round(trade_ratio,5),
                      "not_independent_OOS":True}
    return result


def study(root=INPUT):
    bars,source=read_verified(root,min_sessions=252)
    flags=risk_flags(bars,full_week_endpoints(bars))
    cases={}
    for name,parameters in CANDIDATES.items():
        baseline=run_case(bars,flags,parameters)
        carry={str(x):run_case(bars,flags,parameters,borrow=x)
               for x in BORROW_STRESS if x!=5.}
        fees={str(x):run_case(bars,flags,parameters,trade_bps=x)
              for x in TRADE_STRESS if x!=3.6}
        execution={str(x):run_case(bars,flags,parameters,lag=x)
                   for x in LAG_STRESS if x!=0}
        cases[name]={"parameters":{"fast_rule":parameters[0],
                                   "cap":parameters[1],"hold_weeks":parameters[2]},
                     "reference":baseline,"borrow_stress":carry,
                     "trade_stress":fees,"one_week_late_guard":execution}
    gates=pass_gates(cases)
    screened=[name for name,gate in gates.items()
              if gate["passed_all_historical_gates"]]
    # Only research WATCHLIST; no locked model, no trading.
    # Tie-break is explicitly after the historical screening and subject to bias.
    screened.sort(key=lambda n:(
        -cases[n]["reference"]["full"]["calmar"],n))
    return {"schema":VERSION,"status":"PASS_GOVERNANCE_RESEARCH_ONLY",
        "source":source,"weekly_topup_target":TARGET,
        "reference":"REFERENCE_MA200_20","compared_candidates":list(CANDIDATES),
        "cases":cases,"relative_gates":gates,
        "historical_research_shortlist":screened,
        "historical_research_front_runner_NOT_CHAMPION":screened[0] if screened else None,
        "dynamic_risk_limits_added":False,"no_daily_symmetric_rebalancing":True,
        "PIT_MACRO_VIX_CREDIT_VERIFIED":CREDIT_SIGNAL_USED,
        "seen_historical_folds_only":True,
        "economic_performance_verified":False,"alpha_claim_allowed":False,
        "champion_promoted":False,"production_rules_changed":False,
        "automatic_orders_enabled":False,
        "limitations":["SQQQ cash distributions short liabilities excluded (price-only).",
                       "Borrow availability, recall, margin and rebate not verified.",
                       "All historical folds already seen; candidates are retrospective.",
                       "One-week delayed guard models stale timing, not slippage.",
                       "Winning this predeclared screen does not meet economic or unseen-data gates."]}


def markdown(result):
    fmt=lambda v:"NA" if v is None else f"{v*100:.2f}%"
    lines=["# SQQQ v1.5｜研究冠军候选治理：稳健性与成本压力","",
           "**结论在研究层面，不是生产冠军；原60%周度非对称补空逻辑完全保留。**","",
           "## 同成本主情景（5%年假设借券，3.6bp单边）","",
           "| 候选 | CAGR代理 | MDD | Calmar | 年波动率 | 风控买回次数 | 研究门禁 |",
           "|---|---:|---:|---:|---:|---:|---|"]
    for key,case in result["cases"].items():
        r=case["reference"]
        x=r["full"]
        gate=result["relative_gates"].get(key)
        approved="参考基线" if gate is None else ("研究筛选通过" if gate["passed_all_historical_gates"] else "未通过")
        lines.append(f"| {key} | {fmt(x['cagr'])} | {fmt(x['mdd'])} | "
                     f"{x['calmar']:.3f} | {fmt(x['realized_vol_annual'])} | "
                     f"{r['guard_reductions']} | {approved} |")
    lines+=["","## 成本及执行延迟压力","",
            "| 候选 | 借券0%时Calmar | 借券10%时Calmar | 单边15bp Calmar | 单边30bp Calmar | 风控滞后一周MDD |",
            "|---|---:|---:|---:|---:|---:|"]
    for key,case in result["cases"].items():
        lines.append(f"| {key} | "
             f"{case['borrow_stress']['0.0']['full']['calmar']:.3f} | "
             f"{case['borrow_stress']['10.0']['full']['calmar']:.3f} | "
             f"{case['trade_stress']['15.0']['full']['calmar']:.3f} | "
             f"{case['trade_stress']['30.0']['full']['calmar']:.3f} | "
             f"{fmt(case['one_week_late_guard']['1']['full']['mdd'])} |")
    lines+=["","## 研究候选准入（所有门槛同时满足）","",
            "- 历史全样本MDD优于原年线策略≥7个百分点，Calmar优于≥0.10，CAGR不能低超过2个百分点，净值不归零。",
            "- 防守买回次数≤原参考1.4倍；2024—2026测试Calmar不能差超过0.05，2022—2023测试MDD不能差超过2个百分点。",
            "- 这些门槛只是**已观察历史的筛选规则**，不能作为真正盲测或Alpha证明。",
            "- 不引入强制保证金仓位上限或固定止损；QQQ风控仅在完整周线收盘后、下一开盘执行。",""]
    for name,g in result["relative_gates"].items():
        failed=[k for k,valid in g["tests"].items() if not valid]
        lines.append(f"- {name}: {'PASS' if not failed else 'FAIL'}；未通过项：{', '.join(failed) if failed else '无'}")
    lines+=["","**历史研究领先候选（不是实盘冠军）**："
            +str(result["historical_research_front_runner_NOT_CHAMPION"]), "",
            "## 严格阻断与下一验证","",
            "- 价格回测没有计入SQQQ分配款应付，真实借券费、可借数量、融券召回均无审计证据。",
            "- 未见样本外、新增宏观发布时点（VIX、信用利差、美债利率等）尚未通过完整审计。",
            "- champion_promoted=false; production_rules_changed=false; automatic_orders_enabled=false。",""]
    return "\n".join(lines)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input-dir",type=Path,default=INPUT)
    args=ap.parse_args()
    path=args.input_dir/"sqqq_v15_candidate_governance.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    try:
        report=study(args.input_dir)
        path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        (args.input_dir/"sqqq_v15_candidate_governance.md").write_text(
            markdown(report),encoding="utf8")
        print(json.dumps({"status":report["status"],
            "candidate":report["historical_research_front_runner_NOT_CHAMPION"],
            "orders":False,"champion":False},ensure_ascii=False))
    except Exception as e:
        path.write_text(json.dumps({"status":"BLOCKED","reason":str(e),
            "orders":False,"champion":False})+"\n",encoding="utf8")
        raise


if __name__=="__main__":
    main()
