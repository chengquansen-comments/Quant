"""S2-E1 point-in-time source audit. Reproduce only from evidence cards and frozen Git data."""
import argparse
import csv
import io
import json
import subprocess
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from .contracts import document, validate
from .evidence import bundle
from .v4_m0 import CURRENT, Inputs, V3, sha
from .v4_m3 import groups

SOURCES = "research_hub/v41_s2e1_sources.json"
H = 30
D = timedelta(days=1)


def window_support(data, protocol, bounds):
    rows = list(csv.DictReader(io.StringIO(data.decode())))
    days = [date.fromisoformat(row["utc_session"]) for row in rows]
    if any(b-a != D for a,b in zip(days,days[1:])):
        raise ValueError("frozen daily grid has a calendar gap")
    columns = {k for cols in protocol["C"]["models"].values() for k in cols} | {"close"}
    left_bound, right_bound = map(date.fromisoformat,bounds)
    calendar_common = [i for i,r in enumerate(rows) if left_bound<=days[i]<=right_bound and all(r[k] for k in columns)]
    mature = {i for i in calendar_common if i+H+1<len(rows) and all(r["close"] for r in rows[i:i+H+2])}
    v = protocol["validation"]
    starts = v["fold_starts"]
    folds = []
    scored = []
    for start,end in zip(starts,[*starts[1:],None],strict=True):
        left = days.index(date.fromisoformat(start))
        right = days.index(date.fromisoformat(end)) if end else len(days)
        train = sum(i<max(0,left-2*H-1) for i in mature)
        test = [i for i in range(left,max(left,right-H-1)) if i in mature]
        used = test if train>=v["stats"]["minimum_n"] else []
        selected = groups(used,H)
        folds.append({"start":start,"end_exclusive":end,"complete_original_fold":start in v["complete_test_folds"],
                      "training_mature_origins":train,"test_mature_before_training_gate":len(test),
                      "test_scorable_origins":len(used),"separated":selected,"begin_index":left,"end_index":right,
                      "qualifies_complete_fold":start in v["complete_test_folds"] and selected>=2})
        scored.extend(used)
    sides = []
    for threshold in v["price_time_cells"]["drawdown_edges"]:
        episodes = {}
        last = None
        anchor = 0
        for i,r in enumerate(rows):
            side = float(r["drawdown"])>=threshold if r["drawdown"] else None
            if side != last:
                anchor, last = i, side
            episodes[i] = (side,anchor)
        for side in (False,True):
            points = [i for i in scored if episodes[i][0] == side]
            freq = Counter(episodes[i][1] for i in points)
            big = max(freq,key=lambda i:(freq[i],-i),default=None)
            largest_fold = max(folds,key=lambda f:sum(f["begin_index"]<=i<f["end_index"] for i in points))
            sides.append({"drawdown":threshold,"side":"ge" if side else "lt","origins":len(points),
                          "events":len(freq),"separated":groups(points,H),
                          "largest_event_start":days[big].isoformat() if big is not None else None,
                          "largest_event_share":freq[big]/len(points) if points else None,
                          "largest_fold_start":largest_fold["start"] if points else None,
                          "largest_fold_share":sum(largest_fold["begin_index"]<=i<largest_fold["end_index"] for i in points)/len(points) if points else None,
                          "separated_after_largest_event":groups([i for i in points if episodes[i][1]!=big],H),
                          "separated_after_largest_fold":groups([i for i in points if not largest_fold["begin_index"]<=i<largest_fold["end_index"]],H)})
    halvings = [date.fromisoformat(d) for d in ["2012-11-28",*starts]]
    return {"bounds":bounds,"hypothetical_calendar_days":(right_bound-left_bound).days+1,
            "complete_halving_intervals_in_calendar_window":sum(left_bound<=a and b<=right_bound for a,b in zip(halvings,halvings[1:])),
            "first_common_price_origin":days[calendar_common[0]].isoformat() if calendar_common else None,
            "last_common_price_origin":days[calendar_common[-1]].isoformat() if calendar_common else None,
            "common_pre_label":len(calendar_common),"mature_contiguous_price_before_fold_and_train":len(mature),
            "scorable_origins":len(scored),"separated":groups(scored,H),
            "eligible_complete_folds":sum(f["qualifies_complete_fold"] for f in folds),
            "folds":folds,"threshold_sides":sides}


def run(spec,out,code):
    cfg = json.loads(Path(spec).read_bytes())
    if cfg["frozen_sample_design"]["limits"]["total_usd"] != 0:
        raise ValueError("E2 design must remain zero cost")
    inputs = Inputs(Path("."))
    task = json.loads(inputs.fixed(cfg["task_commit"],cfg["task_path"],"Planning E1 正式任务"))
    validate("task",task)
    for ref in task["source_refs"]:
        commit,path = ref.split("/blob/",1)[1].split("/",1)
        inputs.fixed(commit,path,"正式 Task 固定引用")
    prior_path = ("research_hub/projects/crypto-cycle-surface/tasks/v4-1-s2-ab-evidence-rebuild/"
                  "runs/cycle-scenarios-v4-1-s2-ab-01/results.json")
    parent = json.loads(inputs.fixed(cfg["evidence_commit"],prior_path,"继承原 A/B 逐行及支持"))
    old = {x["experiment_id"]:x["metrics"] for x in parent["experiment_results"]}
    protocol = json.loads(inputs.fixed(V3,f"{CURRENT}/artifacts/protocol.json","30日 MAE 原冻结折及时间隔离"))
    binance = inputs.fixed(V3,f"{CURRENT}/factors/BTCUSDT.csv","冻结 Binance C 价格与基线输入")
    reference = inputs.fixed(V3,f"{CURRENT}/factors/BTC-REF.csv","BTC-REF 用于假设边界敏感性")
    short = ["2025-07-01",cfg["anchor_cutoff"]]
    full = [cfg["frozen_sample_design"]["windows"][0][0],cfg["anchor_cutoff"]]
    cases = {"glassnode_standard_binance_optimistic":window_support(binance,protocol,short),
             "glassnode_standard_ref_only_optimistic":window_support(reference,protocol,short),
             "full_existing_archive_envelope_binance":window_support(binance,protocol,full),
             "full_existing_archive_envelope_ref_only":window_support(reference,protocol,full)}
    if any(cases[k]["eligible_complete_folds"] for k in cases if k.startswith("glassnode_standard")):
        raise ValueError("late PIT window unexpectedly qualified a historical complete fold")
    previous = old["support-recount"]
    frozen = {k:[row["total"],row["separated"],row["complete_folds"]]
              for k,row in previous["windows"].items() if k.startswith("30/")}
    if frozen["30/archive"]!=[2324,76,1] or frozen["30/binance_parent"]!=[2342,77,1]:
        raise ValueError("prior fixed counts do not match")
    cards = cfg["cards"]
    if len({r["id"] for r in cards}) != len(cards):
        raise ValueError("source card IDs must be unique")
    card_hash = sha(document(cards))
    signed = [{"ref":r["url"],"sha256":r["source_sha256"],"scope":"公开文档固定原字节摘要，不含数据样本"}
              for r in cards if r["source_sha256"]]
    cfg_pin = f"https://github.com/chengquansen-comments/Quant/blob/{code}/{spec}"
    links = list(inputs.pinned.values())+signed+[
        {"ref":cfg_pin,"sha256":sha(document(cfg)),"scope":"结构化文档卡及样本设计，按 Research Hub canonical JSON 计算"}]
    matrix = [
        {"route":"CM 标准日频","status":"归档定义可验，历史 PIT 待证","ids":["CapMVRVCur","CapRealUSD","CapMrktCurUSD"],
         "start_end":"MVRV已冻结观察 2010-07-18 至 2026-05-23；直接 Cap 的同版/PIT 首末未知",
         "cadence":"1d","first_release":"逐日首次公开与前驱未核；NDP 1.0 是指标发布版次，00:00 是完成/计算边界",
         "version_attestation":"未见目标指标的历史逐点首发档、签名或公开修订链；状态页和一般 review 字段不足",
         "license_cost":"社区免费且 CC BY-NC 4.0；机构权益及是否有免费合格配对样本待核，Pro实际报价未公布",
         "action":"暂停样本；如出现合规免费同版首发归档，按另行授权的小样验证",
         "docs":["cm-realized","cm-mvrv","cm-time","cm-catalog","cm-status","cm-api","cm-license","cc-license","cm-pro","cm-price","cm-pro-terms"]},
        {"route":"Glassnode 标准市场","status":"标准定义可验，7月扩展只给有条件边界","ids":["market/mvrv","market/marketcap_realized_usd"],
         "start_end":"普通档和两标准 PIT 精确首末未核。早清单未见标准 pair，若按2025-07扩展，保守起点待逐项确认；上界计算用最早可能月首",
         "cadence":"评估 24h；标准市场档和 PIT 的套餐频率及到账时间单独核验",
         "first_release":"computed_at 自2024-09对部分数据可见，和 API 发布之间有滞后，统计分位不做硬时钟",
         "version_attestation":"标准精确 PIT 指标 ID 未在核到的公开目录中确认，逐点 publish/版本/签名未知",
         "license_cost":"Advanced 49 美元/月年付无 PIT；Professional 584 美元/月起年付未税，目标数据权限/额度/价格待核",
         "action":"该路线在原历史折几何不足；暂缓，不为对照开试用或购买",
         "docs":["gn-standard","gn-pit","gn-reorg","gn-pricing","gn-api-access","gn-license"]},
        {"route":"Glassnode 实体调整旧 PIT","status":"供应商声明有同类直发 PIT，仍待证明同口径版本配对","ids":["indicators/mvrv_account_based_pit","indicators/rcap_account_based_pit"],
         "start_end":"都在2025-07以前名单，但各 BTC 日频精确同窗、首尾及此前是否有计算/发布字段未知",
         "cadence":"仅拟用24h，后者文档另列10m/1h",
         "first_release":"只追加的首次计算状态描述不证明首次可用；两条同版、时钟及元数据逐行未核",
         "version_attestation":"实体聚类、内部转移排除、价格版次和确认/重组另核，未见同版分母承诺或逐日签名",
         "license_cost":"属于专业权限候选，未发现合规免费公开小样承诺；存储、再分发、审阅和价格待确认",
         "action":"保留为明确的同源候选接口，不与标准系列混用、不增加候选预算；有合法零费用时点样本才申请 E2",
         "docs":["gn-pit","gn-legacy","gn-reorg","gn-pricing","gn-license"]}
    ]
    definitions = {"direct":"供应商独立给出的 Realized Cap 字段。标准 UTXO 口径对给定当期状态下全部可计入输出 × 各自创建日期的价格聚合；实体调整另排除估计的实体内转移。",
                   "implicit":"同发布版本的 Market Cap / MVRV。只是恒等式，两变量共享价格及成本基底，不能算独立信息或验证直接值。",
                   "reconstructed":"用合法原始链的高度/块哈希、当时确认状态、输出创建时间、当时可见价格版本及修订链独立复算。只有今天的规范链及当前价格归档时仅能作描述级。",
                   "strict_A":"同版发布、历史实际接收、规范化提交和可见均不晚于完成日次日00:15 UTC；交易系统 Z2 原时钟独立。",
                   "public_B":"合法首版及历史实际可用时点可以重构。官方签名或独立的发布日期日志可绑定内容；本机今后计算的哈希只能绑定当前字节。",
                   "C":"当前归档或历史回填，可描述。",
                   "D":"缺记录、版本相关时钟或需未来真实接收；本次无新样本。",
                   "known_unattributed_second_window_dates":["2022-09-09","2022-09-10","2022-09-11","2022-09-12"],
                   "gaps":"保留币量定义、供应取样、价格源/版次、确认深度、重组/修订、前驱、再分发权限和特定时点证明的未知。"}
    support = {"inputs":"原C字段、完整30日标签路径、训练标签隔离与原折保留。仅为每一窗口内假定所有候选值同版合格的日历覆盖上界。",
               "hypothetical":cases,"unchanged_binance_archive_counts":frozen,
               "prior_deep_archive":previous["deep_archive"],"prior_reference_only":previous["reference_coverage_only"],
               "actual_verified_A":{"origins":0,"separated":0,"folds":0},"actual_verified_B":{"origins":0,"separated":0,"folds":0},
               "legacy_pit_earliest_both":None,"macro_joint_complete_periods":0,"independent_forward":0,
               "m3_gate":previous["frozen_admission"],"old_365_closed":True}
    addendum=cfg["frozen_sample_design"]
    addendum["decision"] = "暂缓 E2 及采购。公开资料不足以证明一个候选来源能合法零费提供覆盖两窗的同版首发样本。若将来确认，再单独向用户申请一来源有限样本，保持样本失败可结案。"
    manifest={"sources":links,"data_window":"两历史区间及既有冻结BTC日因子；文档采信时点见来源卡",
              "assets":["BTC"],"visibility":"文档、已冻结归档、假设上界、实际A/B分列"}
    metrics={"public-source-matrix":{"matrix":matrix,"document_cards":cards,"canonical_cards_sha256":card_hash,
                 "external_spend_usd":0,"data_endpoint_requests":0,"data_rows_received":0},
             "definition-and-clock":definitions,"coverage-upper-bound":support,
             "bounded-sample-design":addendum}
    command=f"python -B -m research_hub.v41_s2e1 <empty-output-dir> --code {code}"
    limitations=["页面声明与文档统计为产品证据，不是实际同版观测。部分页面不公开精确更新日，保存查阅UTC、特定标题/章节口径和归纳摘要；文档原字节哈希仅用于四个公开固定 Git 文档。","价格为可见公开起价，套餐、额度、权限和合规样本实际情况依书面授权；未联系或试用。","覆盖上界使用冻结价格/基线，无新增指标、预测或调整。更长历史同源数据不能产生额外独立市场周期；BTC-REF不替代 Binance。","四个价格乘供应差异仍未归因；直接 Realized Cap 不得由隐含量替代。"]
    report={**{k:task[k] for k in ("protocol_version","project_id","task_id","task_version")},
            "run_id":cfg["run_id"],"code_commit":code,"data_manifest":manifest,
            "experiment_results":[{"experiment_id":x["experiment_id"],"outcome":"完成公开文档可行性审计",
                                   "metrics":metrics[x["experiment_id"]]} for x in task["experiments"]],
            "baseline_results":["Binance联合2324/76/1；父2342/77/1；BTC-REF仅参考3713/122/2；深侧350/14，删最大事件5、删最大折0。"],
            "failed_experiments":["未从公开文档证实任一候选有目标样本可合法零费获取并穿越两历史区间；A/B均0，尚无效果准入。"],
            "robustness_results":["沿用30日成熟、31日分离、原训练/折隔离、20/40/60深跌两侧与删最大事件/折，分别显示日历/训练上界。"],
            "limitations":limitations,"evidence_refs":list(dict.fromkeys(r["ref"] for r in links)),
            "reproduction_command":command}
    data = io.StringIO(newline="")
    w = csv.writer(data,lineterminator="\n")
    w.writerow(("type","id","scope","evidence_status","version","checked_at_utc","url","sha256","finding"))
    for r in cards:
        w.writerow(("document",r["id"],"",r["evidence"],r["version"],r["checked_at_utc"],r["url"],r["source_sha256"] or "",r["finding"]))
    for s in matrix:
        w.writerow(("route",s["route"],"BTC broad or entity variant",s["status"],"","","","",s["action"]))
    for k,v in cases.items():
        w.writerow(("ceiling",k,*([""]*6),json.dumps({n:v[n] for n in (
            "hypothetical_calendar_days","common_pre_label","mature_contiguous_price_before_fold_and_train",
            "scorable_origins","separated","eligible_complete_folds")})))
    for k,v in addendum["probe_dates"].items():
        w.writerow(("sample_design",k,"BTC", "待授权，未获取","","","","",v))
    readme="""# BTC v4.1 S2-E1 链上 PIT 公开来源可行性

已核 Coin Metrics 两项日频标准指标及 Glassnode 标准和实体调整 PIT 路线。Coin Metrics 的直接字段有公开定义，历史首发与逐行版本链尚无证据。Glassnode 的早期清单明确列出实体调整版，标准指标较晚的平台覆盖服务无法补齐原早期验证折。计算至公开发布存在时间差，零费可验收样本尚无可核授权。实际 A/B 共同原点均为 0。推荐暂缓 E2 与采购。

[来源证据 CSV](evidence.csv) · [完整矩阵、逐折/事件上界与有限样本设计](results.json) · [任务](protocol.json) · [清单](data_manifest.json) · [复算](reproduction.md) · [局限](limitations.md) · [账本](research_ledger.md)
"""
    reproduction=f"""# 复算

从固定代码 {code} 用原本机已有 Git 对象和冻结页卡运行：

    {command}

不访问供应商、账户或数据端点。文档核对使用 evidence.csv 的固定 URL、标明版次及查阅时间。四条文档保留公开固定 Git 原字节 SHA-256，其他条目以来源与短归纳及 canonical cards digest 绑定，避免把归纳哈希冒充原网页哈希。覆盖分析用旧价格/基线、原切分和日期遮罩，只计数。
"""
    ledger="""# 研究账本

S2-E1 执行限公开文档。Coin Metrics 保留为标准方法参考；Glassnode 的早期实体调整 PIT 仅是可行来源声明，待核同版和权益。标准路线的 2025-07 理想月首覆盖进入原末尾未完整折，既有早折缺训练窗口。

原 365 日结案。M1 至少两个完整合格宏观周期；M3 保留 32 个分离标签、两完整折、5%增量、Holm、499次、30日区块、60%正折及删最大事件与折。保持既有负面证据和四日差异。

E2 保持暂缓。只有存在明确零费且合法的相同版本直发指标，才申请执行一次冻结的有界验收。供应商联系、试用、费用、前瞻、生产和交易各维持独立授权。
"""
    files={"README.md":readme.encode(),"results.json":document(report),"protocol.json":document(task),
           "evidence.csv":data.getvalue().encode(),"data_manifest.json":document(manifest),
           "reproduction.md":reproduction.encode(),"research_ledger.md":ledger.encode(),
           "limitations.md":("# 局限\n\n"+"\n".join(f"- {x}" for x in limitations)+"\n").encode()}
    sealed,_ = bundle(task,files,seal=True)
    out.mkdir(parents=True,exist_ok=False)
    for name,value in sealed.items():
        (out/name).write_bytes(value)
    print(json.dumps({k:[v["hypothetical_calendar_days"],v["common_pre_label"],v["mature_contiguous_price_before_fold_and_train"],
                        v["scorable_origins"],v["separated"],v["eligible_complete_folds"]] for k,v in cases.items()}))


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--code",required=True)
    a=p.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=a.code:
        raise ValueError("use pinned code")
    run(SOURCES,a.output,a.code)
