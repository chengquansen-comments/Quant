#!/usr/bin/env python3
"""SQQQ v1.2: weekly asymmetric refill target search + QQQ 200d risk guards.

Reuse the SAME original weekly SOXS-v1.9-style simulate() engine.
Chronological folds are retrospective pseudo-OOS, never independent untouched OOS.
"""
import argparse
from collections import Counter
import datetime as dt
import json
import math
from pathlib import Path
import statistics

from sqqq_research import INPUT, read_verified, metric_summary
from sqqq_v12_weekly import (REFERENCE_TARGET, FEE_BPS, RESTORE_SLIPPAGE_BPS,
                             full_week_endpoints, simulate, drawdown_episodes)

VERSION="SQQQ_v12_v1.2_target_risk_20261013"
TARGETS=(.25,.30,.35,.40,.45,.50,.55,.60,.625,.65,.70,.75,.80,.90,.95,1.0)
GUARDS=("NONE","QQQ_MA200_FLAT","QQQ_MA200_DEFENSIVE20",
        "QQQ_MA200_CONFIRM2_FLAT","QQQ_MA200_HYSTERESIS1_FLAT",
        "QQQ_MA200_MOM60_FLAT")
BORROW_PCT=5.0
FOLDS=(("covid_2020_2021","2016-01-04","2019-12-31","2020-01-01","2021-12-31"),
       ("bear_2022_2023","2016-01-04","2021-12-31","2022-01-01","2023-12-31"),
       ("recent_2024_2026","2016-01-04","2023-12-31","2024-01-01","2026-12-31"))
CRISES=(("COVID_2020","2020-02-03","2020-06-30"),
        ("BEAR_2022","2022-01-03","2022-12-30"),
        ("RISK_2025","2025-01-02","2025-12-31"))


def build_guard_schedules(bars):
    """Only QQQ data available at completed NYSE week close."""
    prices=[x["QQQ_close"] for x in bars]
    schedules={g:{} for g in GUARDS}
    below=above=0
    confirm=hysteresis=False
    for index in sorted(full_week_endpoints(bars)):
        day=bars[index]["date"].isoformat()
        if index<199:
            for mode in GUARDS:
                schedules[mode][day]={"cap":None,"label":"WARMUP_NO_FILTER",
                                      "known_at_close":day}
            continue
        ma200=statistics.fmean(prices[index-199:index+1])
        dist=prices[index]/ma200-1
        neg=dist<0
        below=below+1 if neg else 0
        above=above+1 if not neg else 0
        if below>=2: confirm=True
        if above>=2: confirm=False
        if dist<-.01: hysteresis=True
        elif dist>.01: hysteresis=False
        mom60=prices[index]/prices[index-60]-1
        caps={"NONE":None,
              "QQQ_MA200_FLAT":0.0 if neg else None,
              "QQQ_MA200_DEFENSIVE20":.20 if neg else None,
              "QQQ_MA200_CONFIRM2_FLAT":0.0 if confirm else None,
              "QQQ_MA200_HYSTERESIS1_FLAT":0.0 if hysteresis else None,
              "QQQ_MA200_MOM60_FLAT":0.0 if neg and mom60<0 else None}
        for mode in GUARDS:
            schedules[mode][day]={"cap":caps[mode],
                "label":mode if caps[mode] is not None else "NONE",
                "known_at_close":day,"QQQ_close":prices[index],
                "ma200":round(ma200,8),"distance":round(dist,8),"mom60":round(mom60,8)}
    return schedules


def cut(path,start,end):
    a,b=dt.date.fromisoformat(start),dt.date.fromisoformat(end)
    rows=[(d,e) for d,e in path if a<=d<=b]
    if len(rows)<20 or rows[0][1]<=0:return None
    return [(d,e/rows[0][1]) for d,e in rows]


def metrics(path,start,end):
    sub=cut(path,start,end)
    return metric_summary(sub) if sub else None


def research_score(x):
    if x is None or x["terminal_wealth"]<=0 or x["calmar"] is None:
        return None
    return round(x["calmar"]+.20*x["cagr"]+.35*x["cdar95"]-.10*abs(x["mdd"]),8)


def crisis_attribution(path,exposures,bars,weekly,guard_schedule):
    index={x["date"]:i for i,x in enumerate(bars)}
    by_exposure=dict(exposures)
    by_week={dt.date.fromisoformat(x["week_close"]):x for x in weekly}
    out=[]
    for name,start,end in CRISES:
        observed=cut(path,start,end)
        if observed is None:
            out.append({"period":name,"status":"BLOCKED_NO_SURVIVING_EQUITY"});continue
        best=observed[0][1]
        best_day=observed[0][0]
        trough=peak=best_day
        depth=0.0
        for day,equity in observed:
            dd=equity/best-1
            if dd<depth:
                depth=dd;peak=best_day;trough=day
            if equity>best:
                best=equity;best_day=day
        p=bars[index[peak]]
        t=bars[index[trough]]
        prior20=bars[max(0,index[peak]-20)]
        prev=[d for d in by_week if d<peak]
        prevweek=by_week[max(prev)] if prev else None
        signals=[dt.date.fromisoformat(d) for d,feature in guard_schedule.items()
                 if feature["cap"] is not None and
                 peak-dt.timedelta(days=45)<=dt.date.fromisoformat(d)<=trough]
        early=[d for d in signals if d<peak]
        signal=min(early) if early else min(signals) if signals else None
        out.append({"period":name,"status":"RETROSPECTIVE",
            "peak":peak.isoformat(),"trough":trough.isoformat(),
            "drawdown":round(depth,8),"peak_to_trough_sessions":index[trough]-index[peak],
            "QQQ_open_change":round(t["QQQ"]/p["QQQ"]-1,8),
            "SQQQ_open_change":round(t["SQQQ"]/p["SQQQ"]-1,8),
            "QQQ_prior20_momentum":round(p["QQQ_close"]/prior20["QQQ_close"]-1,8),
            "short_exposure_at_peak":round(by_exposure[peak],8)
                if by_exposure.get(peak) is not None else None,
            "short_exposure_at_trough":round(by_exposure[trough],8)
                if by_exposure.get(trough) is not None else None,
            "last_complete_week_before_peak":prevweek["week_close"] if prevweek else None,
            "risk_at_prior_week":prevweek["risk"] if prevweek else None,
            "guard_at_prior_week":prevweek.get("guard") if prevweek else None,
            "nearby_guard_signal":signal.isoformat() if signal else None,
            "guard_lead_calendar_days":(peak-signal).days if signal else None,
            "guard_before_peak":bool(early)})
    return out


def evaluate(bars,schedules,target,mode,borrow=BORROW_PCT,trend_risk=True):
    path,audit,ledger,weekly,exposures=simulate(
        bars,target=target,borrow_pct=borrow,trend_risk=trend_risk,
        trade_bps=FEE_BPS,restore_slip_bps=RESTORE_SLIPPAGE_BPS,
        guard_schedule=schedules[mode] if mode!="NONE" else None)
    counts=Counter(row["action"] for row in ledger)
    return {"candidate_id":mode+"__target_"+str(target).replace(".","p"),
            "target":target,"risk_policy":mode,"borrow_assumed_pct":borrow,
            "trend_risk_v19":trend_risk,
            "full_sample":metric_summary(path),"accounting":audit,
            "turnover":dict(counts),
            "folds":{name:{"train":metrics(path,t0,t1),"test":metrics(path,s0,s1)}
                     for name,t0,t1,s0,s1 in FOLDS},
            "crisis":crisis_attribution(path,exposures,bars,weekly,schedules[mode]),
            "worst_drawdown_episodes":drawdown_episodes(path,5)}


def train_only_fold_selection(results, max_train_drawdown=1.0):
    """Training-only eligible set. Risk budgets filter SEARCH, never trading caps."""
    if not 0 < max_train_drawdown <= 1:
        raise ValueError('INVALID_TRAIN_DRAWDOWN_BUDGET')
    baselines={x["target"]:x for x in results if x["risk_policy"]=="NONE"}
    out=[]
    for name,t0,t1,s0,s1 in FOLDS:
        scored=[(research_score(x["folds"][name]["train"]),x["candidate_id"],x)
                for x in results
                if (x["folds"][name]["train"] is not None and
                    x["folds"][name]["train"]["mdd"] >= -max_train_drawdown)]
        ranked=sorted((p for p in scored if p[0] is not None),key=lambda v:(-v[0],v[1]))
        if not ranked:
            out.append({"fold":name,"status":"BLOCKED_NO_TRAIN_SURVIVORS"});continue
        val,_,winner=ranked[0]
        test=winner["folds"][name]["test"]
        vol=winner["folds"][name]["train"]["realized_vol_annual"]
        match=min(baselines.values(),key=lambda x:(
            abs(x["folds"][name]["train"]["realized_vol_annual"]-vol)
            if x["folds"][name]["train"]["realized_vol_annual"] is not None
            else math.inf,x["target"]))
        comparisons={}
        for label,other in (("train_rms_nearest_no_guard",match),
                            ("same_target_no_guard",baselines[winner["target"]]),
                            ("historical_625_reference",baselines[REFERENCE_TARGET])):
            other_test=other["folds"][name]["test"]
            diffs=None if test is None or other_test is None else {
                key:round(test[key]-other_test[key],8)
                if test[key] is not None and other_test[key] is not None
                else None for key in ("cagr","mdd","calmar","cdar95","realized_vol_annual")}
            comparisons[label]={"candidate":other["candidate_id"],
               "train_vol":other["folds"][name]["train"]["realized_vol_annual"],
               "test":other_test,"test_delta_winner_minus_comparison":diffs}
        out.append({"fold":name,"status":"RETROSPECTIVE_PSEUDO_OOS",
                    "train_start":t0,"train_end":t1,"test_start":s0,"test_end":s1,
                    "chosen_by_train_only":winner["candidate_id"],
                    "train_drawdown_budget":max_train_drawdown,
                    "chosen_train_score":val,
                    "chosen_train":winner["folds"][name]["train"],
                    "chosen_test":test,"comparisons":comparisons,
                    "eligible_candidates":len(ranked),
                    "objective":"Calmar+.20*CAGR+.35*CDaR95-.10*abs(MDD)"})
    return out


def retrospective_stability(results):
    # Diagnostics use *seen* pseudo-test folds: NEVER a champion-selection route.
    out=[]
    for row in results:
        ss=[research_score(row["folds"][fold[0]]["test"]) for fold in FOLDS]
        if None in ss:continue
        out.append({"candidate_id":row["candidate_id"],"target":row["target"],
                    "risk_policy":row["risk_policy"],
                    "fold_scores":ss,"worst_fold_score":min(ss),
                    "mean_fold_score":round(statistics.fmean(ss),8)})
    return sorted(out,key=lambda x:(-x["worst_fold_score"],
                                    -x["mean_fold_score"],x["candidate_id"]))


def study(root=INPUT):
    bars,source=read_verified(root,min_sessions=252)
    schedules=build_guard_schedules(bars)
    matrix=[evaluate(bars,schedules,target,mode) for mode in GUARDS for target in TARGETS]
    ablations=[evaluate(bars,schedules,target,mode,trend_risk=False)
               for target in (.35,.50,REFERENCE_TARGET,.75)
               for mode in ("NONE","QQQ_MA200_CONFIRM2_FLAT")]
    stress=[evaluate(bars,schedules,target,mode,borrow=borrow)
            for mode,target in (("NONE",REFERENCE_TARGET),
                ("QQQ_MA200_CONFIRM2_FLAT",.35),
                ("QQQ_MA200_HYSTERESIS1_FLAT",.50))
            for borrow in (0.0,10.0)]
    return {"schema":VERSION,"status":"PASS_RETROSPECTIVE_RESEARCH_ONLY",
        "source":source,"freeze_62p5":False,
        "historical_625_only_reference":REFERENCE_TARGET,
        "candidate_targets":list(TARGETS),"candidate_guards":list(GUARDS),
        "candidate_grid_count":len(matrix),"matrix":matrix,
        "trend_risk_ablation":ablations,
        "borrow_cost_sensitivity_0_10_pct":stress,
        "retrospective_fold_selection":train_only_fold_selection(matrix),
        "train_only_drawdown_budget_sensitivity":{
            str(int(maxdd*100))+"pct":train_only_fold_selection(matrix,maxdd)
            for maxdd in (.50,.65,.80)},
        "retrospective_seen_test_ranking_NOT_CHAMPION":retrospective_stability(matrix),
        "ruined_scenarios_count":sum(bool(x["accounting"]["ruin"]) for x in matrix),
        "reference_625_no_guard":next(x for x in matrix if
            x["target"]==REFERENCE_TARGET and x["risk_policy"]=="NONE"),
        "strategy_invariants":{"weekly_asymmetric_refill_only":True,
           "do_not_cover_rising_price_solely_due_to_over_target":True,
           "SOXS_v19_risk_reduction_and_delayed_restore":True,
           "completed_week_close_next_open_fixed_share_orders":True},
        "cost_assumptions":{"one_side_trade_bps":FEE_BPS,
             "restore_extra_slippage_bps":RESTORE_SLIPPAGE_BPS,
             "borrow_annual_pct_main":BORROW_PCT},
        "macro_status":{"VIX":"NOT_USED_NO_VINTAGE",
                        "Treasury_yields":"NOT_USED_NO_VINTAGE",
                        "credit_spreads":"NOT_USED_NO_VINTAGE"},
        "limitations":["Split-adjusted SIP price proxy excludes SQQQ cash distributions owed by shorts.",
                       "Borrow rates, recalls, cash financing and margin are not verified.",
                       "All chronological folds have been historically inspected: retrospective pseudo-OOS.",
                       "Weekly QQQ MA200 signal can materially lag the earliest crash days.",
                       "Refill targets are NOT actual short exposure upper limits."],
        "economic_performance_verified":False,"alpha_claim_allowed":False,
        "champion_promoted":False,"automatic_orders_enabled":False}


def markdown(result):
    cells={(r["risk_policy"],r["target"]):r for r in result["matrix"]}
    pct=lambda x:"NA" if x is None else f"{x*100:.2f}%"
    lines=["# SQQQ v1.2｜周度非对称补空与风险过滤联合研究","",
      "**历史价格代理，不代表可实现交易回报，也不证明独立Alpha。**","",
      "- 62.5%不锁定：研究目标25%-100%；周线收盘发信号、下个交易日开盘成交。",
      "- 非风险时只在低于目标后补空；SQQQ上涨超目标不会自动回补；保留原SOXS v1.9 Trend-Risk和延后恢复。",
      "- 仅QQQ完成周线的200日均线/动量用于新增风险覆盖，VIX/利率/信用没有通过PIT校验，未纳入。",
      "- 单边交易3.6bp；恢复额外25bp；固定借券年费5%仅研究假设。","",
      "## 静态参数 × QQQ过滤联合结果（2016—2026）","",
      "| QQQ过滤 | 补空目标 | CAGR代理 | MDD | Calmar | 最高实际空头敞口/净值 |",
      "|---|---:|---:|---:|---:|---:|"]
    for mode in ("NONE","QQQ_MA200_FLAT","QQQ_MA200_DEFENSIVE20",
                 "QQQ_MA200_CONFIRM2_FLAT","QQQ_MA200_HYSTERESIS1_FLAT"):
        for target in (.25,.35,.40,.50,.60,.625,.75,.90,1.0):
            row=cells[(mode,target)]
            full=row["full_sample"]
            lines.append(f"| {mode} | {target*100:g}% | {pct(full['cagr'])} | "
                f"{pct(full['mdd'])} | {full['calmar']} | "
                f"{row['accounting']['max_actual_short_exposure']:.2f}x |")
    lines+=["","## 三次历史回撤起点（原62.5%无QQQ过滤）","",
       "| 历史压力 | 峰值日 | 谷底日 | 期间回撤 | 谷底实际空头敞口/权益 |",
       "|---|---|---|---:|---:|"]
    for c in result["reference_625_no_guard"]["crisis"]:
        lines.append(f"| {c['period']} | {c.get('peak')} | {c.get('trough')} | "
                     f"{pct(c.get('drawdown'))} | {c.get('short_exposure_at_trough')}x |")
    lines+=["","## 逐次训练选择与回顾性时间切片检验","",
            "| 测试段 | 训练期选择的参数 | 测试CAGR | 测试MDD | 相对训练期RMS匹配基线的Calmar差额 |",
            "|---|---|---:|---:|---:|"]
    for f in result["retrospective_fold_selection"]:
        if f["status"]!="RETROSPECTIVE_PSEUDO_OOS":continue
        obs=f["chosen_test"]
        delta=f["comparisons"]["train_rms_nearest_no_guard"]["test_delta_winner_minus_comparison"]
        lines.append(f"| {f['fold']} | {f['chosen_by_train_only']} | "
                     f"{pct(obs['cagr']) if obs is not None else 'BANKRUPT/NO_VALID_SEGMENT'} | "
                     f"{pct(obs['mdd']) if obs is not None else 'NA'} | "
                     f"{delta['calmar'] if delta else 'NA'} |")
    lines+=["","对高仓位方案，训练期高收益可能在2022测试期面临权益归零；不能用全样本最高CAGR挑冠军。",
            "按时间切片的测试仍属于以前见过的数据，不是独立封存的未来样本。","",
            "## 借券成本压力（仍不含历史分配款）","",
            "| 候选 | 借券年费假设 | CAGR代理 | MDD |","|---|---:|---:|---:|"]
    for r in result["borrow_cost_sensitivity_0_10_pct"]:
        m=r["full_sample"]
        lines.append(f"| {r['candidate_id']} | {r['borrow_assumed_pct']:.0f}% | "
                     f"{pct(m['cagr'])} | {pct(m['mdd'])} |")
    lines+=["","## 风控研究门禁","",
            "- 200日均线是完成周线才能确认的过滤信号，有可能发生在回撤开始以后；不能声称提前预知。",
            "- SOXS v1.9参数移植到SQQQ不等于SQQQ已经找到Alpha；测试含回顾性挑参和样本选择偏差。",
            "- 用户要求本轮不补现金分配模块，但所有收益必须继续标记SQQQ分配款负债缺失。",
            "- economic_performance_verified=false; alpha_claim_allowed=false; champion_promoted=false; automatic_orders_enabled=false.",""]
    return "\n".join(lines)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input-dir",type=Path,default=INPUT)
    args=ap.parse_args()
    out=args.input_dir/"sqqq_v12_target_risk_research.json"
    out.parent.mkdir(parents=True,exist_ok=True)
    try:
        report=study(args.input_dir)
        out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (args.input_dir/"sqqq_v12_target_risk_research.md").write_text(
            markdown(report),encoding="utf-8")
        print(json.dumps({"status":report["status"],"cases":len(report["matrix"]),
            "champion":False,"orders":False},ensure_ascii=False),flush=True)
    except Exception as error:
        out.write_text(json.dumps({"status":"BLOCKED","error_type":type(error).__name__,
            "error":str(error),"automatic_orders_enabled":False})+"\n",encoding="utf-8")
        raise


if __name__=="__main__":main()
