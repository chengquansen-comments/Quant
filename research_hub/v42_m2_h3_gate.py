"""Generate v4.2-M2's H3 non-duplication and definition-approval design audit."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess

from .contracts import document, validate
from .evidence import bundle
from .v4_m0 import Inputs, sha

TASK_COMMIT = "f80e8a0a5e110e997679a776bcb95035a6c73248"
TASK_PATH = "research_hub/inbox/crypto-v4-2-m2-h3-state-coverage.v1.json"
RUN = "crypto-v4-2-m2-h3-definition-gate-01"
V3 = "2a195c634d5675f2c3118ef23464d6354fe0f03c"
M3 = "930260efe6d0b727877fc1b2fb7ebfd2fe31f6c4"
ROOT = "research_hub/projects/crypto-cycle-surface/tasks"
PRIOR = [
    ("m3","v4-m3-recovery-clock-preregistration",
     "候选钟、载荷准入、共同输入及暖机、DD阈值两侧及剔除；仍需批准具体实现。",
     "覆盖与事件剔除是可支持性审计。未见经批准且实际执行的两个候选联合状态注册、异步和等回撤反例。"),
    ("s0","v4-1-cycle-scenario-design",
     "历史事件图谱，A/B/C 各轴时间与证据不足。",
     "已有事件标签和状态缺口设计，未见按统一且已批准的C1/C2逐日状态矩阵或联合反例。"),
    ("s1","v4-1-s1-historical-scenario-review",
     "复核冻结事件集合、回撤和重置叙述；严格联合为0，状态顺序仍待证。",
     "已有事件和剔除诊断，未见C1/C2同窗状态的分别出现、异步冲突与反例登记。"),
    ("s2ab","v4-1-s2-ab-evidence-rebuild",
     "现货与永续接收、载荷和版本时钟逐条证据；活动流量同源。",
     "证明样本归档和时间缺口，不决定两个候选是出现、未出现还是未知。"),
    ("m0","v4-2-m0-objective-and-validation-design",
     "H3设计与价格基线及反证，授权等级、效果准入与数据缺口。",
     "明确待验证问题，未执行联合状态、滞后或等回撤异常比较。"),
]

PENDING_SEMANTICS = [
    {"id":"C1.Q","title":"成交额90分位插值","frozen":"过去60完整日的成交额，90分位。",
     "open_choices":["有限样本最近秩第54顺位","对第54和55顺位作0.1权重的线性插值（Type 7）"],
     "proposal":"仅建议事前采用最近秩。严格使用冻结前60个连续完整 UTC 日，只使用报价成交额，排除当前日。无完整连续日时标 UNKNOWN。",
     "paper_check":"对纸面样本顺位01到60，最近秩阈值54，Type 7为54.1。值54.05在两种定义下可能不同。"},
    {"id":"C1.BOUNDARY","title":"边界及回撤条件","frozen":"回撤40%关注，单日确认。",
     "open_choices":["超阈值或等于阈值也触发","40%是分层关注还是先验事件过滤，边界是否包含"],
     "proposal":"仅建议比较符号严格大于阈，量异常本身单日标记。DD40作为主要关注层并保留全层计数；若旧协议将40%定义为过滤，则应批准明确的包含等号与过滤边界。日回撤只用冻结 BTC 现货资料。",
     "paper_check":"值恰等于阈的同一日，仅比较边界即可改变是否触发。"},
    {"id":"C2.DAY","title":"三个结算的 UTC 日和确认钟","frozen":"08:00、16:00和次日00:00的有符号结算和；容差1秒；UTC完成日次日00:15。",
     "open_choices":["00UTC结算如何映射到日期和日频确认记录","重复、缺席、移时结算及引用覆盖规则；等界与四钟历史可见性"],
     "proposal":"仅建议把三笔分别分配到同一归档完成日，±1秒内每槽要求唯一冻结同品种值，重复或缺槽为UNKNOWN。另存结算、首次公布、实际接收、规范化提交与manifest可见；C级归档只做归属，不证明当日可读。Z2 UTC20独立。",
     "paper_check":"D+1的00:00归属D的签名总和。将它改记D+1就改变D的完整度及两次确认的日期。"},
    {"id":"C2.BAND","title":"资金费中位带、方向与边界","frozen":"过去21日绝对值中位带、有符号三次结算，先越界再回归。",
     "open_choices":["每天有符号和的绝对值中位数","三笔各绝对值的日总额中位数或其他带宽","越界与回归等于带宽如何处理"],
     "proposal":"仅建议先求每日有符号和 f(D)，以其绝对值为幅度，带宽是前21个连续完整日 |f| 的中位数，作为相对零的对称带；先越界严格大于 B，回归包含等号。零带、缺窗及异常槽条件需一并批准。",
     "paper_check":"纸面三笔 +0.01、0、−0.01，先求签名和再取绝对值是0；逐笔绝对值求和是0.02。"},
    {"id":"C2.LAG","title":"带宽更新及恢复确认状态","frozen":"先越界，随后两个完成日均回归。",
     "open_choices":["越界日锚定带宽或每确认日使用其自身前21日带宽","两确认日是否紧接越界、可等待窗口、隔日/缺失重置及重复触发"],
     "proposal":"仅建议每个判定日只取该日前21完整日，将首次越界作为待确认。如果下一连续完整日仍在外则不确认；首次回带后须连续两日均在带内，第二日且四钟齐时才登记恢复。缺日使状态未知并清除跟踪连续性。明确是否需要等待上限、如何重新武装及持久状态是否仅在事件内有效。",
     "paper_check":"带宽分别为0.005、0.008，随后第2日|f|=0.006。用每日滚动带是回带，锚定首日带不回带。若中间一日缺失，两日连续性也不能自动成立。"},
]

APPROVAL = {
    "status":"DEFINITION_APPROVAL_REQUIRED",
    "selectable_proposals_only":PENDING_SEMANTICS,
    "clocks":["UTC现货完成日、08/16/次日00 UTC结算、研究截止次日00:15。Z2 UTC20和实际执行钟独立。",
              "字段发生/结算、公开、实际接收、规范化提交和最终可见必须分别登记。当前缺版本与接收链；归档级时钟不能升格。"],
    "later_required":["Planning独立审阅后确定唯一口径及边界，包括C1分位和C2聚合定义、带宽、滞后、日频跟踪及缺失重置。",
                      "另获授权和正式Task后，在看新增结果前冻结原始输入、数据版本、共同窗、暖机、UTC日界、最小支持和所有剔除规则。",
                      "明确输入/版本覆盖不足、状态无增量或依赖单事件时的停止条件；不依结果调整。"],
    "no_approved_selection":True,
}

STATE_DESIGN = {
    "status":"NOT_RUN_DEFINITION_APPROVAL_REQUIRED",
    "labels":["TRUE 已知并满足条件","FALSE 所有时钟和依赖已知且不满足定义","UNKNOWN 缺原始输入/版本/依赖/暖机；保留原因"],
    "cross_table":[[a,b,"已知联合" if "UNKNOWN" not in (a,b) else "待证/未知"]
                   for a in ("TRUE","FALSE","UNKNOWN") for b in ("TRUE","FALSE","UNKNOWN")],
    "equal_drawdown":"计划沿原20/40/60档记同钟、跨冻结事件的不同 C1/C2 组合。档内最大可比回撤差、代表和并列日的确定性规则需要批准并事前冻结。",
    "asynchrony":"分开同日出现、跨日延迟、反向顺序、同日不一致和缺证。C1=FALSE/C2=TRUE 仅说明同日没有达到量异常规则；缺C1绝不解释为之前从未异常。",
    "support":"建议比较共同可证C级日和独立DD事件簇；至少3簇及2个完整减半区间作为待批的强跨周期描述边界。只有单区间时可登记限定样本，不能给强跨周期结论。支持仍不足则停止当前分支。",
    "exclusions":"拟按事前可证共同日支持找最大事件与最大完整减半区间，数量相同固定按原编号最小。分别剔除并重新汇总相同冻结规则，未获准时不运行。",
    "number_of_calculated_states":None,
    "number_of_matched_examples":None,
    "concentration_metrics":None,
    "no_new_future_labels":True
}


def fixed_url(inputs, url, note):
    commit,path=url.split("/blob/",1)[1].split("/",1)
    return inputs.fixed(commit,path,note)


def refs_and_data(inputs,task):
    reviews={}
    official_results={}
    for url in task["source_refs"]:
        b=fixed_url(inputs,url,"Planning 固定引用")
        if url.endswith(".review.v1.json"):
            j=json.loads(b)
            validate("review",j)
            reviews[j["task_id"]]=(url,j)
    items=[]
    for key,name,old_answer,new_question in PRIOR:
        review_ref,review=reviews[name]
        link=next(x for x in review["evidence_refs"] if x.endswith("/results.json"))
        result=json.loads(fixed_url(inputs,link,f"{key} 底层固定交付"))
        if result["task_id"]!=name or result["run_id"]!=review["run_id"] or review["verdict"]!="ACCEPTED":
            raise ValueError("unexpected frozen predecessor disposition")
        official_results[key]=result
        items.append({"prior":key,"task":name,"review":review_ref,"result":link,
                      "experiment_ids":[x["experiment_id"] for x in result["experiment_results"]],
                      "prior_scope":old_answer,"difference":new_question})
    return items,official_results


def collect_meta(inputs,old):
    m3={r["experiment_id"]:r["metrics"] for r in old["m3"]["experiment_results"]}
    ab={r["experiment_id"]:r["metrics"] for r in old["s2ab"]["experiment_results"]}
    scope=json.loads(inputs.fixed(M3,"research_hub/v4_m3_scope.json","M3实际冻结初版范围，含C1/C2旧公式"))
    if scope!=m3["preregistration"]:
        raise ValueError("M3 published scope does not match its analysis manifest")
    windows=m3["support-count"]["windows"]
    def triple(key):
        w=windows[key]
        return [w["total"],w["separated"],w["complete_folds"]]
    joint=triple("30/joint_archive")
    strict=triple("30/joint_strict_first_public")
    parent=triple("30/parent")
    deep=next(x for x in windows["30/joint_archive"]["threshold_sides"] if x["threshold"]==0.6 and x["side"]=="ge")
    if joint!=[2324,76,1] or parent!=[2342,77,1] or strict!=[0,0,0]:
        raise ValueError("inherited support records differ from the formal Task")
    if [deep[k] for k in ("origins","separated","without_max_event","without_max_fold")]!=[350,14,5,0]:
        raise ValueError("inherited deep side support differs from the formal Task")
    agg=ab["market-payload-audit"]
    clocks=ab["market-clock-rebuild"]
    dd=inputs.fixed(V3,"data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery/factors/BTCUSDT.csv",
                    "既有BTCUSDT冻结回撤文件，仅读取摘要")
    prior_events=next(v for r,v in inputs.pinned.items() if "/v4-1-cycle-scenario-design/" in r and r.endswith("results.json"))
    sha0,p0=prior_events["ref"].split("/blob/",1)[1].split("/",1)
    idx=p0.rsplit("/",1)[0]+"/evidence.csv"
    raw_index=inputs.fixed(sha0,idx,"原S0事件/减半区间索引，仅读取摘要")
    meta={"existing_only":True,"state_scoring_performed":False,
          "old_support_metric":"M3 30日归档支持，包含旧暖机和正式标签资格。不能当新L2实际状态数组。",
          "binance_archive_joint":joint,"binance_parent":parent,"strict_joint":strict,"deep_side":deep,
          "normalized_aggregate":{"generation":agg["generation"],"verified_spot_quote_days":agg["matched_distinct_keys"]["quote"],
             "verified_spot_taker_quote_days":agg["matched_distinct_keys"]["taker"],
             "expected_spot_days":agg["expected_spot_days"],"matching_funding_ticks":agg["matched_distinct_keys"]["funding"],
             "funding_nominal_slots_missing":agg["funding_8h_slots_missing"],
             "funding_observed_spacing_ms":agg["funding_min_max_actual_spacing_ms"],
             "same_version_public_proven":clocks["same_version_public_proven"],
             "same_version_binance_commit_proven":clocks["same_version_binance_commit_proven"],
             "near_funding_settlement_rows":clocks["near_funding_settlement_rows"],
             "restriction":"成交额和主动成交额源自同一载荷。不从相邻字段生成新指标；原始文件哈希不在本轮重新计算。"},
          "frozen_dd_file_sha256":sha(dd),"frozen_event_index_sha256":sha(raw_index),
          "new_C1_C2_joint_window":None,"new_warmup_qualified_support":None,
          "old_365d":"CLOSED","M1_macro_min_complete_cycles":2,"M3_gate":scope["effect_gate"],
          "independent_forward":0,"E2":"DEFERRED","R1_real_UTXO":"BLOCKED"}
    return scope,meta


def build(out,code):
    inputs=Inputs(Path("."))
    task=json.loads(inputs.fixed(TASK_COMMIT,TASK_PATH,"Planning 正式M2定义门槛任务"))
    validate("task",task)
    if "本Task不补授定义批准" not in task["hypothesis"]:
        raise ValueError("Task is not the definition-only authorization")
    previous,old=refs_and_data(inputs,task)
    scope,meta=collect_meta(inputs,old)
    phase={
        "novelty-gate":{"classification":"DISTINCT_QUESTION_NOT_PREVIOUSLY_ANSWERED",
                        "inherited_evidence":previous,
                        "unanswered":"固定事件簇的同回撤区间内，两个候选实际是否异步、冲突和未知，剔除最大事件和区间后是否仍可描述。这个问题与原暖机可用性、未来回落及事件结果不同。"},
        "definition-approval-gate":{"disposition":APPROVAL["status"],"old_preregistration":scope,**APPROVAL},
        "conditional-prespec-and-support":{"frozen_support_only":meta,"future_approval_items":APPROVAL["later_required"],
             "pending_support_design":STATE_DESIGN["support"],"pending_cut_design":STATE_DESIGN["exclusions"],
             "candidate_calculated":False},
        "conditional-state-description":STATE_DESIGN,
    }
    if set(phase)!={e["experiment_id"] for e in task["experiments"]}:
        raise ValueError("Definition gate differs from approved task")
    manifest={"sources":list(inputs.pinned.values()),"data_window":"本轮仅读冻结预注册、已发表结果、固定回撤和事件索引字节摘要",
              "assets":["BTCUSDT spot quote archive","BTCUSDT USD-M funding archive"],
              "visibility":"待批L2设计；未判断新状态、回撤反例、异步、暖机及剔除结果"}
    command=f"python -B -m research_hub.v42_m2_h3_gate <empty-output-dir> --code {code}"
    limits=["纸面例只说明口径差异。建议口径各项仍待批准，非唯一现行实现。",
            "旧暖机/折元数据不等于新的状态覆盖。字段为null表未运行，不能解释为共同状态为零。",
            "C级归档同日可能标注实际发生日期，尚无足够时点、版本及提交证据用于正式效果。"]
    record={**{k:task[k] for k in ("protocol_version","project_id","task_id","task_version")},
            "run_id":RUN,"code_commit":code,"data_manifest":manifest,
            "experiment_results":[{"experiment_id":p["experiment_id"],
                "outcome":"未运行，定义仍待批" if p["experiment_id"]=="conditional-state-description" else "完成门槛核验",
                "metrics":phase[p["experiment_id"]]} for p in task["experiments"]],
            "baseline_results":["原M3趋势负增量、30日MAE MSE及Vol30/Down30/EWMA强基线，原M1/M3及365日停止口径保持。"],
            "failed_experiments":["DEFINITION_APPROVAL_REQUIRED，是预设结案路径。未执行状态覆盖、反例或真实剔除。"],
            "robustness_results":["只设计同回撤控制、共同窗缺失处理和两种单独剔除。实际支持未计算。"],
            "limitations":limits,"evidence_refs":[r["ref"] for r in manifest["sources"]],"reproduction_command":command}
    buf=io.StringIO(newline="")
    w=csv.writer(buf,lineterminator="\n")
    w.writerow(("kind","id","status","detail","reference"))
    for r in previous:
        w.writerow(("nondup",""+r["prior"],"REVIEWED",r["prior_scope"]+" "+r["difference"],r["review"]))
    for r in PENDING_SEMANTICS:
        w.writerow(("definition",r["id"],"PENDING_APPROVAL",json.dumps(r,ensure_ascii=False), ""))
    for label,values in (("30d_joint",meta["binance_archive_joint"]),("30d_parent",meta["binance_parent"]),
                         ("30d_strict",meta["strict_joint"]),("normalized_archive",meta["normalized_aggregate"])):
        w.writerow(("old_coverage",label,"FROZEN_METADATA",json.dumps(values,ensure_ascii=False),""))
    for key in ("equal_drawdown","asynchrony","support","exclusions"):
        w.writerow(("conditional",key,STATE_DESIGN["status"],STATE_DESIGN[key],""))
    readme="""# BTC v4.2-M2 H3 定义批准门槛

**DEFINITION_APPROVAL_REQUIRED。** 既有研究覆盖原M3候选、覆盖、回撤分层和事件审计，尚无按明确且已批准的 C1/C2 定义生成的联合状态证据。新增可检验的问题是同回撤下的市场状态差异与出清、修复的异步。先结案于定义核验。

C1的分位算法、相等边界、40%关注方式及 C2的带宽、延迟、连续日、恢复确认和缺失语义仍须批准。逐项保留备选、建议与纸面验证例。未运行联合状态、配对、暖机后支持和剔除。原旧覆盖数字仅作元数据。

[结构化门槛与待批协议](results.json) · [逐项证据](evidence.csv) · [原任务](protocol.json) · [来源](data_manifest.json) · [复核](reproduction.md) · [限制](limitations.md) · [账本](research_ledger.md)
"""
    reproduction=f"""# 复核

签出固定代码 {code}，从现有冻结 Git 对象生成同样八文件。

    {command}

复算只读取固定协议、研究汇总、事件及价格文件摘要，不读取行情以计算候选状态。核对旧门槛、两个候选的明确部分及待批准项，纸面例与实际覆盖分列。
"""
    ledger="""# 研究账本

M2完成定义核验。C1/C2尚无唯一获批实现，状态覆盖、反例与剔除未运行。待Planning独立审阅、用户明确后续授权并发布另一正式Task，再在结果前锁定数据版本、可见钟、暖机、共同窗、阈值及所有失败/未知规则。

原365日保持结案，M1/M3正式门槛继续生效。S2-E2暂缓，真实UTXO原型仍BLOCKED。
"""
    payload={"README.md":readme.encode(),"results.json":document(record),"protocol.json":document(task),
             "evidence.csv":buf.getvalue().encode(),"data_manifest.json":document(manifest),
             "reproduction.md":reproduction.encode(),"research_ledger.md":ledger.encode(),
             "limitations.md":("# 限制\n\n"+"\n".join(f"- {i}" for i in limits)+"\n").encode()}
    bundle_files,_=bundle(task,payload,seal=True)
    out.mkdir(parents=True,exist_ok=False)
    for name,val in bundle_files.items():
        (out/name).write_bytes(val)
    print(json.dumps({"disposition":APPROVAL["status"],"predecessors_reviewed":len(previous),
                      "pending_definition_items":len(PENDING_SEMANTICS),
                      "state_analysis":STATE_DESIGN["status"],"sources":len(manifest["sources"])}))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--code",required=True)
    a=p.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=a.code:
        raise ValueError("use pinned code")
    build(a.out,a.code)
