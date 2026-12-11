"""M1 descriptive state coverage with prespecified event-pair representatives."""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
import io
from itertools import combinations, product
import json
from pathlib import Path
import statistics
import subprocess

from .contracts import document, validate
from .evidence import bundle
from .v4_m0 import Inputs, sha

SPEC = "research_hub/v42_m1_h2_prespec.json"
BANDS = ("DD00-20","DD20-40","DD40-60","DD60+")


def pinned(inputs, link, scope):
    commit,path=link.split("/blob/",1)[1].split("/",1)
    return inputs.fixed(commit,path,scope)


def check_inputs(inputs, spec):
    raw={}
    for key,ref in spec["inputs"].items():
        raw[key]=pinned(inputs,ref["ref"],ref.get("purpose",f"C级冻结归档 {key}"))
        if sha(raw[key])!=ref["sha256"]:
            raise ValueError(f"{key} source does not match preregistration")
    return raw


def table(raw):
    return csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))


def valid_decimal(text, lower=None, upper=None, positive=False):
    try:
        v=Decimal(text)
    except (InvalidOperation,TypeError):
        return None
    if not v.is_finite() or (positive and v<=0) or (lower is not None and v<lower) or (upper is not None and v>=upper):
        return None
    return v


def collect_market(raw, spec):
    prices={}
    mvrv={}
    for r in table(raw["price"]):
        day=r["utc_session"]
        if day in prices:
            raise ValueError(f"duplicate source price day {day}")
        close=valid_decimal(r["close"],positive=True)
        dd=valid_decimal(r["drawdown"],lower=0,upper=1)
        prices[day]=dd if close is not None else None
    for r in table(raw["mvrv"]):
        day=r["time"][:10]
        if day in mvrv:
            raise ValueError(f"duplicate source MVRV day {day}")
        mvrv[day]=valid_decimal(r["CapMVRVCur"],positive=True)

    ranges=[]
    for r in table(raw["event_index"]):
        if r["kind"]!="btc_drawdown_cluster":
            continue
        event=json.loads(r["full_event_json"])
        for member in event["retrospective"]["event_detail"]["members"]:
            if member["key"].startswith("BTC-REF/"):
                ranges.append((member["start"],member["end"],r["id"]))
    halving_days=spec["calendar"]["halvings"]
    lower=[Decimal(str(b[0])) for b in spec["calendar"]["bands"]]
    days=[]
    missing=Counter()
    all_days=sorted(prices.keys()|mvrv.keys())
    for key in all_days:
        if prices.get(key) is None or mvrv.get(key) is None:
            missing["missing_price_or_drawdown"]+=prices.get(key) is None
            missing["missing_mvrv"]+=mvrv.get(key) is None
            missing["excluded_union_days"]+=1
            continue
        matches={name for a,b,name in ranges if a<=key<=b}
        if len(matches)>1:
            raise ValueError(f"BTC-REF cluster membership overlaps on {key}")
        dd=prices[key]
        days.append({"day":key,"dd":dd,"mvrv":mvrv[key],"event":next(iter(matches),None),
                     "cycle":f"HALV-{bisect_right(halving_days,key)}","band":bisect_right(lower,dd)-1,
                     "warning":key in spec["preserved"]["unattributed"]})
    calendar=spec["calendar"]
    if (days[0]["day"],days[-1]["day"],len(days)) != (
            calendar["overlap_start"],calendar["overlap_end"],calendar["valid_join_count"]):
        raise ValueError("actual common window differs from the frozen coverage metadata")
    return days,dict(missing)


def matches_by_event(rows):
    buckets=[defaultdict(list) for _ in BANDS]
    for r in rows:
        if r["event"]:
            buckets[r["band"]][r["event"]].append(r)
    return buckets


def closest(left,right,field):
    # Rows are already in date order. Keep the first day for each tied right value.
    first={}
    for row in right:
        first.setdefault(row[field],row)
    ordered=sorted(first)
    best=None
    candidate=None
    for a in left:
        i=bisect_left(ordered,a[field])
        for j in (i-1,i):
            if not 0<=j<len(ordered):
                continue
            b=first[ordered[j]]
            gap=abs(a[field]-b[field]) if field=="dd" else ratio(a[field],b[field])
            key=(gap,a["day"],b["day"])
            if best is None or key<best:
                best=key
                candidate=(a,b)
    if candidate is None:
        raise ValueError("nonempty event buckets are required")
    return candidate


def ratio(a,b):
    return max(a,b)/min(a,b)


def compact_row(row):
    return {**row,"dd":str(row["dd"]),"mvrv":str(row["mvrv"]),"band":BANDS[row["band"]]}


def pairs(rows,spec):
    out=[]
    groups=matches_by_event(rows)
    same=spec["matching"]["same_drawdown"]
    inv=spec["matching"]["different_drawdown"]
    def row_result(group,a,b,status):
        return {"group":group,"left":compact_row(a),"right":compact_row(b),"status":status,
                "dd_delta":str(abs(a["dd"]-b["dd"])),"mvrv_ratio":str(ratio(a["mvrv"],b["mvrv"]))}
    for band,buckets in zip(BANDS,groups,strict=True):
        for ea,eb in combinations(sorted(buckets),2):
            a,b=closest(buckets[ea],buckets[eb],"dd")
            if abs(a["dd"]-b["dd"])>Decimal(str(same["max_dd_gap"])):
                status="NO_MATCHED_DD"
            else:
                status="STATE_DIFFERENT" if ratio(a["mvrv"],b["mvrv"])>=Decimal(str(same["min_mvrv_ratio"])) else "STATE_NOT_DIFFERENT"
            out.append(row_result(band,a,b,status))
    for i,j in combinations(range(len(groups)),2):
        if j-i<2:
            continue
        for ea,eb in product(sorted(groups[i]),sorted(groups[j])):
            if ea==eb:
                continue
            a,b=closest(groups[i][ea],groups[j][eb],"mvrv")
            if abs(a["dd"]-b["dd"])<Decimal(str(inv["min_dd_gap"])):
                status="INVERSE_DD_GAP_TOO_SMALL"
            else:
                status="INVERSE_STATE_SIMILAR" if ratio(a["mvrv"],b["mvrv"])<=Decimal(str(inv["max_mvrv_ratio"])) else "INVERSE_STATE_NOT_SIMILAR"
            out.append(row_result(f"{BANDS[i]}/{BANDS[j]}",a,b,status))
    return out


def support(rows,spec):
    counts=defaultdict(Counter)
    eligible=defaultdict(set)
    for p in rows:
        counts[p["group"]][p["status"]]+=1
        if p["status"]=="STATE_DIFFERENT":
            for end in ("left","right"):
                rr=p[end]
                if rr["cycle"] in spec["calendar"]["complete_intervals"]:
                    eligible[p["group"]].add((rr["event"],rr["cycle"]))
    result={}
    for label in (*BANDS,"DD00-20/DD40-60","DD00-20/DD60+","DD20-40/DD60+"):
        unique={e for e,_ in eligible[label]}
        cycles={c for _,c in eligible[label]}
        target=spec["matching"]["support"]
        result[label]={"status_counts":dict(counts[label]),"independent_events_in_complete_intervals":sorted(unique),
                       "complete_intervals":sorted(cycles),"total_event_pair_representatives":sum(counts[label].values()),
                       "minimum_met":len(unique)>=target["min_events_in_complete_intervals"] and
                                    len(cycles)>=target["min_complete_interval_count"]}
    return result


def coverage(rows,missing):
    used=[r for r in rows if r["event"]]
    band_counts=[]
    for i,label in enumerate(BANDS):
        group=[r for r in rows if r["band"]==i]
        assigned=[r for r in group if r["event"]]
        values=sorted(float(r["mvrv"]) for r in group)
        band_counts.append({"band":label,"all_days":len(group),"event_days":len(assigned),
                            "events":len({r["event"] for r in assigned}),
                            "daywise_mvrv_range":[values[0],values[-1]] if values else None,
                            "daywise_mvrv_median":statistics.median(values) if values else None,
                            "unknown_event_days":len(group)-len(assigned),
                            "event_days_by_cycle":dict(Counter(r["cycle"] for r in assigned))})
    events=Counter(r["event"] for r in used)
    periods=Counter(r["cycle"] for r in used)
    coverage_cells=Counter((r["event"],r["cycle"],BANDS[r["band"]]) for r in used)
    return {"joint_days":len(rows),"event_assigned_days":len(used),"unknown_events_days":len(rows)-len(used),
            "missing":missing,"bands":band_counts,"event_day_support":dict(sorted(events.items())),
            "interval_day_support":dict(sorted(periods.items())),
            "daily_origins_by_halving_interval":dict(sorted(Counter(r["cycle"] for r in rows).items())),
            "joint_day_first":rows[0]["day"],"joint_day_last":rows[-1]["day"],
            "distinct_event_clusters":len(events),
            "event_strata":[{"event":e,"cycle":c,"band":b,"days":n} for (e,c,b),n in sorted(coverage_cells.items())],
            "retained_price_definition_exceptions":[compact_row(r) for r in rows if r["warning"]]}


def analysis(raw,spec):
    rows,miss=collect_market(raw,spec)
    cov=coverage(rows,miss)
    event_days=cov["event_day_support"]
    cycle_days=cov["interval_day_support"]
    eligible={k:cycle_days.get(k,0) for k in spec["calendar"]["complete_intervals"]}
    if not event_days or not any(eligible.values()):
        raise ValueError("no preregistered cluster-interval path with observations")
    largest_event=min(event_days,key=lambda k:(-event_days[k],k))
    largest_cycle=min(eligible,key=lambda k:(-eligible[k],k))
    primary=pairs(rows,spec)
    views={"primary":support(primary,spec)}
    for name,exclude in [("drop_max_event",[r for r in rows if r["event"]!=largest_event]),
                         ("drop_max_interval",[r for r in rows if r["cycle"]!=largest_cycle])]:
        views[name]=support(pairs(exclude,spec),spec)
    robust=[b for b in BANDS if all(view[b]["minimum_met"] for view in views.values())]
    if robust:
        result="STATE_DIFFERENCE_WARRANTS_FURTHER_TESTING"
        reason="这些回撤档在原始样本、删最大事件及删最大完整区间后，仍达到固定跨事件和完整减半区间的最低描述支持。后续检验需另立授权。"
    else:
        result="INSUFFICIENT_ROBUST_SUPPORT"
        reason="没有回撤档在基准及两种剔除中均达到最小的跨事件和完整减半区间支持。"
    disposition={"classification":result,"reason":reason,"qualified_strata":robust,
                 "largest_event":largest_event,"largest_event_days":event_days[largest_event],
                 "largest_event_share_of_assigned_days":event_days[largest_event]/cov["event_assigned_days"],
                 "largest_complete_interval":largest_cycle,"largest_interval_days":eligible[largest_cycle],
                 "largest_interval_share_of_assigned_days":eligible[largest_cycle]/cov["event_assigned_days"],
                 "views":views,"old_365d":"CLOSED","strict_A_B_support":0,"actual_forward":0,"next_task":None}
    return cov,primary,disposition


def review_old(inputs,spec):
    for row in spec["novelty"]["prior"]:
        result=json.loads(pinned(inputs,row["run_ref"],f"{row['key']} 原底层结果"))
        review=json.loads(pinned(inputs,row["review_ref"],f"{row['key']} 固定裁决"))
        validate("review",review)
        if result["task_id"]!=review["task_id"] or result["run_id"]!=review["run_id"] or review["verdict"]!="ACCEPTED":
            raise ValueError(f"{row['key']} frozen relationship changed")
    if spec["novelty"]["decision"]!="PROCEED_DESCRIPTIVE":
        raise ValueError("non-duplication gate did not pass")


def build(spec_path,freeze,out,code):
    inputs=Inputs(Path("."))
    raw=inputs.fixed(freeze,spec_path,"结果前冻结的增量核验、日期、事件、阈值、配对及剔除")
    spec=json.loads(raw)
    task=json.loads(pinned(inputs,spec["task_ref"],"Planning 正式 Task"))
    validate("task",task)
    for link in task["source_refs"]:
        pinned(inputs,link,"Planning 固定输入或既有 Review")
    review_old(inputs,spec)
    sources=check_inputs(inputs,spec)
    cov,case_rows,disposition=analysis(sources,spec)
    metrics={"novelty-gate":spec["novelty"],
             "freeze-and-coverage":{"protocol_commit":freeze,"calendar":spec["calendar"],"coverage":cov,
                                    "source_versions":spec["inputs"]},
             "matched-state-counterexamples":{"matching":spec["matching"],"pair_count":len(case_rows),
                "counts":dict(Counter(r["status"] for r in case_rows)),"pair_record":"见 evidence.csv 的 pair 行，完整登记符合及不符合规则的代表"},
             "concentration-and-disposition":disposition}
    manifest={"sources":list(inputs.pinned.values()),"data_window":f"{cov['joint_day_first']} / {cov['joint_day_last']}，C级BTC参考档",
              "assets":["BTC-REF","Coin Metrics CapMVRVCur"],"visibility":"C级档案 L2 描述。没有已证 A/B 或前瞻原点。"}
    command=f"python -B -m research_hub.v42_m1_h2 <empty-output-dir> --code {code} --freeze {freeze}"
    limitations=["按日期比较归档而非同时点可用数据，历史A/B共同0。原365日仍结案，没有转用为未来收益或风险标签。",
                 "不同事件与减半区间是描述去重和集中度单元，不能据此假定独立性。同一事件可能参与多对，配对数不等于独立样本。",
                 "选择每一档的最近代表，将改变的原始口径、样本覆盖、最大事件影响分开留痕，不能推断因果或预测增量。",
                 "未取得直接Realized Cap。2022-09-09至12价格×供应差异原样保留，价格口径可能影响结果。直接字段未补齐。"]
    result={**{f:task[f] for f in ("protocol_version","project_id","task_id","task_version")},
            "run_id":spec["run_id"],"code_commit":code,"data_manifest":manifest,
            "experiment_results":[{"experiment_id":key,"outcome":"完成冻结归档描述","metrics":val} for key,val in metrics.items()],
            "baseline_results":["保留v3-M2a总体高相关和365日冻结负面证据。沿用M2/S0/S1固定事件及减半元数据。"],
            "failed_experiments":["无有效A/B或独立前瞻，本轮不开展效果检验。"],
            "robustness_results":["最大事件/区间按归档共同日数固定，逐个剔除后按预先冻结规则重配对。"],
            "limitations":limitations,"evidence_refs":[r["ref"] for r in manifest["sources"]],"reproduction_command":command}
    f=io.StringIO(newline="")
    w=csv.writer(f,lineterminator="\n")
    w.writerow(("kind","group","result","event_left","event_right","day_left","day_right","halv_left","halv_right","DD_left","DD_right","MVRV_left","MVRV_right","grade","version_or_detail"))
    for i in case_rows:
        a,b=i["left"],i["right"]
        warning=";four_date_flag" if a["warning"] or b["warning"] else ""
        # Results retain exact thresholds. These human-readable projections use 8 decimal places.
        w.writerow(("pair",i["group"],i["status"],a["event"],b["event"],a["day"],b["day"],a["cycle"],b["cycle"],
                    round(float(a["dd"]),8),round(float(b["dd"]),8),round(float(a["mvrv"]),8),round(float(b["mvrv"]),8),
                    "C",spec["inputs"]["mvrv"]["ref"].split("/blob/")[1][:12]+warning))
    for row in cov["event_strata"]:
        w.writerow(("event_coverage",row["band"],row["days"],row["event"],"","","",row["cycle"],"","","","","","C",""))
    for row in cov["retained_price_definition_exceptions"]:
        w.writerow(("unattributed_price_basis",row["band"],"PRESERVED",row["event"] or "","",""+row["day"],"",row["cycle"],"",
                    row["dd"],"",row["mvrv"],"","C","price-times-supply discrepancy; no edit"))
    for cut,groups in disposition["views"].items():
        for b,counts in groups.items():
            w.writerow(("sensitivity",b,str(counts["minimum_met"]),"","","","","","","","","","","C",
                        json.dumps({"cut":cut,**counts},ensure_ascii=False,separators=(",",":"))))
    readme=f"""# BTC v4.2-M1 估值状态覆盖与反例登记

**描述性裁决为 {disposition["classification"]}。** 原归档共有 {cov["joint_days"]:,} 个有效共同日，其中 {cov["event_assigned_days"]:,} 日分配至 {cov["distinct_event_clusters"]} 个既有回撤事件簇。逐档检查跨事件代表，样本及阈值预先冻结。两次剔除后均达最低支持的回撤档为 {", ".join(disposition["qualified_strata"]) or "无"}。

{disposition["reason"]} 严格时点及独立前瞻均为0。既有整体相关和365日结案保持。

[逐对状态与剔除](evidence.csv) · [覆盖及冻结参数](results.json) · [原Task](protocol.json) · [来源](data_manifest.json) · [复算](reproduction.md) · [限制](limitations.md) · [账本](research_ledger.md)
"""
    reproduction=f"""# 复算

获取既有冻结 Git 对象及代码 {code}。对照预分析提交 {freeze} 的数据 SHA、期望日期、阈值和配对规则，然后运行。

    {command}

编排顺序为非重复核验、日期和客观可用标记、事件覆盖、确定性配对及两种单独剔除。逐对结果对非共同支持和未过阈值均登记。代表从不同事件的两组日期中固定选取，每档可重用事件 ID 但不会把这些配对数当独立周期。源价格与 MVRV 数值用于状态描述。不存在后续日期收益或未来风险标签。
"""
    ledger=f"""# 研究账本

v3高冗余及365日停止记录保留。v4 M2 与 S1 定义事件，本轮不复算它们的未来结局。S2-A/B、E1关于覆盖与PIT的负面记录保持。M1新增的是冻结的双向描述性反例登记和重复检查。

{disposition["reason"]} 后续只可另行申请基于真实同版历史证据的研究价值评估，M3与原M1正式门槛继续生效。S2-E2暂缓，真实UTXO原型仍BLOCKED。
"""
    files={"README.md":readme.encode(),"results.json":document(result),"protocol.json":document(task),"evidence.csv":f.getvalue().encode(),
           "data_manifest.json":document(manifest),"reproduction.md":reproduction.encode(),
           "limitations.md":("# 限制\n\n"+"\n".join(f"- {x}" for x in limitations)+"\n").encode(),
           "research_ledger.md":ledger.encode()}
    sealed,_=bundle(task,files,seal=True)
    out.mkdir(parents=True,exist_ok=False)
    for name,v in sealed.items():
        (out/name).write_bytes(v)
    print(json.dumps({"result":disposition["classification"],"joint_days":cov["joint_days"],
                      "covered_event_days":cov["event_assigned_days"],"representatives":len(case_rows),
                      "case_counts":dict(Counter(i["status"] for i in case_rows)),
                      "max_event":disposition["largest_event"],"max_interval":disposition["largest_complete_interval"],
                      "robust":disposition["qualified_strata"],"csv_bytes":len(sealed["evidence.csv"])}))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--code",required=True)
    p.add_argument("--freeze",required=True)
    a=p.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=a.code:
        raise ValueError("use pinned code")
    subprocess.run(["git","merge-base","--is-ancestor",a.freeze,a.code],check=True)
    build("research_hub/v42_m1_h2_prespec.json",a.freeze,a.out,a.code)
