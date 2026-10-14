#!/usr/bin/env python3
"""v3 market-index benchmarked stability research. NEVER re-select with holdout.

Historical SPY / QQQ SIP split-adjusted observed 1Day OHLC from Alpaca; QQQ
is a Nasdaq-100 ETF proxy (NOT Nasdaq Composite), SPY an S&P500 ETF proxy.
Same actual observed next-session OPEN and fifth-session CLOSE for index and
signal. Both equal assumed 15bps per side. Matched-direction excess means
long stocks vs long benchmark, short stocks vs short benchmark; SPY/QQQ
long-only relative return is ALSO recorded for opportunity-cost context.
These are event-level observational excess measures, NOT portfolio alpha.
"""
import datetime as dt
import gzip
import hashlib
import json
import math
import os
import pathlib
import statistics
import sys
from collections import defaultdict
from zoneinfo import ZoneInfo

import threshold_walkforward_v1 as wf

ROOT=pathlib.Path(__file__).resolve().parent
VERSION="market_benchmarked_purged_threshold_v3.0"
MARKETS=("SPY","QQQ")
BASE=wf.GRID[0]
MIN_TRAIN_N=100
MIN_VALIDATION_N=50
MIN_HOLDOUT_N=100
MIN_RETENTION=.60
TRAIN_MIN_IMPROVEMENT=.0015
TRAIN_TAIL_ALLOW=.002
VALIDATION_MEAN_ALLOW=.001
VALIDATION_TAIL_ALLOW=.005
MIN_CROSS_WEEK_VALIDATION=1
MIN_CROSS_WEEK_HOLDOUT=2
COST_EXTRA_ROUNDTRIP=.003

def _closed_pairs(study):
    pairs=wf.date_pairs(study["market_session"])
    if (len(pairs)!=60 or pairs[0]["signal"]!=study["signal_range"][0] or
        pairs[-1]["signal"]!=study["signal_range"][1] or
        pairs[0]["exit"]!=study["maturity_range"][0] or
        pairs[-1]["exit"]!=study["maturity_range"][1]):
        raise ValueError("INDEX_GATE: market session/pairs are not anchored in frozen study")
    return pairs

def read_events(folder,study):
    hashes=study.get("source_partition_sha256")
    if not isinstance(hashes,dict) or len(hashes)!=16:
        raise ValueError("INDEX_GATE: require exactly 16 source hashes")
    events=[]
    parts=set()
    for i in range(16):
        name=f"events_{i:02d}.json.gz"
        path=folder/name
        if not path.is_file():raise ValueError("INDEX_GATE: missing "+name)
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=hashes.get(name):
            raise ValueError("INDEX_GATE: source partition SHA mismatch")
        p=json.loads(gzip.decompress(raw))
        if (p.get("partition")!=i or p.get("partitions")!=16 or
            p.get("session")!=study["market_session"] or
            p.get("cohort_sha256")!=study["cohort_sha256"]):
            raise ValueError("INDEX_GATE: archived event partition source mismatch")
        if i in parts:raise ValueError("INDEX_GATE: duplicate partition")
        parts.add(i)
        events.extend(p["events"])
    if len(events)!=study["raw_events"]:
        raise ValueError("INDEX_GATE: historical event count differs from source")
    if len({(x["asset_id"],x["strategy_id"],x["signal"]) for x in events})!=len(events):
        raise ValueError("INDEX_GATE: duplicated historical signal")
    _closed_pairs(study)
    return events

def _validate_bars(rows,symbol,market_session):
    if len(rows)<65:raise ValueError("INDEX_GATE: insufficient benchmark daily bars "+symbol)
    bydate={}
    for r in rows:
        if not isinstance(r,(list,tuple)) or len(r)!=6:
            raise ValueError("INDEX_GATE: unexpected Alpaca benchmark bar schema")
        d=dt.date.fromisoformat(r[0])
        if d>dt.date.fromisoformat(market_session):
            raise ValueError("INDEX_GATE: future benchmark close leaked in")
        if r[0] in bydate:raise ValueError("INDEX_GATE: duplicate benchmark date")
        if any(not isinstance(v,(int,float)) or not math.isfinite(v) or v<=0
               for v in r[1:5]):
            raise ValueError("INDEX_GATE: invalid index OHLC")
        if r[5]<0:raise ValueError("INDEX_GATE: negative index volume")
        bydate[r[0]]={"open":float(r[1]),"close":float(r[4])}
    if market_session not in bydate:
        raise ValueError("INDEX_GATE: latest benchmark market session missing "+symbol)
    return bydate

def market_returns(snapshot,pairs):
    session=pairs[-1]["exit"]
    if (snapshot.get("market_session")!=session or
        snapshot.get("provider")!="alpaca" or
        snapshot.get("feed")!="sip" or
        snapshot.get("adjustment")!="split" or
        snapshot.get("scope")!="NYSE_COMPLETED_HISTORICAL_SESSIONS" or
        snapshot.get("requested_symbols")!=["SPY","QQQ"]):
        raise ValueError("INDEX_GATE: no audited Alpaca SIP matched SPY/QQQ snapshot")
    bars={t:_validate_bars(snapshot.get("bars",{}).get(t,[]),t,session) for t in MARKETS}
    returns={}
    for pair in pairs:
        key=(pair["required"][0],pair["exit"])
        returns[key]={}
        for ticker in MARKETS:
            # Do not extend to nearest available date or ffill an absent bar.
            entry=bars[ticker].get(key[0])
            exit=bars[ticker].get(key[1])
            if entry is None or exit is None:
                raise ValueError("INDEX_GATE: missing exact index entry/exit "+ticker+" "+str(key))
            gross=exit["close"]/entry["open"]-1
            if not math.isfinite(gross):raise ValueError("INDEX_GATE: nonfinite benchmark return")
            returns[key][ticker]={"gross":gross,
                 "entry_open":entry["open"],"exit_close":exit["close"]}
    return returns

def annotate(events,pairs,snapshot,fee_bps_each_side=15):
    # Source study's same bps assumption is authoritative (do not guess fees).
    if not 0<=fee_bps_each_side<=200:raise ValueError("INDEX_GATE: invalid per-side fee")
    fee=2*fee_bps_each_side/10000
    by_pair=market_returns(snapshot,pairs)
    valid={(p["signal"],p["required"][0],p["exit"]):p["week"] for p in pairs}
    enriched=[]
    for e in events:
        key=(e["signal"],e["entry"],e["exit"])
        if key not in valid or valid[key]!=e["week"]:
            raise ValueError("INDEX_GATE: strategy event has wrong historical horizon")
        if e["direction"] not in ("LONG","SHORT"):
            raise ValueError("INDEX_GATE: invalid exposure side")
        if not math.isfinite(e["net"]) or not math.isfinite(e["gross"]):
            raise ValueError("INDEX_GATE: missing strategy event outcome")
        if abs(e["net"]-(e["gross"]-fee))>2e-7:
            raise ValueError("INDEX_GATE: strategy event assumed costs disagree")
        side=1 if e["direction"]=="LONG" else -1
        ex=dict(e)
        for ticker in MARKETS:
            bench=by_pair[(e["entry"],e["exit"])][ticker]["gross"]
            matched_net=side*bench-fee
            passive_long_net=bench-fee
            ex[ticker.lower()+"_benchmark_direction_matched_net"]=round(matched_net,9)
            ex[ticker.lower()+"_benchmark_passive_long_net"]=round(passive_long_net,9)
            ex[ticker.lower()+"_excess_direction_matched"]=round(e["net"]-matched_net,9)
            ex[ticker.lower()+"_excess_vs_passive_long"]=round(e["net"]-passive_long_net,9)
        enriched.append(ex)
    return enriched

def _chosen(events,sid,weeks,threshold):
    return wf.gate_events(events,sid,weeks,threshold)

def _summary(events,weeks,key):
    # Preserve existing fixed-source week de-dup and distribution definition.
    templ=[dict(e,net=e[key]) for e in events]
    return wf.describe(templ,weeks)

def _assess(events,sid,weeks,threshold):
    picked=_chosen(events,sid,weeks,threshold)
    indexes={index:{
       "matched_direction_excess":_summary(picked,weeks,index.lower()+"_excess_direction_matched"),
       "passive_long_excess":_summary(picked,weeks,index.lower()+"_excess_vs_passive_long"),
       "benchmark_direction_matched_net":_summary(
           picked,weeks,index.lower()+"_benchmark_direction_matched_net"),
       "benchmark_passive_long_net":_summary(
           picked,weeks,index.lower()+"_benchmark_passive_long_net")
    } for index in MARKETS}
    raw=_summary(picked,weeks,"net")
    return {"n":len(picked),"strategy_net":raw,"indices":indexes}

def _ex(a,t):
    return a["indices"][t]["matched_direction_excess"]

def _train_gate(candidate,default):
    if (candidate["n"]<MIN_TRAIN_N or
        default["n"]<MIN_TRAIN_N or
        candidate["n"]<MIN_RETENTION*default["n"]):
        return False
    for index in MARKETS:
        a=_ex(candidate,index)
        b=_ex(default,index)
        if (a["n_weeks"]<4 or a["weeks_positive"]<3 or
            a["mean"] is None or b["mean"] is None or
            a["mean"]<=0 or a["mean"]<b["mean"]+TRAIN_MIN_IMPROVEMENT or
            a["tail10"]<b["tail10"]-TRAIN_TAIL_ALLOW):
            return False
    return True

def _validation_gate(a,b):
    if (a["n"]<MIN_VALIDATION_N or
        b["n"]<MIN_VALIDATION_N or
        a["n"]<MIN_RETENTION*b["n"]):
        return False
    for index in MARKETS:
        x=_ex(a,index)
        y=_ex(b,index)
        if (x["n_weeks"]<2 or x["weeks_positive"]<MIN_CROSS_WEEK_VALIDATION or
            x["mean"] is None or y["mean"] is None or
            x["mean"]<=0 or x["mean"]<y["mean"]-VALIDATION_MEAN_ALLOW or
            x["tail10"]<y["tail10"]-VALIDATION_TAIL_ALLOW):
            return False
    return True

def _holdout_safety(a,b):
    checks={
      "holdout_min_samples":a["n"]>=MIN_HOLDOUT_N,
      "holdout_retention":b["n"]>0 and a["n"]>=MIN_RETENTION*b["n"],
    }
    for index in MARKETS:
        x=_ex(a,index); y=_ex(b,index)
        checks[index+"_positive_excess"]=x["mean"] is not None and x["mean"]>0
        checks[index+"_positive_median"]=x["median"] is not None and x["median"]>0
        checks[index+"_extra_30bp_slippage"]=(
            x["mean"] is not None and x["mean"]>COST_EXTRA_ROUNDTRIP)
        checks[index+"_weekly_replication"]=(
            x["n_weeks"]==3 and x["weeks_positive"]>=MIN_CROSS_WEEK_HOLDOUT)
        checks[index+"_tail_not_worse"]=(
            x["tail10"] is not None and y["tail10"] is not None and
            x["tail10"]>=y["tail10"]-TRAIN_TAIL_ALLOW)
    return checks

def decide(events,study,snapshot):
    if (study.get("status")!="PASS_PURGED_CHRONOLOGICAL_PRICE_ADV_RESEARCH" or
        study.get("input_shards")!=64 or study.get("signal_sessions")!=60 or
        study.get("historical_market_cap_pit_available") is not False or
        study.get("independent_forward_oos") is not False or
        study.get("selected_thresholds_not_activated") is not True):
        raise ValueError("INDEX_GATE: unsafe historical research provenance")
    pairs=_closed_pairs(study)
    expected_ids=set(study.get("strategies",{}))
    if len(expected_ids)!=10 or len(events)!=study["raw_events"]:
        raise ValueError("INDEX_GATE: research event count/ten strategy ID mismatch")
    fees=15  # original source supplemental_assumptions_v1: 15 bps each side
    enriched=annotate(events,pairs,snapshot,fees)
    research={}
    for sid,original in study["strategies"].items():
        baseline={period:_assess(enriched,sid,weeks,BASE) for period,weeks in (
            ("training",wf.TRAINING_WEEKS),
            ("validation",wf.VALIDATION_WEEKS),
            ("holdout",wf.HOLDOUT_WEEKS))}
        proposals=[]
        for t in wf.GRID:
            measures={period:_assess(enriched,sid,weeks,t) for period,weeks in (
                ("training",wf.TRAINING_WEEKS),
                ("validation",wf.VALIDATION_WEEKS),
                ("holdout",wf.HOLDOUT_WEEKS))}
            candidate=t["id"]!=BASE["id"]
            train_ok=candidate and _train_gate(measures["training"],baseline["training"])
            proposals.append({"threshold":t,"train_pass":train_ok,
                              "validation_pass":train_ok and
                                  _validation_gate(measures["validation"],baseline["validation"]),
                              **measures})
        # Parameter selection is training-only. Validation vetoes challenger;
        # holdout solely evaluates safety and cannot rescue/train a parameter.
        admissible=[x for x in proposals if x["train_pass"]]
        if admissible:
            champion_train=max(admissible,key=lambda x:(
                min(_ex(x["training"],i)["mean"]-
                    _ex(baseline["training"],i)["mean"] for i in MARKETS),
                min(_ex(x["training"],i)["tail10"] for i in MARKETS),
                x["training"]["n"]))
            challenger=champion_train if champion_train["validation_pass"] else None
        else:
            champion_train=None
            challenger=None
        selected=challenger or proposals[0]
        checks=_holdout_safety(selected["holdout"],baseline["holdout"])
        research[sid]={
            "strategy_name":original["strategy_name"],
            "original_parameter_threshold":BASE,
            "research_shadow_proposal":None if challenger is None else challenger["threshold"],
            "selected_observation_threshold":BASE,
            "comparison_standard":"SPY_QQQ_SAME_DATES_MATCHED_DIRECTION_NET",
            "training":selected["training"],
            "validation":selected["validation"],
            "holdout":selected["holdout"],
            "original_parameter_baseline":baseline,
            "holdout_safety_checks":checks,
            "holdout_safety_pass":all(checks.values()),
            "train_challenger_candidate":None if champion_train is None else champion_train["threshold"],
            "selection_status":(
                "VALIDATED_SHADOW_ONLY_NOT_ACTIVATED"
                if challenger is not None else
                "NO_BOTH_INDEX_TRAIN_VALIDATION_PASS_KEEP_DEFAULT"),
            "grid_tested":len(proposals),
            "grid":proposals}
    return {"status":"PASS_SPY_QQQ_SAME_WINDOW_MARKET_BENCHMARK_STUDY",
        "version":VERSION,"source_research_version":study["version"],
        "market_session":study["market_session"],"signal_range":study["signal_range"],
        "maturity_range":study["maturity_range"],
        "benchmark_proxy":{"SPY":"S&P 500 ETF proxy","QQQ":"Nasdaq-100 ETF proxy, NOT Nasdaq Composite"},
        "primary_market_baseline":"SPY",
        "robustness_market_baseline":"QQQ",
        "param_comparison_is_distinct_from_market_baseline":True,
        "entry":"NEXT_OBSERVED_SESSION_OPEN",
        "exit":"FIFTH_OBSERVED_SESSION_CLOSE",
        "per_side_cost_basis_bps":fees,
        "benchmark_cost_basis_bps_each_side":fees,
        "cost_stress_extra_roundtrip_bps":30,
        "benchmark_direction_matched_net_vs_stock_net":True,
        "also_reports_passive_long_opportunity_cost":True,
        "missing_index_dates_filled":False,
        "source_benchmark_sha256":hashlib.sha256(
            json.dumps(snapshot,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
        "historical_cap_pit_available":False,
        "cap_threshold_backtest":False,
        "frozen_2026_survivor_cohort":True,
        "independent_forward_oos":False,
        "portfolio_backtest":False,
        "orders_enabled":False,"alpha_verified":False,
        "sample_events":len(enriched),"strategies":research,
        "shadow_challengers":sum(x["research_shadow_proposal"] is not None for x in research.values()),
        "promoted_to_daily_filter":0,
        "source_partition_sha256":study["source_partition_sha256"],
        "source_cohort_sha256":study["cohort_sha256"]}

def render(result):
    pct=lambda x:"—" if x is None else f"{100*x:+.2f}%"
    out=[
      "# 美股十大策略｜同期标普500与纳斯达克100相对收益回测 v3.0","",
      f"成熟事件区间：{result['maturity_range'][0]} ~ {result['maturity_range'][1]}；信号日期：{result['signal_range'][0]} ~ {result['signal_range'][1]}。",
      "**市场收益基线为同期SPY（标普500 ETF代理）及QQQ（纳斯达克100 ETF代理）；原始参数仅是调参对照，不是市场基线。**",
      "严格按每个事件下一交易日开盘→第五交易日收盘相同日期衡量；股票净收益与指数净收益均扣除每边15bp假设成本。",
      "超额收益=股票同方向净收益－同期同方向指数净收益；SHORT对应假设做空SPY或QQQ，未计借券成本。同时保留指数做多比较作为机会成本参照。",
      "对9个股价/成交额门槛组合进行训练5周/间隔1周/验证2周/间隔1周/留出3周；挑选只看训练，验证可以否决，留出只用于安全检验。",
      "指数收益不是可直接证明Alpha的模型；同周事件高度相关，固定2026年存活证券样本存在幸存者偏差。",
      "**10亿/20亿美元历史时点市值仍缺失，因此本轮不能称作真正B/C市值筛选回测，策略与阈值不得自动上线。**","",
      "| 策略 | 研究阈值 | 留出事件 | 同期SPY超额均值 | 同期QQQ超额均值 | SPY正超额周 | QQQ正超额周 | 影子参数结果 |",
      "|---|---|---:|---:|---:|---:|---:|---|"]
    for s in result["strategies"].values():
        q=s["research_shadow_proposal"]
        name=("保持$5/$10M" if q is None else f"影子${q['price_min']:g}/${int(q['adv20_min']/1e6)}M")
        x=s["holdout"]["indices"]["SPY"]["matched_direction_excess"]
        y=s["holdout"]["indices"]["QQQ"]["matched_direction_excess"]
        out.append("| "+s["strategy_name"]+" | "+name+" | "+
           str(s["holdout"]["n"])+" | "+pct(x["mean"])+" | "+pct(y["mean"])+
           " | "+f"{x['weeks_positive']}/{x['n_weeks']}"+" | "+f"{y['weeks_positive']}/{y['n_weeks']}"+
           " | "+("留出安全通过（仍不上线）" if s["holdout_safety_pass"] else "未达完整安全要求")+" |")
    out.extend(["",f"- 原始研究事件：{result['sample_events']:,}，两套指数均使用完全一致的事件起止日期和拆股调整日线。",
      f"- 验证通过的影子候选：{result['shadow_challengers']}；**正式准入阈值变更：0**。",
      "- 额外成本敏感性：股票超额均值需在再额外多30bp双边滑点后仍大于0；此压力不代表实际借券、冲击或执行成本已经建模。",
      "- 真正基准跑赢判定应继续增加足够长的未来独立OOS与交易组合回撤及持仓重叠模拟。本报告只是后验事件对照，禁止宣称稳定Alpha。",""])
    return "\n".join(out)

def run(root=ROOT,env=None):
    env=env or os.environ
    folder=root/"output"/"threshold_study"
    study=json.loads((folder/"threshold_walkforward.json").read_text(encoding="utf-8"))
    events=read_events(folder,study)
    # Locked original supplemental cost: do not compare apples to oranges.
    import daily_report
    assumptions=daily_report.read_json(root/"supplemental_assumptions_v1.json")
    if (assumptions.get("metadata",{}).get("cost_bps_each_side")!=15 or
        assumptions.get("status")!="UNVALIDATED_NO_LIVE_ORDERS"):
        raise ValueError("INDEX_GATE: fee assumptions deviate from frozen source study")
    source=folder/"sp500_nasdaq100_sip_benchmarks.json"
    if not source.is_file():
        raise RuntimeError("INDEX_GATE: verified SPY/QQQ SIP data missing; do not invent market baseline")
    snapshot=json.loads(source.read_text(encoding="utf-8"))
    result=decide(events,study,snapshot)
    (folder/"market_benchmark_walkforward_v3.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    (folder/"market_benchmark_walkforward_v3.md").write_text(render(result),encoding="utf-8")
    print("US_INDEX_EXCESS_RESEARCH "+json.dumps({
        "status":result["status"],"events":result["sample_events"],
        "shadow":result["shadow_challengers"],"promotions":0,
        "alpha_verified":False}),flush=True)
    return result

if __name__=="__main__":run()
