"""Reconstruct one frozen macro feature and audit data/sample eligibility."""
import argparse
import csv
import gzip
import io
import math
from bisect import bisect_right
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from .contracts import decode, document
from .evidence import bundle, sha
from .gitstore import Snapshot, git
from .m2a import BRANCH, DAY, HISTORY, forward, maturity, rules, table
from .pilot import PROJECT, V3, WEB, require
from .state import task_path

TASK = "v3-m2b-preregistration"
RUN = "m2b-prereg-01"
ALFRED = f"{HISTORY}/artifacts/data_audit/alfred_public_vintages.json.gz"
REVIEW = "7ecfee2dc972f6d3c905bdf9e3f3fde9c4e2b5bc"
TZ = ZoneInfo("America/New_York")


def stamp(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc)


def timestamp(day):
    return datetime.combine(day, time(), timezone.utc)


def next_ny_midnight(vintage):
    return datetime.combine(date.fromisoformat(vintage) + DAY, time(), TZ).astimezone(timezone.utc)


def series_trace(rows, days, strict):
    events = []
    for row in rows:
        observed = stamp(row["observation_time"]).date()
        public = next_ny_midnight(row["vintage_start"])
        receipt = row.get("collected_at")
        commit = row.get("system_committed_at")
        visible = row.get("operational_visible_at")
        if strict and not (receipt and commit and visible and receipt <= commit <= visible):
            continue
        eligible = max(public, stamp(visible)) if strict else public
        events.append((eligible, observed, public, row))
    events.sort(key=lambda v: (v[0], v[2], v[1], v[3]["revision"]))
    available = {}
    newest = None
    index = 0
    trace = []
    for day in days:
        cutoff = timestamp(day + DAY) + timedelta(minutes=15)
        while index < len(events) and events[index][0] <= cutoff:
            _, observed, public, row = events[index]
            require(observed <= public.date(), "public timestamp precedes the observation day")
            if observed not in available or public > available[observed][0]:
                available[observed] = (public, row)
            newest = observed if newest is None else max(newest, observed)
            index += 1
        lag = newest - 91 * DAY if newest else None
        age = (day - newest).days if newest else None
        missing = ("no_visible_version" if newest is None else "older_than_14_days" if age > 14
                   else "exact_91_day_lag_missing" if lag not in available else None)
        item = {"day": day.isoformat(), "cutoff": cutoff.isoformat(), "observation_age_days": age,
                "missing": missing, "latest": None, "lag": None, "x": None}
        for key, point in (("latest", newest), ("lag", lag)):
            if point in available:
                public, row = available[point]
                item[key] = {
                    "observed": point.isoformat(), "vintage": row["vintage_start"], "revision": row["revision"],
                    "conservative_public_utc": public.isoformat(),
                    "collected_utc": stamp(row["collected_at"]).isoformat() if row.get("collected_at") else None,
                    "committed_utc": stamp(row["system_committed_at"]).isoformat() if row.get("system_committed_at") else None,
                    "operational_visible_utc": stamp(row["operational_visible_at"]).isoformat() if row.get("operational_visible_at") else None,
                }
        if not missing:
            top, before = available[newest][1]["value"], available[lag][1]["value"]
            if not all(math.isfinite(value) and value > 0 for value in (top, before)):
                item["missing"] = "nonpositive_or_invalid"
            else:
                item["x"] = math.log(top / before)
        trace.append(item)
    return trace


def longest(items, available):
    best, streak = [], []
    for row in items:
        if (row["x"] is not None) == available:
            streak.append(row["day"])
            if len(streak) > len(best):
                best = streak.copy()
        else:
            streak = []
    return {"first": best[0] if best else None, "last": best[-1] if best else None, "days": len(best)}


def describe(items, btc, halvings):
    from .m2a import correlations
    available = [row for row in items if row["x"] is not None]
    by_cycle = Counter(bisect_right(halvings, item["day"]) for item in available)
    controls = ("drawdown", "time_risk", "underwater")
    shared = [row for row in available if all(btc[row["day"]][key] for key in controls)]
    diagnostics = {"n": len(shared), "correlations": {}, "rank": None, "condition": None}
    if len(shared) >= 4:
        x = np.array([row["x"] for row in shared])
        values = np.array([[float(btc[row["day"]][key]) for key in controls] for row in shared])
        design = np.column_stack((values, x))
        scale = design.std(axis=0)
        for index, key in enumerate(controls):
            y = values[:, index]
            if np.std(y) > 0 and np.std(x) > 0:
                diagnostics["correlations"][key] = correlations(x, y)
        z = (design[:, scale > 0] - design[:, scale > 0].mean(axis=0)) / scale[scale > 0]
        if z.shape[1]:
            diagnostics["rank"] = int(np.linalg.matrix_rank(z))
            cond = float(np.linalg.cond(z))
            diagnostics["condition"] = cond if math.isfinite(cond) else None
    return {
        "available_days": len(available), "unavailable_reasons": dict(Counter(row["missing"] for row in items if row["missing"])),
        "first": available[0]["day"] if available else None, "last": available[-1]["day"] if available else None,
        "available_days_by_cycle": {str(key): value for key, value in sorted(by_cycle.items())},
        "longest_continuous_available": longest(items, True), "longest_continuous_unavailable": longest(items, False),
        "sample_first_available": available[0] if available else None, "sample_last_available": available[-1] if available else None,
        "trace_sha256": sha(document(items)), "descriptive_collinearity": diagnostics,
    }


def run(output, code):
    store = Snapshot("origin", BRANCH)
    task = store.read(f"{task_path(PROJECT, TASK)}/task.json")
    require(task and task["author"] == "chatgpt-planning", "frozen Planning Task required")
    refs = []

    def read(path, scope, commit=V3):
        raw = store.raw(path, commit)
        refs.append({"ref": f"{WEB}{commit}/{path}", "sha256": sha(raw), "scope": scope})
        return raw

    frozen = decode(gzip.decompress(read(ALFRED, "原 ALFRED 公开版本冻结对象，含实际历史批导入元数据")))
    btc_raw = read(f"{HISTORY}/factors/BTC-REF.csv", "原冻结价格、回撤、时间相位及水下持续时间")
    settings = decode(read(f"{HISTORY}/artifacts/protocol.json", "原 365 日目标、折与各项验收门槛"))
    prev = decode(read("research_hub/inbox/crypto-v3-m2a-preregistration.review.v1.json", "第二轮独立裁决", REVIEW))
    previous_state = store.read(f"{task_path(PROJECT, 'v3-m2a-preregistration')}/state.json")
    require(prev["verdict"] == previous_state["status"] == "ACCEPTED", "prior audit not accepted")
    units = frozen["series"]["HH2027__WALCL"]
    require(all(row["unit"] == "USD million" and row["quality"] == "PASS" and not row["vintage_end"]
                and row["visibility"] == "ALFRED_DATE_ONLY_CONSERVATIVE" for row in units),
            "archive date-only/vintage schema changed")
    require(len({(row["observation_time"], row["vintage_start"]) for row in units}) == len(units),
            "conflicting WALCL observation/version")
    obs = sorted({stamp(row["observation_time"]).date() for row in units})
    require((str(obs[0]), str(obs[-1]), len(obs)) == ("2002-12-18", "2026-11-11", 1248),
            "frozen observation scope differs")
    manifest = {"sources": refs, "assets": ["BTC-REF", "WALCL"],
                "data_window": f"ALFRED observations {obs[0]} to {obs[-1]}; BTC cutoff {settings['cutoff']}",
                "visibility": "public-as-of 为保守公开可用性重构；strict-as-of 另要求实际接收及提交可见。"}
    versions = sorted({row["vintage_start"] for row in units})
    lags = [(next_ny_midnight(row["vintage_start"]) -
             timestamp(stamp(row["observation_time"]).date())).total_seconds() / 86400 for row in units]
    seen = {}
    revision_deltas = []
    for row in sorted(units, key=lambda v: (v["observation_time"], v["vintage_start"])):
        day, value = row["observation_time"], row["value"]
        if day in seen:
            revision_deltas.append(value - seen[day])
        seen[day] = value
    vintage_clock = {
        "source": frozen["source"], "source_freeze": frozen["limit"], "series": "WALCL", "unit": "USD million",
        "records": len(units), "weekly_observations": len(obs), "public_vintage_days": len(versions),
        "observed_first": str(obs[0]), "observed_last": str(obs[-1]), "vintage_first": versions[0],
        "vintage_last": versions[-1], "revision_rows_after_first_observed_version": len(units) - len(obs),
        "changed_value_revision_rows": sum(delta != 0 for delta in revision_deltas),
        "largest_abs_change_usd_millions": max(map(abs, revision_deltas), default=0),
        "exact_release_clock_known": False,
        "reconstructed_release_clock": "仅有日期，使用该 vintage 日期次日 00:00 America/New_York。",
        "archive_timestamp_difference_seconds": sorted({
            int((next_ny_midnight(row["vintage_start"]) - stamp(row["published_at"])).total_seconds())
            for row in units}),
        "archived_collection_times": sorted({stamp(row["collected_at"]).isoformat() for row in units}),
        "archived_operational_visible_times": sorted({stamp(row["operational_visible_at"]).isoformat() for row in units}),
        "publication_lag_days_all_revision_rows_min_p50_p90_max": np.quantile(lags, [0, .5, .9, 1]).tolist(),
        "transform": "ln(WALCL_w/WALCL_{w-91d})，两值须为同一时点可用的最新版本且正值；w 资料龄最多14日。",
    }

    btc = {row["utc_session"]: row for row in table(btc_raw)}
    days = [date.fromisoformat(day) for day in sorted(btc)]
    public = series_trace(units, days, False)
    strict = series_trace(units, days, True)
    public_days = [row["day"] for row in public if row["x"] is not None]
    strict_days = [row["day"] for row in strict if row["x"] is not None]
    require(public_days, "no public-as-of feature coverage")
    per_basis = maturity(btc_raw, settings, public_days, strict_days, candidate_label="walcl")
    trade_scope = {"public_asof": describe(public, btc, settings["halvings"]),
                   "strict_asof": describe(strict, btc, settings["halvings"]),
                   "economic_scope": "表内资产规模扩张／收缩；不测银行准备金、净流动性、全球流动性或因果冲击。"}
    effect = rules(settings)
    for key in ("candidate", "models", "comparisons_holm_family", "required_for_future_effect"):
        del effect[key]
    effect.update({
        "candidate": vintage_clock["transform"], "baselines": ["DD", "R2=DD+time_risk", "DD-duration"],
        "models": "原基线与相同 WALCL 13 周对数方向 X，R2 时钟保留1460日尺度，不与 MVRV 联用。",
        "comparisons_holm_family": [["R2+X", "R2"], ["R2+X", "DD-duration"],
                                    ["DD-duration+X", "DD-duration"], ["DD+X", "DD"]],
        "required_for_future_effect": ["R2+X/R2", "R2+X/DD-duration", "DD-duration+X/DD-duration"],
        "execution_order": "冻结窗口结构上限优先，其次分别核对公开重构与严格历史；任一必要门槛失败即保留阻塞。",
        "separate_visibility_tiers": True,
        "current_status": "BLOCKED_AT_FROZEN_SAMPLE_GATE",
    })
    metrics = {
        "walcl-vintage-clock": vintage_clock, "coverage-and-redundancy": trade_scope,
        "maturity-feasibility": {"windows": per_basis, "formal_effect_eligible": False, "no_return_fit": True},
        "freeze-effect-protocol": effect, "forward-and-stop": {
            **forward(), "next_direction": "停止原 365 日正式效果路径。调整期限、候选或策略需要新目标与授权。",
        },
    }
    details = [
        "ALFRED 的日级 vintage 可保守重构公开可用性。快照中实际接收只支持相应批次写入后的可见性。",
        "13 周变化只刻画 WALCL 资产负债表的方向。现有结果不估计因果效应及收益增量。",
        "本轮只做时钟、覆盖、描述相关和成熟数量计算。冻窗上限不足时停止正式收益检验。",
        "逐日版本选择、缺数及截止均可通过固定源码与原输入复算，独立前瞻的接收、预测和成熟标签仍为 0。",
    ]
    command = f"python -B -m research_hub.m2b <empty-output-dir> --code {code}"
    payload = {**{key: task[key] for key in ("protocol_version", "project_id", "task_id", "task_version")},
               "code_commit": code, "run_id": RUN, "data_manifest": manifest,
               "experiment_results": [
                   {"experiment_id": exp["experiment_id"], "outcome": "完成可执行性审计或协议冻结",
                    "metrics": metrics[exp["experiment_id"]]} for exp in task["experiments"]],
               "baseline_results": ["沿用原 DD、R2 与 DD-duration，按最长窗列成熟数及分离数，原 R2 历史效果未通过。"],
               "failed_experiments": ["冻结滚动折上限低于12。正式365日效果实验因样本门槛受阻，未启动。"],
               "robustness_results": ["公开版本重构与本地接收提交分别计算，保留精确91日配对及14日新鲜度限制。"],
               "limitations": details, "evidence_refs": [ref["ref"] for ref in refs], "reproduction_command": command}
    rows = io.StringIO(newline="")
    wr = csv.writer(rows, lineterminator="\n")
    wr.writerow(("scope", "fold", "complete", "train_mature", "test_mature", "scorable",
                 "separated", "eligible_folds", "frozen_fold_cap", "dense_no_fold_cap"))
    for name, result in per_basis.items():
        wr.writerow((name, "all", result["eligible_complete_cycles"], "", "", result["scorable_origins"],
                     result["separated"], result["eligible_folds"], result["fold_calendar_cap"], result["dense_calendar_cap_no_folds"]))
        for fold in result["folds"]:
            wr.writerow((name, fold["start"], fold["complete"], fold["train_mature"], fold["test_mature"],
                         fold["scorable"], fold["separated"], fold["qualifies"], "", ""))
    block = per_basis["archive-common"]
    files = {"README.md": (
                 "# M2b 单一 WALCL 宏观方向审计\n\n"
                 f"冻结归档包含 {len(obs)} 周和 {len(units)} 条版本记录。保守公开重构可用 {len(public_days)} 天，"
                 f"有本地接收和提交可见证据的严格口径可用 {len(strict_days)} 天。公开共同滚动窗可评分 "
                 f"{block['scorable_origins']} 个原点，{block['separated']} 个分离标签，原门槛为 12。\n\n"
                 "[任务](protocol.json) · [结果与冻结协议](results.json) · [逐折计数](evidence.csv) · "
                 "[来源](data_manifest.json) · [复算](reproduction.md) · [局限](limitations.md) · [账本](research_ledger.md)\n"
             ).encode(),
             "results.json": document(payload), "protocol.json": document(task), "evidence.csv": rows.getvalue().encode(),
             "data_manifest.json": document(manifest),
             "reproduction.md": (
                 f"# 复算\n\n签出 {code}，准备 Python、NumPy、jsonschema 与 IANA 时区数据。\n\n    {command}\n\n"
                 "在指定目录生成 bundle 及包外 asof-trace.json。逐日公开与严格 trace 的摘要记录在 results.json。"
                 "使用冻结 Git blob；不调用数据供应商接口。"
             ).encode(),
             "limitations.md": ("# 局限\n\n" + "".join(f"- {line}\n" for line in details)).encode(),
             "research_ledger.md": (
                 "# 研究账本\n\n版本 m2b-prereg-01 / v1，依赖 M2a 预注册审计 ACCEPTED。"
                 "已完成唯一 WALCL 13 周方向的版本审计、覆盖/共线性、成熟计数和两类协议冻结。"
                 "正式 365 日效果检验在样本门槛停止，移交 Planning 独立审阅。"
             ).encode()}
    sealed, _ = bundle(task, files, seal=True)
    output.mkdir(parents=True, exist_ok=False)
    (output / "asof-trace.json").write_bytes(document({"public_asof": public, "strict_asof": strict}))
    (output / "bundle").mkdir()
    for name, raw in sealed.items():
        (output / "bundle" / name).write_bytes(raw)
    print(document({"public_days": len(public_days), "strict_days": len(strict_days),
                    "folds": per_basis["archive-common"], "strict": per_basis["strict-common"]}).decode(), end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--code", required=True)
    args = parser.parse_args()
    require(args.code == git("rev-parse", "HEAD").decode().strip(), "use pinned audit code checkout")
    run(args.directory, args.code)


if __name__ == "__main__":
    main()
