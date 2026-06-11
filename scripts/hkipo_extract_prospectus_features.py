#!/usr/bin/env python3
"""Build a prospectus feature backfill table from cached HKEX documents.

The script intentionally keeps weakly parsed prospectus fields blank instead of
inventing values. It provides a reproducible table for fields that are already
structured in event data / allotment ladders, plus source file references and
derived feature candidates for model experiments.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any


SAMPLE_CODES = {"02589", "09606", "01333", "06831", "02565"}

BASE_FIELDS = [
    "stock_code",
    "name",
    "name_zh",
    "industry",
    "listing_date",
    "prospectus_path",
    "prospectus_url",
    "allotment_result_path",
    "allotment_result_url",
    "offer_price_hkd",
    "board_lot_size",
    "offer_size_hkd",
    "market_cap_hkd",
    "offer_to_market_cap_pct",
    "public_offer_pct",
    "estimated_final_public_offer_pct",
    "estimated_final_public_offer_hkd",
    "public_subscription_multiple",
    "one_lot_success_rate",
    "actual_day1_return_pct",
    "cornerstone_pct",
    "old_share_pct",
    "price_to_sales",
    "price_to_earnings",
    "revenue_growth",
    "gross_margin",
    "net_margin",
    "operating_cash_flow_margin",
    "scarcity_score",
    "float_pressure",
    "scarcity_adjusted_float",
    "old_share_pressure",
    "use_of_proceeds_growth_pct",
    "quality_x_demand",
    "sample_label",
    "confidence",
    "notes",
]

PENDING_PROSPECTUS_FIELDS = [
    "cornerstone_pct",
    "old_share_pct",
    "price_to_sales",
    "price_to_earnings",
    "revenue_growth",
    "gross_margin",
    "net_margin",
    "operating_cash_flow_margin",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", default="data/hkipo_recent_events.json")
    parser.add_argument("--manifest", default="data/hkipo/hkex_documents_manifest.json")
    parser.add_argument("--allocation-ladders", default="data/hkipo/allocation_ladder_results.tsv")
    parser.add_argument("--output", default="data/hkipo/prospectus_feature_backfill.tsv")
    parser.add_argument("--report", default="data/hkipo/prospectus_feature_backfill_report.md")
    args = parser.parse_args()

    events = load_events(Path(args.events))
    manifest = load_manifest(Path(args.manifest))
    final_public_pct = load_final_public_pct(Path(args.allocation_ladders))
    rows = build_rows(events, manifest, final_public_pct)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=BASE_FIELDS, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)

    report_path = Path(args.report)
    report_path.write_text(render_report(rows, output_path), encoding="utf-8")
    print(f"wrote {len(rows)} rows to {output_path}")
    print(f"wrote report to {report_path}")
    return 0


def load_events(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8-sig")).get("events", [])


def load_manifest(path: Path) -> dict[str, dict[str, dict[str, str]]]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, dict[str, dict[str, str]]] = defaultdict(dict)
    for row in raw.get("rows", []):
        code = normalize_code(row.get("stock_code", ""))
        doc_type = row.get("doc_type", "")
        if code and doc_type:
            out[code][doc_type] = {
                "path": row.get("local_path", ""),
                "url": row.get("source_url", ""),
            }
    return out


def load_final_public_pct(path: Path) -> dict[str, float]:
    if not path.exists():
        return {}
    out: dict[str, float] = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            code = normalize_code(row.get("stock_code", ""))
            value = parse_float(row.get("public_final_pct"))
            if code and value > 0:
                out[code] = value
    return out


def build_rows(
    events: list[dict[str, Any]],
    manifest: dict[str, dict[str, dict[str, str]]],
    final_public_pct: dict[str, float],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for event in events:
        candidate = event.get("candidate") or {}
        code = normalize_code(candidate.get("stock_code", ""))
        if not code:
            continue
        docs = manifest.get(code, {})
        public_final_pct = final_public_pct.get(code, 0.0)
        if public_final_pct <= 0:
            public_final_pct = candidate.get("estimated_final_public_offer_pct") or candidate.get("public_offer_pct") or 0.0
        offer_size = parse_float(candidate.get("offer_size_hkd"))
        market_cap = parse_float(candidate.get("market_cap_hkd"))
        public_multiple = parse_float(candidate.get("public_subscription_multiple"))
        one_lot = parse_float(candidate.get("one_lot_success_rate"))
        offer_to_market_cap = parse_float(candidate.get("offer_to_market_cap_pct"))
        if offer_to_market_cap <= 0 and offer_size > 0 and market_cap > 0:
            offer_to_market_cap = offer_size / market_cap
        final_public_hkd = offer_size * public_final_pct if offer_size > 0 and public_final_pct > 0 else 0.0

        row = {
            "stock_code": code,
            "name": candidate.get("name", ""),
            "name_zh": candidate.get("name_zh", ""),
            "industry": candidate.get("industry", ""),
            "listing_date": date_from_ms(event.get("listing_ms")),
            "prospectus_path": docs.get("prospectus", {}).get("path", ""),
            "prospectus_url": docs.get("prospectus", {}).get("url", ""),
            "allotment_result_path": docs.get("allotment_result", {}).get("path", ""),
            "allotment_result_url": docs.get("allotment_result", {}).get("url", ""),
            "offer_price_hkd": fmt(candidate.get("offer_price_hkd")),
            "board_lot_size": fmt(candidate.get("board_lot_size"), digits=0),
            "offer_size_hkd": fmt(offer_size),
            "market_cap_hkd": fmt(market_cap),
            "offer_to_market_cap_pct": fmt(offer_to_market_cap),
            "public_offer_pct": fmt(candidate.get("public_offer_pct")),
            "estimated_final_public_offer_pct": fmt(public_final_pct),
            "estimated_final_public_offer_hkd": fmt(final_public_hkd),
            "public_subscription_multiple": fmt(public_multiple),
            "one_lot_success_rate": fmt(one_lot),
            "actual_day1_return_pct": fmt(parse_float(event.get("actual_exit_return_pct"))),
            "cornerstone_pct": "",
            "old_share_pct": "",
            "price_to_sales": "",
            "price_to_earnings": "",
            "revenue_growth": "",
            "gross_margin": "",
            "net_margin": "",
            "operating_cash_flow_margin": "",
            "scarcity_score": fmt(scarcity_score(public_multiple, one_lot)),
            "float_pressure": fmt(float_pressure(offer_size, public_final_pct, market_cap)),
            "scarcity_adjusted_float": fmt(scarcity_adjusted_float(offer_size, public_final_pct, market_cap, public_multiple)),
            "old_share_pressure": "",
            "use_of_proceeds_growth_pct": "",
            "quality_x_demand": "",
            "sample_label": "1" if code in SAMPLE_CODES else "0",
            "confidence": "1.0",
            "notes": pending_notes(code, docs),
        }
        rows.append(row)
    return sorted(rows, key=lambda row: (row["listing_date"], row["stock_code"]))


def pending_notes(code: str, docs: dict[str, dict[str, str]]) -> str:
    missing_docs = []
    if not docs.get("prospectus", {}).get("path"):
        missing_docs.append("missing_prospectus")
    if not docs.get("allotment_result", {}).get("path"):
        missing_docs.append("missing_allotment_result")
    pending = "pending_prospectus_parse:" + ",".join(PENDING_PROSPECTUS_FIELDS)
    parts = missing_docs + [pending]
    if code in SAMPLE_CODES:
        parts.append("manual_sample")
    return ";".join(parts)


def render_report(rows: list[dict[str, Any]], output_path: Path) -> str:
    total = len(rows)
    lines = [
        "# 招股书特征补全报告",
        "",
        f"- 输出：`{output_path.as_posix()}`",
        f"- 样本数：{total}",
        f"- 5 份人工样本：{sum(1 for row in rows if row['sample_label'] == '1')}",
        "",
        "## 覆盖率",
        "",
        "| 字段 | 非空行数 | 覆盖率 |",
        "|---|---:|---:|",
    ]
    for field in BASE_FIELDS:
        if field in {"notes"}:
            continue
        count = sum(1 for row in rows if str(row.get(field, "")).strip() not in {"", "0", "0.0", "0.00000000"})
        lines.append(f"| `{field}` | {count} | {count / total:.1%} |")
    lines.extend([
        "",
        "## 结论",
        "",
        "- v1 已稳定输出文件来源、需求/配发字段、最终公开发售比例和三个组合特征。",
        "- 招股书财务、基石、旧股和行业字段仍保留空值，等待 OCR/表格解析或人工校验后填充。",
        "- 当前表可直接用于诊断 coverage，也可作为后续回填到 `hkipo_recent_events.json` 的中间表。",
    ])
    return "\n".join(lines) + "\n"


def scarcity_score(public_multiple: float, one_lot_rate: float) -> float:
    if public_multiple <= 0:
        return 0.0
    return math.log1p(public_multiple) - math.log(max(one_lot_rate, 0.0) + 0.01)


def float_pressure(offer_size_hkd: float, public_final_pct: float, market_cap_hkd: float) -> float:
    if offer_size_hkd <= 0 or public_final_pct <= 0 or market_cap_hkd <= 0:
        return 0.0
    return offer_size_hkd * public_final_pct / market_cap_hkd


def scarcity_adjusted_float(offer_size_hkd: float, public_final_pct: float, market_cap_hkd: float, public_multiple: float) -> float:
    pressure = float_pressure(offer_size_hkd, public_final_pct, market_cap_hkd)
    if pressure <= 0 or public_multiple <= 0:
        return 0.0
    return pressure / math.log1p(public_multiple)


def parse_float(value: Any) -> float:
    try:
        if value is None or value == "":
            return 0.0
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def fmt(value: Any, digits: int = 8) -> str:
    parsed = parse_float(value)
    if digits == 0:
        return str(int(round(parsed)))
    return f"{parsed:.{digits}f}"


def normalize_code(value: Any) -> str:
    text = str(value or "").strip()
    return text.zfill(5) if text else ""


def date_from_ms(value: Any) -> str:
    import datetime as dt

    ms = parse_float(value)
    if ms <= 0:
        return ""
    return dt.datetime.utcfromtimestamp(ms / 1000).date().isoformat()


if __name__ == "__main__":
    raise SystemExit(main())
