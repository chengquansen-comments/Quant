"""Read-only local input gate for BTC S2-R1. Capture metadata, then seal the report."""
import argparse
import csv
import ctypes as ct
from ctypes import wintypes as wt
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import winreg

from .contracts import document, validate
from .evidence import bundle
from .v4_m0 import Inputs, V3, CURRENT, sha

TASK_COMMIT = "fe4e4bca738babf6f9d36624e29fbef6d80672df"
TASK_PATH = "research_hub/inbox/crypto-v4-1-s2-r1-local-input-feasibility.v1.json"
RUN = "cycle-scenarios-v4-1-s2-r1-gate-01"
CAPTURE = "research_hub/v41_s2r1_gate_capture.json"
E1 = "de685b299722ed7ab21d1bb0024219ba15f2f165"
R0 = "cec8cfd6074b72580ae7561f92ac86fedae5a0d5"
PROJECT = "research_hub/projects/crypto-cycle-surface/tasks"
GIT_ROOT = "https://github.com/chengquansen-comments/Quant/blob"
CANDIDATE = re.compile(
    r"^(?:blk|rev)\d{5}\.dat$|(?:utxo|chainstate|prevout|realized[-_ ]?cap|consensus[-_ ]?proof|blocks[-_ ]?snapshot)",
    re.IGNORECASE,
)
SKIP = {".git", ".venv", "venv", "node_modules", "wallet", "wallets", "credentials", "secrets", "__pycache__"}
LOCAL_BYTES_LIMIT = 2 * 1024 * 1024


def stamp():
    return datetime.now(timezone.utc).isoformat()


def reparse(info):
    return bool(getattr(info,"st_file_attributes",0) & 0x400) or stat.S_ISLNK(info.st_mode)


def fixed_drive(path):
    kernel = ct.WinDLL("kernel32",use_last_error=True)
    kernel.GetDriveTypeW.argtypes = (wt.LPCWSTR,)
    kernel.GetDriveTypeW.restype = wt.UINT
    return bool(path.anchor and kernel.GetDriveTypeW(path.anchor) == 3)


def path_info(path):
    if not fixed_drive(path):
        return "NON_FIXED_OR_UNAVAILABLE",None
    try:
        for node in [*reversed(path.parents),path]:
            info = node.lstat()
            if reparse(info):
                return "SKIPPED_REPARSE",None
    except FileNotFoundError:
        return "MISSING",None
    except PermissionError:
        return "ACCESS_DENIED",None
    except OSError as err:
        return f"ERROR_{err.errno}",None
    return "PRESENT",info


def check_core(path):
    status,_ = path_info(path)
    result={"scope":"explicit_core_location","path":path.as_posix(),"status":status}
    if status=="PRESENT":
        keys=["blocks","chainstate","indexes","chainstate_snapshot","utxo.dat","utxo_snapshot.dat"]
        result["known_child_status"]={k:path_info(path/k)[0] for k in keys}
    return result


def name_inventory(path):
    status,_ = path_info(path)
    result={"scope":"research_data_name_inventory","path":path.as_posix(),"status":status,
            "match_count":0,"matches":[],"errors":[],"skipped_reparse":0,"files_examined":0,
            "entry_limit":200000,"match_limit":100,"truncated":False}
    if status!="PRESENT":
        return result
    pending=[path]
    while pending:
        try:
            with os.scandir(pending.pop()) as listing:
                for e in listing:
                    if e.name.lower() in SKIP or e.name.lower().startswith("wallet"):
                        continue
                    try:
                        info=e.stat(follow_symlinks=False)
                        if reparse(info):
                            result["skipped_reparse"]+=1
                            continue
                        if stat.S_ISDIR(info.st_mode):
                            pending.append(Path(e.path))
                            if e.name.lower() in ("blocks","chainstate","chainstate_snapshot"):
                                result["matches"].append({"entry":Path(e.path).as_posix(),"kind":"directory"})
                                result["match_count"]+=1
                        else:
                            result["files_examined"]+=1
                            if CANDIDATE.search(e.name):
                                result["matches"].append({"entry":Path(e.path).as_posix(),"kind":"file",
                                                          "size_bytes":info.st_size})
                                result["match_count"]+=1
                        if (result["files_examined"]>=result["entry_limit"]
                                or result["match_count"]>=result["match_limit"]):
                            result["truncated"]=True
                            return result
                    except OSError as err:
                        result["errors"].append({"path":Path(e.path).as_posix(),"errno":err.errno})
        except OSError as err:
            result["errors"].append({"path":Path(err.filename or path).as_posix(),"errno":err.errno})
    result["matches"].sort(key=lambda x:x["entry"])
    return result


def hardware(roots):
    class Memory(ct.Structure):
        _fields_=[("length",wt.DWORD),("memory_load",wt.DWORD),("physical_total",ct.c_ulonglong),
                  ("physical_available",ct.c_ulonglong),("page_total",ct.c_ulonglong),("page_available",ct.c_ulonglong),
                  ("virtual_total",ct.c_ulonglong),("virtual_available",ct.c_ulonglong),("extended",ct.c_ulonglong)]
    m=Memory()
    m.length=ct.sizeof(m)
    k=ct.WinDLL("kernel32",use_last_error=True)
    k.GlobalMemoryStatusEx.argtypes=(ct.POINTER(Memory),)
    k.GlobalMemoryStatusEx.restype=wt.BOOL
    if not k.GlobalMemoryStatusEx(ct.byref(m)):
        raise ct.WinError(ct.get_last_error())
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as cpu:
        model=winreg.QueryValueEx(cpu,"ProcessorNameString")[0].strip()
    drives=[]
    for root in sorted(set(x.anchor for x in roots)):
        p=Path(root)
        status,_=path_info(p)
        v=shutil.disk_usage(p) if status=="PRESENT" else None
        drives.append({"root":p.as_posix(),"status":status,"free_bytes":v.free if v else None,
                       "total_bytes":v.total if v else None})
    return {"measured_at_utc":stamp(),"cpu_model":model,"logical_cpus_available":os.cpu_count(),
            "physical_total_bytes":m.physical_total,"physical_available_bytes":m.physical_available,
            "volumes":drives,"methods":"CPU Windows hardware registry and os.cpu_count. RAM GlobalMemoryStatusEx. Disk shutil.disk_usage on fixed-volume roots only."}


def capture(workspace):
    start=stamp()
    # AppData is used only to locate the known Core directory. Its other contents are outside this inventory.
    roots=[Path(os.environ["APPDATA"])/"Bitcoin",Path(os.environ["LOCALAPPDATA"])/"Bitcoin",
           Path("H:/Bitcoin"),Path("H:/BitcoinCore"),workspace/"data/bitcoin",
           workspace/"data/local/bitcoin",workspace/"data/local/bitcoin_core",workspace/"data/local/chainstate"]
    core=[check_core(p) for p in roots]
    scanned=[name_inventory(workspace/p) for p in ("data/local/market_research",
            "data/local/data_center/research","data/local/data_center/normalized","data")]
    captures=[]
    for name in ("tools/market/aiyuan_btc_cycle_inputs.py","tools/market/aiyuan_btc_cycle_aligned.py",
                 "tools/data_center/storage.py"):
        p=workspace/name
        status,info=path_info(p)
        digest=None
        if status=="PRESENT" and stat.S_ISREG(info.st_mode) and info.st_size<=LOCAL_BYTES_LIMIT:
            digest=sha(p.read_bytes())
        captures.append({"scope":"reviewed_research_component","path":name,"status":status,
                         "size_bytes":info.st_size if info else None,"sha256":digest})
    resources=hardware([*roots,workspace])
    return {"workspace":workspace.as_posix(),"started_at_utc":start,"completed_at_utc":stamp(),
            "explicit_locations":core,"targeted_inventory":scanned,"existing_research_components":captures,
            "resources":resources,"dataset_downloads":0,"node_calls":0,
            "raw_transaction_parses":0,"fees_usd":0}


def make_bundle(capture_path,out,code):
    cap_raw=capture_path.read_bytes()
    observed=json.loads(cap_raw)
    if (any(r["match_count"] for r in observed["targeted_inventory"])
            or any("PRESENT" in r.get("known_child_status",{}).values() for r in observed["explicit_locations"])):
        raise ValueError("candidate inputs need an independent provenance check before recording a disposition")
    inputs=Inputs(Path("."))
    task=json.loads(inputs.fixed(TASK_COMMIT,TASK_PATH,"Planning 发布并验证的 R1 本地入场任务"))
    validate("task",task)
    for link in task["source_refs"]:
        commit,p=link.split("/blob/",1)[1].split("/",1)
        inputs.fixed(commit,p,"Planning 冻结参考")
    prior=inputs.fixed(E1,f"{PROJECT}/v4-1-s2-e1-pit-source-feasibility/runs/cycle-scenarios-v4-1-s2-e1-01/results.json",
                       "价格及链上数据证据的历史等级")
    card=next(x["metrics"] for x in json.loads(prior)["experiment_results"] if x["experiment_id"]=="public-source-matrix")
    proof=inputs.fixed(R0,f"{PROJECT}/v4-1-s2-r0-realized-cap-reconstruction-feasibility/runs/cycle-scenarios-v4-1-s2-r0-01/results.json",
                       "R0 的技术可行性、归档假设与数据缺口")
    r0=next(x["metrics"] for x in json.loads(proof)["experiment_results"] if x["experiment_id"]=="historical-price-and-visibility")
    price_files=[]
    for path,label in (("data/local/market_research/aiyuan_btc_cycle_aligned_inputs/coinmetrics.csv","Coin Metrics 冻结 USD 归档"),
                       (f"{CURRENT}/factors/BTC-REF.csv","BTC-REF 冻结归档"),
                       (f"{CURRENT}/factors/BTCUSDT.csv","BTCUSDT 冻结归档")):
        material=inputs.fixed(V3,path,label)
        price_files.append({"path":path,"bytes":len(material),"sha256":sha(material),"grade":"C"})
    status="BLOCKED"
    requirements=[
        ["可信历史断点","缺失","范围内未找到可证明高度、块哈希、链工作量及共识验证版本的本地输入。"],
        ["初始 UTXO 清单与完整性","缺失","无与上述断点绑定的已验证状态承诺或范围声明。"],
        ["验证窗口区块及完整 prevout","缺失","未发现与连续链前缀对应且可独立复核的 prevout 资料。"],
        ["创建时间与初始成本基底","缺失","候选没有覆盖既有 UTXO 创建价的可验证清单。价格文件不能替代该映射。"],
        ["实际分支与确认","未知","无历史分支、确认日志或可绑定块哈希的已验证快照。"],
        ["数据许可","未知","未知目标输入的提供者、许可、留存、审阅及可发布范围。公开方法文档不授予数据使用权。"],
        ["冻结价格","已知归档，原型口径待定","USD 至 USDT、估值日界、创建价格版本与缺价处置仍需绑定到已验证区块。"],
        ["资源可执行证据","部分","CPU、RAM、存储已做只读测量。真实输入体积和届时上限未核，无性能测试。"]]
    price_notes={"candidates":r0["price_sources"],"provenance":"以已冻结 S2-E1 与 S2-R0 审计指针为准，未重新拉取历史数据。",
                 "e1_public_route_count":len(card["matrix"]),"frozen_price_artifacts":price_files,"same_historical_version_proven":False,
                 "origins":{"A":0,"B":0,"C":"仅已见市场及链上归档，不能构成 UTXO 成本表","D":"未来待证"},
                 "utc_cutoff":"每个 UTC 完成日次日00:15；Z2 UTC20:00 独立。",
                 "same_day_prices":"USD/USDT 独立；无首发、修订前驱、实际接收、提交与 manifest 上界链。",
                 "retention_and_review":"Coin Metrics 社区档 CC BY-NC 4.0。实际真实 UTXO/价格的使用许可、留存和 Planning 审阅权均需源文件登记。",
                 "unresolved_dates":r0["unresolved_dates"],"candidate_budget":1}
    decision={"entry_decision":status,
              "minimum_to_reopen":["一个可追溯的合法本地历史断点。源、验证器版本、高度、哈希、链工作量、状态承诺须可查。",
                                   "同链局部核验所需的完整 prevouts、创建区块和创建价格版本。限定单一冻结价格口径并说明原始许可。",
                                   "按实际字节、块、交易及 UTXO 数冻结用量。至多 12 个已验证块，至多两个相邻 UTC 日，局部不作全网指标。",
                                   "在独立研究目录事先冻结总 CPU、墙钟、内存、磁盘/输出和零费用界限。保存实际资源回执和独立复算材料。"],
              "next_task":None,"resource_test_ran":False,"prototype_ran":False,
              "note":"先核可信数据和可复核时间范围，再评估是否申请真实原型；盘面空间不能替代数据证明。"}
    capture_ref=f"{GIT_ROOT}/{code}/{CAPTURE}"
    all_sources=[*inputs.pinned.values(),{"ref":capture_ref,"sha256":sha(cap_raw.replace(b"\r\n",b"\n")),
                                        "scope":"时间戳路径检查、组件摘要与资源测量。Git LF 字节。"}]
    manifest={"sources":all_sources,"data_window":"本机检查时点和冻结 R0/E1 证据，未查询网络历史数据",
              "assets":["BTC"],"visibility":"当前路径观察仅限指定目录。A/B 共同原点未增加。"}
    results={"local-input-inventory":observed,"trusted-checkpoint-and-prevout":{"requirements":requirements},
             "price-license-and-pit":price_notes,"resource-and-entry-decision":{"resources":observed["resources"],**decision}}
    command=f"python -B -m research_hub.v41_s2r1_gate pack <empty-output-dir> --code {code}"
    limits=["扫描是指定本地工作区与已知 Core 路径的时点盘点；未查全盘、远程或钱包。目录不存在、访问未核和未发现候选各有不同含义。",
            "命名匹配只能提示进一步核验。任何同名文件均不能单凭名称被视为共识验证、完整 prevout 或许可。",
            "RAM 与可用磁盘为本机取样，原型的真实输入大小和性能未知。未运行压力测试、节点或簿记。"]
    report={**{k:task[k] for k in ("protocol_version","project_id","task_id","task_version")},
            "run_id":RUN,"code_commit":code,"data_manifest":manifest,
            "experiment_results":[{"experiment_id":p["experiment_id"],"outcome":"已完成入场证据核验",
                                    "metrics":results[p["experiment_id"]]} for p in task["experiments"]],
            "baseline_results":["R0 的归档重算仍为有条件可行，既有研究阈值与样本支持不变。"],
            "failed_experiments":["真实原型入场 BLOCKED，当前缺可信断点、完整 prevout 及创建成本证据。"],
            "robustness_results":["指定路径存在性分列，查询跳过钱包和 Windows reparse point。价格证据与块状态证据分开绑定。"],
            "limitations":limits,"evidence_refs":[s["ref"] for s in all_sources],"reproduction_command":command}
    csv_buf=io.StringIO(newline="")
    w=csv.writer(csv_buf,lineterminator="\n")
    w.writerow(("type","name","status","evidence"))
    for row in observed["explicit_locations"]+observed["targeted_inventory"]+observed["existing_research_components"]:
        identity=row.get("path") or row["scope"]
        w.writerow((row["scope"],identity,row["status"],json.dumps(row,ensure_ascii=False,sort_keys=True)))
    for req,state,note in requirements:
        w.writerow(("gate",req,state,note))
    for row in price_files:
        w.writerow(("price_archive",row["path"],row["sha256"],json.dumps(row,ensure_ascii=False,sort_keys=True)))
    w.writerow(("machine","local","SNAPSHOT",json.dumps(observed["resources"],ensure_ascii=False,sort_keys=True)))
    readme="""# BTC v4.1 S2-R1 本地输入入场核验

**真实 UTXO 原型入场为 BLOCKED。** 在已检查范围内，没有可追溯的可信历史断点、完整 prevout 或与区块绑定的创建成本清单。现有已冻结价格资料保留原等级。结果适用于已检查的目录及取样时点。

[结构化证据](results.json) · [逐项盘点](evidence.csv) · [任务](protocol.json) · [清单](data_manifest.json) · [复算](reproduction.md) · [限制](limitations.md) · [账本](research_ledger.md)
"""
    reproduction=f"""# 复算

签出 {code}。由已冻结的本机盘点快照生成同样证据包。

    {command}

若用户授权在同一台 Windows 主机重查实时状态，可在隔离输出路径用以下命令另生成盘点快照。新盘点的时间、 RAM 和磁盘可用值可能与原时点不同。

    python -B -m research_hub.v41_s2r1_gate capture H:/Quant <new-snapshot.json>

盘点记录 CPU 注册表字段、逻辑核、物理内存及本地盘字节数。只读取已知路径元数据与特定小型研究组件，不接触钱包、远程目录或实际交易内容。
"""
    ledger="""# 研究账本

真实簿记 BLOCKED。现有 BTC 价格研究档等待合法的历史断点、共识验证、完整 prevout、创建版本及权限，不能增加已验证的 A/B 共同原点。保留 R0 技术结论、四处价格/供应差异、单一候选预算、365 日结案及 M1/M3 原判定门槛。

即使后来找到输入，真实原型也需另行正式授权并事前冻结性能与数据上限。局部验证限定于最多 12 个已验证区块、两相邻 UTC 日，不代表全网 Realized Cap。
"""
    payload={"README.md":readme.encode(),"results.json":document(report),"protocol.json":document(task),
               "evidence.csv":csv_buf.getvalue().encode(),"data_manifest.json":document(manifest),
               "reproduction.md":reproduction.encode(),"research_ledger.md":ledger.encode(),
               "limitations.md":("# 限制\n\n"+"\n".join(f"- {x}" for x in limits)+"\n").encode()}
    sealed,_=bundle(task,payload,seal=True)
    out.mkdir(parents=True,exist_ok=False)
    for name,val in sealed.items():
        (out/name).write_bytes(val)
    print(json.dumps({"decision":status,"known_core_directories":len(observed["explicit_locations"]),
                      "scans":[{k:r[k] for k in ("path","files_examined","match_count","truncated")}
                               for r in observed["targeted_inventory"]]}))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_subparsers(dest="mode",required=True)
    live=modes.add_parser("capture")
    live.add_argument("workspace",type=Path)
    live.add_argument("out",type=Path)
    pack=modes.add_parser("pack")
    pack.add_argument("out",type=Path)
    pack.add_argument("--code",required=True)
    a=p.parse_args()
    if a.mode=="capture":
        cap=capture(a.workspace.absolute())
        with a.out.open("xb") as f:
            f.write(document(cap))
    else:
        if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=a.code:
            raise ValueError("use pinned code")
        make_bundle(Path(CAPTURE),a.out,a.code)
