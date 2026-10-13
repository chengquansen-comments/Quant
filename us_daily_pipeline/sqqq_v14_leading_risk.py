#!/usr/bin/env python3
"""SQQQ v1.4: PREDECLARED earlier-than-MA200 QQQ risk signals, 60% weekly top-up.

Uses only completed NYSE weekly closes and historic QQQ closes, then executes at
the *next* market session open with original SOXS v1.9 risk/restore engine.
Returns are SPLIT-ADJUSTED PRICE ONLY, not dividends/borrow verified economics.
All historical OOS segments have been seen; no production champion promotion.
"""
import argparse
import datetime as dt
import json
import math
from pathlib import Path
import statistics

from sqqq_research import INPUT, read_verified, metric_summary
from sqqq_v12_weekly import simulate, full_week_endpoints
from sqqq_v12_optimize import FOLDS, CRISES, metrics, crisis_attribution, research_score

SCHEMA = "SQQQ_60pct_predeclared_fast_defense_v1.4"
TARGET = 0.60
BORROW = 5.0
DEFENSES = (0.20, 0.30)
HOLDS = (0, 2)  # Extra *completed* no-fast-risk weeks before guard release.
FAST_RULES = (
    "MA50", "MA100", "D20_04", "D20_06",
    "W01_03", "W01_05", "W02_06", "W02_08",
    "VOL20_30", "VOL20_40", "MA50_OR_W01_03",
    "D20_04_OR_W01_03", "MA50_AND_W01_03",
)
MAX_TRAIN_MDD = (0.50, 0.65, 0.80)
# No market-derived picks after inspecting 2020: all choices registered here.
CRASH_WINDOWS = (
    ("COVID_2020", "2020-02-03", "2020-06-30"),
    ("BEAR_2022", "2022-01-03", "2022-12-30"),
    ("RISK_2025", "2025-01-02", "2025-12-31"),
)


def risk_flags(q, full_week_indices):
    """Return weekly QQQ risks: all measurements <= same completed week close.

    200-day warmup is enforced consistently for every variant, to avoid
    artificial early-series advantages to fast filters.
    """
    result = {}
    last_week_close = []
    for i in sorted(full_week_indices):
        day = q[i]["date"].isoformat()
        if i < 199:
            result[day] = {"ready": False, "yearline": False, "fast": {}}
            continue
        close = q[i]["QQQ_close"]
        closes = [x["QQQ_close"] for x in q]
        ma200 = statistics.fmean(closes[i-199:i+1])
        ma100 = statistics.fmean(closes[i-99:i+1])
        ma50 = statistics.fmean(closes[i-49:i+1])
        d20 = close / max(closes[i-19:i+1]) - 1
        last_week_close.append(close)
        w1 = close / last_week_close[-2] - 1 if len(last_week_close) >= 2 else 0.0
        w2 = close / last_week_close[-3] - 1 if len(last_week_close) >= 3 else 0.0
        returns = [closes[j] / closes[j-1] - 1 for j in range(i-19, i+1)]
        vol20 = statistics.stdev(returns) * math.sqrt(252)
        fl = {
            "MA50": close < ma50,
            "MA100": close < ma100,
            "D20_04": d20 <= -0.04,
            "D20_06": d20 <= -0.06,
            "W01_03": w1 <= -0.03,
            "W01_05": w1 <= -0.05,
            "W02_06": w2 <= -0.06,
            "W02_08": w2 <= -0.08,
            "VOL20_30": vol20 >= 0.30,
            "VOL20_40": vol20 >= 0.40,
        }
        fl["MA50_OR_W01_03"] = fl["MA50"] or fl["W01_03"]
        fl["D20_04_OR_W01_03"] = fl["D20_04"] or fl["W01_03"]
        fl["MA50_AND_W01_03"] = fl["MA50"] and fl["W01_03"]
        result[day] = {"ready":True,"yearline":close < ma200,
            "fast":fl, "ma200":round(ma200,8),
            "qqq_week_close":close, "weekly_return":round(w1,8),
            "twoweek_return":round(w2,8), "drawdown_20d":round(d20,8),
            "volatility20_annual":round(vol20,8)}
    return result


def make_schedule(flags, fast_rule, cap, hold):
    if not (0 <= cap <= TARGET and isinstance(hold,int) and hold >= 0):
        raise ValueError("INVALID_DEFENSE_SETTINGS")
    if fast_rule is not None and fast_rule not in FAST_RULES:
        raise ValueError("INVALID_FAST_RULE")
    output = {}
    last_trigger_week = -10000
    weeks = sorted(flags)
    for wi, day in enumerate(weeks):
        ft = flags[day]
        fast_now = ft["ready"] and bool(ft["fast"].get(fast_rule,False))
        year_now = ft["ready"] and ft["yearline"]
        active = fast_now or year_now
        if active:
            last_trigger_week = wi
        cooldown = (not active and wi - last_trigger_week <= hold)
        on = active or cooldown
        output[day] = {"cap":cap if on else None,
            "label":("MA200_OR_" + (fast_rule or "NONE")) if on else "NONE",
            "known_at_close":day,
            "fast_risk":fast_now, "ma200_risk":year_now,
            "hold_weeks":hold, "trigger":active, "cooldown":cooldown}
    return output


def key(fast, cap, hold):
    return f"MA200_OR_{fast or 'NONE'}__CAP{int(cap*100)}__HOLD{hold}"


def cut(path, a, b):
    first,last = dt.date.fromisoformat(a),dt.date.fromisoformat(b)
    subset=[(d,v) for d,v in path if first<=d<=last]
    if len(subset)<10 or subset[0][1]<=0:return None
    return [(d,v/subset[0][1]) for d,v in subset]


def evaluate(bars, flags, fast, cap, hold, borrow=BORROW):
    schedule = make_schedule(flags,fast,cap,hold)
    path,audit,trades,weeks,exposure=simulate(
        bars, target=TARGET, borrow_pct=borrow, guard_schedule=schedule)
    stat=metric_summary(path)
    fold={name:{"train":metrics(path,tr0,tr1),
                "test":metrics(path,te0,te1)}
          for name,tr0,tr1,te0,te1 in FOLDS}
    crises=crisis_attribution(path,exposure,bars,weeks,schedule)
    return {"id":key(fast,cap,hold),"fast":fast,"cap":cap,"hold_weeks":hold,
        "borrow_assumption_annual_pct":borrow,
        "full":stat,"audit":audit,"folds":fold,"crisis":crises,
        "guard_active_weeks":sum(1 for value in schedule.values() if value["cap"] is not None),
        "guard_reductions":audit["guard_reductions"],
        "trade_count":len(trades)}


def clean_baseline(bars):
    path,audit,_,weeks,exposure=simulate(bars,target=TARGET,borrow_pct=BORROW)
    return {"full":metric_summary(path),"audit":audit,
        "folds":{name:{"train":metrics(path,tr0,tr1),
                       "test":metrics(path,te0,te1)}
            for name,tr0,tr1,te0,te1 in FOLDS},
        "crisis":crisis_attribution(path,exposure,bars,weeks,{})}


def admissible(train, max_drawdown):
    return (train is not None and train["terminal_wealth"]>0 and
            train["mdd"] >= -max_drawdown and research_score(train) is not None)


def fold_selections(rows, reference, budget):
    """Chronological TRAIN ranking, comparison to *predeclared* MA200+20%."""
    out=[]
    for name,tr0,tr1,te0,te1 in FOLDS:
        allowed=[x for x in rows if admissible(x["folds"][name]["train"],budget)]
        allowed.sort(key=lambda x:(
            -research_score(x["folds"][name]["train"]), x["id"]))
        if not allowed:
            out.append({"fold":name,"budget":budget,"status":"NO_ELIGIBLE_TRAIN"});continue
        selected=allowed[0]
        chosen=selected["folds"][name]["test"]
        base=reference["folds"][name]["test"]
        deltas=(None if chosen is None or base is None else {
            k:round(chosen[k]-base[k],8) if chosen[k] is not None and base[k] is not None
            else None for k in ("cagr","mdd","calmar","cdar95")})
        out.append({"fold":name,"status":"RETROSPECTIVE_PSEUDO_OOS",
            "budget":budget,"train_start":tr0,"train_end":tr1,
            "test_start":te0,"test_end":te1,
            "selected_using_train_only":selected["id"],
            "train_score":research_score(selected["folds"][name]["train"]),
            "test":chosen,"baseline_ma200_20_test":base,
            "test_deltas":deltas,"eligible":len(allowed),
            "test_ruin_or_invalid":chosen is None or chosen["terminal_wealth"]<=0})
    return out


def crisis_shortlist(rows):
    """Retrospective Pareto table, never a deployable champion selector."""
    out=[]
    for x in rows:
        crises={c["period"]:c for c in x["crisis"]}
        if any(c.get("status") != "RETROSPECTIVE" for c in crises.values()):
            continue
        out.append({"id":x["id"],"cagr":x["full"]["cagr"],
            "mdd":x["full"]["mdd"],"calmar":x["full"]["calmar"],
            "crisis_max":max(abs(c["drawdown"]) for c in crises.values()),
            "covid_mdd":crises["COVID_2020"]["drawdown"],
            "bear2022_mdd":crises["BEAR_2022"]["drawdown"],
            "risk2025_mdd":crises["RISK_2025"]["drawdown"],
            "weeks_active":x["guard_active_weeks"],
            "guard_reductions":x["guard_reductions"]})
    return sorted(out,key=lambda x:(-x["calmar"], x["crisis_max"], x["id"]))


def study(root=INPUT):
    bars,source=read_verified(root,min_sessions=252)
    flags=risk_flags(bars,full_week_endpoints(bars))
    matrix=[evaluate(bars,flags,fast,cap,hold)
            for fast in (None,)+FAST_RULES for cap in DEFENSES for hold in HOLDS]
    reference=next(x for x in matrix if x["fast"] is None and
                   x["cap"]==0.20 and x["hold_weeks"]==0)
    raw=clean_baseline(bars)
    folds={str(round(d*100)):fold_selections(matrix,reference,d)
            for d in MAX_TRAIN_MDD}
    stress=[evaluate(bars,flags,fast,cap,hold,borrow=b)
            for fast,cap,hold in (
                (None,.20,0),("MA50",.20,0),("D20_04",.20,2),
                ("W01_03",.30,2))
            for b in (0.,10.)]
    return {"schema":SCHEMA,"status":"PASS_RESEARCH_ONLY",
        "source":source,"weekly_topup_target":TARGET,
        "candidate_families":list(FAST_RULES),
        "candidate_defensive_caps":list(DEFENSES),
        "candidate_holds":list(HOLDS),
        "historical_reference_60_no_QQQ":raw,
        "historical_reference_60_MA200_20":reference,
        "matrix":matrix,"retrospective_risk_ranking_NOT_CHAMPION":crisis_shortlist(matrix),
        "train_only_selection_by_drawdown_budget":folds,
        "borrow_sensitivity":stress,
        "latest_completed_week_flags":flags[max(flags)],
        "all_historical_samples_previously_observed":True,
        "QQQ_signals_known_at_complete_week_close":True,
        "execution_next_session_open":True,
        "original_weekly_asymmetric_refill_and_SOXS_v19_risk_preserved":True,
        "economic_performance_verified":False,
        "alpha_claim_allowed":False,"champion_promoted":False,
        "automatic_orders_enabled":False,
        "limitations":["Split-only price returns omit SQQQ distributions payable by short sellers.",
                       "Hypothetical borrow cost, no recalls, locate or margin.",
                       "Historical folds already seen; no independent prospective blind OOS.",
                       "Close-confirmed weekly price guards cannot anticipate the first intraday crash.",
                       "Fast filters and hold were researched as predeclared fixed grid; retrospective best is not live champion."]}


def write_md(r):
    pct=lambda x:"NA" if x is None else f"{x*100:.2f}%"
    lines=["# SQQQ v1.4｜60%周度非对称补空＋QQQ领先风险信号探索","",
           "**全样本为拆股价格代理，非真实经济收益或独立样本外证明。**","",
           "- 不变主干：SOXS v1.9周度非对称补空＋Trend-Risk＋延后一周恢复；目标60%为用户指定的本轮研究基线。",
           "- 13组预设QQQ领先风险条件 × 2档防守仓位20/30% × 2档解除延后0/2周，另有仅MA200对照。",
           "- QQQ完成周末收盘后确认信号，下一完整交易日开盘成交，不引用未来数据。",
           "- 假设借券成本5%年、单边3.6bp、恢复额外25bp；未计现金分配款应付义务。","",
           "## 与原有60% + MA200下方20%对照","",
           "| 参数 | CAGR代理 | 全期MDD | Calmar | 2020事件MDD | 2022事件MDD | 2025事件MDD |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    raw=r["historical_reference_60_no_QQQ"]
    ref=r["historical_reference_60_MA200_20"]
    for item in ({"id":"60%无QQQ风险覆盖","full":raw["full"],"crisis":raw["crisis"]},
                 {"id":"60%+MA200/20%参考","full":ref["full"],"crisis":ref["crisis"]}):
        crises={c["period"]:c for c in item["crisis"]}
        lines.append(f"| {item['id']} | {pct(item['full']['cagr'])} | {pct(item['full']['mdd'])} | {item['full']['calmar']} | "
            f"{pct(crises['COVID_2020'].get('drawdown'))} | {pct(crises['BEAR_2022'].get('drawdown'))} | "
            f"{pct(crises['RISK_2025'].get('drawdown'))} |")
    for ranked in r["retrospective_risk_ranking_NOT_CHAMPION"][:15]:
        lines.append(f"| {ranked['id']} | {pct(ranked['cagr'])} | {pct(ranked['mdd'])} | {ranked['calmar']:.4f} | "
                     f"{pct(ranked['covid_mdd'])} | {pct(ranked['bear2022_mdd'])} | {pct(ranked['risk2025_mdd'])} |")
    lines += ["","## TRAIN-only风险预算：时间分段测试（已观察过的伪OOS）","",
             "| 训练最大回撤准入 | 测试区间 | 训练期所选参数 | 测试CAGR | 测试MDD | 相对60%+MA200/20%的测试Calmar差 |",
             "|---|---|---|---:|---:|---:|"]
    for budget, folds in r["train_only_selection_by_drawdown_budget"].items():
        for fold in folds:
            test=fold.get("test")
            delta=fold.get("test_deltas")
            lines.append(f"| {budget}% | {fold['fold']} | {fold.get('selected_using_train_only','NONE')} | "
              f"{pct(test['cagr']) if test else 'NA'} | {pct(test['mdd']) if test else 'NA'} | "
              f"{delta.get('calmar') if delta else 'NA'} |")
    lines += ["","## 限制与冠军治理","",
        "- 2020年是否提前于重大回撤达到风控条件，必须以完成周收盘信号日验证；不能用日内已跌后的事后判定。",
        "- 训练选择只读训练期间指标，但各段历史均已被此前研究见过，因此无独立盲测证据。",
        "- 策略研究中没有加入现金分配款应付义务，不得宣称回测CAGR为实际利润或可执行交易成本。",
        "- 暂不宣布/启用冠军；保留候选名单，等待独立新增行情与PIT宏观指标验证。",
        "- economic_performance_verified=false; alpha_claim_allowed=false; champion_promoted=false; automatic_orders_enabled=false.",""]
    return "\n".join(lines)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input-dir",type=Path,default=INPUT)
    arg=p.parse_args()
    path=arg.input_dir/"sqqq_v14_leading_risk_research.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    try:
        r=study(arg.input_dir)
        path.write_text(json.dumps(r,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        (arg.input_dir/"sqqq_v14_leading_risk_report.md").write_text(
            write_md(r),encoding="utf8")
        print(json.dumps({"status":r["status"],"candidates":len(r["matrix"]),
                "last":r["source"]["last"],
                "champion":False,"orders":False},ensure_ascii=False))
    except Exception as err:
        path.write_text(json.dumps({"status":"BLOCKED","type":type(err).__name__,
            "error":str(err),"orders":False},ensure_ascii=False,indent=2)+"\n")
        raise


if __name__=="__main__":
    main()
