"""Audit one frozen chain-cost proxy without computing future returns."""
import argparse
import csv
import io
import math
import os
from bisect import bisect_right
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import numpy as np

from .contracts import decode, document
from .evidence import bundle, sha
from .gitstore import Snapshot, git
from .pilot import COWEN, PROJECT, V3, WEB, require
from .pilot_recompute import spans
from .state import task_path

TASK = "v3-m2a-preregistration"
RUN = "m2a-prereg-01"
HISTORY = "data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery"
CHAIN = "data/local/market_research/aiyuan_btc_cycle_aligned_inputs/coinmetrics.csv"
PREVIOUS = "26f86aec94b7a9989067486fd760b0889d817ba1"
PREVIOUS_INBOX = "research_hub/inbox/crypto-v3-evidence-audit.review.v1.json"
BRANCH = "research/quant-research-hub-v1"
DAY = timedelta(days=1)


def sources(store):
    collected = []

    def take(path, scope, commit=V3):
        raw = store.raw(path, commit)
        collected.append({"ref": f"{WEB}{commit}/{path}", "sha256": sha(raw), "scope": scope})
        return raw

    inputs = (
        take(CHAIN, "已冻结 Coin Metrics 最新版快照"),
        take(f"{HISTORY}/factors/BTC-REF.csv", "原日级竞争因子和收盘覆盖"),
        take(f"{HISTORY}/artifacts/protocol.json", "冻结 A 协议和时钟"),
        take(f"{HISTORY}/data_manifest.json", "旧链上时点与证据登记"),
        take(PREVIOUS_INBOX, "上轮独立 Planning 裁决", PREVIOUS),
    )
    return inputs, collected


def table(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def ranks(values):
    _, tags, counts = np.unique(values, return_inverse=True, return_counts=True)
    return (np.cumsum(counts) - (counts + 1) / 2)[tags]


def correlations(x, y):
    return {"pearson": float(np.corrcoef(x, y)[0, 1]),
            "spearman": float(np.corrcoef(ranks(x), ranks(y))[0, 1])}


def first_stage(inputs, task):
    chain, btc, original, prior, _ = inputs
    provenance, settings = decode(prior)["chain"], decode(original)
    require(sha(chain) == provenance["sha256"], "Coin Metrics archive hash changed")
    reference = {row["utc_session"]: row for row in table(btc) if row["close"]}
    rows = table(chain)
    require(len({row["time"][:10] for row in rows}) == len(rows), "duplicate chain days")
    by_day = {}
    clock = []
    for row in rows:
        day = row["time"][:10]
        if day not in reference:
            continue
        try:
            mvrv, cap, supply = (float(row[key]) for key in ("CapMVRVCur", "CapMrktCurUSD", "SplyCur"))
        except ValueError:
            continue
        if not all(math.isfinite(value) and value > 0 for value in (mvrv, cap, supply)):
            continue
        close = datetime.combine(date.fromisoformat(day) + DAY, time(), timezone.utc)
        stamp = row["AssetEODCompletionTime"]
        completed = (datetime.fromtimestamp(int(stamp), timezone.utc) if stamp.isdigit()
                     else datetime.fromisoformat(stamp.replace("Z", "+00:00")))
        delay = (completed - close).total_seconds()
        price = float(reference[day]["close"])
        by_day[day] = math.log(mvrv)
        clock.append((delay, abs((cap / supply) / price - 1), completed.isoformat()))
    days = sorted(by_day)
    require(days, "no common rows")
    expected = provenance["completion_audit"]
    delays = np.array([row[0] for row in clock])
    late = int(np.sum(delays > 86400))
    on_clock = int(np.sum(delays <= 900))
    require((len(days), late, on_clock) ==
            (expected["count"], expected["completed_over_one_day_after_observation_close"],
             expected["completed_on_or_before_0015_utc"]), "prior time audit does not reproduce")
    metrics = {
        "snapshot_total_rows": len(rows), "shared_days": len(days),
        "first": days[0], "last": days[-1],
        "internal_missing_days": (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days + 1 - len(days),
        "tail_days_without_candidate": (max(map(date.fromisoformat, reference)) - date.fromisoformat(days[-1])).days,
        "archive_completion_after_close_24h": late, "archive_completion_by_cutoff": on_clock,
        "distinct_completion_stamps": len({row[2] for row in clock}),
        "completion_lag_hours_min_p50_p90_max": [float(n) for n in np.quantile(delays / 3600, [0, .5, .9, 1])],
        "verified_first_publications": 0, "verified_historical_vintages": 0,
        "verified_decision_time_receipts": 0, "strict_asof_rows": 0,
        "archive_file_mtime_utc": provenance["observed_snapshot_file_mtime"],
        "utc_clock": "观察日 D 的日线于 D+1 00:00 收盘，决策截止 D+1 00:15。归档文件 mtime 只证明本地文件元数据。",
    }
    group_rows = []
    halvings = settings["halvings"]
    for period in [None, *range(len(halvings) + 1)]:
        subset = [day for day in days if period is None or bisect_right(halvings, day) == period]
        if not subset:
            continue
        x = np.array([by_day[day] for day in subset])
        y = np.array([float(reference[day]["drawdown"]) for day in subset])
        stats = correlations(x, y)
        valid = [day for day in subset if reference[day]["time_risk"] and reference[day]["underwater"]]
        covariates = np.array([[float(reference[day][k]) for k in ("drawdown", "time_risk", "underwater")]
                               + [by_day[day]] for day in valid])
        rank, condition = None, None
        if len(valid) >= 4:
            centered = covariates - covariates.mean(axis=0)
            scale = centered.std(axis=0)
            z = centered[:, scale > 0] / scale[scale > 0]
            rank = int(np.linalg.matrix_rank(z))
            cond = float(np.linalg.cond(z))
            condition = cond if math.isfinite(cond) else None
        group_rows.append({"period": "all" if period is None else f"cycle-{period}",
                           "first": subset[0], "last": subset[-1], "n": len(subset),
                           **stats, "all_control_n": len(valid),
                           "standardized_design_rank": rank, "standardized_design_condition": condition})
    redundancy = {
        "formula": "log(MVRV)=log(市值)-log(实现市值)。市值包含现价和流通供应；DD=1-当前收盘/已知高点。",
        "market_cap_per_coin_vs_reference_price_max_relative_difference": max(row[1] for row in clock),
        "descriptive_only": True, "periods": group_rows,
    }
    return {"task_hash": sha(document(task)), "input_hashes": [sha(blob) for blob in inputs],
            "metrics": metrics, "redundancy": redundancy, "candidate_dates": days}


def maturity(btc, settings, candidate_days, strict_days=(), candidate_label='mvrv'):
    frame = table(btc)
    days = np.array([row["utc_session"] for row in frame], dtype="datetime64[D]")
    require(np.all(np.diff(days) == np.timedelta64(1, "D")), "BTC calendar needs a daily grid")
    h = 365
    price_ok = np.array([bool(row["close"]) for row in frame])
    priced = np.lib.stride_tricks.sliding_window_view(price_ok, h + 2).all(axis=1)
    mature = np.zeros(len(days), dtype=bool)
    mature[:len(priced)] = priced
    features = {name: np.array([bool(row[name]) for row in frame])
                for name in ("drawdown", "time_risk", "underwater")}
    candidate = np.isin(days, np.array(candidate_days, dtype="datetime64[D]"))
    control = features["drawdown"] & features["time_risk"] & features["underwater"]
    shared = control & candidate
    strict = control & np.isin(days, np.array(strict_days, dtype="datetime64[D]"))
    native_cutoff = days[-1] + np.timedelta64(1, "D")
    chain_cutoff = np.datetime64(candidate_days[-1]) + np.timedelta64(1, "D")
    scopes = {
        "dd-longest": (features["drawdown"], native_cutoff),
        "r2-longest": (features["drawdown"] & features["time_risk"], native_cutoff),
        "dd-duration-longest": (features["drawdown"] & features["underwater"], native_cutoff),
        f"r2-plus-{candidate_label}-longest": (features["drawdown"] & features["time_risk"] & candidate, native_cutoff),
        "archive-common": (shared, native_cutoff),
        f"archive-both-end-at-{'chain' if candidate_label == 'mvrv' else 'feature'}-cutoff": (shared, chain_cutoff),
        "strict-common": (strict, native_cutoff),
    }
    folds = settings["validation"]["fold_starts"]
    completed = settings["validation"]["complete_test_folds"]
    results = {}
    for scope, (mask, stop) in scopes.items():
        latest = int(days.searchsorted(stop))
        theoretical = np.flatnonzero(mask & (np.arange(len(days)) < latest - h - 1))
        # Dense calendar cap ignores folds; raw-window actual enforces each price mark.
        dense = 0 if not len(theoretical) else 1 + int(theoretical[-1] - theoretical[0]) // (h + 1)
        folds_out, scored, calendar_fold_origins = [], [], []
        for start, end in zip(folds, [*folds[1:], str(stop)], strict=True):
            left, end_index = (int(days.searchsorted(np.datetime64(value))) for value in (start, end))
            right = min(latest, end_index)
            train = np.flatnonzero(mask[:max(0, left - 2*h - 1)] & mature[:max(0, left - 2*h - 1)])
            indices = np.arange(left, max(left, right - h - 1))
            window_indices = np.intersect1d(indices, theoretical)
            calendar_fold_origins.extend(window_indices.tolist())
            test = indices[(mask & mature)[indices]]
            qualified_training = len(train) >= settings["validation"]["stats"]["minimum_n"]
            if qualified_training:
                scored.extend(test.tolist())
            count = spans(test, h) if qualified_training else 0
            folds_out.append({"start": start, "last": str(days[right-1]) if right > left else None,
                              "complete": start in completed and right == end_index,
                              "train_mature": len(train), "test_mature": len(test), "scorable": len(test) if qualified_training else 0,
                              "separated": count, "qualifies": count >= 2})
        results[scope] = {
            "dense_calendar_cap_no_folds": dense,
            "raw_window_separated": spans(theoretical[mature[theoretical]], h),
            "fold_calendar_cap": spans(calendar_fold_origins, h),
            "scorable_origins": len(scored), "separated": spans(scored, h),
            "eligible_folds": sum(row["qualifies"] for row in folds_out),
            "eligible_complete_cycles": sum(row["qualifies"] and row["complete"] for row in folds_out),
            "folds": folds_out,
        }
    return results


def rules(settings):
    a = settings["A"]
    v = settings["validation"]
    return {
        "candidate": "log(CapMVRVCur), 无量纲；同源正值；缺失保留；不搜索替代代理",
        "models": {"DD": ["drawdown"], "R2": ["drawdown", "time_risk"],
                   "DD-duration": ["drawdown", "underwater"], "R3": ["drawdown", "time_risk", "log_mvrv"],
                   "DD-MVRV": ["drawdown", "log_mvrv"], "DD-duration-MVRV": ["drawdown", "underwater", "log_mvrv"]},
        "phase_days": settings["parameters"]["phase_days"],
        "comparisons_holm_family": [
            ["R3", "R2"], ["R3", "DD-duration"], ["DD-duration-MVRV", "DD-duration"], ["DD-MVRV", "DD"],
        ],
        "required_for_future_effect": ["R3/R2", "R3/DD-duration", "DD-duration-MVRV/DD-duration"],
        "primary_target": "365 日对数收益 MSE；t+1 至 t+366 的收盘价。使用共同原点。",
        "minimum_relative_improvement": a["minimum_skill"], "holm_alpha": v["stats"]["alpha"],
        "block_bootstrap_replicates": v["stats"]["bootstrap_replicates"], "block_days": 365,
        "bootstrap_seed": v["stats"]["bootstrap_seed"], "hac_lag_days": 365,
        "bootstrap_percentile_95_lower_strictly_positive": True,
        "min_separated": a["minimum_spans"], "min_positive_complete_cycles": a["minimum_complete_cycles"],
        "min_separated_per_qualifying_fold": 2, "positive_eligible_fold_fraction": v["minimum_fold_fraction"],
        "min_train_origins": v["stats"]["minimum_n"],
        "train_only_sample_sd_floor": 1e-9, "ridge_mean_square_penalty": 0.10, "intercept_exempt": True,
        "fold_starts": v["fold_starts"], "complete_folds": v["complete_test_folds"],
        "purge": "t+366 严格早于折开端减 365 日，测试标签严格在本折截止前完整成熟",
        "event_and_cycle_ablation": "固定 UTC epoch 的365日区块及完整或尾部验证周期，分别删除绝对配对损失差总和最大的组，余下差必须为正；平局取最早组",
        "missing": "任一必需源、价格路径或严格时点记录缺失时共同原点一致排除，不调整折或门槛",
        "execution_order": "先严格时点、再样本数、再冻结模型与训练/评分许可。E1/E2 单列。最长窗只诊断。任何硬门未过或不可估均保留失败/受阻。",
        "historical_reference": "原 R2 对 DD 及 MA365 的冻结门槛未通过，原账本保留。",
        "failure_rule": "任一必要相对门槛失败则不接受；严格时点或样本数不足，正式效果检验保持 BLOCKED。",
        "current_status": "BLOCKED_AT_DATA_AND_SAMPLE_GATE",
    }


def forward():
    return {
        "evidence_grade": "independent_forward_when_observed",
        "status": "DESIGN_ONLY", "authorized_receipts": 0, "forward_predictions": 0, "matured_labels": 0,
        "origin": "首个完整 UTC 日线 D，决策截止 D+1 00:15 UTC。该截止晚于协议冻结及未来模型冻结，当时已经授权且已收到合格版本。",
        "receipt_fields": ["series", "observation_day_utc", "source_revision", "first_publication_utc",
                           "received_utc", "cutoff_utc", "availability", "features_sha256", "model_version",
                           "prediction_commit_before_label", "label_matures_utc"],
        "available_if": "来源版本及首次公开可证，接收不晚于截止，且模型与预测已在标签前固定。",
        "missing": "缺口记录不可用，历史不得回填；修订追加新版本，首次预测、首版可用性不覆盖。",
        "earliest_score_for_first_origin": "D+367 在 00:00 收盘可成熟；最早 D+367 00:15 UTC 批评分。",
        "earliest_twelfth_separated_score": "D+4393 在 00:15 UTC；12=1+11 个相隔 366 日的原点，另加 367 日。约 12 年，无缺失的日历下界。",
        "actual_first_maturity": None, "actual_twelfth_maturity": None,
        "activation": "等待另行授权的数据接收及模型冻结，当前不启动采集、模型、打分或交易。",
    }


def write_bundle(out, task, checkpoint, inputs, refs, code):
    _, btc, original, _, _ = inputs
    settings = decode(original)
    window = maturity(btc, settings, checkpoint["candidate_dates"])
    clock, redundancy = checkpoint["metrics"], checkpoint["redundancy"]
    metrics = {
        "proxy-clock-audit": clock, "redundancy-audit": redundancy,
        "maturity-feasibility": {"windows": window, "formal_effect_eligible": False, "no_return_fit": True},
        "freeze-effect-protocol": rules(settings), "forward-protocol": forward(),
    }
    manifest = {"sources": refs, "assets": ["BTC-REF"],
                "data_window": f"Chain common {clock['first']} to {clock['last']}; BTC cutoff {settings['cutoff']}",
                "visibility": "Coin Metrics 最新版 E1，可明确标记 E2 归档探索；严格历史和真实前瞻均无有效样本。"}
    limitations = [
        "已冻结证据包中可核实的首次公开、历史版本及在原决策时点的真实接收均为 0。快照 mtime 和指标完成时间不能承担这三项证据。",
        "原点分离按 366 日贪心计数。时间区间不重叠也可能受共同长周期冲击。",
        "共线性只描述冻结归档，不证明独立预测价值。未计算任何未来收益数值、回归系数、MSE 或仓位。",
        "本轮未补采；未来实际启动时间须等授权后产生。现有样本不足以开展正式效果检验。",
    ]
    stages = [{"experiment_id": stage["experiment_id"], "outcome":
               "完成；严格样本与正式效果入口不可执行" if stage["experiment_id"] in ("proxy-clock-audit", "maturity-feasibility")
               else "完成冻结或描述性审计", "metrics": metrics[stage["experiment_id"]]} for stage in task["experiments"]]
    command = f"python -B -m research_hub.m2a reproduce <scratch-dir> --code {code}"
    result = {**{key: task[key] for key in ("protocol_version", "project_id", "task_id", "task_version")},
              "run_id": RUN, "code_commit": code, "data_manifest": manifest, "experiment_results": stages,
              "baseline_results": ["计数分别给出 DD、原 R2、DD+水下持续时间的最长窗；原 R2 效果未通过的历史裁决沿用。"],
              "failed_experiments": ["严格历史版本、首次公开及接收条件缺失；共同折分离标签不足。正式效果检验未启动。"],
              "robustness_results": ["报告原折边界、共同窗与最长窗，以及强制标签终点不超过链上数据截止的敏感性。"],
              "limitations": limitations, "evidence_refs": [item["ref"] for item in refs],
              "reproduction_command": command}
    csvout = io.StringIO(newline="")
    writer = csv.writer(csvout, lineterminator="\n")
    writer.writerow(("scope", "fold", "complete", "train_mature", "test_mature", "scorable",
                     "separated", "eligible", "calendar_cap", "no_fold_dense_cap", "raw_window_separated"))
    for scope, row in window.items():
        writer.writerow((scope, "all", row["eligible_complete_cycles"], "", "", row["scorable_origins"], row["separated"],
                         row["eligible_folds"], row["fold_calendar_cap"], row["dense_calendar_cap_no_folds"], row["raw_window_separated"]))
        for item in row["folds"]:
            writer.writerow((scope, item["start"], item["complete"], item["train_mature"], item["test_mature"],
                             item["scorable"], item["separated"], item["qualifies"], "", "", ""))
    common = window["archive-common"]
    files = {
        "protocol.json": document(task), "data_manifest.json": document(manifest), "results.json": document(result),
        "evidence.csv": csvout.getvalue().encode(),
        "README.md": (
            "# M2a 链上成本代理预注册与时点审计\n\n"
            f"唯一代理为 log(MVRV)。归档共同覆盖 {clock['shared_days']} 日，其中 {clock['archive_completion_after_close_24h']} 日的"
            f"计算完成时间晚于观察收盘一天。可证明严格时点版本为 0。共同滚动窗可评分原点 {common['scorable_origins']}，"
            f"分离标签 {common['separated']}，低于冻结门槛 12。正式效果检验停止于数据与样本门槛。\n\n"
            "[冻结任务](protocol.json) · [结果与两份冻结协议](results.json) · [逐折计数](evidence.csv) · "
            "[证据来源](data_manifest.json) · [复算](reproduction.md) · [局限](limitations.md) · [账本](research_ledger.md)\n"
        ).encode(),
        "reproduction.md": (
            f"# 复算\n\n签出代码 {code}，使用 Python、NumPy、jsonschema 和 Quant 私库读权限。\n\n"
            f"    {command}\n\n在空目标路径生成同名 checkpoint 和 bundle。原地恢复用 checkpoint/finish 两个子命令。"
            "原输入摘要来自 Git blob；不调用外部数据接口。对比 results.json 的两项 SHA-256。\n"
        ).encode(),
        "limitations.md": ("# 局限\n\n" + "".join(f"- {item}\n" for item in limitations)).encode(),
        "research_ledger.md": (
            "# M2a 研究账本\n\n版本 m2a-prereg-01 / v1；依赖 v3-evidence-audit/v1 ACCEPTED。\n\n"
            "完成链上时钟与描述性冗余、365 日成熟与样本检验、唯一候选效果协议、独立前瞻协议。"
            "先审计、后停止正式效果检验。现有数据仅适用于 E1 描述和明确标记的 E2 归档探索。"
            "保留由 Planning 裁决的下一任务路径。\n"
        ).encode()
    }
    sealed, _ = bundle(task, files, seal=True)
    out.mkdir(parents=True, exist_ok=False)
    for name, raw in sealed.items():
        (out / name).write_bytes(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("checkpoint", "finish", "reproduce"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--code", required=True)
    args = parser.parse_args()
    store = Snapshot("origin", BRANCH)
    root = task_path(PROJECT, TASK)
    task = store.read(f"{root}/task.json")
    require(task and task["task_version"] == "v1", "missing frozen task")
    inputs, refs = sources(store)
    path = args.directory / "stage-one.json"
    if args.stage in ("checkpoint", "reproduce"):
        checkpoint = document(first_stage(inputs, task))
        args.directory.mkdir(parents=True, exist_ok=False)
        staging = path.with_suffix(".tmp")
        staging.write_bytes(checkpoint)
        staging.replace(path)
    checkpoint_raw = path.read_bytes()
    if args.stage == "finish":
        state = store.read(f"{root}/state.json")
        require(state["status"] == "RUNNING" and state["checkpoint"] == sha(checkpoint_raw),
                "Git checkpoint differs from local stage one")
    checkpoint = decode(checkpoint_raw)
    require(checkpoint["task_hash"] == sha(document(task)) and
            checkpoint["input_hashes"] == [sha(blob) for blob in inputs], "checkpoint lineage mismatch")
    if args.stage in ("finish", "reproduce"):
        write_bundle(args.directory / "bundle", task, checkpoint, inputs, refs, args.code)
    print(document({"stage": args.stage, "pid": os.getpid(), "checkpoint_sha256": sha(checkpoint_raw),
                    "task_sha256": checkpoint["task_hash"], "source_count": len(refs)}).decode(), end="")


if __name__ == "__main__":
    main()
