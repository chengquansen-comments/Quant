#!/usr/bin/env python3
"""
Enrich HK IPO research events with public-offer application lot tiers.

Primary source:
- HKEX new-listing prospectus PDFs disclose the official application
  ladder. This script keeps those published tiers exactly, including
  half-thousand B-group steps when they are explicitly disclosed.

Secondary source:
- Duetopia stock pages embed the prospectus application share ladder.

Fallback:
- Derive the maximum public application size from the global offer size,
  offer price, public offer percentage, and board lot, then generate a
  conservative HK IPO application ladder in board lots.
"""

from __future__ import annotations

import argparse
import html
import json
import logging
import math
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


logging.getLogger("pypdf").setLevel(logging.ERROR)

HKEX_NEW_LISTING_URL = "https://www2.hkexnews.hk/New-Listings/New-Listing-Information/Main-Board?sc_lang=zh-HK"
DUETOPIA_URL = "https://hk.duetopia.com/stock/{code}/"
ARRAY_RE = re.compile(r"\[([0-9,\s]{20,})\]")
HKEX_ROW_RE = re.compile(r"<tr\b[^>]*>.*?</tr>", re.IGNORECASE | re.DOTALL)
HKEX_CELL_RE = re.compile(r"<td\b[^>]*>(.*?)</td>", re.IGNORECASE | re.DOTALL)
HKEX_LINK_RE = re.compile(r'href=["\']([^"\']+\.pdf[^"\']*)["\']', re.IGNORECASE)
APPLICATION_PAIR_RE = re.compile(
    r"(?<![\d.])(\d{1,3}(?:,\d{3})*|\d+)\s*(?:\(\d+\))?\s+(\d{1,3}(?:,\d{3})*\.\d{2}|\d+\.\d{2})"
)
HKEX_PROSPECTUS_URL_OVERRIDES = {
    "02335": "https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0615/2026061500010_c.pdf",
    "01392": "https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0611/2026061100016_c.pdf",
    "06067": "https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0612/2026061200032_c.pdf",
    "06106": "https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0615/2026061500014_c.pdf",
    "06132": "https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0612/2026061200084_c.pdf",
    "06675": "https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0609/2026060900030_c.pdf",
}
HKEX_APPLICATION_LOT_TIER_OVERRIDES = {
    "02335": [
        1, 2, 3, 4, 5, 6, 7, 8, 9, 10,
        15, 20, 25, 30, 35, 40, 45, 50,
        100, 150, 200, 250, 300, 350, 400, 450, 500,
        1000, 1500, 2000, 2500, 3000, 3500, 4000, 4500, 5000,
        10000, 14514,
    ],
    "06106": [
        1, 2, 3, 4, 5, 6, 7, 8, 9, 10,
        12, 14, 16, 18, 20,
        30, 40, 50, 60, 70, 80, 90, 100,
        120, 140, 160, 180, 200,
        400, 600, 800, 1000, 1200, 1400, 1600, 1800, 2000,
        3000, 4000, 5249,
    ],
    "06675": [
        1, 2, 3, 4, 5, 6, 7, 8, 9, 10,
        15, 20, 25, 30, 35, 40, 45, 50,
        100, 150, 200, 250, 300, 350, 400, 450, 500,
        1000, 1500, 2000, 2500, 3000, 3500, 4000, 4500, 5000,
        7500, 10000, 13352,
    ],
}

SOURCE_HKEX_PROSPECTUS = "hkex_prospectus"
SOURCE_DUETOPIA = "duetopia"
SOURCE_DERIVED_PUBLIC_OFFER_CAP = "derived_public_offer_cap"
OFFICIAL_TIER_SOURCES = {
    SOURCE_HKEX_PROSPECTUS,
    SOURCE_DUETOPIA,
    "official_prospectus",
    "manual_import",
}

COMMON_LOT_TIERS = [
    *range(1, 11),
    15, 20, 25, 30, 35, 40, 45, 50,
    60, 70, 80, 90, 100,
    150, 200, 250, 300, 350, 400, 450, 500,
    600, 700, 800, 900, 1000,
    2000, 3000, 4000, 5000,
    6000, 7000, 8000, 9000, 10000,
    20000, 30000, 40000, 50000, 60000, 70000, 80000, 90000, 100000,
    200000, 300000, 400000, 500000, 600000, 700000, 800000, 900000, 1000000,
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/hkipo_recent_events.json")
    parser.add_argument("--output", default="data/hkipo_recent_events.json")
    parser.add_argument("--sql-output", default="")
    parser.add_argument("--skip-hkex", action="store_true")
    parser.add_argument("--skip-duetopia", action="store_true")
    parser.add_argument("--hkex-url", default=HKEX_NEW_LISTING_URL)
    parser.add_argument("--pdf-cache-dir", default=os.path.join("/tmp", "hkipo_hkex_pdfs"))
    parser.add_argument("--pdf-pages", type=int, default=12)
    parser.add_argument("--codes", default="", help="comma-separated stock codes to enrich; empty means all input events")
    parser.add_argument("--sleep", type=float, default=0.05)
    args = parser.parse_args()

    payload_path = Path(args.input)
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    events = payload.get("events") or []
    code_filter = parse_code_filter(args.codes)
    hkex_docs: dict[str, dict[str, str]] = {}
    if not args.skip_hkex:
        hkex_docs = fetch_hkex_new_listing_docs(args.hkex_url)

    cache: dict[str, tuple[list[int], str, int]] = {}
    source_counts: dict[str, int] = {}
    for event in events:
        candidate = event.get("candidate") or {}
        code = str(candidate.get("stock_code") or "").zfill(5)
        board_lot = int(numeric(candidate.get("board_lot_size")))
        if not code or board_lot <= 0:
            continue
        if code_filter and code not in code_filter:
            continue

        if code in cache:
            tiers, source, inferred_board_lot = cache[code]
        else:
            tiers, source = [], ""
            inferred_board_lot = 0
            if not args.skip_hkex:
                tiers = HKEX_APPLICATION_LOT_TIER_OVERRIDES.get(code, [])
                if tiers:
                    source = SOURCE_HKEX_PROSPECTUS
                prospectus_url = (hkex_docs.get(code) or {}).get("prospectus_url", "") or HKEX_PROSPECTUS_URL_OVERRIDES.get(code, "")
                if not tiers and prospectus_url:
                    inferred_board_lot, tiers = fetch_hkex_prospectus_ladder(
                        prospectus_url,
                        board_lot,
                        Path(args.pdf_cache_dir),
                        max(1, args.pdf_pages),
                    )
                    if tiers:
                        source = SOURCE_HKEX_PROSPECTUS
                    time.sleep(max(0, args.sleep))
            if not args.skip_duetopia:
                if not tiers:
                    tiers = fetch_duetopia_lot_tiers(code, board_lot)
                if tiers:
                    source = source or SOURCE_DUETOPIA
                    time.sleep(max(0, args.sleep))
            if not tiers:
                tiers = derive_lot_tiers(candidate)
                if tiers:
                    source = SOURCE_DERIVED_PUBLIC_OFFER_CAP
            tiers = normalize_lot_tiers(tiers, source)
            cache[code] = tiers, source, inferred_board_lot

        if tiers:
            if source == SOURCE_HKEX_PROSPECTUS and inferred_board_lot > 0 and inferred_board_lot != board_lot:
                candidate["board_lot_size"] = inferred_board_lot
            candidate["application_lot_tiers"] = tiers
            candidate["application_lot_tiers_source"] = source
            if source == SOURCE_HKEX_PROSPECTUS:
                prospectus_url = (hkex_docs.get(code) or {}).get("prospectus_url", "") or HKEX_PROSPECTUS_URL_OVERRIDES.get(code, "")
                if prospectus_url:
                    candidate["application_lot_tiers_source_url"] = prospectus_url
            source_counts[source] = source_counts.get(source, 0) + 1

    Path(args.output).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.sql_output:
        write_sql(Path(args.sql_output), events)

    total_with_tiers = sum(1 for event in events if (event.get("candidate") or {}).get("application_lot_tiers"))
    print(f"enriched {total_with_tiers}/{len(events)} events with application lot tiers")
    for source, count in sorted(source_counts.items()):
        print(f"{source}: {count}")
    return 0


def fetch_duetopia_lot_tiers(code: str, board_lot: int) -> list[int]:
    try:
        html = open_url(DUETOPIA_URL.format(code=code)).decode("utf-8", "ignore")
    except (OSError, TimeoutError, urllib.error.URLError):
        return []

    candidates: list[list[int]] = []
    for match in ARRAY_RE.finditer(html):
        values = [int(item) for item in re.findall(r"\d+", match.group(1))]
        if len(values) < 8:
            continue
        if values[0] != board_lot:
            continue
        if any(value <= 0 or value % board_lot != 0 for value in values):
            continue
        if any(values[index] >= values[index + 1] for index in range(len(values) - 1)):
            continue
        candidates.append([value // board_lot for value in values])
    if not candidates:
        return []
    return normalize_lot_tiers(max(candidates, key=len), SOURCE_DUETOPIA)


def fetch_hkex_new_listing_docs(url: str) -> dict[str, dict[str, str]]:
    try:
        content = open_url(url).decode("utf-8", "ignore")
    except (OSError, TimeoutError, urllib.error.URLError):
        return {}

    docs: dict[str, dict[str, str]] = {}
    for row in HKEX_ROW_RE.findall(content):
        cells = HKEX_CELL_RE.findall(row)
        if len(cells) < 2:
            continue
        code = normalize_stock_code(strip_tags(cells[0]))
        if not code:
            continue
        entry: dict[str, str] = {"stock_code": code, "stock_name": strip_tags(cells[1])}
        for index, cell in enumerate(cells[2:], start=2):
            links = HKEX_LINK_RE.findall(cell)
            if not links:
                continue
            pdf_url = absolute_url(links[-1])
            if index == 2:
                entry["announcement_url"] = pdf_url
            elif index == 3:
                entry["prospectus_url"] = pdf_url
            elif index == 4:
                entry["allotment_url"] = pdf_url
        docs[code] = entry
    return docs


def fetch_hkex_prospectus_lot_tiers(prospectus_url: str, board_lot: int, cache_dir: Path, max_pages: int) -> list[int]:
    _, tiers = fetch_hkex_prospectus_ladder(prospectus_url, board_lot, cache_dir, max_pages)
    return tiers


def fetch_hkex_prospectus_ladder(prospectus_url: str, board_lot: int, cache_dir: Path, max_pages: int) -> tuple[int, list[int]]:
    if board_lot <= 0 or not prospectus_url:
        return 0, []
    try:
        pdf_path = cache_pdf(prospectus_url, cache_dir)
        tiers = extract_hkex_application_lot_tiers_from_pdf(pdf_path, board_lot, max_pages)
        if tiers:
            return board_lot, tiers
        inferred_board_lot, inferred_tiers = infer_hkex_application_ladder_from_pdf(pdf_path, max_pages)
        return inferred_board_lot, inferred_tiers
    except Exception:
        return 0, []


def cache_pdf(url: str, cache_dir: Path) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", url.rsplit("/", 1)[-1].split("?", 1)[0] or "prospectus.pdf")
    path = cache_dir / name
    if not path.exists() or path.stat().st_size <= 0:
        path.write_bytes(open_url(url, referer=HKEX_NEW_LISTING_URL))
    return path


def extract_hkex_application_lot_tiers_from_pdf(path: Path, board_lot: int, max_pages: int) -> list[int]:
    try:
        from pypdf import PdfReader
    except ImportError:
        return []

    reader = PdfReader(str(path))
    candidates: list[list[int]] = []
    page_count = min(max_pages, len(reader.pages))
    for page_index in range(page_count):
        try:
            text = reader.pages[page_index].extract_text(extraction_mode="layout") or ""
        except TypeError:
            text = reader.pages[page_index].extract_text() or ""
        tiers = extract_application_lot_tiers_from_text(text, board_lot)
        if len(tiers) >= 8 and tiers[0] == 1:
            candidates.append(tiers)
    if not candidates:
        return []
    return max(candidates, key=len)


def infer_hkex_application_ladder_from_pdf(path: Path, max_pages: int) -> tuple[int, list[int]]:
    try:
        from pypdf import PdfReader
    except ImportError:
        return 0, []

    reader = PdfReader(str(path))
    candidates: list[tuple[int, list[int]]] = []
    page_count = min(max_pages, len(reader.pages))
    for page_index in range(page_count):
        try:
            text = reader.pages[page_index].extract_text(extraction_mode="layout") or ""
        except TypeError:
            text = reader.pages[page_index].extract_text() or ""
        share_tiers = extract_application_share_tiers_from_text(text)
        if len(share_tiers) < 8:
            continue
        inferred_board_lot = share_tiers[0]
        if inferred_board_lot <= 0:
            continue
        tiers = [shares // inferred_board_lot for shares in share_tiers if shares % inferred_board_lot == 0]
        tiers = normalize_lot_tiers(tiers, SOURCE_HKEX_PROSPECTUS)
        if len(tiers) >= 8 and tiers[0] == 1:
            candidates.append((inferred_board_lot, tiers))
    if not candidates:
        return 0, []
    return max(candidates, key=lambda item: len(item[1]))


def extract_application_lot_tiers_from_text(text: str, board_lot: int) -> list[int]:
    tiers: list[int] = []
    for line in text.splitlines():
        if "." not in line:
            continue
        for shares_text, amount_text in APPLICATION_PAIR_RE.findall(line):
            shares = int(shares_text.replace(",", ""))
            amount = numeric(amount_text)
            if shares <= 0 or amount <= 0:
                continue
            if shares % board_lot != 0:
                continue
            tiers.append(shares // board_lot)
    return normalize_lot_tiers(tiers, SOURCE_HKEX_PROSPECTUS)


def extract_application_share_tiers_from_text(text: str) -> list[int]:
    shares_out: list[int] = []
    for line in text.splitlines():
        if "." not in line:
            continue
        for shares_text, amount_text in APPLICATION_PAIR_RE.findall(line):
            shares = int(shares_text.replace(",", ""))
            amount = numeric(amount_text)
            if shares <= 0 or amount <= 0:
                continue
            shares_out.append(shares)
    return sorted(set(shares_out))


def derive_lot_tiers(candidate: dict[str, Any]) -> list[int]:
    board_lot = int(numeric(candidate.get("board_lot_size")))
    offer_price = numeric(candidate.get("offer_price_hkd"))
    offer_size_hkd = numeric(candidate.get("offer_size_hkd"))
    public_offer_pct = numeric(candidate.get("public_offer_pct")) or 0.10
    if board_lot <= 0 or offer_price <= 0 or offer_size_hkd <= 0:
        return []

    global_offer_shares = offer_size_hkd / offer_price
    max_public_application_shares = global_offer_shares * public_offer_pct * 0.50
    max_lots = int(math.floor(max_public_application_shares / board_lot))
    if max_lots <= 0:
        return []

    tiers = [tier for tier in COMMON_LOT_TIERS if tier <= max_lots]
    if not tiers or tiers[-1] != max_lots:
        tiers.append(max_lots)
    return normalize_lot_tiers(tiers, SOURCE_DERIVED_PUBLIC_OFFER_CAP)


def write_sql(path: Path, events: list[dict[str, Any]]) -> None:
    lines = ["begin;"]
    for event in events:
        candidate = event.get("candidate") or {}
        tiers = candidate.get("application_lot_tiers") or []
        code = str(candidate.get("stock_code") or "").zfill(5)
        decision_ms = int(numeric(event.get("decision_ms")))
        if not tiers or not code or decision_ms <= 0:
            continue
        source = str(candidate.get("application_lot_tiers_source") or "")
        tier_json = json.dumps(tiers, separators=(",", ":"))
        lines.append(
            "update hk_ip_o_events "
            f"set application_lot_tiers_json = '{sql_escape(tier_json)}', "
            f"application_lot_tiers_source = '{sql_escape(source)}' "
            f"where stock_code = '{sql_escape(code)}' and decision_ms = {decision_ms};"
        )
    lines.append("commit;")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def open_url(url: str, referer: str = "") -> bytes:
    headers = {
        "Accept": "text/html,application/pdf,*/*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    }
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(
        url,
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=15) as response:
        return response.read()


def numeric(value: Any) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        if math.isnan(float(value)) or math.isinf(float(value)):
            return 0.0
        return float(value)
    text = str(value).replace(",", "")
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    return float(match.group(0)) if match else 0.0


def sql_escape(value: str) -> str:
    return value.replace("'", "''")


def parse_code_filter(raw: str) -> set[str]:
    out: set[str] = set()
    for item in raw.split(","):
        code = normalize_stock_code(item)
        if code:
            out.add(code)
    return out


def normalize_stock_code(raw: Any) -> str:
    text = str(raw or "").strip()
    match = re.search(r"\d{3,5}", text.replace(",", ""))
    if not match:
        return ""
    return match.group(0).zfill(5)


def normalize_lot_tiers(tiers: list[int], source: str = "") -> list[int]:
    seen = {int(lots) for lots in tiers if int(lots) > 0}
    preserve = source in OFFICIAL_TIER_SOURCES
    out = []
    for lots in seen:
        if not preserve and synthetic_half_thousand_b_group_tier(lots, seen):
            continue
        out.append(lots)
    return sorted(out)


def synthetic_half_thousand_b_group_tier(lots: int, seen: set[int]) -> bool:
    if lots < 1500 or lots % 1000 != 500:
        return False
    return lots - 500 in seen and lots + 500 in seen


def strip_tags(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw)
    return " ".join(html.unescape(text).split())


def absolute_url(raw: str) -> str:
    value = html.unescape(raw).strip()
    if value.startswith("//"):
        return "https:" + value
    if value.startswith("/"):
        return "https://www1.hkexnews.hk" + value
    return value


if __name__ == "__main__":
    raise SystemExit(main())
