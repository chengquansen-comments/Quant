"""Quant BTC v4.0 M0. Read-only evidence and Factor Hub coverage audit."""
import argparse
import csv
import hashlib
import io
import json
import re
import statistics
import subprocess
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from html import unescape
from pathlib import Path

import duckdb

from .contracts import document
from .evidence import bundle
from .gitstore import Snapshot
from .state import task_path

BRANCH = "research/quant-research-hub-v1"
PROJECT = "crypto-cycle-surface"
TASK = "v4-m0-evidence-and-design"
RUN = "multiscale-v4-m0-01"
MW = "2026-12-10T00:15:00+00:00"
LIMIT = int(datetime.fromisoformat(MW).timestamp() * 1000)
MINUTES15 = 900_000
GITHUB = "https://github.com/chengquansen-comments/Quant/blob/"
V3 = "2a195c634d5675f2c3118ef23464d6354fe0f03c"
COWEN = "684ef04b0603795e9346810d1030267bbb66d239"
REVIEW = "f07320eb63a82b58801ead403ca13411ee0e2157"
RECENT = "aef672b602cc3787eba61cdb295865670e6a4f9e"
HISTORY = "data/local/market_research/crypto_position_trend_surface"
CURRENT = f"{HISTORY}/v3.0-cycle-risk-recovery"
TRANSFER = "research_hub/projects/crypto-cycle-surface/research"
AW = "data/local/market_research/classic_all_weather"
OLD_INPUTS = f"{AW}/risk-parity-v2_1_0/history_inputs"
NEW_INPUTS = f"{AW}/risk-parity-v4_0_0/inputs"
MACRO = {
    "fred": ("DGS2", "DGS10", "DTWEXBGS", "NFCI", "BAMLH0A0HYM2", "DCOILWTICO"),
    "honghao2027_alfred": ("HH2027__DGS10", "HH2027__DTWEXBGS", "HH2027__WALCL",
                           "HH2027__M2SL", "HH2027__BAMLH0A0HYM2", "HH2027__IPG3344S"),
    "honghao2027_ecb_assets": ("HH2027__EUROSYSTEM_ASSETS",),
    "honghao2027_boj_bs01": ("HH2027__BOJ_TOTAL_ASSETS",),
    "honghao2027_pbc_assets": ("HH2027__PBOC_TOTAL_ASSETS",),
    "cboe": ("VIX",),
}
MISSING = {
    "A": ("INDPRO", "UNRATE/PAYEMS", "美国PMI/ISM", "PCE首发档", "TGA和RRP同版本", "政策预期时间带", "跨技术世代同期资本开支"),
    "B": ("完整链上风险首版", "热力资本/盈利供给可核版本", "逐点社会情绪/投机热度档案"),
    "C": ("巨鲸综合分数及权重", "未平仓量与清算首版", "可追溯历史主动买卖/订单簿深度", "同意口径的市场广度版本"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stamp(x):
    return datetime.fromtimestamp(x / 1000, timezone.utc).isoformat() if x is not None else None


def earlier(xs):
    return min(xs, default=None)


def git_bytes(commit, path):
    return subprocess.check_output(["git", "show", f"{commit}:{path}"])


class Inputs:
    def __init__(self, repo):
        self.repo = repo
        self.local = {}
        self.pinned = {}

    def read(self, rel):
        raw = (self.repo / rel).read_bytes()
        checksum = sha(raw)
        if self.local.setdefault(rel, checksum) != checksum:
            raise ValueError(f"local source changed while being audited: {rel}")
        return raw

    def fixed(self, commit, path, scope):
        raw = git_bytes(commit, path)
        ref = f"{GITHUB}{commit}/{path}"
        self.pinned[ref] = {"ref": ref, "sha256": sha(raw), "scope": scope}
        return raw


def asof_obs(rows, receipt):
    good = [r for r in rows if r["value"] is not None and r["quality"] == "PASS"]
    obs = sorted({r["observation_time"] for r in good})
    vintage = [r for r in good if r["visibility"] == "ALFRED_DATE_ONLY_CONSERVATIVE" and
               r["vintage_start"] and r["published_at"] and r["observation_time"] <= r["published_at"] <= LIMIT]
    collected = [r["collected_at"] for r in good if r["collected_at"] is not None]
    joined = [max(r["available_at"], r["collected_at"], receipt[r["raw_ref"]]) for r in good
              if r["raw_ref"] in receipt and r["available_at"] and r["collected_at"]]
    joined = [x for x in joined if x <= LIMIT]
    return {
        "rows": len(rows), "valid_rows": len(good), "unique_observations": len(obs),
        "first_observation": stamp(earlier(obs)), "last_observation": stamp(max(obs, default=None)),
        "public_version_rows_by_cutoff": len(vintage),
        "distinct_public_vintage_dates": len({r["vintage_start"] for r in vintage}),
        "first_public_proxy_utc": stamp(earlier(r["published_at"] for r in vintage)),
        "first_local_collection_utc": stamp(earlier(collected)),
        "receipt_joined_rows_by_cutoff": len(joined),
        "first_commit_gated_utc": stamp(earlier(joined)),
        "source_visibility": sorted({r["visibility"] for r in rows if r["visibility"]}),
        "row_sha256": sha(document(rows)),
    }


def catalog(inputs):
    dc_rel = "data/local/data_center"
    dc = inputs.repo / dc_rel
    manifest_path = f"{dc_rel}/normalized/manifest.json"
    m = json.loads(inputs.read(manifest_path))
    receipt = json.loads(inputs.read(f"{dc_rel}/checkpoints/honghao2027/committed.json"))
    control = f"{dc_rel}/control.json"
    inputs.read(control)
    stop = f"{dc_rel}/checkpoints/scheduler_stop.json"
    if (inputs.repo / stop).is_file():
        inputs.read(stop)
    con = duckdb.connect(":memory:")
    with con as db:
        for name in ("observations", "bars"):
            db.read_parquet([str(dc / x) for x in m["files"][name]]).create_view(name)
        series = [series for names in MACRO.values() for series in names]
        data = db.execute("""
          select source,series,observation_time,value,quality,vintage_start,published_at,
                 collected_at,available_at,visibility,version,revision,raw_ref,instrument_id
          from observations
          where observation_time <= ? and collected_at <= ?
            and (series in (select unnest(?)) or
                 (source='binance' and instrument_id='binance:usdm:BTCUSDT'
                  and series in ('funding_rate','funding_mark_price')))
          order by source,series,observation_time,collected_at,revision,raw_ref
        """, [LIMIT, LIMIT, series])
        columns = [d[0] for d in data.description]
        groups = defaultdict(list)
        for row in data.fetchall():
            item = dict(zip(columns, row, strict=True))
            groups[row[:2]].append(item)
        inventory = []
        for source, names in MACRO.items():
            for series in names:
                inventory.append({"line": "A", "source": source, "series": series,
                                  **asof_obs(groups[source, series], receipt)})
        fund = {}
        for series in ("funding_rate", "funding_mark_price"):
            rows = groups["binance", series]
            recorded = {r["observation_time"] for r in rows if r["value"] is not None and r["quality"] == "PASS"
                        and r["collected_at"] and r["available_at"] and
                        r["observation_time"] <= r["collected_at"] and
                        max(r["available_at"], r["collected_at"]) <= r["observation_time"] + MINUTES15}
            fund[series] = {**asof_obs(rows, receipt), "clock_proximity_observations": len(recorded),
                            "clock_proximity_days": len({stamp(x)[:10] for x in recorded})}
            inventory.append({"line": "C", "source": "binance", "series": series, **fund[series]})
        data = db.execute("""
          select source,market,symbol,session,close_time,collected_at,available_at,quality,revision,
                 close > 0 as close_ok, quote_volume > 0 as quote_volume_ok, volume > 0 as volume_ok
          from bars where interval='1d' and close_time <= ? and collected_at <= ?
            and ((source='binance' and symbol='BTCUSDT' and market in ('spot','mark')) or
                 (source='alpaca' and symbol in ('SPY','QQQ','GLD','TLT','DBC','UUP') and market='us_equity'))
          order by source,market,symbol,session,collected_at,revision
        """, [LIMIT, LIMIT]).fetchall()
    groups_bar = defaultdict(list)
    for row in data:
        groups_bar[row[:3]].append(row)
    bars = {}
    for (source, market, symbol), rows in sorted(groups_bar.items()):
        quality = [r for r in rows if r[7] == "PASS" and r[9]]
        dates = sorted({str(r[3]) for r in quality})
        on_time = {str(r[3]) for r in quality if r[5] and r[6] and r[4] <= r[5] and
                   max(r[5], r[6]) <= r[4] + MINUTES15}
        item = {
            "source": source, "market": market, "symbol": symbol, "rows": len(rows),
            "passing_dates": len(dates), "first": dates[0] if dates else None, "last": dates[-1] if dates else None,
            "clock_proximity_days": len(on_time), "quote_volume_days": len({str(r[3]) for r in quality if r[10]}),
            "native_volume_days": len({str(r[3]) for r in quality if r[11]}),
            "row_metadata_sha256": sha(document(rows)),
        }
        bars[f"{market}/{symbol}"] = item

    definition = inputs.read("internal/quant/factorhub/catalog.go").decode("utf-8")
    factors = sorted(set(re.findall(r'\bdef\("([a-z0-9_.-]+)"', definition)))
    selected_factors = [x for x in factors if re.search("drawdown|vol|funding|volume|spread|flow|trend|liquidity", x)]
    inputs.read(manifest_path)
    return {
        "snapshot": {"generation": m["generation"], "manifest_sha256": inputs.local[manifest_path],
                     "counts": m["counts"], "stop_marker_present": stop in inputs.local, "read_cutoff_utc": MW},
        "factor_catalog_seed_definition_count": len(factors), "relevant_seed_ids": selected_factors,
        "inventory": inventory, "bars": bars, "funding": fund,
    }


def nber(inputs, oldest_btc):
    raw = inputs.read(f"{OLD_INPUTS}/nber_cycles.html")
    manifest = json.loads(inputs.read(f"{OLD_INPUTS}/manifest.json"))
    if sha(raw) != manifest["files"]["nber_cycles.html"]["sha256"]:
        raise ValueError("NBER snapshot differs from its archived manifest")
    chronological = []
    for row in re.findall(r"<tr\b.*?</tr>", raw.decode(), re.I | re.S):
        cells = [unescape(re.sub(r"<[^>]+>", "", cell)).strip()
                 for cell in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.I | re.S)]
        pair = [re.match(r"([A-Za-z]+ [0-9]{4})", cell) for cell in cells[:2]]
        if len(pair) == 2 and all(pair):
            peak, trough = [datetime.strptime(x[1], "%B %Y").date() for x in pair]
            if peak.year >= 1945:
                chronological.append((peak, trough))
    chronological.sort()
    if len(chronological) < 8:
        raise ValueError("too few NBER rows parsed")
    troughs = [end for _, end in chronological]
    months = [(b.year - a.year) * 12 + b.month - a.month for a, b in zip(troughs, troughs[1:])]
    return {
        "post_1945_recessions": [{"peak": a.isoformat()[:7], "trough": b.isoformat()[:7]} for a, b in chronological],
        "trough_to_trough_months": months, "complete_trough_to_trough_intervals": len(months),
        "min_median_max_months": [min(months), statistics.median(months), max(months)],
        "complete_since_1990": sum(a.year >= 1990 for a in troughs[:-1]),
        "recessions_in_btc_reference_window": sum(a >= oldest_btc for a, _ in chronological),
        "complete_trough_cycles_in_btc_reference_window": sum(a >= oldest_btc for a in troughs[:-1]),
        "label_use": "仅事后评价；发布滞后表需下一阶段独立归档，不能回填成交易输入。",
    }


def check_older(inputs):
    names = ((f"{NEW_INPUTS}/gdp_vintage.json", "GDP先发", "gdp"), (f"{OLD_INPUTS}/CPIAUCNS_initial.json", "CPI初版", "cpi"),
             (f"{AW}/risk-parity-v5_0_0/fred_dff.csv", "DFF政策利率", "dff"))
    details = {}
    for path, name, key in names:
        raw = inputs.read(path)
        if key == "gdp":
            rows = json.loads(raw)["observations"]
        elif key == "cpi":
            rows = [row for payload in json.loads(raw) for row in payload["response"]["observations"]]
        else:
            rows = list(csv.DictReader(io.StringIO(raw.decode())))
        dates = [row.get("date", row.get("observation_date")) for row in rows]
        details[name] = {"path": path, "sha256": sha(raw), "rows": len(rows), "first": min(dates), "last": max(dates),
                         "dates_with_vintage_record": len({row["date"] for row in rows if row.get("realtime_start")}),
                         "historical_receipts_verified": 0}
    return details


def long_market_archives(inputs):
    source = json.loads(inputs.read(f"{NEW_INPUTS}/manifest.json"))
    coverage = {}
    for asset in ("SPY", "GLD", "TLT", "DBC"):
        name = f"{asset}.json"
        raw = inputs.read(f"{NEW_INPUTS}/{name}")
        expected = source["files"][name]
        if (len(raw), sha(raw)) != (expected["bytes"], expected["sha256"]):
            raise ValueError(f"cross-asset archived bytes differ: {asset}")
        dates = json.loads(raw)["chart"]["result"][0]["timestamp"]
        coverage[asset] = {"first": stamp(dates[0] * 1000)[:10], "last": stamp(dates[-1] * 1000)[:10],
                           "price_timestamps": len(dates), "sha256": sha(raw),
                           "status": "archive-only coverage; adjustment and precise release subject to M1 audit"}
    return coverage


def ancestors(inputs):
    frozen = {}
    for day in ("1205", "1207", "1208"):
        raw = inputs.fixed(COWEN, f"docs/research/cowen/cowen{day}.md", "Cowen 原文")
        prose = raw.decode("utf-8-sig")
        frozen[day] = {"sha256": sha(raw), "bytes": len(raw), "lines": len(prose.splitlines())}
    readings = (
        (V3, f"{HISTORY}/v2.0-m012-20261210/results.json", "v2 冻结检验"),
        (V3, f"{CURRENT}/artifacts/protocol.json", "v3 原限制"),
        (V3, f"{CURRENT}/data_manifest.json", "v3 链上原始证据"),
        (REVIEW, "research_hub/inbox/crypto-v3-m2b-preregistration.review.v1.json", "M2b 独立裁决"),
        (RECENT, f"{TRANSFER}/sample-support-v1/results.json", "样本及深跌敏感性"),
        (RECENT, f"{TRANSFER}/risk-lens-transfer-v1/results.json", "30 日风险转移复核"),
        (V3, f"{CURRENT}/artifacts/btc_prices.json", "冻结 BTC 日档案"),
    )
    old, original, v3_manifest, review, support, transfer, prices = [
        json.loads(inputs.fixed(*file)) for file in readings
    ]
    if review["next_task"] is not None:
        raise ValueError("the v3 M2b stop boundary differs")
    v2_comparisons = [r for m in old["models"] for r in m["comparisons"]]
    v2_thr = 0.05
    shortlist = [r for r in old["screen"] if r["holdout"]["adjusted_p"] is not None and
                 r["holdout"]["adjusted_p"] <= v2_thr]
    old_counts = (len(old["screen"]), len(shortlist), sum(r["model"] == "M4" for r in v2_comparisons))
    if old_counts != (162, 0, 18):
        raise ValueError("v2 historical counts differ")
    m2b_path = f"research_hub/projects/{PROJECT}/tasks/v3-m2b-preregistration/runs/m2b-prereg-01/results.json"
    m2b = json.loads(inputs.fixed("3f1629f2e1d26e029f8fdae9a8304fbc6219c605", m2b_path, "M2b冻结可见性与成熟结果"))
    m2b_runs = {item["experiment_id"]: item["metrics"] for item in m2b["experiment_results"]}
    m2b_walcl = m2b_runs["coverage-and-redundancy"]
    walcl = {"public_asof_days": m2b_walcl["public_asof"]["available_days"],
             "strict_asof_days": m2b_walcl["strict_asof"]["available_days"],
             "strict_mature_scorable_origins": m2b_runs["maturity-feasibility"]["windows"]["strict-common"]["scorable_origins"]}
    if list(walcl.values()) != [5618, 10, 0]:
        raise ValueError("WALCL prior visibility audit differs")
    inputs.fixed(V3, f"{CURRENT}/research_ledger.md", "v3 配置与下行负面证据")
    halving = original["halvings"]
    cycle_sizes = {}
    for scope, marks in prices.items():
        dates = sorted(marks)
        cycle_sizes[scope] = {
            "first": dates[0], "last": dates[-1], "observations": len(dates),
            "complete_halving_date_intervals": [{"start": left, "end_exclusive": right,
                "observations": sum(left <= d < right for d in dates)}
                for left, right in zip(halving, halving[1:]) if dates[0] <= left and dates[-1] >= right],
            "calendar_gaps": (date.fromisoformat(dates[-1]) - date.fromisoformat(dates[0])).days + 1 - len(dates),
        }
    spot = next(x for x in support["horizons"] if x["scope"] == "c-spot" and x["horizon_days"] == 30)
    deep = next(x for x in spot["threshold_sides"] if x["threshold"] == 0.6 and x["side"] == "ge")
    long = next(x for x in support["horizons"] if x["scope"] == "a-reference" and x["horizon_days"] == 365)
    risk = {scope: {r["baseline"]: r["relative_improvement"] for r in rows} for scope, rows in transfer["scopes"].items()}
    if not all(x < 0 for series in risk.values() for x in series.values()):
        raise ValueError("published risk-transfer findings differ")
    if (long["separated_labels"], long["min_separated_from_frozen_family"]) != (8, 12):
        raise ValueError("365 day gate no longer matches frozen original")
    return {"cowen": frozen, "v2_single_and_interaction_counts": list(old_counts), "v2_Holm_alpha": v2_thr,
            "v2_interaction_pass": sum(r["gate"]["passed"] for r in v2_comparisons if r["model"] == "M4"),
            "v3_365_stopped": True, "v3_365_separated_vs_required": [8, 12], "btc_halving_spans": cycle_sizes,
            "walcl_m2b": walcl, "mvrv_strict_rows": v3_manifest["chain"]["point_in_time_rows_proven"],
            "mvrv_completion_scope": v3_manifest["chain"]["completion_audit"],
            "archived_risk_transfer": risk, "deep_drawdown_60pct": deep, "spot_complete_folds_30d": spot["eligible_complete_folds"],
            "independent_forward_samples": 0}

def write_pack(output, task, code_commit, inputs, prior, scan, macro, archived):
    project_scope = f"2026-12-09 UTC BTC 冻结日线；本地 Factor Hub 证据截止 {MW}。"
    manifest = {"sources": list(inputs.pinned.values()), "data_window": project_scope,
                "assets": ["BTC-REF", "BTCUSDT", "US macro", "SPY", "QQQ", "GLD", "TLT", "DBC", "UUP"],
                "visibility": "M0。public-as-of、接收提交时点、archive-only 分列，independent-forward=0。"}
    long_markets = long_market_archives(inputs)
    grade = {
        "public-as-of": "只认可已核发布/版本日期语义的重构，用实际决策截止连接；同日精确时点未知。",
        "strict-as-of": "要有当时实际接收、可用和规范化提交凭证；目录聚合或原始记录近钟只见证接收线索。",
        "archive-only": "最新/归档行情、链上及版本不全的宏观仅作描述或已见历史诊断。",
        "independent-forward": "M0未采集、未预测、未评分，样本0。",
    }
    horizons = {"A": "月/季状态、整经济周期事件复核；BTC样本留作错位描述。",
                "B": "日线状态变化、整BTC周期留一及风险重置事件；不重启365日收益。",
                "C": "7/30/90日候选、先冻结主期限，以事件和验证折判断支持。",
                "D/E": "A/B/C 独立成立之后才登记模型交互或两类资金配置。"}
    metrics = {
        "source-and-prior": prior,
        "a-macro-inventory": {"macro_series": [row for row in scan["inventory"] if row["line"] == "A"],
                              "nber": macro, "archived_launch_sources": archived, "catalog": scan["snapshot"],
                              "long_market_archives": long_markets,
                              "unverified_candidates": list(MISSING["A"])},
        "b-btc-identifiability": {"halving_spans": prior["btc_halving_spans"], "mvrv_strict_rows": prior["mvrv_strict_rows"],
                                 "states": "回撤和水下可描述；减半是先验；链上/社会复合时点缺失。",
                                 "unverified_candidates": list(MISSING["B"])},
        "c-market-evidence": {"bars": scan["bars"], "funding_receipt": scan["funding"], "deep": prior["deep_drawdown_60pct"],
                              "archived_trend": prior["archived_risk_transfer"], "unverified_candidates": list(MISSING["C"])},
        "design-and-gates": {"status": "M0_AUDIT_AND_DESIGN_ONLY", "stages": horizons, "grades": grade,
                             "coverage": {"seed_factor_definitions": scan["factor_catalog_seed_definition_count"],
                                          "related_seed_ids": scan["relevant_seed_ids"]},
                             "local_source_sha256": inputs.local,
                             "research_gates": {"A": "长档案机制可描述，BTC 同窗可比较经济周期不足。",
                                                "B": "冻结价格和减半可进行描述性重置对照；完整链上和社会候选阻塞。",
                                                "C": "量、资金费时点另行核验；当前保持描述性与预注册，正式效果不启动。",
                                                "D/E": "WAIT_FOR_A_B_C", "forward": "USER_AUTH_REQUIRED"}},
    }
    limitations = [
        "原 365 日路径结案。较短期限仅适用既定任务与独立批准的主标签。",
        "相同 BTC 市场的现货和参考档案不增加独立样本。NBER 回顾标签及事后确认周期仅供评价。",
        "MVRV/WALCL 无正式预测增量。批量回填、公布代理、近钟接收不等价；没有逐日原始收据核验的变量保持降级。",
        "原趋势各强基线负增量，深跌样本集中。八年、AI 延长周期及私有鲸鱼档位尚不能被当前材料正式检验。",
        "M0 不生产新的效果统计、时点回测、交易执行与前瞻收据。",
    ]
    command = f"python -B -m research_hub.v4_m0 H:/Quant <empty-output-dir> --code {code_commit}"
    report = {
        **{key: task[key] for key in ("protocol_version", "project_id", "task_id", "task_version")},
        "run_id": RUN, "code_commit": code_commit, "data_manifest": manifest,
        "experiment_results": [{"experiment_id": row["experiment_id"], "outcome": "M0 数据审计或方案设计完成",
                                "metrics": metrics[row["experiment_id"]]} for row in task["experiments"]],
        "baseline_results": [
            "A 固定8年仅安慰剂，并列单轴；B 原回撤/SMA/减半/水下；C 原 Vol30/Down30/EWMA 与趋势负面。",
            "365日原效果路径受8<12约束继续停止。后续预测结论及仓位验证暂未启动。",
        ],
        "failed_experiments": [
            "v2 单因子及交互未通过；v3 MVRV/WALCL 缺正式预测增量；旧30日价格趋势两档案在强基线下为负。",
            "v3 等预算配置及固定资本各自未通过，深跌样本集中、前瞻为0。",
        ],
        "robustness_results": ["保留原20/40/60%回撤两侧、去最大事件/折与跨周期方法；本轮仅复核已见证据。"],
        "limitations": limitations, "evidence_refs": [x["ref"] for x in manifest["sources"]],
        "reproduction_command": command,
    }
    csvout = io.StringIO(newline="")
    fields = ("line", "source", "series", "rows", "valid_rows", "unique_observations", "first_observation",
              "last_observation", "public_version_rows_by_cutoff", "distinct_public_vintage_dates",
              "first_public_proxy_utc", "first_local_collection_utc", "receipt_joined_rows_by_cutoff",
              "first_commit_gated_utc", "clock_proximity_days", "quote_volume_days", "row_sha256")
    writer = csv.DictWriter(csvout, fields, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    writer.writerows(scan["inventory"])
    for name, row in scan["bars"].items():
        writer.writerow({"line": "C" if row["source"] == "binance" else "A", "series": name,
                         "unique_observations": row["passing_dates"], "first_observation": row["first"],
                         "last_observation": row["last"], "row_sha256": row["row_metadata_sha256"], **row})
    nber_cover = macro["min_median_max_months"]
    bars = scan["bars"]["spot/BTCUSDT"]
    fund = scan["funding"]["funding_rate"]
    readme = f"""# BTC 多尺度周期与动态配置 · v4.0 M0

任务 {TASK}/v1，运行 {RUN}，研究标识 crypto-multiscale-cycle@4.0.0。用户直接授权本轮证据与数据审计。M1–M3 方案提交给原 ChatGPT Planning 对话独立验收。

| 工作线 | M0 结果 | 研究边界 |
| --- | --- | --- |
| A 宏观环境 | NBER 事后档案完整美国周期 {macro['complete_trough_to_trough_intervals']} 段，谷到谷最短／中位／最长 {nber_cover[0]}／{nber_cover[1]:g}／{nber_cover[2]} 个月。BTC 参考价同窗 {macro['recessions_in_btc_reference_window']} 次完整衰退、{macro['complete_trough_cycles_in_btc_reference_window']} 段完整谷到谷。 | 约八年仅作固定日历对照。M1 优先核对版本、时点与有效宏观周期。 |
| B 内生重置 | BTC 参考价档案 {len(prior['btc_halving_spans']['BTC-REF']['complete_halving_date_intervals'])} 段完整减半区间，现货 {len(prior['btc_halving_spans']['BTCUSDT']['complete_halving_date_intervals'])} 段。MVRV 严格实际样本 0。 | 先做价格状态与事件描述；链上和社会风险只按证据级别准入。 |
| C 出清/修复 | Data Center BTCUSDT 现货报价成交额 {bars['quote_volume_days']} 日，有截点邻近接收 {bars['clock_proximity_days']} 日。BTC 资金费 {fund['unique_observations']} 个观察时点，{fund['clock_proximity_observations']} 个临近结算接收时点。 | 邻近接收仅作审计候选。深跌线 14 个分离标签，最大段剔除后 5 个。 |
| D/E 组合与配置 | 等预算动态定投与存量再配保留为独立目标。 | 等待 A/B/C 独立证据。无新回测和独立前瞻样本。 |

原 365 日路径 8/12 且已结案。M2b 的 WALCL 公共重构 5,618 日、严格口径 10 日、成熟原点 0。MVRV、WALCL 均未形成正式效果增量，原 30 日趋势跨行情档案、三类波动率基线分别保留负面结论。

已冻结的跨资产长档案中，SPY 起于 {long_markets['SPY']['first']}，TLT 起于 {long_markets['TLT']['first']}，GLD 起于 {long_markets['GLD']['first']}，DBC 起于 {long_markets['DBC']['first']}。用于长跨资产历史覆盖说明，收益口径和历史可见性须另审。Cowen 的四年内生重置、宏观跨周期、AI 延长及资金配置为待验证机制。

[冻结任务](protocol.json) · [结构化结果](results.json) · [覆盖 CSV](evidence.csv) · [输入清单](data_manifest.json) · [复算](reproduction.md) · [局限](limitations.md) · [原文锚点、方案和门槛](research_ledger.md)
"""
    reproduction = f"""# 复算

从研究分支签出代码 {code_commit} 后准备 Python、DuckDB 和 Research Hub 依赖。只读使用已有 H:/Quant Data Center 及历史归档，在新的输出路径运行。

    {command}

同一 manifest generation 和本地归档字节是重现前提。报告不携带本机原始数据库。若档案被更新，先按 results.json 所记的本地输入摘要核对，差异即说明是新盘点。公开证据用固定 Git blob 复核。应比对本次 input_hash、output_hash、CSV 和各输入 SHA-256。

CSV 的 public_version_rows_by_cutoff 表示保守日期版本有证据，不承诺每个原点通过新 schema；receipt_joined_rows_by_cutoff 是按现有批次收据匹配的档案行，不能当作那么多真实独立接收。clock_proximity_days 的窗口为15分钟，需核查原始接收证明才可升级。
"""
    design = (Path(__file__).parent / "v4_m0_design.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    files = {"README.md": readme.encode(), "protocol.json": document(task), "results.json": document(report),
             "evidence.csv": csvout.getvalue().encode(), "data_manifest.json": document(manifest),
             "reproduction.md": reproduction.encode(),
             "limitations.md": ("# 局限\n\n" + "".join(f"- {v}\n" for v in limitations)).encode(),
             "research_ledger.md": design.encode()}
    sealed, _ = bundle(task, files, seal=True)
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in sealed.items():
        (output / name).write_bytes(raw)
    print(document({"nber": macro["min_median_max_months"], "nber_count": macro["complete_trough_to_trough_intervals"],
                    "btc": prior["btc_halving_spans"], "bars": bars, "funding": fund,
                    "legacy": archived}).decode(), end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("quant_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--code", required=True)
    args = parser.parse_args()
    if subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip() != args.code:
        raise ValueError("check out the recorded audit code")
    store = Snapshot("origin", BRANCH)
    task = store.read(f"{task_path(PROJECT, TASK)}/task.json")
    if not task or task["objective_version"] != "v4.0":
        raise ValueError("frozen M0 task missing")
    inputs = Inputs(args.quant_root)
    for url in task["source_refs"]:
        commit, path = url.removeprefix(GITHUB).split("/", 1)
        inputs.fixed(commit, path, "固定前置研究与原文")
    inputs.fixed(args.code, "research_hub/v4_m0_design.md", "v4 候选设计与原文锚点")
    prior = ancestors(inputs)
    scan = catalog(inputs)
    macro = nber(inputs, date.fromisoformat(prior["btc_halving_spans"]["BTC-REF"]["first"]))
    archives = check_older(inputs)
    write_pack(args.output, task, args.code, inputs, prior, scan, macro, archives)


if __name__ == "__main__":
    main()
