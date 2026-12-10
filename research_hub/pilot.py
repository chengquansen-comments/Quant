"""Reproduce the BTC v3.0 evidence audit from already published Git blobs."""
import argparse
import csv
import io
import math
from pathlib import Path

from .contracts import decode, document
from .evidence import bundle, sha
from .gitstore import Snapshot, git
from .state import task_path

V3 = "2a195c634d5675f2c3118ef23464d6354fe0f03c"
COWEN = "684ef04b0603795e9346810d1030267bbb66d239"
WEB = "https://github.com/chengquansen-comments/Quant/blob/"
ROOT = "data/local/market_research/crypto_position_trend_surface"
OLD = f"{ROOT}/v2.0-m012-20261210"
NEW = f"{ROOT}/v3.0-cycle-risk-recovery"
PUBLICATION = "docs/research/crypto-cycle-risk-recovery-v3.0"
PROJECT, AUDIT, RUN = "crypto-cycle-surface", "v3-evidence-audit", "evidence-audit-01"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(store):
    for commit in (V3, COWEN):
        store.fetch(commit)
    sources = {}

    def load(path, scope, commit=V3):
        raw = store.raw(path, commit)
        ref = f"{WEB}{commit}/{path}"
        sources[ref] = {"ref": ref, "sha256": sha(raw), "scope": scope}
        return decode(raw)

    index = load(f"{PUBLICATION}/publication_manifest.json", "既有 GitHub 发布清单")
    for path, expected in index["files"].items():
        raw = store.raw(path, V3)
        require(sha(raw) == expected["sha256"] and len(raw) == expected["bytes"], f"manifest mismatch: {path}")
    zip_name = "crypto-cycle-risk-recovery-v3.0.zip"
    zip_digest = store.raw(f"{PUBLICATION}/{zip_name}.sha256", V3).decode().split()[0]
    require(sha(store.raw(f"{PUBLICATION}/{zip_name}", V3)) == zip_digest, "ZIP hash mismatch")

    records = load(f"{NEW}/sources/source_manifest.json", "Cowen 原文登记")["sources"]
    require(len(records) == 3, "expected three source transcripts")
    for record in records:
        path = record["repository_path"]
        frozen = store.raw(path, COWEN)
        replica = store.raw(f"{NEW}/sources/{record['filename']}", V3)
        require(frozen == replica and sha(replica) == record["file_sha256"], f"source mismatch: {path}")
        ref = f"{WEB}{COWEN}/{path}"
        sources[ref] = {"ref": ref, "sha256": sha(frozen), "scope": "Cowen 转录原文，作为经济假设来源"}

    old = load(f"{OLD}/results.json", "v2.0 原始结果")
    protocol = load(f"{OLD}/protocol.json", "v2.0 冻结协议")
    current = load(f"{NEW}/results.json", "v3.0 原始结果")
    proposal = load(f"{NEW}/artifacts/protocol.json", "v3.0 冻结协议")
    for field, name in (("input", "inputs.json"), ("ledger", "ledger.md"), ("protocol", "protocol.json"),
                        ("report", "report.html"), ("results", "results.json")):
        require(sha(store.raw(f"{OLD}/{name}", V3)) == current["inheritance"][f"{field}_sha256"],
                f"v2 lineage mismatch: {name}")
    alpha = protocol["stats"]["alpha"]
    screen_pass = sum(row["holdout"]["adjusted_p"] is not None and row["holdout"]["adjusted_p"] <= alpha
                      for row in old["screen"])
    entries = [row for model in old["models"] for row in model["comparisons"]]
    interactions = [row for row in entries if row["model"] == "M4"]
    interaction_pass = sum(row["gate"]["passed"] for row in interactions)
    for key, value in (("screen_n", len(old["screen"])), ("screen_pass", screen_pass),
                       ("interaction_n", len(interactions)), ("interaction_pass", interaction_pass)):
        require(current["inheritance"][key] == value, f"inheritance count mismatch: {key}")
    v2_risk = next(row for row in entries if row["id"] == "30/mae/M3-M1")
    require(v2_risk == current["inheritance"]["v2_30d_mae"], "v2 risk row differs")
    metrics = []
    required_rows = [
        ("v2-30-rolling", v2_risk, "holdout"),
        ("v2-30-historical-holdout", v2_risk, "historical_holdout"),
    ]
    for category, ids in (
        ("A", {"365/R2-DD", "365/R2-MA365", "365/DD+duration-DD", "365/R2x-R2"}),
        ("C", {"30/MA365+Trend-MA365", "30/Vol30+Trend-Vol30"}),
    ):
        required_rows.extend((row["id"], row, "holdout") for row in current[category]["common"] if row["id"] in ids)
    for key, row, holdout in required_rows:
        stat = row[holdout]
        gain = 1 - stat["model_loss"] / stat["baseline_loss"]
        if "skill" in stat:
            require(math.isclose(gain, stat["skill"], rel_tol=1e-12), f"relative loss mismatch: {key}")
        metrics.append((key, stat["baseline_loss"], stat["model_loss"], gain, stat["n"],
                        stat["nonoverlapping_n"], row["gate"]["passed"]))
    require(len(metrics) == 8, "required metric rows missing")
    gate = current["B"]["gate"]
    require(current["grade"] == "E2" and current["forward_n"] == 0, "unexpected historical evidence scope")
    items = {
        "publication": {
            "manifest_files_verified": len(index["files"]), "zip_digest_verified": True,
            "cowen_sources_verified": len(records), "v2_lineages_verified": 5,
        },
        "inheritance": {
            "screen_tests": len(old["screen"]), "screen_pass": screen_pass,
            "interaction_tests": len(interactions), "interaction_pass": interaction_pass,
        },
        "relative-loss": {
            "rows_recomputed": len(metrics), "v2_rolling_skill": metrics[0][3],
            "v2_historical_holdout_skill": metrics[1][3], "a_and_c_gate_passes": sum(row[6] for row in metrics[2:]),
        },
        "evidence-grade": {
            "historical_grade": current["grade"], "forward_n": current["forward_n"],
            "full_exchange_cycles": gate["full_exchange_cycles"],
            "dca_passed": gate["dca"]["passed"], "capital_passed": gate["capital"]["passed"],
        },
    }
    return items, metrics, list(sources.values()), proposal["cutoff"]


def package(task, code, items, metrics, sources, cutoff):
    manifest = {"sources": sources, "data_window": f"BTC-REF 2010-07-18 至 {cutoff}",
                "assets": ["BTC-REF", "BTCUSDT"], "visibility": "已发布历史档案。原证据 E2，前瞻样本 0。"}
    limitations = [
        "复算读取冻结的聚合损失和逐条检验记录。原始训练、时点对齐和逐笔执行仍需按原 v3.0 协议重跑。",
        "分离标签区间仍可能存在经济依赖。现货配置共同窗只有一个完整减半周期。",
        "Cowen 转录用于经济假设。这里核验文本血缘，未用文本证明市场规律。",
        "链上成本代理、原始可见时点及前瞻验证留给 M2a 另行冻结。",
    ]
    result = {
        "protocol_version": task["protocol_version"], "project_id": task["project_id"],
        "task_id": task["task_id"], "task_version": task["task_version"],
        "run_id": RUN, "code_commit": code, "data_manifest": manifest,
        "experiment_results": [
            {"experiment_id": row["experiment_id"], "outcome": "冻结证据的审计断言通过",
             "metrics": items[row["experiment_id"]]}
            for row in task["experiments"]
        ],
        "baseline_results": [
            "v2.0 M3−M1 的 30 日最大不利波动滚动改善约 3.72%，历史留出恶化约 0.24%。",
            "v3.0 R2 相对回撤改善约 22.19%，水下持续时间对照相对回撤改善约 36.88%。",
            "v3.0 修复趋势对均线位置有 5.87% 改善，对简单波动率为 −2.98%。",
        ],
        "failed_experiments": ["原 v2.0 162 项单因子与 18 项交互均无通过。",
                               "原 v3.0 的 A/C 本次主对照未满足冻结门槛，DCA 和固定资本两项均未通过。"],
        "robustness_results": ["365 日主要对照只有 8 个分离标签区间。",
                               "配对的历史留出和强波动率对照推翻了只看滚动或均线基线的正向判断。"],
        "limitations": limitations, "evidence_refs": [item["ref"] for item in sources],
        "reproduction_command": "python -B -m research_hub.pilot <empty-output-dir>",
    }
    csvout = io.StringIO(newline="")
    writer = csv.writer(csvout, lineterminator="\n")
    writer.writerow(("comparison", "baseline_loss", "model_loss", "relative_improvement",
                     "daily_origins", "non_overlapping_labels", "original_gate_passed"))
    writer.writerows(metrics)
    files = {
        "protocol.json": document(task), "data_manifest.json": document(manifest),
        "results.json": document(result), "evidence.csv": csvout.getvalue().encode(),
        "README.md": (
            "# BTC v3.0 冻结证据审计\n\n"
            "复核 GitHub 发行件、Cowen 原文、v2.0 继承统计及 v3.0 相对基线算式。"
            "验收范围是证据审计。原 v3.0 为 E2 已见历史，前瞻样本 0。\n\n"
            "[任务](protocol.json) · [结果](results.json) · [对照表](evidence.csv) · "
            "[来源](data_manifest.json) · [复算](reproduction.md) · [局限](limitations.md) · [账本](research_ledger.md)\n"
        ).encode(),
        "reproduction.md": (
            f"# 复算\n\n签出代码提交 {code}，使用有 Quant 私有仓库读取权限的 Git。"
            "安装 research_hub/requirements.txt 后在仓库根执行下列命令。\n\n"
            "    python -B -m research_hub.pilot <empty-output-dir>\n\n"
            "脚本从 Git 下载缺失的冻结对象，重算审计数据和两项证据摘要。"
            "比较输出包的 input_hash、output_hash 与已发布结果。\n"
        ).encode(),
        "limitations.md": ("# 局限\n\n" + "".join(f"- {item}\n" for item in limitations)).encode(),
        "research_ledger.md": (
            "# 研究账本\n\n研究对象 BTC 周期风险与修复 v3.0；历史对照 v2.0。"
            "审计运行 evidence-audit-01。\n\n"
            f"- 核对 {items['publication']['manifest_files_verified']} 个发布清单条目、ZIP 摘要、"
            "3 份原文和 5 条 v2.0 血缘。\n"
            "- v2.0 单因子、交互检验通过数均为 0，保留原门槛和失败记录。\n"
            "- 以 8 条配对损失复算相对改善，A/C/配置中的已查原门槛仍未通过。\n"
            "- 下一研究问题来自已有 M2a 路线图，须先预注册单一链上成本代理、严格数据时钟、"
            "回撤与水下持续时间对照并保留前瞻缺口。\n"
        ).encode(),
    }
    return bundle(task, files, seal=True)[0]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--code", help="Pinned commit containing this exact script; defaults to HEAD")
    args = cli.parse_args()
    code = args.code or git("rev-parse", "HEAD").decode().strip()
    store = Snapshot("origin", "research/quant-research-hub-v1")
    task = store.read(f"{task_path(PROJECT, AUDIT)}/task.json")
    require(task, "pilot task is not frozen on the Research Hub branch")
    files = package(task, code, *audit(store))
    args.output.mkdir(parents=True, exist_ok=False)
    for name, raw in files.items():
        (args.output / name).write_bytes(raw)


if __name__ == "__main__":
    main()
