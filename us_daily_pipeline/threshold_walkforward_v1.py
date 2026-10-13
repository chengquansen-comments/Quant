#!/usr/bin/env python3
"""12-cohort, purged chronological research of price/turnover overlays v1.0.

Original 10 strategy engine and rules remain frozen. Cohort is a CURRENT
2026-10-12 surviving US equity universe (not historical PIT). Capitalization
and security type are NOT available historically; this study CANNOT measure
market-cap-filtered returns or establish Alpha. Each event is evaluated only
with EOD bars through its signal close, next observed session open as entry,
fifth session close as maturity, assumed 15bp per side. No orders.
"""
import collections
import datetime as dt
import gzip
import hashlib
import json
import math
import pathlib
import statistics
import sys

import exchange_calendars as xc
import daily_report
import history_daily_incremental as inc
import supplemental_research

ROOT=pathlib.Path(__file__).resolve().parent
PARTITIONS=16
WEEKS=12
TRADING_SESSIONS_PER_WEEK=5
HOLD=5
MIN_HISTORY=220
PRICE_GRID=(5.0,10.0,20.0)
ADV_GRID=(10_000_000,20_000_000,50_000_000)
WEEK_SPLITS={"training":list(range(0,5)),"purge":list((5,8)),
             "validation":list((6,8)),"holdout":list(range(9,12))}
# Week 5 is train->validation gap, week 8 validation->holdout gap.
PURGE_WEEKS=(5,8)
VALIDATION_WEEKS=(6,7)
TRAINING_WEEKS=tuple(range(5))
HOLDOUT_WEEKS=(9,10,11)
EXPECTED_COLO=("date","open","high","low","close","volume")
POLICY_VERSION="price_turnover_overlay_purged_wf_v1.0"
GRID=[{"price_min":p,"adv20_min":v,
       "id":f"P{int(p)}_ADV{int(v/1_000_000)}M"}
      for p in PRICE_GRID for v in ADV_GRID]

def date_pairs(end):
    dates=xc.get_calendar("XNYS").sessions_in_range(
        (dt.date.fromisoformat(end)-dt.timedelta(days=210)).isoformat(),
        end).strftime("%Y-%m-%d").tolist()
    if not dates or dates[-1]!=end or len(dates)<WEEKS*5+HOLD+MIN_HISTORY//5:
        # Above rejects infeasibly short calendar history; 210 days normally ~145 sessions.
        raise ValueError("WF_GATE: insufficient calendar dates")
    exits=dates[-WEEKS*5:]
    pairs=[]
    for k,e in enumerate(exits):
        pos=dates.index(e)
        required=dates[pos-HOLD+1:pos+1]
        pairs.append({"signal":dates[pos-HOLD],"exit":e,"required":required,
                      "week":k//5})
    if len(pairs)!=60 or any(len(x["required"])!=5 for x in pairs):
        raise ValueError("WF_GATE: unaligned mature cohorts")
    return pairs

def collect_events(state,pairs,registry,config,part=0,parts=PARTITIONS,evaluator=None):
    if not 0<=part<parts or parts<1:
        raise ValueError("WF_GATE: invalid work partition")
    evaluator=evaluator or supplemental_research.evaluate_all
    fee=float(config["metadata"]["cost_bps_each_side"])/10000
    if not 0<fee<=0.02:
        raise ValueError("WF_GATE: unsupported fee")
    ids={x["id"] for x in registry["strategies"]}
    if len(ids)!=10:raise ValueError("WF_GATE: expected frozen 10 strategy ids")
    events=[]
    counted={"assets":0,"evaluations":0,"eligible":0,"no_bar":0,
             "too_short":0,"missing_outcome":0,"missing_close_features":0}
    if len(pairs)!=WEEKS*5:raise ValueError("WF_GATE: incorrect study weeks")
    for sid in sorted(state):
        if sid%parts!=part:continue
        shard=state[sid]
        for asset in shard["selection"]:
            symbol=asset["symbol"]
            counted["assets"]+=1
            rows=shard["data"][symbol]
            ix={row[0]:i for i,row in enumerate(rows)}
            for pair in pairs:
                pos=ix.get(pair["signal"])
                if pos is None:
                    counted["no_bar"]+=1
                    continue
                if pos+1<MIN_HISTORY:
                    counted["too_short"]+=1
                    continue
                # Outcome must consist of the next five exact NYSE sessions.
                req=pair["required"]
                if any(ix.get(day)!=pos+offset for offset,day in enumerate(req,1)):
                    counted["missing_outcome"]+=1
                    continue
                entry=rows[pos+1][1]
                exit_price=rows[ix[pair["exit"]]][4]
                price=rows[pos][4]
                if not all(math.isfinite(v) and v>0 for v in (entry,exit_price,price)):
                    counted["missing_close_features"]+=1
                    continue
                window=rows[pos-19:pos+1]
                if len(window)!=20 or any(not math.isfinite(float(v)) or float(v)<0
                                           for bar in window for v in (bar[4],bar[5])):
                    counted["missing_close_features"]+=1
                    continue
                adv=sum(row[4]*row[5] for row in window)/20
                # Avoid expensive 10-screen evaluation only if event could not
                # pass any price/turnover grid; candidates below floors are
                # retained in baseline raw stats of independent daily job.
                if price<min(PRICE_GRID) or adv<min(ADV_GRID):
                    continue
                bars=[dict(zip(EXPECTED_COLO,row)) for row in rows[:pos+1]]
                decisions=evaluator(registry,bars,config)
                counted["evaluations"]+=1
                if len(decisions)!=10:raise ValueError("WF_GATE: missing strategy evaluations")
                for x in decisions:
                    if x.get("orders_enabled") is not False or x.get("confirmed_trade_signal") is not False:
                        raise ValueError("WF_GATE: an executable signal reached research")
                    if not x.get("research_candidate"):continue
                    direction=x["direction"]
                    if x["strategy_id"] not in ids or direction not in ("LONG","SHORT"):
                        raise ValueError("WF_GATE: invalid strategy or direction")
                    gross=(exit_price/entry-1)*(1 if direction=="LONG" else -1)
                    net=gross-2*fee
                    if not math.isfinite(net):raise ValueError("WF_GATE: nonfinite outcome")
                    counted["eligible"]+=1
                    events.append({"asset_id":asset["asset_id"],
                        "symbol":symbol,"strategy_id":x["strategy_id"],
                        "week":pair["week"],"signal":pair["signal"],
                        "entry":req[0],"exit":pair["exit"],
                        "direction":direction,"price":round(price,6),
                        "adv20_proxy":round(adv,2),
                        "net":round(net,9),"gross":round(gross,9)})
    return events,counted

def gate_events(events,sid,weeks,threshold):
    first={}
    for e in events:
        if (e["strategy_id"]!=sid or e["week"] not in weeks or
            e["price"]<threshold["price_min"] or
            e["adv20_proxy"]<threshold["adv20_min"]):
            continue
        key=(e["asset_id"],e["strategy_id"],e["week"])
        if key not in first or e["signal"]<first[key]["signal"]:
            first[key]=e
    return list(first.values())

def describe(events,weeks):
    byweek=collections.defaultdict(list)
    for x in events:
        byweek[x["week"]].append(x["net"])
    values=[x["net"] for x in events]
    if not values:return {"n":0,"mean":None,"median":None,"win":None,"p10":None,
                          "tail10":None,"stress_mean_30bps_each_side":None,
                          "n_weeks":0,"weeks_positive":0,"weekly_means":{}}
    s=sorted(values)
    tail=s[:max(1,math.ceil(len(s)*0.1))]
    wm={str(w):round(statistics.mean(byweek[w]),8) if byweek[w] else None for w in weeks}
    return {"n":len(values),"mean":round(statistics.mean(values),8),
            "median":round(statistics.median(values),8),
            "win":round(sum(v>0 for v in values)/len(values),8),
            "p10":round(s[max(0,math.ceil(len(s)*.1)-1)],8),
            "tail10":round(statistics.mean(tail),8),
            # Original cost already 15bp each side; stress to 30bp each side.
            "stress_mean_30bps_each_side":round(statistics.mean(values)-.003,8),
            "n_weeks":sum(bool(byweek[w]) for w in weeks),
            "weeks_positive":sum(bool(byweek[w]) and statistics.mean(byweek[w])>0 for w in weeks),
            "weekly_means":wm}

def _safe_training_improvement(x,base):
    if x["n"]<100 or x["n_weeks"]<4 or x["n"]<.3*base["n"]:
        return False
    if x["mean"]<base["mean"]+.0015:return False
    if x["median"]<base["median"]-.002:return False
    if x["tail10"]<base["tail10"]-.002:return False
    return True

def _validation_guard(x,base):
    if x["n"]<30 or x["n_weeks"]<2 or x["n"]<.3*base["n"]:
        return False
    if x["mean"]<base["mean"]-.001:return False
    if x["median"]<base["median"]-.002:return False
    if x["tail10"]<base["tail10"]-.005:return False
    return True

def aggregate(events,registry,calendar_pairs,expected_parts=PARTITIONS):
    ids=[x["id"] for x in registry["strategies"]]
    if len(ids)!=10 or len(set(ids))!=10:raise ValueError("WF_GATE: ten strategies required")
    if not events:raise ValueError("WF_GATE: missing historical events")
    if len(calendar_pairs)!=60:raise ValueError("WF_GATE: expected 60 matured sessions")
    if any(e["week"] not in range(WEEKS) or
           e["signal"]>e["entry"] or e["entry"]>e["exit"] or
           e["strategy_id"] not in ids for e in events):
        raise ValueError("WF_GATE: bad event order or id")
    if len({(e["asset_id"],e["strategy_id"],e["signal"]) for e in events})!=len(events):
        raise ValueError("WF_GATE: duplicate source event")
    base=GRID[0]
    strategies={}
    for spec in registry["strategies"]:
        sid=spec["id"]
        train_base=describe(gate_events(events,sid,TRAINING_WEEKS,base),TRAINING_WEEKS)
        val_base=describe(gate_events(events,sid,VALIDATION_WEEKS,base),VALIDATION_WEEKS)
        test_base=describe(gate_events(events,sid,HOLDOUT_WEEKS,base),HOLDOUT_WEEKS)
        attempts=[]
        for t in GRID:
            tr=describe(gate_events(events,sid,TRAINING_WEEKS,t),TRAINING_WEEKS)
            vl=describe(gate_events(events,sid,VALIDATION_WEEKS,t),VALIDATION_WEEKS)
            te=describe(gate_events(events,sid,HOLDOUT_WEEKS,t),HOLDOUT_WEEKS)
            admissible=(t["id"]==base["id"] or
                        (train_base["n"]>=100 and
                         _safe_training_improvement(tr,train_base)))
            attempts.append({"id":t["id"],"threshold":t,"training":tr,
                 "validation":vl,"holdout":te,
                 "train_eligible":admissible,
                 "validation_eligible":(
                     t["id"]==base["id"] or
                     (admissible and val_base["n"]>=30 and
                      _validation_guard(vl,val_base)))})
        # Choose only by training statistics. Validation vetoes after choice.
        train_candidates=[x for x in attempts if x["train_eligible"]]
        if train_base["n"]==0:
            # Every strategy still appears, with a null/no-sample baseline.
            # Never infer alpha or optimize an empty training distribution.
            proposal=attempts[0]
        else:
            ranked=sorted(train_candidates,key=lambda x:(
                x["training"]["mean"]-train_base["mean"]-
                0.002*max(0,1-x["training"]["n"]/max(1,train_base["n"])),
                x["training"]["tail10"],x["training"]["n"]),reverse=True)
            proposal=ranked[0]
        accepted=proposal["id"]!=base["id"] and proposal["validation_eligible"]
        chosen=proposal if accepted else attempts[0]
        out_test=chosen["holdout"]
        comparison={
            "training_mean_diff":None if train_base["n"]==0 or chosen["training"]["n"]==0 else
                round(chosen["training"]["mean"]-train_base["mean"],8),
            "validation_mean_diff":None if val_base["n"]==0 or chosen["validation"]["n"]==0 else
                round(chosen["validation"]["mean"]-val_base["mean"],8),
            "holdout_mean_diff":None if test_base["n"]==0 or out_test["n"]==0 else
                round(out_test["mean"]-test_base["mean"],8),
            "holdout_tail10_diff":None if test_base["n"]==0 or out_test["n"]==0 else
                round(out_test["tail10"]-test_base["tail10"],8)}
        reason=("PROVISIONAL_VALIDATION_PASS_NEEDS_FUTURE_OOS_AND_HISTORICAL_PIT_CAP"
                if accepted else
                "NO_STABLE_VALIDATION_IMPROVEMENT_USE_FROZEN_BASELINE")
        strategies[sid]={"strategy_name":spec["name"],"recommended":chosen["threshold"],
                        "baseline_threshold":base,"selection_status":reason,
                        "training_baseline":train_base,"validation_baseline":val_base,
                        "holdout_baseline":test_base,"chosen_training":chosen["training"],
                        "chosen_validation":chosen["validation"],
                        "chosen_holdout":chosen["holdout"],
                        "comparison":comparison,
                        "explored_hypotheses":len(GRID),
                        "grid":attempts}
    # This is an ex-post research hypothesis, never an automatically activated
    # production parameter patch: holdout retained for external audit only.
    return {"status":"PASS_PURGED_CHRONOLOGICAL_PRICE_ADV_RESEARCH",
            "version":POLICY_VERSION,"market_session":calendar_pairs[-1]["exit"],
            "signal_range":[calendar_pairs[0]["signal"],calendar_pairs[-1]["signal"]],
            "maturity_range":[calendar_pairs[0]["exit"],calendar_pairs[-1]["exit"]],
            "weeks":WEEKS,"signal_sessions":60,
            "training_weeks":list(TRAINING_WEEKS),"purge_weeks":list(PURGE_WEEKS),
            "validation_weeks":list(VALIDATION_WEEKS),"holdout_weeks":list(HOLDOUT_WEEKS),
            "hypotheses_per_strategy":len(GRID),
            "filter_features_use_signal_close_only":True,
            "frozen_2026_survivor_cohort":True,
            "historical_market_cap_pit_available":False,
            "cap_threshold_1b_or_2b_backtest":False,
            "selected_thresholds_not_activated":True,
            "independent_forward_oos":False,"portfolio_backtest":False,
            "orders_enabled":False,"alpha_verified":False,
            "input_shards":expected_parts*4,
            "raw_events":len(events),"strategies":strategies}

def render(result):
    p=lambda x:"—" if x is None else f"{100*x:+.2f}%"
    lines=["# 美股十大策略｜历史价格与流动性阈值微调研究 v1.0","",
           f"成熟区间：{result['maturity_range'][0]} 至 {result['maturity_range'][1]}；信号区间：{result['signal_range'][0]} 至 {result['signal_range'][1]}。","",
           "训练5组×5交易日→隔离1组→验证2组×5交易日→隔离1组→留出3组×5交易日；每组同证券同策略仅保留最早合格信号。",
           "参数格点：价格5/10/20美元，20日平均成交额1,000万/2,000万/5,000万美元；冻结原策略参数不变。",
           "每笔成本15bp/边，额外30bp/边压力；测试保留用于报告，不能当作调参数据。",
           "**历史市值与证券类型PIT未知，以下不是B/C市值过滤后的收益；不能修改10亿美元市值基线或声明稳定Alpha。**",
           "固定2026年存活资产池、历史只有约650自然日、日K拆股调整成交额为代理；不是完整持仓组合回测。","",
           "| 策略 | 研究阈值(股价/日均额) | 训练样本 | 训练均值 | 验证均值 | 留出样本 | 留出均值 | 留出相对原门槛 | 结论 |",
           "|---|---|---:|---:|---:|---:|---:|---:|---|"]
    for sid,item in result["strategies"].items():
        q=item["recommended"]
        lines.append("| "+item["strategy_name"]+" | $"+str(q["price_min"])+
          "/$"+str(q["adv20_min"]//1_000_000)+"M | "+
          str(item["chosen_training"]["n"])+" | "+p(item["chosen_training"]["mean"])+" | "+
          p(item["chosen_validation"]["mean"])+" | "+str(item["chosen_holdout"]["n"])+" | "+
          p(item["chosen_holdout"]["mean"])+" | "+
          p(item["comparison"]["holdout_mean_diff"])+" | "+
          ("仅研究观察" if "PROVISIONAL" in item["selection_status"] else "保持原阈值")+" |")
    lines+=["","**风险护栏：** 训练入选需至少100样本、4组有样本、留存≥30%、均值改善≥15bp、左尾不恶化超过20bp；验证至少30样本/2组、左尾不恶化超过50bp。无法通过则维持价格≥5美元、成交额≥1,000万美元。留出检验只披露不再二次选择。","",
       "**未启动生产策略调参或自动交易。** 需要历史时点市值才能真正比较B/C市值门槛的Alpha；候选新阈值未来还要前瞻观察。",""]
    return "\n".join(lines)

def gather(root=ROOT,part=0,parts=PARTITIONS):
    audit=json.loads((root/"output"/"incremental"/"mixed_daily_audit.json").read_text())
    if (audit.get("observed_shard_count")!=64 or
        audit.get("orders_enabled") is not False or
        audit.get("source_bar_adjustment")!="split"):
        raise ValueError("WF_GATE: full nontrade archived SIP audit required")
    state,base,cohort=inc.load_bases(root)
    if len(state)!=64 or cohort!=audit["cohort_sha256"]:
        raise ValueError("WF_GATE: unmatched frozen assets")
    inc.replay(state,base,inc.load_delta_archives(root,cohort))
    pairs=date_pairs(audit["market_session"])
    reg=daily_report.read_json(root/"strategy_registry.json")
    config=daily_report.read_json(root/"supplemental_assumptions_v1.json")
    if daily_report.inspect_source(reg,root)["status"]!="PRIMARY_SOURCE_MAPPED":
        raise ValueError("WF_GATE: missing original source verification")
    ev,counts=collect_events(state,pairs,reg,config,part=part,parts=parts)
    meta={"version":POLICY_VERSION,"session":audit["market_session"],
          "cohort_sha256":cohort,"partition":part,"partitions":parts,
          "source_strategy_sha256":hashlib.sha256((root/"supplemental_research.py").read_bytes()).hexdigest(),
          "original_rule_source_sha256":hashlib.sha256((root/"source"/"top_10_trading_systems.md").read_bytes()).hexdigest(),
          "events":ev,"counts":counts}
    folder=root/"output"/"threshold_study"
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/f"events_{part:02d}.json.gz"
    target.write_bytes(gzip.compress(json.dumps(meta,separators=(",",":")).encode(),mtime=0))
    print("US_THRESHOLD_PARTITION "+json.dumps({"partition":part,"total":parts,
          "events":len(ev),**counts}),flush=True)
    return meta

def merge(root=ROOT,parts=PARTITIONS):
    folder=root/"output"/"threshold_study"
    files=sorted(folder.glob("events_*.json.gz"))
    if len(files)!=parts:raise ValueError("WF_GATE: incomplete partition evidence")
    audit=json.loads((root/"output"/"incremental"/"mixed_daily_audit.json").read_text())
    events=[]
    hashes=set()
    for file in files:
        meta=json.loads(gzip.decompress(file.read_bytes()))
        if meta["partition"] in hashes:raise ValueError("WF_GATE: duplicate partition")
        hashes.add(meta["partition"])
        if meta["partitions"]!=parts or meta["session"]!=audit["market_session"] or meta["cohort_sha256"]!=audit["cohort_sha256"]:
            raise ValueError("WF_GATE: inconsistent source partition")
        events+=meta["events"]
    if hashes!=set(range(parts)):raise ValueError("WF_GATE: incomplete partitions")
    reg=daily_report.read_json(root/"strategy_registry.json")
    out=aggregate(events,reg,date_pairs(audit["market_session"]),expected_parts=parts)
    out["source_partition_sha256"]={file.name:hashlib.sha256(file.read_bytes()).hexdigest() for file in files}
    out["cohort_sha256"]=audit["cohort_sha256"]
    (folder/"threshold_walkforward.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
    (folder/"threshold_walkforward.md").write_text(render(out),encoding="utf-8")
    print("US_THRESHOLD_RESEARCH "+json.dumps({"status":out["status"],"events":len(events),
             "provisional":sum("PROVISIONAL" in s["selection_status"] for s in out["strategies"].values()),
             "historical_cap_pit":False,"orders_enabled":False}),flush=True)
    return out

if __name__=="__main__":
    if len(sys.argv)>=2 and sys.argv[1]=="collect":
        gather(part=int(sys.argv[2]),parts=int(sys.argv[3]) if len(sys.argv)>3 else PARTITIONS)
    elif len(sys.argv)>=2 and sys.argv[1]=="merge":
        merge(parts=int(sys.argv[2]) if len(sys.argv)>2 else PARTITIONS)
    else:raise SystemExit("usage: threshold_walkforward_v1.py collect INDEX [PARTITIONS] | merge [PARTITIONS]")
