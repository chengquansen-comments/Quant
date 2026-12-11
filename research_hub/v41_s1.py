"""Validate and describe the S0 event universe without fitting any effect."""
import argparse
import csv
import io
import json
import math
import subprocess
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .contracts import document
from .evidence import bundle
from .gitstore import Snapshot
from .state import task_path
from .v4_m0 import BRANCH, CURRENT, PROJECT, V3, Inputs
from .v4_m1 import AGE, midnight_next
from .v4_m2 import calendar, episodes
from .v41_s0 import M1, M2, M3, RECENT, capture, first, metrics, month, month_tapes, rows

TASK = "v4-1-s1-historical-scenario-review"
RUN = "cycle-scenarios-v4-1-s1-01"
S0 = "57e842321cc9fe5e8e5fe654391a575b77c5b40c"
CODE_SCOPE = "research_hub/v41_s1_scope.json"
DAY = timedelta(days=1)


def check_members(m2_rows, universe, prices, frozen, scope):
    expected = {}
    thresholds = frozen["validation"]["price_time_cells"]["drawdown_edges"]
    for asset, values in prices.items():
        daily = calendar(values, frozen["halvings"])
        for x in thresholds:
            for idx, episode in enumerate(episodes(daily, x, scope), 1):
                expected[f"{asset}/{x}/{idx}"] = episode
    def iso(value):
        return value.isoformat() if isinstance(value, date) else value

    original = {}
    for row in m2_rows:
        key = f"{row['asset']}/{row['threshold']}/{row['episode_id']}"
        if key in original or key not in expected:
            raise ValueError(f"unexpected or duplicate source member: {key}")
        event = expected[key]
        for key_field in ("start","end","end_reason","followup","new_low_day","complete_until","observations"):
            if ("" if event[key_field] is None else str(iso(event[key_field]))) != row[key_field]:
                raise ValueError(f"member mismatch for {key}/{key_field}")
        for field in ("lowest_close","dd_at_entry","water_at_entry","sma365_log_ratio_at_entry","halving_age_at_entry"):
            value=event[field]
            if (value is None and row[field]) or (value is not None and not math.isclose(
                    float(row[field]),value,rel_tol=1e-12,abs_tol=1e-13)):
                raise ValueError(f"member value mismatch for {key}/{field}")
        original[key] = row
    if set(original)!=set(expected):
        raise ValueError("member set differs from independent recomputation")

    mapped={}
    for e in universe:
        for row in e["retrospective"]["event_detail"].get("members",[]):
            identity=row["key"]
            if identity in mapped or identity not in original:
                raise ValueError(f"invalid S0 member mapping: {identity}")
            wanted=original[identity]
            for field in ("start","end","end_reason","followup"):
                if row[field]!=wanted[field]:
                    raise ValueError(f"S0 member discrepancy for {identity}/{field}")
            if ((row["new_low_day"] or "")!=wanted["new_low_day"] or
                    not math.isclose(row["known_entry_drawdown"],float(wanted["dd_at_entry"])) or
                    not math.isclose(row["lowest_completed_close_ex_post"],float(wanted["lowest_close"]))):
                raise ValueError(f"S0 member detail discrepancy for {identity}")
            if not (e["start"] <= row["start"] <= row["end"] <= e["end_inclusive"]):
                raise ValueError("member outside merged interval")
            mapped[identity]=e["event_id"]
    if set(mapped)!=set(original):
        raise ValueError("S0 merged families are not exhaustive")
    return original,mapped


def compare_clocks(events, inputs):
    macro=metrics(capture(inputs,M1,"v4-m1-macro-clock-and-mechanism","multiscale-v4-m1-01","results.json","M1 时点控制"))
    m1_rows=capture(inputs,M1,"v4-m1-macro-clock-and-mechanism","multiscale-v4-m1-01","evidence.csv","M1 冻结逐月选版")
    months,finance,_,_,_=month_tapes(inputs,m1_rows,macro["candidate-freeze"]["local_source_sha256"])
    checks=[]
    for event in events:
        day=date.fromisoformat(event["start"])
        index=month(day+DAY)-1
        snapshot=first(index+1)-DAY
        if event["macro_completed_month"]!=first(index).isoformat()[:7]:
            raise ValueError("S0 month cutoff mismatch")
        macro_gdp={k:months.get(index,{}).get(k) for k in ("GDP","CPI") if k in months.get(index,{})}
        if (macro_gdp or "unknown")!=event["macro_activity_public"]:
            raise ValueError("S0 macro activity is inconsistent with the public month")
        fin=finance.get(index)
        if (fin or "unknown")!=event["macro_finance_public"]:
            raise ValueError("S0 financial context differs from the public evidence")
        status="missing_endpoints"
        if fin:
            status=fin["direction"] or "mixed_or_zero"
            for point, offset in (("current",0),("three_months_prior",-3)):
                end=first(index+offset+1)-DAY
                counterpart=datetime.combine(end+DAY,datetime.min.time(),timezone.utc)+timedelta(minutes=15)
                for name,key in fin[point].items():
                    mark=date.fromisoformat(key["observation"])
                    proof=midnight_next(key["vintage"])
                    if not (0<=(end-mark).days<=AGE[name]) or proof>counterpart:
                        raise ValueError(f"stale or future macro endpoint: {event['event_id']}/{name}")
                    if proof.strftime("%Y-%m-%d %H:%M")!=key["public_cutoff_proxy_utc"]:
                        raise ValueError("archive publication time no longer matches M1")
        for field in ("as_of_valuation_strict","macro_policy_actual","policy_expectations","macro_finance_strict",
                      "B_btc_risk","C_repair","capitulation"):
            if event[field]!="unknown":
                raise ValueError("S0 assigned a state lacking traceable evidence")
        checks.append({"event_id":event["event_id"],"a_status":status,"macro_month":snapshot.isoformat(),
                       "endpoints_verified":4 if fin else 0,
                       "btc_cutoff":(day+DAY).isoformat()+" 00:15 UTC",
                       "NBER_label":"retrospective","DFF_label":"archive_only"})
    return checks


def outcomes(original, mapping, folds):
    result=[]
    for identity,row in original.items():
        start=date.fromisoformat(row["start"])
        fold=next((item for item in folds if item["start"]<=start.isoformat()<=item["end_inclusive"]),None)
        result_row={"id":identity,"asset":row["asset"],"threshold":float(row["threshold"]),
                    "cluster":mapping[identity],"window":fold["event_id"] if fold else None,
                    "archive_outcome":row["followup"],"unified_outcome":"censored",
                    "is_complete_window":bool(fold and fold["retrospective"]["event_detail"]["window"]=="complete")}
        if fold and result_row["is_complete_window"]:
            end=fold["end_inclusive"]
            if row["end_reason"]=="confirmed_exit" and row["end"]<=end:
                if row["followup"]=="new_low" and row["new_low_day"] and row["new_low_day"]<=end:
                    result_row["unified_outcome"]="new_low"
                elif row["followup"]=="no_new_low" and row["complete_until"] and row["complete_until"]<=end:
                    result_row["unified_outcome"]="no_new_low"
        result.append(result_row)
    return result


def overlap(event,start,end):
    return event["start"]<=end and start<=event["end_inclusive"]


def compact_summary(events,results,clock):
    ids={e["event_id"] for e in events}
    members=[r for r in results if r["cluster"] in ids]
    ref=[r for r in members if r["asset"]=="BTC-REF"]
    sixty=[r for r in ref if r["threshold"]==.6 and r["is_complete_window"]]
    valid=[r for r in sixty if r["unified_outcome"]!="censored"]
    return {"indices":len(ids),"raw_members":len(members),
            "a_clock_counts":dict(Counter(r["a_status"] for r in clock if r["event_id"] in ids)),
            "clusters_any_archive_new_low":len({x["cluster"] for x in members if x["archive_outcome"]=="new_low"}),
            "clusters_60_archive_new_low":len({x["cluster"] for x in members if x["threshold"]==.6 and x["archive_outcome"]=="new_low"}),
            "ref_60_complete_resolved":len(valid),"ref_60_complete_new_low":sum(x["unified_outcome"]=="new_low" for x in valid),
            "three_axes_joint_proven":0}


def stress_review(scenario, event_ids):
    seen=[]
    for design in scenario["pressure_design"]:
        if design["executed"] or not set(design["linked_event_ids"])<=event_ids:
            raise ValueError("unknown stress anchor or forbidden result")
        row={"id":design["id"],"existing_links":design["linked_event_ids"],
             "status":"设计可审计；未运行；历史锚只是片段，不证明联合机制。"}
        if design["id"]=="P2":
            row["precision"]="S0 P2 的19段是任意阈值；另列60%集合与统一折末结果。"
        seen.append(row)
    scenarios=scenario["cases"]
    if len({x["scenario_id"] for x in scenarios})!=8 or any(x["historical_full_matches"] or x["probability"] is not None for x in scenarios):
        raise ValueError("S0 scenarios or probabilities differ")
    return {"eight_cases":[{"id":x["scenario_id"],"full_joint_evidence":0,"state":"保留未知"} for x in scenarios],
            "stress":seen,"independent_forward":0}


def audit(inputs,code):
    spec=json.loads(inputs.fixed(code,CODE_SCOPE,"S1 冻结审计、截断及三种剔除规则"))
    s0=metrics(capture(inputs,S0,"v4-1-cycle-scenario-design","cycle-scenarios-v4-1-s0-01","results.json","S0 事件/情景覆盖"))
    s0_rows=rows(capture(inputs,S0,"v4-1-cycle-scenario-design","cycle-scenarios-v4-1-s0-01","evidence.csv","S0完整冻结事件矩阵"))
    events=[json.loads(r["full_event_json"]) for r in s0_rows]
    if len({x["event_id"] for x in events})!=spec["counts"]["events"]:
        raise ValueError("S0 event universe mismatch")
    for e,r in zip(events,s0_rows,strict=True):
        if (e["event_id"],e["start"],e["end_inclusive"],e["kind"])!=(r["id"],r["start"],r["end_inclusive"],r["kind"]):
            raise ValueError("S0 full JSON and CSV keys disagree")
    folds=sorted([x for x in events if x["kind"]=="btc_halving_interval"],key=lambda x:x["start"])
    clusters=[x for x in events if x["kind"]=="btc_drawdown_cluster"]
    if len(folds)!=spec["counts"]["halving_windows"] or len(clusters)!=spec["counts"]["drawdown_clusters"]:
        raise ValueError("frozen exposure windows or connected components differ")
    price=json.loads(inputs.fixed(V3,f"{CURRENT}/artifacts/btc_prices.json","BTC冻结快照"))
    parent=json.loads(inputs.fixed(V3,f"{CURRENT}/artifacts/protocol.json","v3冻结原口径"))
    source=rows(capture(inputs,M2,"v4-m2-btc-reset-description","multiscale-v4-m2-01","evidence.csv","M2全事件逐成员"))
    m2=metrics(capture(inputs,M2,"v4-m2-btc-reset-description","multiscale-v4-m2-01","results.json","M2冻结阈值及随访设定"))
    original,mapping=check_members(source,events,price,parent,m2["price-state-design"])
    if len(original)!=spec["counts"]["members"]:
        raise ValueError("unexpected fixed member population")
    clock=compare_clocks(events,inputs)
    member=outcomes(original,mapping,folds)
    baseline=compact_summary(events,member,clock)
    reference=price["BTC-REF"]
    largest=max(clusters,key=lambda x:sum(x["start"]<=d<=x["end_inclusive"] for d in reference))
    for other in clusters:
        if sum(largest["start"]<=d<=largest["end_inclusive"] for d in reference)==sum(other["start"]<=d<=other["end_inclusive"] for d in reference) and other["start"]<largest["start"]:
            largest=other
    support=json.loads(inputs.fixed(RECENT,"research_hub/projects/crypto-cycle-surface/research/sample-support-v1/results.json",
                                    "原 BTCUSDT C30 合格折评分原点"))
    cohort=next(r for r in support["horizons"] if r["scope"]=="c-spot" and r["horizon_days"]==30)
    fold=max([x for x in cohort["folds"] if x["complete"] and x["separated_labels"]>=2],
             key=lambda x:x["test_scored_origin_count"])
    fold_end=(date.fromisoformat(fold["end_exclusive"])-DAY).isoformat()
    sensitivity=[]
    for e in folds:
        if e["retrospective"]["event_detail"]["window"]=="complete":
            reduced=[x for x in events if not overlap(x,e["start"],e["end_inclusive"])]
            sensitivity.append({"drop":e["event_id"],**compact_summary(reduced,member,clock)})
    sensitivity.append({"drop":largest["event_id"],"basis":"max observed BTC-REF date count",
                        "days":sum(largest["start"]<=d<=largest["end_inclusive"] for d in reference),
                        **compact_summary([x for x in events if x!=largest],member,clock)})
    sensitivity.append({"drop":"largest_c30_complete_fold","start":fold["start"],"end_inclusive":fold_end,
                        "scorable_origins":fold["test_scored_origin_count"],
                        **compact_summary([x for x in events if not overlap(x,fold["start"],fold_end)],member,clock)})
    low60=sorted({x["cluster"] for x in member if x["threshold"]==.6 and x["archive_outcome"]=="new_low"})
    any_low=sorted({x["cluster"] for x in member if x["archive_outcome"]=="new_low"})
    pressure=stress_review(s0["scenario-design"],{e["event_id"] for e in events})
    premise=[
        {"question":"约四年内生风险重置","partial_support_ids":[x["event_id"] for x in folds if x["retrospective"]["event_detail"]["window"]=="complete"],
         "counterexample_ids":low60,"unidentified":"日期两端可见；风险重置幅度和底部不可从回撤确认。"},
        {"question":"变长宏观周期横跨多个BTC周期","partial_support_ids":["HALV-3","HALV-4","NBER-2020-02"],
         "counterexample_ids":[],"unidentified":"同一个开放事后标签不是政策、金融和内生条件相同；BTC完整共同宏观周期0。"},
        {"question":"宏观改善、出清与市场修复不同步","partial_support_ids":[x["event_id"] for x in events if x["capitulation_archive_receipt_days"]],
         "counterexample_ids":any_low,"unidentified":"C修复未确认；现有量与资金费无法证明出清、修复顺序。"},
        {"question":"技术投资延长经济周期","partial_support_ids":[],"counterexample_ids":[],
         "unidentified":"多年代可见资本开支及生产率时间带缺失，无可识别因果证据。"},
        {"question":"有限资金风险分档与动态储备","partial_support_ids":[],"counterexample_ids":low60,
         "unidentified":"S1不是资金实验；v3双账本未过，回撤反例仅表明底部不可由深度确认。"},
    ]
    for row in premise:
        if not set(row["partial_support_ids"]+row["counterexample_ids"])<={e["event_id"] for e in events}:
            raise ValueError("mechanism reference does not exist")
    known_public={"GDP初版","CPI初版","DGS10与广义美元","信用压力","全球净流动性","回撤／水下／SMA365","减半时间","MVRV"}
    route_records=s0["evidence-rebuild"]["routes"]
    if len(route_records)!=14:
        raise ValueError("frozen route registry differs")
    closure=[{"input":r["input"],"reconstruction":"可部分重构；须保留原公开/归档等级" if r["input"] in known_public
              else "缺合规历史版本或时点；先核查来源或未来取得实际收据",
              "minimum_gap":r["version_clock_requirements"],"first_possible_maturity":r["first_possible_maturity"],
              "future_receipts_required_for_forward":True,
              "independent_cycle_shortage_not_repaired_by_archive":True} for r in route_records]
    return {
        "frozen-event-audit":{"counts":spec["counts"],"verified_event_clock_rows":len(clock),"verified_raw_member_rows":len(member),
                              "validation":"逐成员独立复算并与M2及S0双重逐项核对。M1 A 两期时钟、资料龄与公开版日期重新校验。",
                              "a_clock_counts":baseline["a_clock_counts"],"members":member,"clock":clock,
                              "p2_archive_any_threshold_clusters":any_low,"p2_archive_60_threshold_clusters":low60},
        "mechanism-falsification":{"premises":premise,"base":baseline,"sensitivity":sensitivity,
             "by_halving_window":[{"id":e["event_id"],"window":e["retrospective"]["event_detail"]["window"],
             **compact_summary([x for x in events if e["start"]<=x["start"]<=e["end_inclusive"]],
                               [y for y in member if y["window"]==e["event_id"]],clock)} for e in folds]},
        "scenario-review":pressure,
        "closure-and-evidence":{"routes":closure,"local_source_sha256":inputs.local,"independent_forward":0,
                                "next_authorization":"S2补采及独立前瞻与S3效果各需授权，现有样本门槛不变。"}
    }


def output_pack(inputs,out,task,code,result):
    command=f"python -B -m research_hub.v41_s1 H:/Quant <empty-output-dir> --code {code}"
    manifest={"sources":list(inputs.pinned.values()),"assets":["BTC-REF","BTCUSDT","DGS10","USD","GDP","CPI","NBER"],
              "data_window":"固定S0事件全集；BTC至2026-12-09与M1月末时点",
              "visibility":"E1/E2事后与档案描述，严格缺口保留，独立前瞻为0。"}
    limits=["任意阈值和深侧反例共用行情且互相重叠，计数不是独立样本。",
            "A是公开方向观察；混合或零与端点缺失分开。无实际同时点政策期货验证。",
            "B/C不以价格或成交额替代，修复不存在与未知分开。",
            "压力仍是协议；无模拟、收益、预测、收集或交易。"]
    main=result["mechanism-falsification"]["base"]
    receipt=result["frozen-event-audit"]
    a=main["a_clock_counts"]
    full={"README.md":f"""# BTC v4.1 S1 冻结历史情景复核

在冻结102个索引与150个成员内逐项复算。A的公开方向锚改善 {a.get('improving',0)}、恶化 {a.get('deteriorating',0)}、混合或零 {a.get('mixed_or_zero',0)}、端点缺失 {a.get('missing_endpoints',0)}。三轴同证据仍为0。

任意阈值档案再创新低连通段 {len(receipt['p2_archive_any_threshold_clusters'])}，其中60%档 {len(receipt['p2_archive_60_threshold_clusters'])}。统一按完整参考价减半折末截断后，60%档 {main['ref_60_complete_resolved']} 个可判随访中 {main['ref_60_complete_new_low']} 个再创新低。这些事件不是独立市场样本。

[冻结任务](protocol.json) · [验证与反例](results.json) · [逐索引与成员](evidence.csv) · [输入](data_manifest.json) · [复算](reproduction.md) · [局限](limitations.md) · [账本](research_ledger.md)
""".encode()}
    payload={**{k:task[k] for k in ("protocol_version","project_id","task_id","task_version")},
             "run_id":RUN,"code_commit":code,"data_manifest":manifest,"experiment_results":[
             {"experiment_id":x["experiment_id"],"outcome":"S1冻结历史核对完成",
              "metrics":result[x["experiment_id"]]} for x in task["experiments"]],
             "baseline_results":["旧减半/96月安慰剂、回撤、均线、水下、三波动率及负面趋势保留。"],
             "failed_experiments":["完整三轴史证据为0；365日路径继续结案；未做效果检验。"],
             "robustness_results":["留一完整周期、删最大连通段、删原C30最大完整折后用同一规则复算。"],
             "limitations":limits,"evidence_refs":[x["ref"] for x in manifest["sources"]],
             "reproduction_command":command}
    csvout=io.StringIO(newline="")
    writer=csv.writer(csvout,lineterminator="\n")
    writer.writerow(("kind","id","record_json"))
    for name,records in (("event_clock",receipt["clock"]),("member",receipt["members"])):
        for row in records:
            writer.writerow((name,row.get("event_id",row.get("id")),json.dumps(row,ensure_ascii=False,sort_keys=True)))
    full.update({"results.json":document(payload),"protocol.json":document(task),"evidence.csv":csvout.getvalue().encode(),
                 "data_manifest.json":document(manifest),
                 "reproduction.md":f"# 复算\n\n签出 {code}，使用 Python、DuckDB、冻结量化本机归档。\n\n    {command}\n".encode(),
                 "limitations.md":("# 局限\n\n"+"".join(f"- {line}\n" for line in limits)).encode(),
                 "research_ledger.md":("# 账本\n\n只读S0固定全集。S0的P2历史链接是任意阈值再低，S1单列60%及折末截断。"
                                       "八格未知保持，六项压力仅检查设计与索引。"
                                       "S2采集和独立前瞻、S3效果及生产必须另获准入。".encode())})
    sealed,_=bundle(task,full,seal=True)
    out.mkdir(parents=True,exist_ok=False)
    for name,value in sealed.items():
        (out/name).write_bytes(value)
    print(document({"base":main,"sensitivity":result["mechanism-falsification"]["sensitivity"]}).decode(),end="")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--code",required=True)
    a=cli.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=a.code:
        raise ValueError("use verified code checkout")
    inp=Inputs(a.archive)
    s=Snapshot("origin",BRANCH)
    task=s.read(f"{task_path(PROJECT,TASK)}/task.json")
    if not task or task["author"]!="chatgpt-planning":
        raise ValueError("formal S1 Task missing")
    for link in task["source_refs"]:
        sha,path=link.split("/blob/",1)[1].split("/",1)
        inp.fixed(sha,path,"正式固定前置证据")
    output_pack(inp,a.output,task,a.code,audit(inp,a.code))
