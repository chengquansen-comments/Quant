"""Build the S2-R0 evidence package from approved local and synthetic inputs."""
import argparse
import csv
import io
import json
import subprocess
from pathlib import Path

from .contracts import document, validate
from .evidence import bundle
from .v4_m0 import Inputs, sha

FIXTURE = "research_hub/v41_s2r0_synthetic.json"
BTC = "https://github.com/bitcoin/bitcoin/blob/d0f6d9953a15d7c7111d46dcb76ab2bb18e5dee3"
BIP = "https://github.com/bitcoin/bips/blob/c1adae92e056679a24d0849d46a9909e5f3cbf93"
CM = "https://github.com/coinmetrics/docs-website/blob/094bd5886c055d3c5a3bde82acadd9d693ff5d78"
PUBLIC = [
    [f"{BTC}/src/coins.h","Bitcoin Core v30.0","Coin 带值、创建高度和 coinbase 标识。活动 UTXO 集须绑定具体链状态。"],
    [f"{BTC}/src/consensus/consensus.h","Bitcoin Core v30.0","真实 coinbase 成熟是共识门槛。报告中的合成补贴是校验输入。"],
    [f"{BTC}/doc/design/assumeutxo.md","Bitcoin Core v30.0","UTXO 快照有基块与验证步骤。单一快照无法给出更早观察状态及接收/发布历史。"],
    [f"{BTC}/src/validation.cpp","Bitcoin Core v30.0","链验证、连接和断开块依赖状态及撤销材料。原型只验证簿记。"],
    [f"{BIP}/bip-0030.mediawiki","BIP 30 固定版","历史 outpoint 重名与异常覆盖要交给共识验证源处理，不能只依裸 txid 做全历史身份。"],
    [f"{BIP}/bip-0050.mediawiki","BIP 50 固定版","历史可见链可能与今天选择的规范链不同。"],
    [f"{BIP}/bip-0113.mediawiki","BIP 113 固定版","MTP 用于共识锁定时间检查。它是可复算的链时钟，不能替代市场发布或接收时钟。"],
    [f"{CM}/asset-metrics/market/caprealusd.md","Coin Metrics 固定版","直接 USD Realized Cap 通用口径按 UTXO 创建日美元收盘价值；另有最后可用区块状态定义。"],
    [f"{CM}/asset-metrics/market/capmvrvcur.md","Coin Metrics 固定版","标准 MVRV 等于同口径市值除以 Realized Cap。"],
    ["https://docs.glassnode.com/data/point-in-time-metrics","公开动态文档","计算时间与发布之间有滞后；覆盖开始按指标。实体调整的同版价格与聚类证据另设门槛。"],
    ["https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information","Windows API 文档","Windows Job Object 的进程用户 CPU 时间上限以100ns为单位。"],
    ["https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information","Windows API 文档","ProcessMemoryLimit 是提交内存上限，PeakProcessMemoryUsed 是实测峰值字段。"],
]
LOCAL = [
    ("docs/系统总体拓扑结构.md","现有研究角色与控制面；仅 Lab 可计算，生产与交易分离。"),
    ("docs/策略数学引擎.md","原生时钟、时点对齐、量纲及缺失口径。"),
    ("docs/进化计算引擎.md","冻结协议、时点分类、独立性和效果研究门槛。"),
    ("internal/quant/factorhub/engine.go","复用纯因子边界、因子版本和 observation；无 UTXO 处理需求。"),
    ("internal/quant/factorhub/catalog.go","复用后续定义和目录；本任务不登记生产因子。"),
    ("tools/data_center/storage.py","复用不可变 Parquet、读取版本、as-of及原子 manifest 思路；单 available_at 字段需要加证据门槛。"),
    ("tools/data_center/honghao2027_data.py","复用研究接收/提交记录模式；原有收据不可用于 BTC。"),
    ("internal/saas/researchauto/service.go","复用 Lab 任务、租约、尝试与审计；本任务不加服务与任务类型。"),
    ("internal/saas/store/auto_research.go","复用现有 GORM 实验元数据；UTXO 状态另放隔离有序KV。"),
    ("internal/saas/researchauto/process_windows.go","现有任务进程的隐藏启动/停止；原型使用已有系统的 Job Object 硬上限。"),
]


def estimates():
    # All constants are scenario assumptions in decimal GB, not current Bitcoin measurements.
    rows = []
    for name,b,n,entry,amp,undo,temporary,io_mb,mut,rate,mbps,cache in [
        ("low",700,100,64,2,.10,8,300,1,200000,200,1),
        ("base",850,200,96,2.5,.15,16,160,2,70000,100,4),
        ("stress",1000,300,128,3,.20,32,80,4,20000,25,8),
    ]:
        kv = n * entry * amp / 1000
        raw_plus = b * (1+undo) + 2*kv + temporary
        rows.append({"scenario":name,"assumed_source_gb":b,"assumed_live_utxo_million":n,
                     "assumed_bytes_per_kv":entry,"kv_amplification":amp,"undo_source_fraction":undo,
                     "tmp_decimal_gb":temporary,"sequential_mib_per_second":io_mb,
                     "mutation_workload_billions":mut,"mutation_rate_per_second":rate,
                     "network_mbps":mbps,"ram_disk_cache_gib":cache,
                     "kv_gb":round(kv,2),"raw_undo_two_states_temp_gb":round(raw_plus,2),
                     "disk_with_twenty_percent_margin_gb":round(raw_plus*1.2,2),
                     "sequential_raw_read_hours":round(b*1e9/(io_mb*2**20*3600),2),
                     "mutation_loop_hours":round(mut*1e9/rate/3600,2),
                     "transfer_only_hours":round(b*8000/mbps/3600,2)})
    return {"run_class":"assumption_sensitivity_not_measurement",
            "full_scan":{"time":"O(validated block bytes + total output and prevout mutations * storage cost)","state":"O(live UTXO + undo retained + price cohorts)"},
            "incremental":{"time":"O(new mutations * store cost + affected price cohorts); day snapshots O(number of priced creation cohorts) if not checkpointing a sufficient aggregate",
                           "daily_mutations_assumed":[500000,4000000],
                           "daily_mutation_only_seconds":[2.5,200],
                           "network_if_separately_approved_daily_gb_assumed":[0.2,1],
                           "maintenance_internal_days_per_month_assumed":[0.25,1]},
            "formulas":{"kv_gb":"N_million * entry_bytes * amplification / 1000",
                        "disk":"1.2*(chain_gb*(1+undo_fraction)+2*kv_gb+temp_gb)",
                        "scan_hours":"chain_gb*1e9/(read_MiB_s*2^20*3600)",
                        "mutation_hours":"mutations_billion*1e9/(mutations_per_second*3600)",
                        "download_hours":"chain_gb*8000/(network_Mbps*3600)"},
            "scenarios":rows,"unpriced_items":"Initial block validation, random I/O, pruning policy, write amplification, actual live set size, full restore, price rights, cloud costs and available disk. Transfer-only not setup time. No hardware or chain benchmark.",
            "external_spend_usd_this_task":0}


def report(local,trace,freeze,code,out):
    inputs=Inputs(local.resolve())
    raw_fixture=subprocess.check_output(["git","show",f"{freeze}:{FIXTURE}"])
    fixture=json.loads(raw_fixture)
    subprocess.run(["git","merge-base","--is-ancestor",freeze,code],check=True)
    sources = {}
    for p,note in LOCAL:
        val=inputs.read(p)
        sources[p]={"sha256":sha(val),"scope":note}
    local_hash=sha(document(sources))
    task=json.loads(inputs.fixed(fixture["task_commit"],fixture["task_path"],"Planning 正式 R0 任务"))
    validate("task",task)
    inputs.fixed(freeze,FIXTURE,"执行前固定的合成输入、预期和资源限制")
    for ref in task["source_refs"]:
        ref_commit,ref_path=ref.split("/blob/",1)[1].split("/",1)
        inputs.fixed(ref_commit,ref_path,"继承 Planning 冻结证据")
    run=json.loads(trace.read_bytes())
    if run["limits"]!=fixture["limits"] or "Windows Job Object" not in run["resource_guard"]:
        raise ValueError("R7 trace lacks verified execution limits")
    expected={r[0]:r[1:] for r in fixture["cases"]}
    obtained={r["case"]:[r["supply_sat"],r["priced_sat"],r["realized_numerator"]] for r in run["cases"]}
    if expected!=obtained or len(run["safety_checks"])!=9:
        raise ValueError("R7 trace differs from frozen expectations")
    run["synthetic_trace_sha256"]=sha(trace.read_bytes())
    run["network_data_queries"]=0
    chain = {
        "population":"BTC 可表示且尚未花费的输出，活集以 (txid,vout) 查找。每次创建证据以 (block_hash,txid,vout) 标识，防止分支/历史异常混同。币量整数 sat。可证明不可花费输出从活集移除。未成熟 coinbase 可进供应但不能提前花费。未知私钥或长期休眠不擅自扣除。",
        "valuation":"UTC 每日观察边界先选当时可证、足够确认的历史分支前缀。归档情景另选当前可证规范链和冻结的创建日 MTP UTC 约定。按 UTXO 创建日同版本 USD 收盘价计值，整数美分/BTC p 与整数 sat q 的乘积先求和后除 1e8 得美分。缺价不填0，不按当前价格重估。报告有价余额和完整度；严格分母缺项则 Realized Cap 与 MVRV 为空。",
        "fee_and_burn":"手续费=普通交易输入之和减输出之和（包括明确烧毁输出）；补贴加手续费是 coinbase 上限，矿工少申领取差保留为实际未发行量。全块余额变化=实际 coinbase − 普通费用 − 明确烧毁。重复标识、缺 prevout、非父块或重组缺撤销立即拒绝并登记。",
        "comparable_versions":"同链分支、同覆盖供应、同 UTC 日及价格发布版本的 Market Cap=现价×相同口径供应，MVRV=Market Cap/已完整计价的正 Realized Cap。独立计算、供应商直接字段及代数反推分列。标准 UTXO 与实体调整不混合。",
        "reorg":"从可信共识解码块记录高度、块哈希、父哈希、链工作量、使用的确认深度、观测与发布链。若发生分支转移按块逆序保留 undo，恢复输入、删该块输出并原子回滚状态/供给/队列水位，再按新分支正序接回。深重组超 undo 或快照下界时从可信 checkpoint 重放；暂停发布，不覆盖原已发布行。",
        "historical_corner_cases":"正式适配使用经验证的 Bitcoin Core 版本处理 BIP30 历史例外、genesis、币量上下界、可证明不可花费脚本及共识校验。MTP 的过去 11 块共识语义仅作选定归档约定，不等同于 Coin Metrics 历史时钟或节点接收记录。原型不是共识引擎。"
    }
    visibility={"routes":[
        {"grade":"C","route":"当前规范链归档","feasibility":"条件可行","bounds":"若另获合法块与价格数据，可用可复算的现存规范链、固定日界与价格口径重算。前交易年代价格仍可缺，严格值应为空；不得升级到 B。"},
        {"grade":"B","route":"公开历史重构","feasibility":"当前证据下不可启动","bounds":"需要历史时间戳与日期锚定的分支/确认日志（或独立可信公开快照），同版价格首发可用及修订前驱，且许可允许按时点重建。仅保存规范区块的散列不是当时可见证据。"},
        {"grade":"A","route":"历史真实接收","feasibility":"当前证据未恢复","bounds":"需记录当时同版发布、实际接收、原始字节 hash、规范化提交、manifest 首次可见，均不晚于完成 UTC 日的次日 00:15；节点接受的时间与矿工写入的时间均不能替代发布时间。"},
        {"grade":"D","route":"未来受控接收","feasibility":"技术上可设计，单独待批","bounds":"从获批后实际记录多源接收、时间标准和提交回执。后补资料始终标历史回填，前瞻支持为0。"}
        ],"price_sources":[
            ["Coin Metrics 已冻结 PriceUSD / 同表市值供应","部分可恢复","现存归档字节与公开方法可固定；有效上市窗口有差异。价格历史逐行首次发布、当时取样及修订前驱暂无。免费档非商业。"],
            ["Binance BTCUSDT UTC 完成日","部分可恢复","既有 USD-T 交易对档仅支持归档 C，不把 USDT 当同源 USD 估值。近钟接收六日缺同版首次公开/提交。Z2 UTC20另计。"],
            ["BTC-REF","部分可恢复","跨长历史归档可校对覆盖。没有完整历史首发和输入价格版本，禁止替代实际 Binance 折。"],
            ["Glassnode 标准与实体调整 PIT","当前不可恢复","公开名单和 computed_at 说明非逐日可用/发布证据；标准版精确同窗、早期实体分母和价格版本、许可均待验证。"]
        ],"unresolved_dates":["2022-09-09","2022-09-10","2022-09-11","2022-09-12"],
        "cutoff":"UTC 完成日次日00:15。历史价币种/价格补点、交易所构成、供应定义均保持固定；不得静默修正。"}
    ar=estimates()
    ar.update({"local_inventory":sources,"local_inventory_sha256":local_hash,
               "local_inventory_limit":"H:/Quant 是用户当前工作树。盘点以只读本地文件内容哈希复核，部分文件与其 Git HEAD 有本地差异，未将本地工作区当成发布分支。",
               "candidate_layout":["经授权的只读区块与带版本价格清单","按块验证输入及增量 outpoint KV","创建日聚合和断点/undo 原子提交","追加原始/修订事实和分支归档","Parquet与manifest只读投影","Lab 隔离对照与人工审阅"],
               "checkpoint":"幂等键(network, block_hash, input_blobs_digest, rules_version)。KV batch 同时提交 coins、按创建日供给、tip、undo、checkpoint。读取世代在事务提交后单独登记；中断重试使用固定 hash，不增加市场观察记录。先校验状态再切 manifest；大于保留期则从快照+完整块带重放。",
               "reuse":"Data Center 可用只读存储、分区 Parquet、manifest、已见版本引用和可见过滤。Lab 可用调度、租约和隔离目录；Factor Hub 可用纯算子和目录。缺 BTC 验证输入、UTXO索引、历史链版本/价格首发保障，不改共享生产流程。"
    })
    DECISION={"verdict":"CONDITIONAL_FEASIBLE","scope":"独立重算的归档实现条件可行；用当前证据替代商业历史 PIT 或提高实际 A/B 支持不可行。",
              "comparisons":[["独立重算","定义和异动可复核","要合法块、时点价格与稳定运维；恢复链旧分支/版本证据是核心门槛","条件可行，仅归档"],
                             ["商业 PIT","若供应方能证明同版时点可减少工程投入","价格、许可、早窗、版本和发布承诺未获，采购并不创造独立周期","暂不启动"],
                             ["暂缓","零采集、零许可成本，保留现有冻结档","不增加支持；新的可信历史证据出现才重启","推荐当前对实际 PIT 采取"]],
              "next_minimum":"若另获授权，先交经共识校验的本地历史断点、资金 UTXO 及创建区块/价版本证明，最多两相邻 UTC 日和 12 个已验证块的概念验证，允许受控分支样例。发布前校对量守恒、hash、确认、价格覆盖和单次恢复。先定输入权限、费用和硬资源上限；价或分支的首发证据未通过则停止追加采集或采购。",
              "old_365_closed":True,"currently_A_B_common":0,"individual_forward":0,"macro_joint_complete":0,
              "existing_capped_coverage":{"BTC-REF":[3544,116,2],"Binance":[2173,71,1]},
              "negative_evidence":["原 Binance联合2324/76/1、父2342/77/1、深侧350/14删事件5删折0。", "M1至少两宏观完整周期。M3至少32标签、两个完整合格折、5%经济增量、Holm、499 bootstrap、30日区块、60%正折并保持剔除门槛。"]}
    manifest={"sources":list(inputs.pinned.values()),"data_window":"已冻结证据、只读本地架构文件、固定公共文档引用及合成输入",
              "assets":["BTC research scope","artificial satoshi bookkeeping only"],
              "visibility":"无真实数据补充。归档C、条件公开重构B、真实历史接收A及未来D分别设门槛。"}
    metrics={"utxo-definition-and-finality":{"definition":chain,"public_references":PUBLIC},
             "historical-price-and-visibility":visibility,"architecture-and-cost":ar,
             "synthetic-bookkeeping":run,"route-decision":DECISION}
    command=f"python -B -m research_hub.v41_s2r0 H:/Quant <trace.json> <empty-output-dir> --code {code} --freeze {freeze}"
    limitations=["合成仅校验封闭 fixture 下的簿记及失效处理，不能估计真实链性能、全历史共识边缘或时点合规。","本机代码/文档按内容哈希盘点。GitHub独立审阅者需有同一份本地素材才能进一步复核其原字节。","历史发布、接收、价格版本和早期链分支缺口未恢复。工作量以明确假设计算，未测量真实磁盘或网络吞吐。"]
    result={**{k:task[k] for k in ("protocol_version","project_id","task_id","task_version")},
            "run_id":fixture["run_id"],"code_commit":code,"data_manifest":manifest,
            "experiment_results":[{"experiment_id":e["experiment_id"],"outcome":"完成可行性分析",
                                   "metrics":metrics[e["experiment_id"]]} for e in task["experiments"]],
            "baseline_results":["旧归档支持及正式效果门槛继承，未运行实际效果。"],
            "failed_experiments":["当前缺真实历史时点和同版价格，无法给出新增 A/B 或真实链运行结论。"],
            "robustness_results":["增量余额与独立扫描统一按冻结预期，覆盖重组、价格修订、双花输入失败及截止点保留。"],
            "limitations":limitations,"evidence_refs":[r["ref"] for r in manifest["sources"]],"reproduction_command":command}
    data=io.StringIO(newline="")
    w=csv.writer(data,lineterminator="\n")
    w.writerow(("type","name","status","detail"))
    for d,v,note in PUBLIC:
        w.writerow(("public_document",d,v,note))
    for p,row in sources.items():
        w.writerow(("local_component",p,row["sha256"],row["scope"]))
    for r in run["cases"]:
        w.writerow(("synthetic_case",r["case"],"MATCH",json.dumps(r,ensure_ascii=False,sort_keys=True)))
    for n in run["safety_checks"]:
        w.writerow(("synthetic_guard",n,"PASS",""))
    for e in ar["scenarios"]:
        w.writerow(("cost_scenario",e["scenario"],"ASSUMPTIONS",json.dumps(e,ensure_ascii=False,sort_keys=True)))
    readme="""# BTC v4.1 S2-R0 独立重算可行性

当前判断为**有条件可行**。具备可信区块与历史价格输入后可重算事后归档。现有证据无法证明历史每日分支、首次公开的价格版本与当时实际可用性，A/B 共同原点仍为 0。仅用合成资料完成 11 个冻结对照和 9 项安全检查。R0 未下载数据、调用节点或运行真实链计算。

[结果及架构成本](results.json) · [逐项证据](evidence.csv) · [任务](protocol.json) · [清单](data_manifest.json) · [复算](reproduction.md) · [限制](limitations.md) · [账本](research_ledger.md)
"""
    reproduction=f"""# 复算

签出代码 {code}。验证合成协议来自起跑前固定提交 {freeze}。用 Windows 运行以下命令，需支持嵌套 Job Object。原型先施加每进程 CPU 和内存硬上限、单进程限制与无网络审计钩子，再运行合成输入。资源的实际测量写控制台，生成的簿记内容可逐字节复跑。

    python -B -m research_hub.v41_s2r0_model research_hub/v41_s2r0_synthetic.json <trace.json>
    {command}

H:/Quant 路径中的本地能力盘点文件按 evidence.csv 原字节哈希校验；报告生成只读这些文件、已有 Git 对象和合成证据。所有生产系统与链节点操作均不需要。
"""
    ledger="""# 研究账本

R1–R4 已明确定义、确认与重组、价格时点及归档可恢复性。R5–R6 形成扫描与增量架构、成本假设和复用检查。R7 合成簿记在固定资源上限下通过。R8 保留独立重算归档的条件可行性，暂不启动任何历史 PIT 获取、真实链原型或采购。正式效果准入继续执行原门槛。
"""
    payload={"README.md":readme.encode(),"results.json":document(result),"protocol.json":document(task),
             "evidence.csv":data.getvalue().encode(),"data_manifest.json":document(manifest),
             "reproduction.md":reproduction.encode(),"research_ledger.md":ledger.encode(),
             "limitations.md":("# 局限\n\n"+"\n".join(f"- {x}" for x in limitations)+"\n").encode()}
    sealed,_=bundle(task,payload,seal=True)
    out.mkdir(parents=True,exist_ok=False)
    for name,contents in sealed.items():
        (out/name).write_bytes(contents)
    print(json.dumps({"verdict":DECISION["verdict"],"cases":len(run["cases"]),"safety_checks":len(run["safety_checks"]),
                      "source_files":len(sources),"assumed_disk_gb":[r["disk_with_twenty_percent_margin_gb"] for r in ar["scenarios"]]}))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("local",type=Path)
    p.add_argument("trace",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--code",required=True)
    p.add_argument("--freeze",required=True)
    a=p.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=a.code:
        raise ValueError("identify pinned code")
    report(a.local,a.trace,a.freeze,a.code,a.out)
