"""Reproduce the BTC v3.0 evidence audit from already published Git blobs."""
import argparse
import csv
import io
import math
import zipfile

from .pilot_recompute import compare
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

    def capture(path, scope, commit=V3):
        raw = store.raw(path, commit)
        ref = f"{WEB}{commit}/{path}"
        sources[ref] = {"ref": ref, "sha256": sha(raw), "scope": scope}
        return raw

    def load(path, scope, commit=V3):
        return decode(capture(path, scope, commit))

    index = load(f"{PUBLICATION}/publication_manifest.json", "既有 GitHub 发布清单")
    manifest_checks = []
    zip_name = "crypto-cycle-risk-recovery-v3.0.zip"
    zip_hash_file = capture(f"{PUBLICATION}/{zip_name}.sha256", "ZIP 发布摘要")
    zip_raw = capture(f"{PUBLICATION}/{zip_name}", "原发布复算包")
    zip_digest = zip_hash_file.decode().split()[0]
    require(sha(zip_raw) == zip_digest, "ZIP hash mismatch")
    with zipfile.ZipFile(io.BytesIO(zip_raw)) as archive:
        for path, expected in sorted(index["files"].items()):
            raw = store.raw(path, V3)
            actual = {"sha256": sha(raw), "bytes": len(raw)}
            require(actual == expected and archive.read(path) == raw, f"manifest mismatch: {path}")
            manifest_checks.append({"path": path, "expected": expected, "actual": actual})
        zip_extras = sorted(set(archive.namelist()) - set(index["files"]))
        for path in zip_extras:
            require(archive.read(path) == store.raw(path, V3), f"ZIP metadata mismatch: {path}")

    records = load(f"{NEW}/sources/source_manifest.json", "Cowen 原文登记")["sources"]
    require(len(records) == 3, "expected three source transcripts")
    cowen_checks = []
    anchors = {"cowen1205.md": (25, 31, "confluence"),
               "cowen1207.md": (21, 38, "i would want to buy more"),
               "cowen1208.md": (643, 648, "mvrv score")}
    evidence_registry = capture(f"{NEW}/cowen_evidence_registry.md", "原文观点与自主假设分列").decode()
    for record in records:
        path = record["repository_path"]
        frozen = capture(path, "Cowen 转录原文，作为经济假设来源", COWEN)
        replica = store.raw(f"{NEW}/sources/{record['filename']}", V3)
        lines = frozen.decode().splitlines()
        first, last, anchor = anchors[record["filename"]]
        require(frozen == replica and sha(replica) == record["file_sha256"]
                and len(lines) == record["line_count"] and len(frozen) == record["byte_count"],
                f"source mismatch: {path}")
        require(record["original_video_url"] in evidence_registry and
                anchor in " ".join(lines[first - 1:last]).casefold(), f"source citation mismatch: {path}")
        cowen_checks.append({"path": path, "sha256": sha(frozen), "video": record["original_video_url"],
                             "lines_checked": [first, last],
                             "scope": "外部原文观点，与项目自主推论分开"})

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
    for name, expected in current["provenance"]["code"].items():
        raw = capture(f"tools/market/cycle_risk_recovery/{name}", "v3.0 原研究代码")
        require(sha(raw) == expected, f"historical code mismatch: {name}")
    for name, expected in old["code_sha256"].items():
        raw = capture(f"tools/market/position_trend_surface/{name}", "v2.0 原研究代码")
        require(sha(raw) == expected, f"historical code mismatch: {name}")
    for name, expected in current["provenance"]["input_evidence"].items():
        path = name.replace(chr(92), "/")
        raw = capture(f"{NEW}/{path}", "v3.0 冻结输入血缘")
        require(sha(raw) == expected, f"historical input mismatch: {name}")
    for name, key in (("inputs.json", "inputs_sha256"), ("daily_factors.csv", "daily_factors_sha256")):
        require(sha(capture(f"{OLD}/{name}", "v2.0 冻结输入")) == old[key], f"v2 historical input mismatch: {name}")
    require(current["provenance"]["source_commit"] == COWEN, "Cowen source SHA mismatch")

    metrics, fold_rows = [], []
    for family, asset, h, pairs in (
        ("A", "BTC-REF", 365, (("R2", "DD"), ("R2", "MA365"), ("DD+duration", "DD"), ("R2x", "R2"))),
        ("C", "BTCUSDT", 30, (("MA365+Trend", "MA365"), ("Vol30+Trend", "Vol30"),
                             ("Down30+Trend", "Down30"), ("EWMA+Trend", "EWMA"))),
    ):
        raw = store.raw(f"{NEW}/factors/{asset}.csv", V3)
        comparisons, folds = compare(raw, proposal, current, family, h, pairs)
        metrics.extend(comparisons)
        fold_rows.extend(folds)

    v2_metrics = {}
    for label in ("holdout", "historical_holdout"):
        stat = v2_risk[label]
        improvement = 1 - stat["model_loss"] / stat["baseline_loss"]
        v2_metrics[label] = improvement
        metrics.append((f"v2-30-{label}", stat["baseline_loss"], stat["model_loss"], improvement,
                        stat["n"], stat["nonoverlapping_n"], v2_risk["gate"]["passed"]))
    gate = current["B"]["gate"]
    require(current["grade"] == "E2" and current["forward_n"] == 0, "unexpected historical evidence scope")
    main_window = current["B"]["scenarios"]["main"]["windows"][0]
    accounts = {}
    for ledger, candidate, baselines in (
        ("dca", "D4-R2", ("D0", "D1")),
        ("capital", "C5-R2", ("C1-fixed", "C3-time")),
    ):
        section = main_window[ledger]
        candidate_data = section[candidate]
        for name in baselines:
            baseline = section[name]
            require(candidate_data["contributions"] == baseline["contributions"], f"budget mismatch: {name}")
            gain = candidate_data["final_equity"] / baseline["final_equity"] - 1
            original_name = next(key for key in section if key == name)
            published = next(row for row in gate[ledger]["comparisons"] if row["pair"] == f"{candidate}-{original_name}")
            require(math.isclose(gain, published["scenario_terminal_gains"]["main"], rel_tol=1e-10),
                    f"published capital summary mismatch: {name}")
            accounts[f"{candidate}-{name}"] = {
                "funding_usdt": candidate_data["contributions"],
                "candidate_final_equity": candidate_data["final_equity"],
                "baseline_final_equity": baseline["final_equity"], "relative_gain": gain,
            }
    capture(f"{NEW}/next_stage.md", "M2a 预注册建议")
    capture(f"{NEW}/data_audit.md", "链上历史版本及可见时点缺口")
    items = {
        "manifest-integrity": {
            "manifest_files_verified": len(manifest_checks), "zip_digest_verified": True, "zip_metadata_verified": zip_extras,
            "frozen_run_artifacts_declared": index["frozen_run_artifacts"], "checks": manifest_checks,
        },
        "source-lineage": {
            "cowen_sources": cowen_checks, "v2_lineages_verified": 5,
            "v2_code_hashes_verified": len(old["code_sha256"]),
            "v3_code_hashes_verified": len(current["provenance"]["code"]),
            "v3_input_hashes_verified": len(current["provenance"]["input_evidence"]),
            "screen_tests": len(old["screen"]), "screen_pass": screen_pass,
            "interaction_tests": len(interactions), "interaction_pass": interaction_pass,
            "v2_30d_relative_loss": v2_metrics, "historical_grade": current["grade"], "forward_n": current["forward_n"],
        },
        "independent-recalculation": {
            "comparisons_refit": len(metrics) - 2, "fold_comparisons": len(fold_rows),
            "comparisons_report_crosscheck_only": 2, "allocation_summary_crosschecks_only": accounts,
            "full_exchange_cycles": gate["full_exchange_cycles"],
            "dca_passed": gate["dca"]["passed"], "capital_passed": gate["capital"]["passed"],
        },
        "m2a-gate": {
            "primary": proposal["A"]["primary"], "minimum_skill": proposal["A"]["minimum_skill"],
            "minimum_spans": proposal["A"]["minimum_spans"],
            "minimum_positive_complete_cycles": proposal["A"]["minimum_complete_cycles"],
            "minimum_spans_per_eligible_fold": 2,
            "holm_alpha": proposal["validation"]["stats"]["alpha"],
            "minimum_positive_fold_fraction": proposal["validation"]["minimum_fold_fraction"],
            "bootstrap": "95% 区块区间下界大于 0；499 次；365 日主目标用至少 365 日的区块",
            "ablation": "单独剔除最大贡献事件区块及周期后均须仍为正",
            "comparisons": "单一 MVRV 或隐含 Realized Price；共同窗 R3−R2 及回撤＋水下持续时间，各自最长窗另列。",
            "evidence_limit": "源历史公开版本数为 0，5789 日里 3882 日完成时间晚于观察收盘一天；只登记 E1/E2 探索。",
            "forward_requirement": "冻结首次公开、版本、实际接收、决策时钟和成熟规则后再累积独立前瞻。",
        },
    }
    return items, metrics, fold_rows, list(sources.values()), proposal["cutoff"]


def package(task, code, items, metrics, fold_rows, sources, cutoff):
    manifest = {"sources": sources, "data_window": f"BTC-REF 2010-07-18 至 {cutoff}",
                "assets": ["BTC-REF", "BTCUSDT"], "visibility": "已发布历史档案。原证据 E2，前瞻样本 0。"}
    limitations = [
         "A/C 从冻结日级因子重建前瞻标签，以独立增广最小二乘重拟合并逐折复算配对 MSE。v2.0、配置账本与统计显著性仅核对冻结记录。",
        "未从原始日线重新构建所有因子、重估自助区间或进行全量逐笔复算。",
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
    writer.writerow(("comparison", "scope", "fold", "train_origins", "test_origins", "non_overlapping_labels",
                     "baseline_mse", "model_mse", "relative_improvement", "original_gate_passed"))
    for name, baseline, model, gain, n, separated, passed in metrics:
        scope = "report-crosscheck" if name.startswith("v2-") else "independent-refit"
        writer.writerow((name, scope, "all", "", n, separated, baseline, model, gain, passed))
    for name, fold, train, n, separated, baseline, model in fold_rows:
        writer.writerow((name, "independent-refit", fold, train, n, separated,
                         baseline, model, 1 - model / baseline, ""))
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
            "安装 research_hub/requirements.txt 和 NumPy 后在仓库根执行下列命令。\n\n"
            "    python -B -m research_hub.pilot <empty-output-dir>\n\n"
            "脚本从 Git 下载缺失的冻结对象，重算审计数据和两项证据摘要。"
            "比较输出包的 input_hash、output_hash 与已发布结果。\n"
        ).encode(),
        "limitations.md": ("# 局限\n\n" + "".join(f"- {item}\n" for item in limitations)).encode(),
        "research_ledger.md": (
            "# 研究账本\n\n研究对象 BTC 周期风险与修复 v3.0；历史对照 v2.0。"
            "审计运行 evidence-audit-01。\n\n"
            f"- 核对 {items['manifest-integrity']['manifest_files_verified']} 个发布清单条目、ZIP 摘要、"
            "3 份原文和 5 条 v2.0 血缘。\n"
            "- v2.0 单因子、交互检验通过数均为 0，保留原门槛和失败记录。\n"
            "- A/C 共 8 组从日级因子独立重拟合及逐折复算，v2.0 和 B 账本只核对冻结摘要。原门槛未通过。\n"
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
