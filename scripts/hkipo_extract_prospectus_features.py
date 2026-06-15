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
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any


SAMPLE_CODES = {"02589", "09606", "01333", "06831", "02565"}

BASE_FIELDS = [
    "stock_code",
    "name",
    "name_zh",
    "industry",
    "sponsors",
    "sponsor_score",
    "underwriter_score",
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

LOCAL_PYMUPDF_PATH = Path(".codex/tmp/pymupdf")

ZH = {
    "market_cap": "\u5e02\u503c",
    "h_share_market_cap": "H\u80a1\u5e02\u503c",
    "a_share_market_cap": "A\u80a1\u5e02\u503c",
    "shares_market_cap": "\u80a1\u4efd\u5e02\u503c",
    "our_market_cap": "\u6211\u5011\u7684\u5e02\u503c",
    "completion_market_cap": "\u5b8c\u6210\u5f8c\u80a1\u4efd\u5e02\u503c",
    "public": "\u516c\u773e",
    "public_offer": "\u516c\u958b\u767c\u552e",
    "offer_shares_market_cap": "\u767c\u552e\u80a1\u4efd\u5e02\u503c",
    "minimum": "\u6700\u4f4e",
    "exceed": "\u8d85\u904e",
    "far_exceed": "\u9060\u8d85",
    "requirement": "\u8981\u6c42",
    "listing_rules": "\u4e0a\u5e02\u898f\u5247",
    "market_cap_separator": "\u5e02\u503c\u2571",
    "hkd": "\u6e2f\u5143",
    "million": "\u767e\u842c",
    "hundred_million": "\u5104",
    "billion": "\u5341\u5104",
    "gross_profit": "\u6bdb\u5229",
    "gross_margin": "\u6bdb\u5229\u7387",
    "revenue": "\u6536\u5165",
    "revenue_alt": "\u6536\u76ca",
    "total_revenue": "\u7e3d\u6536\u5165",
    "financial_ratio": "\u4e3b\u8981\u8ca1\u52d9\u6bd4\u7387",
    "financial_indicator": "\u4e3b\u8981\u8ca1\u52d9\u6307\u6a19",
    "profitability_indicator": "\u76c8\u5229\u80fd\u529b\u6307\u6a19",
    "by_product": "\u6309\u7522\u54c1",
    "by_business_line": "\u6309\u696d\u52d9\u7dda",
    "downstream": "\u4e0b\u6e38\u61c9\u7528",
    "segment": "\u5206\u90e8",
    "other_income": "\u5176\u4ed6\u6536\u5165",
    "ratio": "\u5229\u7387",
    "cornerstone": "\u57fa\u77f3\u6295\u8cc7\u8005",
    "total": "\u5408\u5171",
    "not_more_than": "\u4e0d\u8d85\u904e",
    "about": "\u7d04",
    "waiver": "\u8c41\u514d",
}

CJK_RE = re.compile(r"[\u3400-\u9fff]")
NUMBER_RE = re.compile(r"\(?-?\d{1,3}(?:,\d{3})*(?:\.\d+)?\)?%?|-?\d+(?:\.\d+)?%?")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", default="data/hkipo_recent_events.json")
    parser.add_argument("--manifest", default="data/hkipo/hkex_documents_manifest.json")
    parser.add_argument("--allocation-ladders", default="data/hkipo/allocation_ladder_results.tsv")
    parser.add_argument("--manual-overrides", default="data/hkipo/prospectus_feature_manual_overrides.tsv")
    parser.add_argument("--output", default="data/hkipo/prospectus_feature_backfill.tsv")
    parser.add_argument("--report", default="data/hkipo/prospectus_feature_backfill_report.md")
    parser.add_argument("--skip-pdf-parse", action="store_true", help="Only use structured event/allotment/manual data.")
    args = parser.parse_args()

    events = load_events(Path(args.events))
    manifest = load_manifest(Path(args.manifest))
    final_public_pct = load_final_public_pct(Path(args.allocation_ladders))
    manual_overrides = load_manual_overrides(Path(args.manual_overrides))
    pdf_parser = None if args.skip_pdf_parse else load_pdf_parser()
    rows = build_rows(events, manifest, final_public_pct, manual_overrides, pdf_parser)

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


def load_manual_overrides(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    out: dict[str, dict[str, str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            code = normalize_code(row.get("stock_code", ""))
            if not code:
                continue
            out[code] = {k: (v or "").strip() for k, v in row.items()}
    return out


def build_rows(
    events: list[dict[str, Any]],
    manifest: dict[str, dict[str, dict[str, str]]],
    final_public_pct: dict[str, float],
    manual_overrides: dict[str, dict[str, str]],
    pdf_parser: Any | None,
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
        sponsors = str(candidate.get("sponsors") or event.get("sponsors") or "").strip()
        sponsor_score = parse_float(candidate.get("sponsor_score"))
        if sponsor_score <= 0 and sponsors:
            sponsor_score = sponsor_score_from_text(sponsors)
        underwriter_score = parse_float(candidate.get("underwriter_score"))
        if underwriter_score <= 0 and sponsor_score > 0:
            underwriter_score = sponsor_score
        if offer_to_market_cap <= 0 and offer_size > 0 and market_cap > 0:
            offer_to_market_cap = offer_size / market_cap
        final_public_hkd = offer_size * public_final_pct if offer_size > 0 and public_final_pct > 0 else 0.0

        row = {
            "stock_code": code,
            "name": candidate.get("name", ""),
            "name_zh": candidate.get("name_zh", ""),
            "industry": candidate.get("industry", ""),
            "sponsors": sponsors,
            "sponsor_score": fmt(sponsor_score),
            "underwriter_score": fmt(underwriter_score),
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
        if pdf_parser is not None:
            auto_features = parse_prospectus_auto_features(
                pdf_parser,
                Path(str(row.get("prospectus_path", ""))),
                offer_price=parse_float(row.get("offer_price_hkd")),
                offer_size_hkd=offer_size,
                current_market_cap_hkd=market_cap,
            )
            apply_auto_prospectus_features(row, auto_features)
        apply_manual_override(row, manual_overrides.get(code, {}))
        refresh_sponsor_fields(row)
        rows.append(row)
    return sorted(rows, key=lambda row: (row["listing_date"], row["stock_code"]))


def load_pdf_parser() -> Any | None:
    try:
        import fitz  # type: ignore

        return fitz
    except ImportError:
        if LOCAL_PYMUPDF_PATH.exists():
            sys.path.insert(0, str(LOCAL_PYMUPDF_PATH.resolve()))
        try:
            import fitz  # type: ignore

            return fitz
        except ImportError:
            print("warning: PyMuPDF is unavailable; prospectus PDF auto-parse skipped")
            return None


def parse_prospectus_auto_features(
    pdf_parser: Any,
    prospectus_path: Path,
    offer_price: float,
    offer_size_hkd: float,
    current_market_cap_hkd: float,
) -> dict[str, dict[str, Any]]:
    if not prospectus_path.is_file():
        return {}
    try:
        doc = pdf_parser.open(str(prospectus_path))
    except Exception as exc:  # pragma: no cover - depends on local PDF health
        return {"_error": {"message": str(exc)}}

    try:
        out: dict[str, dict[str, Any]] = {}
        if current_market_cap_hkd <= 0:
            market_cap = parse_market_cap_from_prospectus(doc, offer_price)
            if market_cap:
                out["market_cap_hkd"] = market_cap

        gross_margin = parse_gross_margin_from_prospectus(doc)
        if gross_margin:
            out["gross_margin"] = gross_margin

        cornerstone_pct = parse_cornerstone_pct_from_prospectus(doc, offer_size_hkd)
        if cornerstone_pct:
            out["cornerstone_pct"] = cornerstone_pct
        return out
    finally:
        doc.close()


def parse_market_cap_from_prospectus(doc: Any, offer_price: float) -> dict[str, Any] | None:
    for page_index, page in enumerate(doc):
        if page_index > 120:
            break
        text = page.get_text("text")
        if ZH["market_cap"] not in text:
            continue
        lines = clean_pdf_lines(text)
        for idx, line in enumerate(lines):
            if ZH["market_cap"] not in line:
                continue
            if any(token in line for token in [
                ZH["h_share_market_cap"],
                ZH["a_share_market_cap"],
                ZH["public_offer"],
                ZH["offer_shares_market_cap"],
            ]):
                continue
            if ZH["market_cap_separator"] in line:
                continue
            if any(
                token in line
                for token in [
                    ZH["public"],
                    ZH["minimum"],
                    ZH["exceed"],
                    ZH["far_exceed"],
                    ZH["requirement"],
                    ZH["listing_rules"],
                ]
            ) and not any(
                token in line
                for token in [
                    ZH["shares_market_cap"],
                    ZH["our_market_cap"],
                    ZH["completion_market_cap"],
                ]
            ):
                continue

            values: list[float] = []
            for next_idx in range(idx, min(idx + 10, len(lines))):
                if next_idx > idx and any(
                    stop in lines[next_idx]
                    for stop in [
                        ZH["h_share_market_cap"],
                        ZH["a_share_market_cap"],
                        "\u5099\u8003",
                        "\u6709\u5f62\u8cc7\u7522",
                    ]
                ):
                    break
                values.extend(extract_hkd_values_from_line_window(lines, next_idx))
            values = [value for value in values if value >= 300_000_000]
            chosen = choose_column_value_by_offer_price(values, extract_offer_prices_before(lines, idx), offer_price)
            if chosen:
                return {
                    "value": chosen,
                    "page": page_index + 1,
                    "method": "market-statistics",
                }
    return None


def parse_gross_margin_from_prospectus(doc: Any) -> dict[str, Any] | None:
    candidates: list[tuple[int, float, int, str]] = []
    for page_index, page in enumerate(doc):
        if page_index > 100:
            break
        text = page.get_text("text")
        if ZH["gross_profit"] not in text:
            continue

        downrank = any(token in text for token in [
            ZH["by_product"],
            ZH["by_business_line"],
            ZH["downstream"],
            ZH["segment"],
        ])
        rank = 2 if downrank else 1
        lines = clean_pdf_lines(text)
        page_head = "\n".join(lines[:80])

        if any(token in page_head for token in [
            ZH["financial_ratio"],
            ZH["financial_indicator"],
            ZH["profitability_indicator"],
        ]):
            for idx, line in enumerate(lines):
                if ZH["gross_margin"] not in line:
                    continue
                values = row_numeric_values(lines, idx, max_lines=10)
                percentages = [value for value in values if -100 <= value <= 100]
                if percentages:
                    candidates.append((0, percentages[-1] / 100, page_index + 1, "ratio-table"))

        gross_idx = find_financial_row(lines, [ZH["gross_profit"]])
        if gross_idx is None:
            continue

        gross_values = row_numeric_values(lines, gross_idx, max_lines=14)
        percentages = [value for value in gross_values if -100 <= value <= 100]
        if len(gross_values) >= 4 and percentages:
            candidates.append((rank, percentages[-1] / 100, page_index + 1, "gross-row-percent"))
            continue

        revenue_idx = find_financial_row(lines, [ZH["revenue"], ZH["revenue_alt"], ZH["total_revenue"]])
        if revenue_idx is None:
            continue
        revenue_amounts = [value for value in row_numeric_values(lines, revenue_idx, max_lines=14) if abs(value) > 100 or value == 0]
        gross_amounts = [value for value in gross_values if abs(value) > 100 or value == 0]
        if revenue_amounts and gross_amounts and revenue_amounts[-1] != 0:
            gross_margin = gross_amounts[-1] / revenue_amounts[-1]
            if -1 <= gross_margin <= 1:
                candidates.append((rank + 1, gross_margin, page_index + 1, "gross-over-revenue"))

    candidates = [candidate for candidate in candidates if -1 <= candidate[1] <= 1]
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[2]))
    _, value, page, method = candidates[0]
    return {
        "value": value,
        "page": page,
        "method": method,
    }


def parse_cornerstone_pct_from_prospectus(doc: Any, offer_size_hkd: float) -> dict[str, Any] | None:
    if offer_size_hkd <= 0:
        return None
    unit_pattern = "|".join(re.escape(unit) for unit in [ZH["million"], ZH["billion"], ZH["hundred_million"]])
    amount_patterns = [
        re.compile(
            re.escape(ZH["total"])
            + r".{0,40}"
            + re.escape(ZH["about"])
            + r"?\s*([0-9][0-9,]*(?:\.\d+)?)\s*("
            + unit_pattern
            + r")?\s*"
            + re.escape(ZH["hkd"]),
            re.S,
        ),
        re.compile(
            r"(?:"
            + re.escape(ZH["not_more_than"])
            + r")?"
            + re.escape(ZH["about"])
            + r"?\s*([0-9][0-9,]*(?:\.\d+)?)\s*("
            + unit_pattern
            + r")?\s*"
            + re.escape(ZH["hkd"]),
            re.S,
        ),
    ]

    for page_index, page in enumerate(doc):
        text = page.get_text("text")
        if ZH["cornerstone"] not in text or ZH["hkd"] not in text:
            continue
        lines = clean_pdf_lines(text)
        head = "\n".join(lines[:8])
        if ZH["cornerstone"] not in head or ZH["waiver"] in head:
            continue

        for pattern in amount_patterns:
            for match in pattern.finditer(text):
                amount_hkd = scale_money_value(parse_number(match.group(1)), match.group(2))
                if amount_hkd is None or amount_hkd < 10_000_000:
                    continue
                pct = amount_hkd / offer_size_hkd
                if 0 < pct <= 0.9:
                    return {
                        "value": pct,
                        "page": page_index + 1,
                        "method": "cornerstone-hkd-amount",
                        "amount_hkd": amount_hkd,
                    }
    return None


def apply_auto_prospectus_features(row: dict[str, Any], features: dict[str, dict[str, Any]]) -> None:
    applied: list[str] = []
    for field in ["market_cap_hkd", "cornerstone_pct", "gross_margin"]:
        info = features.get(field)
        if not info:
            continue
        value = parse_float(info.get("value"))
        if value <= 0 and field != "gross_margin":
            continue
        if field == "gross_margin" and value == 0:
            continue
        if parse_float(row.get(field)) > 0:
            continue
        row[field] = fmt(value)
        applied.append(f"{field}[p{info.get('page')}:{info.get('method')}]")

    if not applied:
        return
    refresh_derived_fields(row)
    row["notes"] = refresh_pending_notes(row.get("notes", ""), row)
    row["notes"] = append_note(row.get("notes", ""), "auto_prospectus_parse:" + ",".join(applied))


def apply_manual_override(row: dict[str, Any], override: dict[str, str]) -> None:
    if not override:
        return
    overridden_fields: set[str] = set()
    for field in BASE_FIELDS:
        if field in {"stock_code", "name", "name_zh", "prospectus_path", "prospectus_url", "allotment_result_path", "allotment_result_url"}:
            continue
        value = override.get(field, "")
        if value != "":
            row[field] = value
            overridden_fields.add(field)

    refresh_derived_fields(row)
    row["notes"] = remove_auto_notes_for_fields(row.get("notes", ""), overridden_fields)
    row["notes"] = refresh_pending_notes(row.get("notes", ""), row, known_fields=overridden_fields)

    source_note = override.get("source_note", "")
    if source_note:
        row["notes"] = append_note(row.get("notes", ""), "manual_prospectus_parse:" + source_note)


def refresh_sponsor_fields(row: dict[str, Any]) -> None:
    sponsors = str(row.get("sponsors", "")).strip()
    if not sponsors:
        return
    sponsor_score = parse_float(row.get("sponsor_score"))
    if sponsor_score <= 0:
        sponsor_score = sponsor_score_from_text(sponsors)
        row["sponsor_score"] = fmt(sponsor_score)
    if parse_float(row.get("underwriter_score")) <= 0 and sponsor_score > 0:
        row["underwriter_score"] = fmt(sponsor_score)


def sponsor_score_from_text(value: str) -> float:
    text = value.lower()
    tier1 = ["goldman", "morgan stanley", "j.p. morgan", "jp morgan", "cicc", "china international capital", "citic"]
    tier2 = ["huatai", "haitong", "boci", "ubs", "clsa", "guotai", "ping an"]
    if any(token in text for token in tier1):
        return 0.85
    if any(token in text for token in tier2):
        return 0.70
    return 0.50 if text else 0.0


def refresh_derived_fields(row: dict[str, Any]) -> None:
    market_cap = parse_float(row.get("market_cap_hkd"))
    offer_size = parse_float(row.get("offer_size_hkd"))
    public_final_pct = parse_float(row.get("estimated_final_public_offer_pct"))
    public_multiple = parse_float(row.get("public_subscription_multiple"))
    old_share_pct = parse_float(row.get("old_share_pct"))
    if offer_size > 0 and market_cap > 0:
        row["offer_to_market_cap_pct"] = fmt(offer_size / market_cap)
    row["float_pressure"] = fmt(float_pressure(offer_size, public_final_pct, market_cap))
    row["scarcity_adjusted_float"] = fmt(scarcity_adjusted_float(offer_size, public_final_pct, market_cap, public_multiple))
    row["old_share_pressure"] = fmt(old_share_pct * offer_size / market_cap if old_share_pct > 0 and offer_size > 0 and market_cap > 0 else 0.0)
    row["quality_x_demand"] = fmt(quality_x_demand(row, public_multiple))


def clean_pdf_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def extract_hkd_values_from_line_window(lines: list[str], index: int) -> list[float]:
    values: list[float] = []
    unit_pattern = "|".join(re.escape(unit) for unit in [ZH["million"], ZH["billion"], ZH["hundred_million"]])
    line = lines[index]
    pattern = re.compile(
        r"([0-9][0-9,]*(?:\.\d+)?)\s*("
        + unit_pattern
        + r")?\s*"
        + re.escape(ZH["hkd"])
    )
    for match in pattern.finditer(line):
        value = scale_money_value(parse_number(match.group(1)), match.group(2))
        if value is not None:
            values.append(value)

    if values:
        return [value for value in values if value > 0]

    numbers = [parse_number(token) for token in NUMBER_RE.findall(line)]
    numbers = [number for number in numbers if number is not None]
    if not numbers or index + 1 >= len(lines):
        return []

    next_line = lines[index + 1]
    unit = None
    if ZH["million"] in next_line and ZH["hkd"] in next_line:
        unit = ZH["million"]
    elif ZH["billion"] in next_line and ZH["hkd"] in next_line:
        unit = ZH["billion"]
    elif ZH["hundred_million"] in next_line and ZH["hkd"] in next_line:
        unit = ZH["hundred_million"]
    elif ZH["hkd"] in next_line:
        unit = ""
    if unit is None:
        return []

    for number in numbers:
        value = scale_money_value(number, unit)
        if value is not None and value > 0:
            values.append(value)
    return values


def extract_offer_prices_before(lines: list[str], index: int) -> list[float]:
    text = "\n".join(lines[max(0, index - 15):index + 1])
    pattern = re.compile(r"([0-9]+(?:\.\d+)?)\s*" + re.escape(ZH["hkd"]) + r"\s*\u8a08\u7b97")
    prices: list[float] = []
    for match in pattern.finditer(text):
        value = parse_number(match.group(1))
        if value is None or not 0.1 <= value <= 2_000:
            continue
        if not any(abs(value - existing) < 1e-6 for existing in prices):
            prices.append(value)
    return prices


def choose_column_value_by_offer_price(values: list[float], prices: list[float], offer_price: float) -> float | None:
    if len(values) == 1:
        return values[0]
    if offer_price > 0 and len(values) == len(prices):
        for value, price in zip(values, prices):
            if abs(price - offer_price) <= max(0.05, offer_price * 0.002):
                return value
    return None


def row_numeric_values(lines: list[str], index: int, max_lines: int = 14) -> list[float]:
    values: list[float] = []
    for next_idx in range(index, min(len(lines), index + max_lines)):
        line = lines[next_idx].strip()
        if next_idx > index and values and CJK_RE.search(line):
            break
        if line in {"-", "\u2013", "\u2014"}:
            values.append(0.0)
            continue
        for token in NUMBER_RE.findall(line):
            value = parse_number(token)
            if value is not None and abs(value) < 1_000_000_000:
                values.append(value)
    return values


def find_financial_row(lines: list[str], names: list[str]) -> int | None:
    for index, line in enumerate(lines):
        compact = re.sub(r"[\.\s\u00b7]+", "", line)
        if not any(compact.startswith(name) for name in names):
            continue
        if any(blocked in compact for blocked in [ZH["other_income"], ZH["ratio"]]):
            continue
        return index
    return None


def scale_money_value(value: float | None, unit: str | None) -> float | None:
    if value is None:
        return None
    if unit == ZH["million"]:
        return value * 1_000_000
    if unit == ZH["hundred_million"]:
        return value * 100_000_000
    if unit == ZH["billion"]:
        return value * 1_000_000_000
    return value


def parse_number(value: Any) -> float | None:
    text = str(value or "").strip().replace(",", "").replace("%", "")
    text = text.replace("(", "-").replace(")", "")
    if text in {"", "-", "\u2013", "\u2014"}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def refresh_pending_notes(notes: str, row: dict[str, Any], known_fields: set[str] | None = None) -> str:
    known_fields = known_fields or set()
    parts = [part for part in str(notes or "").split(";") if part and not part.startswith("pending_prospectus_parse:")]
    missing = [
        field
        for field in PENDING_PROSPECTUS_FIELDS
        if field not in known_fields and not has_reportable_value(row.get(field))
    ]
    if missing:
        parts.append("pending_prospectus_parse:" + ",".join(missing))
    return ";".join(parts)


def remove_auto_notes_for_fields(notes: str, fields: set[str]) -> str:
    if not fields:
        return notes
    parts: list[str] = []
    for part in str(notes or "").split(";"):
        if not part:
            continue
        if not part.startswith("auto_prospectus_parse:"):
            parts.append(part)
            continue
        entries = part.removeprefix("auto_prospectus_parse:").split(",")
        entries = [entry for entry in entries if entry.split("[", 1)[0] not in fields]
        if entries:
            parts.append("auto_prospectus_parse:" + ",".join(entries))
    return ";".join(parts)


def has_reportable_value(value: Any) -> bool:
    text = str(value or "").strip()
    return text not in {"", "0", "0.0", "0.00000000"}


def quality_x_demand(row: dict[str, Any], public_multiple: float) -> float:
    if public_multiple <= 0:
        return 0.0
    quality = (
        parse_float(row.get("revenue_growth"))
        + parse_float(row.get("gross_margin"))
        + parse_float(row.get("net_margin"))
        + parse_float(row.get("operating_cash_flow_margin"))
    )
    return quality * math.log1p(public_multiple)


def append_note(notes: str, note: str) -> str:
    parts = [part for part in [notes, note] if part]
    return ";".join(parts)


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
        "# HK IPO Prospectus Feature Backfill Report",
        "",
        f"- Output: `{output_path.as_posix()}`",
        f"- Rows: {total}",
        f"- Manual sample rows: {sum(1 for row in rows if row['sample_label'] == '1')}",
        "",
        "## Coverage",
        "",
        "| Field | Non-empty rows | Coverage |",
        "|---|---:|---:|",
    ]
    for field in BASE_FIELDS:
        if field in {"notes"}:
            continue
        count = sum(1 for row in rows if str(row.get(field, "")).strip() not in {"", "0", "0.0", "0.00000000"})
        lines.append(f"| `{field}` | {count} | {count / total:.1%} |")
    lines.extend([
        "",
        "## Notes",
        "",
        "- Stable fields come from cached HKEX document references, event data, allotment ladders, high-confidence prospectus PDF parsing, and verified manual prospectus overrides.",
        "- Auto prospectus parsing is limited to explicit global-offering market capitalization rows, cornerstone HKD commitment amounts, and overall gross-margin tables or revenue/gross-profit rows.",
        "- Manual override rows are source-traced by prospectus page references in `data/hkipo/prospectus_feature_manual_overrides.tsv`.",
        "- Remaining empty prospectus fields stay empty when the PDF only exposes H-share/A-share market cap splits, non-HKD cornerstone commitments, missing latest-year revenue, or product-level rather than overall margin tables.",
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
