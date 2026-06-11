#!/usr/bin/env python3
"""
Import official HKEX allotment-result allocation ladders into the HKIPO TSV.

The importer uses HKEX's public stock-list JSON to map stock code -> stockId,
then title search to locate the official "Allotment Results" PDF. It extracts
Pool A / Pool B application rows and writes calibration-ready rows.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import math
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from pypdf import PdfReader


ACTIVE_STOCK_URL = "https://www.hkexnews.hk/ncms/script/eds/activestock_sehk_e.json"
TITLE_SEARCH_URL = "https://www1.hkexnews.hk/search/titlesearch.xhtml?category=0&lang=EN&market=SEHK&stockId={stock_id}"
HKEX_BASE_URL = "https://www1.hkexnews.hk"
DEFAULT_RECENT_EVENTS = "data/hkipo_recent_events.json"
DEFAULT_TSV = "data/hkipo/allocation_ladder_results.tsv"

SOURCE_OFFICIAL_ALLOTMENT = "official_allotment_result"
POOL_A = "A"
POOL_B = "B"
POSITION_HEAD = "b_head"
POSITION_MID = "b_mid"
POSITION_TOP = "b_top"

ALLOTMENT_LINK_RE = re.compile(
    r'<a\s+href=["\']([^"\']+\.pdf)["\'][^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)
ROW_START_RE = re.compile(r"^\s*(\d{1,3}(?:,\d{3})*|\d+)\s+(\d{1,3}(?:,\d{3})*|\d+)(?:\s+(.+))?$")
COMPACT_ROW_RE = re.compile(
    r"(?P<shares>\d{1,3}(?:,\d{3})*|\d+)\s+"
    r"(?P<valid>\d{1,3}(?:,\d{3})*|\d+)\s+"
    r"(?P<basis>.*?)"
    r"(?P<pct>[0-9]+(?:\.\d+)?)\s*%?"
    r"(?=\s+(?:\d{1,3}(?:,\d{3})*|\d+)\s+(?:\d{1,3}(?:,\d{3})*|\d+)\s+|\s+Total\b|\s+As of\b|$)",
    re.IGNORECASE,
)
PCT_EXPLICIT_RE = re.compile(r"([0-9]+(?:\.\d+)?)\s*%")
PCT_TRAILING_RE = re.compile(r"([0-9]+(?:\.\d+)?)\s*$")
ALLOCATION_SECTION_RE = re.compile(
    r"BASIS OF ALLOCATION|BASIS OF ALLOTMENT|分配基準|分配準則|分配准則",
    re.IGNORECASE,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", default=DEFAULT_RECENT_EVENTS)
    parser.add_argument("--tsv", default=DEFAULT_TSV)
    parser.add_argument("--pdf-cache-dir", default="/tmp/hkipo_allotment_pdfs")
    parser.add_argument("--manifest-json", default="", help="local HKEX document manifest; uses local allotment_result PDFs when set")
    parser.add_argument("--only-missing-codes", action="store_true", help="when using --manifest-json, only import stock codes absent from the TSV")
    parser.add_argument("--codes", default="", help="comma-separated stock codes; empty means recent events")
    parser.add_argument("--since", default="", help="include listing_date >= YYYY-MM-DD")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--target-total-stocks", type=int, default=30)
    parser.add_argument("--replace-existing", action="store_true", default=True)
    parser.add_argument("--sleep", type=float, default=0.05)
    args = parser.parse_args()

    events = load_recent_events(Path(args.events))
    existing_rows = read_tsv(Path(args.tsv))
    manifest_docs = load_manifest_allotment_docs(Path(args.manifest_json)) if args.manifest_json else {}
    existing_full_codes = {
        code
        for code, count in stock_row_counts(existing_rows).items()
        if count >= 8
    }
    explicit_codes = parse_code_filter(args.codes)
    if manifest_docs:
        target_codes = explicit_codes or sorted(code for code in manifest_docs if code in events)
        if args.only_missing_codes:
            target_codes = [code for code in target_codes if code not in existing_full_codes]
        if args.limit > 0:
            target_codes = target_codes[:args.limit]
    else:
        target_codes = choose_target_codes(
            events=events,
            existing_full_codes=existing_full_codes,
            explicit_codes=explicit_codes,
            since=parse_date(args.since),
            limit=args.limit,
            target_total_stocks=args.target_total_stocks,
        )
    if not target_codes:
        print("no target codes selected")
        return 0

    stock_ids = {} if manifest_docs else load_stock_ids()
    imported: dict[str, list[dict[str, str]]] = {}
    failures: list[str] = []
    cache_dir = Path(args.pdf_cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    for code in target_codes:
        event = events.get(code)
        stock_id = stock_ids.get(code, 0)
        if not event or (not manifest_docs and not stock_id):
            failures.append(f"{code}: missing event or HKEX stockId")
            continue
        try:
            manifest_doc = manifest_docs.get(code)
            allotment_url = (manifest_doc or {}).get("source_url", "")
            if manifest_doc:
                pdf_path = Path(manifest_doc.get("local_path", ""))
            else:
                allotment_url = find_allotment_pdf_url(stock_id)
                pdf_path = cache_pdf(allotment_url, cache_dir) if allotment_url else Path()
            if not allotment_url or not pdf_path.exists() or pdf_path.stat().st_size <= 0:
                failures.append(f"{code}: allotment PDF not found")
                continue
            rows = parse_allotment_pdf(pdf_path, event, allotment_url)
            if len(rows) < 8:
                failures.append(f"{code}: parsed too few rows ({len(rows)})")
                continue
            imported[code] = rows
            print(f"{code}: imported {len(rows)} rows from {Path(allotment_url).name}")
            time.sleep(max(0, args.sleep))
        except Exception as exc:  # Keep batch import moving; failures are reported.
            failures.append(f"{code}: {exc}")

    if imported:
        write_merged_tsv(Path(args.tsv), existing_rows, imported, replace_existing=args.replace_existing)
    print(f"imported_stocks={len(imported)} imported_rows={sum(len(v) for v in imported.values())}")
    if failures:
        print("failures:")
        for failure in failures:
            print(f"- {failure}")
    return 0


def load_recent_events(path: Path) -> dict[str, dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, dict[str, Any]] = {}
    for event in payload.get("events") or []:
        candidate = event.get("candidate") or {}
        code = normalize_code(candidate.get("stock_code"))
        if not code:
            continue
        listing_ms = numeric(event.get("listing_ms"))
        listing_date = dt.datetime.utcfromtimestamp(listing_ms / 1000).date() if listing_ms > 0 else None
        out[code] = {
            "stock_code": code,
            "stock_name": clean_text(candidate.get("name")),
            "listing_date": listing_date,
            "offer_price": numeric(candidate.get("offer_price_hkd")),
            "lot_size": int(numeric(candidate.get("board_lot_size"))),
            "public_subscription_multiple": numeric(candidate.get("public_subscription_multiple")),
            "margin_subscription_multiple": numeric(candidate.get("margin_subscription_multiple")),
            "public_offer_ratio": numeric(candidate.get("public_offer_pct")) or 0.10,
            "is_post_allocation": candidate.get("stage") == "post_allocation",
        }
    return out


def choose_target_codes(
    events: dict[str, dict[str, Any]],
    existing_full_codes: set[str],
    explicit_codes: list[str],
    since: dt.date | None,
    limit: int,
    target_total_stocks: int,
) -> list[str]:
    if explicit_codes:
        return explicit_codes[:limit]
    current_full_count = len(existing_full_codes)
    need = max(0, target_total_stocks - current_full_count)
    # Add a buffer because some PDFs cannot be parsed cleanly.
    budget = max(limit, need + 15)
    candidates = []
    for code, event in events.items():
        listing_date = event.get("listing_date")
        if code in existing_full_codes:
            continue
        if not event.get("is_post_allocation"):
            continue
        if not listing_date or (since and listing_date < since):
            continue
        if event.get("offer_price", 0) <= 0 or event.get("lot_size", 0) <= 0:
            continue
        candidates.append(event)
    candidates.sort(
        key=lambda item: (
            item.get("public_subscription_multiple", 0),
            item.get("listing_date") or dt.date.min,
        ),
        reverse=True,
    )
    return [item["stock_code"] for item in candidates[:budget]]


def load_stock_ids() -> dict[str, int]:
    payload = json.loads(open_url(ACTIVE_STOCK_URL).decode("utf-8", "ignore"))
    out: dict[str, int] = {}
    for item in payload:
        code = normalize_code(item.get("c"))
        stock_id = int(numeric(item.get("i")))
        if code and stock_id > 0:
            out[code] = stock_id
    return out


def load_manifest_allotment_docs(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("rows", payload if isinstance(payload, list) else [])
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        code = normalize_code(row.get("stock_code"))
        if (
            code
            and row.get("doc_type") == "allotment_result"
            and row.get("status") in {"cached", "downloaded"}
            and row.get("local_path")
        ):
            out[code] = {
                "source_url": row.get("source_url") or "",
                "local_path": row.get("local_path") or "",
            }
    return out


def find_allotment_pdf_url(stock_id: int) -> str:
    content = open_url(TITLE_SEARCH_URL.format(stock_id=stock_id)).decode("utf-8", "ignore")
    candidates: list[tuple[int, str]] = []
    for href, label in ALLOTMENT_LINK_RE.findall(content):
        title = " ".join(html.unescape(strip_tags(label)).split()).lower()
        if "allotment results" in title:
            score = 1
            if "announcement of final offer price and allotment results" in title:
                score += 10
            if "supplemental" in title or "public float" in title:
                score -= 10
            candidates.append((score, absolute_hkex_url(href)))
    if not candidates:
        return ""
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def parse_allotment_pdf(pdf_path: Path, event: dict[str, Any], source_url: str) -> list[dict[str, str]]:
    reader = PdfReader(str(pdf_path))
    texts = [page.extract_text() or "" for page in reader.pages]
    full_text = "\n".join(texts)
    meta = parse_pdf_meta(full_text, event)
    raw_rows = extract_allocation_rows(texts)
    rows: list[dict[str, str]] = []
    for raw in raw_rows:
        shares = raw["application_shares"]
        lot_size = int(meta["lot_size"])
        if lot_size <= 0 or shares <= 0 or shares % lot_size != 0:
            continue
        application_lots = shares // lot_size
        application_amount = application_lots * lot_size * meta["offer_price"]
        actual_rate = allocation_rate_from_basis(raw["basis"], shares)
        if actual_rate <= 0:
            actual_rate = raw["pct"] / 100
        allocated_lots = actual_rate * application_lots
        allocated_amount = actual_rate * application_amount
        pool = raw["pool"] or (POOL_B if application_amount > 5_000_000 else POOL_A)
        rows.append({
            "stock_code": meta["stock_code"],
            "stock_name": meta["stock_name"],
            "listing_date": meta["listing_date"],
            "offer_price": money(meta["offer_price"]),
            "lot_size": str(lot_size),
            "public_subscription_multiple": number(meta["public_subscription_multiple"]),
            "margin_subscription_multiple": number(meta["margin_subscription_multiple"]),
            "public_offer_ratio": number(meta["public_offer_ratio"]),
            "clawback_ratio": number(meta["clawback_ratio"]),
            "allocation_pool": pool,
            "b_position": "",
            "application_lots": str(application_lots),
            "application_amount_hkd": money(application_amount),
            "valid_applications": str(raw["valid_applications"]),
            "actual_allocated_lots": number(allocated_lots),
            "actual_allocated_amount_hkd": money(allocated_amount),
            "actual_allocation_rate": number(actual_rate),
            "basis_of_allocation": raw["basis"],
            "source": SOURCE_OFFICIAL_ALLOTMENT,
            "source_note": f"HKEX {Path(source_url).name}",
            "initial_public_offer_shares": number(meta["initial_public_offer_shares"]),
            "final_public_offer_shares": number(meta["final_public_offer_shares"]),
            "pool_public_offer_shares": number(meta["pool_public_offer_shares"]),
            "public_final_pct": number(meta["public_final_pct"]),
        })
    mark_b_positions(rows)
    rows.sort(key=lambda row: (row["allocation_pool"], int(row["application_lots"])))
    return rows


def parse_pdf_meta(text: str, event: dict[str, Any]) -> dict[str, Any]:
    normalized = " ".join(text.replace("\u00a0", " ").split())
    total_offer = first_number_after(normalized, [
        r"Number of Offer Shares(?:\s*\([^)]+\))?",
        r"發售股份數目(?:（[^）]+）)?",
    ])
    initial_public = first_number_after(normalized, [
        r"No\. of Offer Shares initially available under the Hong Kong Public Offering",
        r"Number of Offer Shares initially available under the Hong Kong Public Offering",
        r"香港公開發售項下初步可供認購的發售股份數目",
    ])
    final_public = first_number_after(normalized, [
        r"Final no\. of Offer Shares under the Hong Kong Public Offering",
        r"Final number of Offer Shares under the Hong Kong Public Offering",
        r"香港公開發售項下最終發售股份數目",
    ])
    public_final_pct = first_percent_after(normalized, [
        r"% of Offer Shares under the Hong Kong Public Offering to the Global Offering",
        r"香港公開發售項下發售股份佔全球發售的百分比",
    ])
    if public_final_pct <= 0 and total_offer > 0 and final_public > 0:
        public_final_pct = final_public / total_offer
    public_offer_ratio = event.get("public_offer_ratio", 0) or 0.10
    if total_offer > 0 and initial_public > 0:
        public_offer_ratio = initial_public / total_offer
    clawback_ratio = 1.0
    if initial_public > 0 and final_public > 0:
        clawback_ratio = final_public / initial_public
    public_subscription_multiple = parse_public_subscription_multiple(normalized)
    if public_subscription_multiple <= 0:
        public_subscription_multiple = event.get("public_subscription_multiple", 0)
    return {
        "stock_code": event["stock_code"],
        "stock_name": event["stock_name"],
        "listing_date": event["listing_date"].isoformat() if event.get("listing_date") else "",
        "offer_price": event["offer_price"],
        "lot_size": event["lot_size"],
        "public_subscription_multiple": public_subscription_multiple,
        "margin_subscription_multiple": event.get("margin_subscription_multiple", 0),
        "public_offer_ratio": public_offer_ratio,
        "clawback_ratio": clawback_ratio,
        "initial_public_offer_shares": initial_public,
        "final_public_offer_shares": final_public,
        "pool_public_offer_shares": final_public / 2 if final_public > 0 else 0,
        "public_final_pct": public_final_pct,
    }


def parse_public_subscription_multiple(text: str) -> float:
    sections = [text]
    start = re.search(r"HONG KONG PUBLIC OFFERING|PUBLIC OFFER|香港公開發售", text, re.IGNORECASE)
    if start:
        sections.insert(0, text[start.start():start.start() + 8000])
    patterns = [
        r"Subscription level\s*([0-9,.]+)\s*times",
        r"subscription level of\s*([0-9,.]+)\s*times",
        r"approximately\s*([0-9,.]+)\s*times of the total number of",
        r"equivalent to approximately\s*([0-9,.]+)\s*times",
    ]
    for section in sections:
        for pattern in patterns:
            match = re.search(pattern, section, re.IGNORECASE)
            if match:
                return numeric(match.group(1))
    return 0


def extract_allocation_rows(page_texts: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    active = False
    pool = ""
    pending = ""
    for text in page_texts:
        if ALLOCATION_SECTION_RE.search(text):
            active = True
        if not active:
            continue
        page_start_count = len(out)
        for raw_line in text.splitlines():
            line = " ".join(raw_line.replace("\u00a0", " ").split())
            if not line:
                continue
            if re.search(r"\bPool\s*A\b|甲組", line, re.IGNORECASE):
                pool = POOL_A
                pending = ""
                continue
            if re.search(r"\bPool\s*B\b|乙組", line, re.IGNORECASE):
                pool = POOL_B
                pending = ""
                continue
            if re.match(r"^(Total|合計)\b", line):
                pending = ""
                continue
            if out and re.search(r"Compliance with|遵守上市規則|PUBLIC FLOAT|公眾持股量", line, re.IGNORECASE):
                active = False
                break
            if pending:
                if ROW_START_RE.match(line) and not pct_match(pending):
                    pending = line
                    if pct_match(pending):
                        row = parse_allocation_row(pool, pending)
                        if row:
                            out.append(row)
                        pending = ""
                    continue
                pending = pending + " " + line
                if pct_match(pending):
                    row = parse_allocation_row(pool, pending)
                    if row:
                        out.append(row)
                    pending = ""
                continue
            if ROW_START_RE.match(line):
                pending = line
                if pct_match(pending):
                    row = parse_allocation_row(pool, pending)
                    if row:
                        out.append(row)
                    pending = ""
        if active and len(out) == page_start_count:
            out.extend(extract_compact_allocation_rows(text))
    return out


def parse_allocation_row(pool: str, line: str) -> dict[str, Any] | None:
    start = ROW_START_RE.match(line)
    pct = pct_match(line)
    if not start or not pct:
        return None
    application_shares = int(clean_number(start.group(1)))
    valid_applications = int(clean_number(start.group(2)))
    if application_shares <= 0 or valid_applications <= 0:
        return None
    basis = line[start.end(2):pct.start()].strip()
    if not looks_like_allocation_basis(basis):
        return None
    return {
        "pool": pool,
        "application_shares": application_shares,
        "valid_applications": valid_applications,
        "basis": basis,
        "pct": float(pct.group(1)),
    }


def extract_compact_allocation_rows(text: str) -> list[dict[str, Any]]:
    normalized = " ".join(text.replace("\u00a0", " ").split())
    start_match = ALLOCATION_SECTION_RE.search(normalized)
    section = normalized[start_match.start():] if start_match else normalized
    stop_match = re.search(r"COMPLIANCE WITH|遵守上市規則|PUBLIC FLOAT|公眾持股量", section, re.IGNORECASE)
    if stop_match:
        section = section[:stop_match.start()]
    rows: list[dict[str, Any]] = []
    for match in COMPACT_ROW_RE.finditer(section):
        basis = " ".join(match.group("basis").split())
        if not looks_like_allocation_basis(basis):
            continue
        prefix = section[:match.start()]
        pool_a_pos = prefix.upper().rfind("POOL A")
        pool_b_pos = prefix.upper().rfind("POOL B")
        pool = POOL_B if pool_b_pos > pool_a_pos else POOL_A if pool_a_pos >= 0 else ""
        rows.append({
            "pool": pool,
            "application_shares": int(clean_number(match.group("shares"))),
            "valid_applications": int(clean_number(match.group("valid"))),
            "basis": basis,
            "pct": float(match.group("pct")),
        })
    return rows


def pct_match(line: str) -> re.Match[str] | None:
    explicit = PCT_EXPLICIT_RE.search(line)
    if explicit:
        return explicit
    trailing = PCT_TRAILING_RE.search(line)
    start = ROW_START_RE.match(line)
    if not trailing or not start:
        return None
    basis = line[start.end(2):trailing.start()].strip()
    if looks_like_allocation_basis(basis):
        return trailing
    return None


def looks_like_allocation_basis(basis: str) -> bool:
    text = " ".join(basis.replace(",", "").split())
    has_share_count = re.search(r"\d+\s*(?:H\s*)?[Ss]hares|\d+\s*(?:股H股|股股份)", text)
    if re.search(r"receive|獲發", text, re.IGNORECASE) and has_share_count:
        return True
    if re.fullmatch(r"\d+\s+(?:H\s+)?[Ss]hares", text):
        return True
    if re.fullmatch(r"\d+\s*(?:股H股|股股份)", text):
        return True
    return False


def allocation_rate_from_basis(basis: str, application_shares: int) -> float:
    text = " ".join(basis.replace(",", "").split())
    if application_shares <= 0:
        return 0
    fixed = re.fullmatch(r"(\d+)\s+(?:H\s+)?[Ss]hares", text)
    if fixed:
        return int(fixed.group(1)) / application_shares
    zh_fixed = re.fullmatch(r"(\d+)(?:股H股|股股份)", text)
    if zh_fixed:
        return int(zh_fixed.group(1)) / application_shares
    plus = re.search(
        r"(\d+) (?:H )?[Ss]hares plus (\d+) out of (\d+)(?: applicants)? to receive (?:an )?additional (\d+) (?:H )?[Ss]hares",
        text,
        re.IGNORECASE,
    )
    if plus:
        base_shares = int(plus.group(1))
        winners = int(plus.group(2))
        valid = int(plus.group(3))
        extra = int(plus.group(4))
        if valid > 0:
            return (base_shares + winners / valid * extra) / application_shares
    simple = re.search(r"(\d+) out of (\d+)(?: applicants)? to receive (\d+) (?:H )?[Ss]hares", text, re.IGNORECASE)
    if simple:
        winners = int(simple.group(1))
        valid = int(simple.group(2))
        shares = int(simple.group(3))
        if valid > 0:
            return winners / valid * shares / application_shares
    zh_plus = re.search(r"(\d+)(?:股H股|股股份).*?(\d+)名申請人中(?:的)?(\d+)名.*?額外(\d+)(?:股H股|股股份)", text)
    if zh_plus:
        base_shares = int(zh_plus.group(1))
        valid = int(zh_plus.group(2))
        winners = int(zh_plus.group(3))
        extra = int(zh_plus.group(4))
        if valid > 0:
            return (base_shares + winners / valid * extra) / application_shares
    zh_simple = re.search(r"(\d+)名(?:申請人)?中(?:的)?(\d+)名獲發(\d+)(?:股H股|股股份)", text)
    if zh_simple:
        valid = int(zh_simple.group(1))
        winners = int(zh_simple.group(2))
        shares = int(zh_simple.group(3))
        if valid > 0:
            return winners / valid * shares / application_shares
    return 0


def mark_b_positions(rows: list[dict[str, str]]) -> None:
    b_rows = [row for row in rows if row.get("allocation_pool") == POOL_B]
    b_rows.sort(key=lambda row: int(row["application_lots"]))
    for index, row in enumerate(b_rows):
        if index == 0:
            row["b_position"] = POSITION_HEAD
        elif index == len(b_rows) - 1:
            row["b_position"] = POSITION_TOP
        else:
            row["b_position"] = POSITION_MID


def cache_pdf(url: str, cache_dir: Path) -> Path:
    filename = re.sub(r"[^A-Za-z0-9_.-]+", "_", url.rsplit("/", 1)[-1])
    path = cache_dir / filename
    if not path.exists() or path.stat().st_size <= 0:
        path.write_bytes(open_url(url))
    return path


def read_tsv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, delimiter="\t"))


def write_merged_tsv(path: Path, existing_rows: list[dict[str, str]], imported: dict[str, list[dict[str, str]]], replace_existing: bool) -> None:
    imported_codes = set(imported)
    if replace_existing:
        rows = [row for row in existing_rows if normalize_code(row.get("stock_code")) not in imported_codes]
    else:
        rows = list(existing_rows)
    for code in sorted(imported_codes):
        rows.extend(imported[code])
    rows.sort(key=lambda row: (row.get("listing_date", ""), row.get("stock_code", ""), int(numeric(row.get("application_lots")))))
    fieldnames = allocation_tsv_fieldnames(existing_rows, imported)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def allocation_tsv_fieldnames(existing_rows: list[dict[str, str]], imported: dict[str, list[dict[str, str]]]) -> list[str]:
    if existing_rows:
        return list(existing_rows[0].keys())
    for rows in imported.values():
        if rows:
            return list(rows[0].keys())
    return []


def stock_row_counts(rows: list[dict[str, str]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        code = normalize_code(row.get("stock_code"))
        if code:
            counts[code] = counts.get(code, 0) + 1
    return counts


def first_number_after(text: str, labels: list[str]) -> float:
    for label in labels:
        match = re.search(label + r"\s+([\d,]+)", text, re.IGNORECASE)
        if match:
            return float(clean_number(match.group(1)))
    return 0


def first_percent_after(text: str, labels: list[str]) -> float:
    for label in labels:
        match = re.search(label + r"\s+([0-9]+(?:\.\d+)?)\s*%", text, re.IGNORECASE)
        if match:
            return float(match.group(1)) / 100
    return 0


def parse_date(value: str) -> dt.date | None:
    if not value:
        return None
    return dt.date.fromisoformat(value)


def parse_code_filter(raw: str) -> list[str]:
    return [code for code in (normalize_code(item) for item in raw.split(",")) if code]


def normalize_code(value: Any) -> str:
    match = re.search(r"\d{1,5}", str(value or ""))
    return match.group(0).zfill(5) if match else ""


def clean_number(value: str) -> str:
    return value.replace(",", "").replace(" ", "")


def numeric(value: Any) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        if math.isnan(float(value)) or math.isinf(float(value)):
            return 0.0
        return float(value)
    match = re.search(r"[-+]?\d+(?:,\d{3})*(?:\.\d+)?|[-+]?\d+(?:\.\d+)?", str(value))
    return float(clean_number(match.group(0))) if match else 0.0


def number(value: float) -> str:
    if value is None or abs(float(value)) < 1e-15:
        return ""
    return f"{float(value):.10f}".rstrip("0").rstrip(".")


def money(value: float) -> str:
    if abs(float(value) - round(float(value))) < 1e-8:
        return str(int(round(float(value))))
    return f"{float(value):.6f}".rstrip("0").rstrip(".")


def clean_text(value: Any) -> str:
    return " ".join(str(value or "").split())


def strip_tags(value: str) -> str:
    return re.sub(r"<[^>]+>", " ", value)


def absolute_hkex_url(href: str) -> str:
    if href.startswith("http"):
        return href
    return HKEX_BASE_URL + href


def open_url(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "text/html,application/pdf,*/*",
            "Accept-Language": "en-US,en;q=0.9,zh-HK;q=0.8,zh;q=0.7",
            "Referer": "https://www.hkexnews.hk/",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read()


if __name__ == "__main__":
    raise SystemExit(main())
