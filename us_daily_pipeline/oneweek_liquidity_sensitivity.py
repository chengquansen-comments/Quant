#!/usr/bin/env python3
"""Fast real-history one-week sensitivity audit; not a stability selection."""
import collections
import hashlib
import json
import pathlib
import statistics

import history_daily_incremental as inc
import daily_report
import threshold_walkforward_v1 as wf

ROOT=pathlib.Path(__file__).resolve().parent

def evaluate(root=ROOT):
    folder=root/"output"/"incremental"
    audit=json.loads((folder/"mixed_daily_audit.json").read_text())
    week=json.loads((folder/"recent_week_event_study.json").read_text())
    events=json.loads((folder/"recent_week_event_events.json").read_text())
    if audit["observed_shard_count"]!=64 or audit["orders_enabled"] is not False:
        raise ValueError("PILOT_GATE: full frozen cohort required")
    if (week["market_session"]!=audit["market_session"] or
        week["raw_events"]!=len(events) or week["status"]!="PASS_RETROSPECTIVE_FIVE_SESSION_EVENT_STUDY"):
        raise ValueError("PILOT_GATE: mismatched matured week evidence")
    state,baseline,cohort=inc.load_bases(root)
    if audit["cohort_sha256"]!=cohort:
        raise ValueError("PILOT_GATE: mismatched frozen cohort")
    inc.replay(state,baseline,inc.load_delta_archives(root,cohort))
    source={}
    for shard in state.values():
        for a in shard["selection"]:
            key=(a["asset_id"],a["symbol"])
            if key in source:raise ValueError("PILOT_GATE: duplicate asset")
            source[key]=shard["data"][a["symbol"]]
    enriched=[]
    missing=collections.Counter()
    for e in events:
        rows=source.get((e["asset_id"],e["symbol"]),[])
        pos=next((i for i in range(len(rows)-1,-1,-1) if rows[i][0]==e["signal_date"]),None)
        if pos is None or pos<19:
            missing["missing_past_20"]+=1
            continue
        daily=rows[pos-19:pos+1]
        if any(x[4]<=0 or x[5]<0 for x in daily):
            missing["nonpositive_or_bad_bar"]+=1
            continue
        price=rows[pos][4]
        adv=sum(x[4]*x[5] for x in daily)/20
        enriched.append({"asset_id":e["asset_id"],"symbol":e["symbol"],
          "strategy_id":e["strategy_id"],"week":0,"signal":e["signal_date"],
          "entry":e["entry_date"],"exit":e["exit_date"],
          "direction":e["direction"],"price":round(price,6),
          "adv20_proxy":round(adv,2),"net":e["net_return"]})
    reg=daily_report.read_json(root/"strategy_registry.json")
    result={"status":"PASS_ONE_WEEK_PRICE_ADV_SENSITIVITY_NOT_STABILITY",
            "market_session":audit["market_session"],
            "original_events":len(events),"enriched_events":len(enriched),
            "source_week_sha256":hashlib.sha256((folder/"recent_week_event_events.json").read_bytes()).hexdigest(),
            "input_shards":64,"missing_features":dict(missing),"grid":wf.GRID,
            "strategies":{},"historical_market_cap_pit_available":False,
            "do_not_activate":True,"alpha_verified":False,"orders_enabled":False}
    for spec in reg["strategies"]:
        sid=spec["id"]
        metrics={}
        for g in wf.GRID:
            gated=wf.gate_events(enriched,sid,{0},g)
            metrics[g["id"]]=wf.describe(gated,[0])
        result["strategies"][sid]={"name":spec["name"],"thresholds":metrics}
    out=root/"output"/"threshold_study"
    out.mkdir(parents=True,exist_ok=True)
    (out/"oneweek_liquidity_sensitivity.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    p=lambda v:"—" if v is None else f"{v*100:+.2f}%"
    lines=["# 美股十策略｜真实5日事件价格/成交额准入敏感性（仅一周）","",
        f"市场日：{audit['market_session']}；历史事件：{len(events)}条；信号时点可取得股价/流动性特征：{len(enriched)}条。",
        "**这是从原始A组真实事件再筛技术门槛的敏感性实验，不含历史市值PIT，不是B/C市值筛选回测，也不是稳定性验证。**",
        "| 策略 | ≥$5且ADV≥$10M事件数 | 均值净收益 | ≥$10且ADV≥$20M事件数 | 均值净收益 | ≥$20且ADV≥$50M事件数 | 均值净收益 |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for spec in reg["strategies"]:
        m=result["strategies"][spec["id"]]["thresholds"]
        a,b,c=m["P5_ADV10M"],m["P10_ADV20M"],m["P20_ADV50M"]
        lines.append(f"| {spec['name']} | {a['n']} | {p(a['mean'])} | {b['n']} | {p(b['mean'])} | {c['n']} | {p(c['mean'])} |")
    lines+=["","一年多的固定存活资产池不代表真实历史可投资股池；只用5日事件观察不能用于直接选取阈值。需等待12组Purge走查训练→验证→留出研究，不满足最小样本与尾部防护则维持原阈值。"]
    (out/"oneweek_liquidity_sensitivity.md").write_text("\n".join(lines))
    print("US_ONE_WEEK_LIQUIDITY_PILOT "+json.dumps({"status":result["status"],
          "raw":len(events),"enriched":len(enriched),
          "alpha_verified":False}),flush=True)
    return result

if __name__=="__main__":evaluate()
