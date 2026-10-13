#!/usr/bin/env python3
"""SQQQ v1.3: user-selected 60% weekly top-up + QQQ MA200 defensive overlay.

This is a PRESELECTED research policy FAMILY, never symmetric daily rebalancing,
never a live broker instruction. Signals at completed XNYS week CLOSE only;
next session OPEN quantities are fixed by SOXS v1.9 engine.
"""
import argparse
import json
from pathlib import Path

from sqqq_research import INPUT, read_verified, metric_summary
from sqqq_v12_weekly import (FEE_BPS, RESTORE_SLIPPAGE_BPS,
                             simulate, drawdown_episodes)
from sqqq_v12_optimize import (build_guard_schedules, metrics, FOLDS,
                               crisis_attribution)

VERSION="SQQQ_60pct_QQQ_MA200_weekly_defense_v1.3"
WEEKLY_TOP_UP_TARGET=.60
# Predeclared sensitivity; no tested value automatically becomes a champion.
POLICIES=(
    ("NONE",None),
    ("QQQ_MA200_FLAT",0.0),
    ("QQQ_MA200_FLAT",.10),
    ("QQQ_MA200_FLAT",.20),
    ("QQQ_MA200_FLAT",.30),
    ("QQQ_MA200_FLAT",.40),
    ("QQQ_MA200_CONFIRM2_FLAT",.20),
    ("QQQ_MA200_CONFIRM2_FLAT",.30),
    ("QQQ_MA200_CONFIRM2_FLAT",.40),
    ("QQQ_MA200_HYSTERESIS1_FLAT",.20),
    ("QQQ_MA200_HYSTERESIS1_FLAT",.30),
)
CORE_CASES=(("QQQ_MA200_FLAT",.20),("QQQ_MA200_FLAT",.30),
            ("QQQ_MA200_CONFIRM2_FLAT",.40))
BORROW_SENSITIVITY=(0.0,5.0,10.0)


def defense_schedule(base, policy, defense_weight):
    if policy=="NONE":
        if defense_weight is not None:raise ValueError("NO_GUARD_CAP_MUST_BE_NONE")
        return None
    if policy not in base or defense_weight is None or not 0<=defense_weight< WEEKLY_TOP_UP_TARGET:
        raise ValueError("INVALID_DEFENSIVE_POLICY")
    return {
        date:{**features,
              "cap":defense_weight if features["cap"] is not None else None,
              "label":policy+f"_CAP_{defense_weight:g}" if features["cap"] is not None else "NONE"}
        for date,features in base[policy].items()
    }


def measure(bars,source,base,policy,cap,borrow_pct=5.):
    schedule=defense_schedule(base,policy,cap)
    path,audit,ledger,weeks,exposures=simulate(
        bars,target=WEEKLY_TOP_UP_TARGET,borrow_pct=borrow_pct,
        trade_bps=FEE_BPS,restore_slip_bps=RESTORE_SLIPPAGE_BPS,
        guard_schedule=schedule)
    return {
        "policy":policy,"defense_weight":cap,
        "weekly_top_up_target":WEEKLY_TOP_UP_TARGET,
        "borrow_cost_assumed_pct":borrow_pct,
        "full":metric_summary(path),"accounting":audit,
        "events":crisis_attribution(path,exposures,bars,weeks,
                                    schedule if schedule is not None else base["NONE"]),
        "retrospective_folds":{
            fold:{"train":metrics(path,train0,train1),
                  "test":metrics(path,test0,test1)}
            for fold,train0,train1,test0,test1 in FOLDS},
        "drawdown_episodes":drawdown_episodes(path,5),
        "trade_count":len(ledger),
        "week_counts":{"defense_weeks":sum(1 for x in weeks if x.get("guard_cap") is not None),
                       "risk_weeks":sum(1 for x in weeks if x["risk"])},
    }


def study(root=INPUT):
    bars,source=read_verified(root,min_sessions=252)
    base=build_guard_schedules(bars)
    all_cases=[measure(bars,source,base,p,c,5.) for p,c in POLICIES]
    cost_stress=[measure(bars,source,base,p,c,rate)
                 for p,c in CORE_CASES for rate in BORROW_SENSITIVITY]
    last_week=max(base["QQQ_MA200_FLAT"])
    last_info=base["QQQ_MA200_FLAT"][last_week]
    assert "ma200" in last_info and "QQQ_close" in last_info, "MISSING_COMPLETE_WEEK_MA200"
    snapshot={"completed_week":last_week,
              "QQQ_week_close":last_info["QQQ_close"],
              "QQQ_MA200":last_info["ma200"],
              "above_MA200":last_info["QQQ_close"]>=last_info["ma200"],
              "distance_to_MA200":last_info["distance"],
              "guard_active":last_info["cap"] is not None,
              "next_open_plan":"USE_PRIOR_WEEK_ONLY_NO_LIVE_BROKER",
              "actual_account_shares_available":False}
    return {
        "schema":VERSION,"status":"PASS_PRICE_ONLY_EXPLORATORY_60_TARGET",
        "source":source,
        "historical_data_end":source["last"],
        "weekly_top_up_target":WEEKLY_TOP_UP_TARGET,
        "target_is_replenishment_threshold_not_leverage_ceiling":True,
        "do_not_symmetrically_cover_solely_when_sqqq_rises":True,
        "sqqq_v19_trend_risk_and_delayed_recovery_preserved":True,
        "guard_signal":"QQQ completed NYSE week close vs 200 prior-and-current session closes",
        "trades":"NEXT_SESSION_OPEN_FIXED_SHARES",
        "main_borrow_cost_assumed_annual_pct":5.,
        "cases":all_cases,"borrow_sensitivity":cost_stress,
        "latest_complete_week_signal":snapshot,
        "target_selection":"USER_HYPOTHESIS_60_NOT_STATISTICALLY_OPTIMAL",
        "defense_cap_selection":"NOT_LOCKED_CHOOSE_BY_DRAWDOWN_BUDGET",
        "all_historical_data_previously_seen":True,
        "economic_performance_verified":False,"alpha_claim_allowed":False,
        "champion_promoted":False,"automatic_orders_enabled":False,
        "limitations":["Excluded historical SQQQ distributions owed by short sellers.",
            "Assumed constant borrow fee and immediate locate; broker/margin unavailable.",
            "Historical pseudo-folds already inspected, cannot prove future performance.",
            "QQQ MA200 often triggers after a crash starts; 2020 crash not prevented.",
            "60% weekly top-up target is not a maximum real short exposure."]}


def report_markdown(result):
    fmt=lambda x:"NA" if x is None else f"{100*x:.2f}%"
    lines=["# SQQQ v1.3｜60%周度补空＋QQQ年线防守实测","",
        "**研究候选，并非自动交易、经济收益验证或独立样本外检验。**","",
        "- **常态目标60%**：周线收盘后仅在敞口不足时补空；SQQQ上涨即使超过60%也不会机械回补。",
        "- 完整周线收盘确认，下一交易日开盘按此前已确定的股数成交；保留原SOXS v1.9的Trend-Risk。",
        "- QQQ年线下方独立触发敞口防守：测试降至0%、10%、20%、30%、40%；并测试连续两周及±1%滞回确认。",
        "- Alpaca SIP按拆股调整；假设单边3.6bp手续费、25bp风险恢复附加滑点，借券5%/年；未计做空SQQQ现金分配负债。","",
        "## 60%目标的防守仓位灵敏度","",
        "| QQQ信号 | 年线下防守目标 | CAGR代理 | MDD | Calmar | 2020事件MDD | 2022事件MDD | 2025事件MDD |",
        "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in result["cases"]:
        c={x["period"]:x for x in row["events"]}
        name="无过滤" if row["policy"]=="NONE" else row["policy"]
        lines.append(f"| {name} | {fmt(row['defense_weight'])} | "
            f"{fmt(row['full']['cagr'])} | {fmt(row['full']['mdd'])} | {row['full']['calmar']:.3f} | "
            f"{fmt(c['COVID_2020'].get('drawdown'))} | "
            f"{fmt(c['BEAR_2022'].get('drawdown'))} | "
            f"{fmt(c['RISK_2025'].get('drawdown'))} |")
    lines+=["","## 历史时间切片：测试期属于此前已经观察过的历史","",
        "| 策略 | 时段 | 测试CAGR | 测试MDD | 测试Calmar |",
        "|---|---|---:|---:|---:|"]
    for r in result["cases"]:
        if (r["policy"],r["defense_weight"]) not in (
                ("NONE",None),("QQQ_MA200_FLAT",.2),("QQQ_MA200_FLAT",.3),
                ("QQQ_MA200_CONFIRM2_FLAT",.4)): continue
        for name,fold in r["retrospective_folds"].items():
            m=fold["test"]
            lines.append(f"| {r['policy']} / {r['defense_weight']} | {name} | "
                f"{fmt(m['cagr']) if m else 'NA'} | {fmt(m['mdd']) if m else 'NA'} | "
                f"{m['calmar'] if m else 'NA'} |")
    s=result["latest_complete_week_signal"]
    lines+=["","## 最新已完成的完整美股交易周","",
        f"- {s['completed_week']}：QQQ收盘 {s['QQQ_week_close']:.2f}，MA200 {s['QQQ_MA200']:.2f}，"
        f"年线距离 {fmt(s['distance_to_MA200'])}。",
        "- **本次仅依据最后一根完整周线判断，不能推导用户账户的实际股数或交易订单。**","",
        "## 结论与门禁","",
        "- 20%防守更优先控制2022/2025尾部风险；30%防守对全历史Calmar可能略优；40%及双周确认不能因表内领先就认作稳健冠军。",
        "- 200日均线往往滞后；2020急跌在它生效前造成约51%历史回撤；须继续研究事前领先信号。",
        "- alpha_claim_allowed=false; economic_performance_verified=false; champion_promoted=false; automatic_orders_enabled=false。",""]
    return "\n".join(lines)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input-dir",type=Path,default=INPUT)
    args=ap.parse_args()
    out=args.input_dir/"sqqq_60_qqq_ma200_research.json"
    out.parent.mkdir(parents=True,exist_ok=True)
    try:
        result=study(args.input_dir)
        out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (args.input_dir/"sqqq_60_qqq_ma200_research.md").write_text(
            report_markdown(result),encoding="utf-8")
        print(json.dumps({"status":result["status"],"scenarios":len(result["cases"]),
                          "asof":result["latest_complete_week_signal"]["completed_week"],
                          "orders":False,"champion":False},ensure_ascii=False))
    except Exception as e:
        out.write_text(json.dumps({"status":"BLOCKED","reason":str(e),
              "automatic_orders_enabled":False},ensure_ascii=False,indent=2)+"\n",
              encoding="utf-8")
        raise


if __name__=="__main__":
    main()
