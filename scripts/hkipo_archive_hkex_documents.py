#!/usr/bin/env python3
"""Archive HKEX raw IPO documents for the current HKIPO research universe.

The script reads `data/hkipo_recent_events.json`, keeps listings on or after the
configured cutoff, searches HKEX title search by stockId, downloads the best
matching raw PDF for:

- new_listing_announcement
- prospectus
- allotment_result

It writes files under `data/hkipo/hkex_documents/<stock_code>/` plus JSON/TSV
manifests for auditability.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


ACTIVE_STOCK_URL = "https://www.hkexnews.hk/ncms/script/eds/activestock_sehk_c.json"
TITLE_SEARCH_URL = "https://www1.hkexnews.hk/search/titlesearch.xhtml?category=0&lang=ZH&market=SEHK&stockId={stock_id}"
TITLE_SEARCH_SERVLET_URL = "https://www1.hkexnews.hk/search/titleSearchServlet.do"
HKEX_BASE_URL = "https://www1.hkexnews.hk"
DEFAULT_INPUT = "data/hkipo_recent_events.json"
DEFAULT_OUTPUT_DIR = "data/hkipo/hkex_documents"
DEFAULT_MANIFEST_JSON = "data/hkipo/hkex_documents_manifest.json"
DEFAULT_MANIFEST_TSV = "data/hkipo/hkex_documents_manifest.tsv"
DEFAULT_WINDOW_DAYS = 15

PDF_LINK_RE = re.compile(r"<a\s+href=[\"']([^\"']+\.pdf)[\"'][^>]*>(.*?)</a>", re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
DATE_IN_URL_RE = re.compile(r"/(20\d{2})/(\d{4})/")

DOC_TYPES = ("new_listing_announcement", "prospectus", "allotment_result")


@dataclass
class EventRow:
    stock_code: str
    name: str
    listing_date: str
    decision_date: str


@dataclass
class SearchDoc:
    url: str
    title: str
    doc_date: str
    doc_id: int = 0


@dataclass
class ManifestRow:
    stock_code: str
    name: str
    listing_date: str
    doc_type: str
    status: str
    title: str = ""
    source_url: str = ""
    local_path: str = ""
    bytes: int = 0
    reason: str = ""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=DEFAULT_INPUT)
    parser.add_argument("--cutoff", default="2025-04-01")
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--manifest-json", default=DEFAULT_MANIFEST_JSON)
    parser.add_argument("--manifest-tsv", default=DEFAULT_MANIFEST_TSV)
    parser.add_argument("--limit", type=int, default=0, help="optional stock limit for smoke tests")
    parser.add_argument("--codes", default="", help="comma-separated stock codes to archive")
    parser.add_argument("--window-days", type=int, default=DEFAULT_WINDOW_DAYS, help="listing-date search window on each side")
    parser.add_argument("--only-missing", action="store_true", help="preserve existing available manifest rows and only fill missing/error rows")
    parser.add_argument("--sleep", type=float, default=0.15, help="seconds between HKEX requests")
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args()

    events = load_events(Path(args.input), args.cutoff)
    if args.codes.strip():
        code_filter = {normalize_code(code) for code in args.codes.split(",") if normalize_code(code)}
        events = [event for event in events if event.stock_code in code_filter]
    if args.limit > 0:
        events = events[: args.limit]
    stock_ids = load_stock_ids(args.timeout)

    output_dir = Path(args.output_dir)
    existing_rows = load_existing_manifest(Path(args.manifest_json)) if args.only_missing else {}
    rows: list[ManifestRow] = []
    for index, event in enumerate(events, start=1):
        if args.only_missing and all(is_available(existing_rows.get((event.stock_code, doc_type))) for doc_type in DOC_TYPES):
            rows.extend(existing_rows[(event.stock_code, doc_type)] for doc_type in DOC_TYPES)
            print(f"[{index}/{len(events)}] {event.stock_code} already complete")
            continue

        stock_id = stock_ids.get(event.stock_code)
        if not stock_id:
            for doc_type in DOC_TYPES:
                existing = existing_rows.get((event.stock_code, doc_type))
                if args.only_missing and is_available(existing):
                    rows.append(existing)
                    continue
                rows.append(ManifestRow(
                    stock_code=event.stock_code,
                    name=event.name,
                    listing_date=event.listing_date,
                    doc_type=doc_type,
                    status="missing",
                    reason="stock_id_not_found",
                ))
            print(f"[{index}/{len(events)}] {event.stock_code} missing stockId")
            continue

        try:
            docs = search_stock_documents(stock_id, event, args.timeout, args.window_days)
        except Exception as exc:
            for doc_type in DOC_TYPES:
                existing = existing_rows.get((event.stock_code, doc_type))
                if args.only_missing and is_available(existing):
                    rows.append(existing)
                    continue
                cached = existing_document(output_dir, event, doc_type)
                if cached:
                    rows.append(cached_manifest_row(event, doc_type, cached, "cached"))
                else:
                    rows.append(ManifestRow(
                        stock_code=event.stock_code,
                        name=event.name,
                        listing_date=event.listing_date,
                        doc_type=doc_type,
                        status="error",
                        reason=f"title_search_failed: {exc}",
                    ))
            print(f"[{index}/{len(events)}] {event.stock_code} title search failed: {exc}")
            continue

        selected = select_documents(docs, event)
        for doc_type, doc in selected.items():
            existing = existing_rows.get((event.stock_code, doc_type))
            if args.only_missing and is_available(existing):
                rows.append(existing)
                continue
            if not doc:
                cached = existing_document(output_dir, event, doc_type)
                if cached:
                    rows.append(cached_manifest_row(event, doc_type, cached, "cached"))
                else:
                    rows.append(ManifestRow(
                        stock_code=event.stock_code,
                        name=event.name,
                        listing_date=event.listing_date,
                        doc_type=doc_type,
                        status="missing",
                        reason="matching_document_not_found",
                    ))
                continue
            local_path = document_path(output_dir, event, doc_type, doc.url)
            status = "cached"
            try:
                if not local_path.exists() or local_path.stat().st_size <= 0:
                    download(doc.url, local_path, args.timeout)
                    status = "downloaded"
                size = local_path.stat().st_size
                rows.append(ManifestRow(
                    stock_code=event.stock_code,
                    name=event.name,
                    listing_date=event.listing_date,
                    doc_type=doc_type,
                    status=status,
                    title=doc.title,
                    source_url=doc.url,
                    local_path=str(local_path).replace("\\", "/"),
                    bytes=size,
                ))
            except Exception as exc:
                cached = existing_document(output_dir, event, doc_type)
                if cached:
                    rows.append(cached_manifest_row(event, doc_type, cached, "cached"))
                else:
                    rows.append(ManifestRow(
                        stock_code=event.stock_code,
                        name=event.name,
                        listing_date=event.listing_date,
                        doc_type=doc_type,
                        status="error",
                        title=doc.title,
                        source_url=doc.url,
                        local_path=str(local_path).replace("\\", "/"),
                        reason=f"download_failed: {exc}",
                    ))
        print(f"[{index}/{len(events)}] {event.stock_code} archived")
        time.sleep(max(0, args.sleep))

    write_manifest(rows, Path(args.manifest_json), Path(args.manifest_tsv))
    summary = summarize(rows)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def load_events(path: Path, cutoff: str) -> list[EventRow]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    seen: set[str] = set()
    rows: list[EventRow] = []
    for event in data.get("events", []):
        candidate = event.get("candidate") or {}
        code = normalize_code(candidate.get("stock_code"))
        if not code or code in seen:
            continue
        listing_date = ms_date(event.get("listing_ms"))
        if not listing_date or listing_date < cutoff:
            continue
        rows.append(EventRow(
            stock_code=code,
            name=str(candidate.get("name") or ""),
            listing_date=listing_date,
            decision_date=ms_date(event.get("decision_ms")),
        ))
        seen.add(code)
    rows.sort(key=lambda item: (item.listing_date, item.stock_code))
    return rows


def load_stock_ids(timeout: int) -> dict[str, int]:
    payload = json.loads(open_url(ACTIVE_STOCK_URL, timeout).decode("utf-8", "ignore"))
    out: dict[str, int] = {}
    for item in payload:
        code = normalize_code(item.get("c"))
        try:
            stock_id = int(float(item.get("i") or 0))
        except (TypeError, ValueError):
            stock_id = 0
        if code and stock_id > 0:
            out[code] = stock_id
    return out


def load_existing_manifest(path: Path) -> dict[tuple[str, str], ManifestRow]:
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("rows", payload if isinstance(payload, list) else [])
    out: dict[tuple[str, str], ManifestRow] = {}
    for row in rows:
        manifest_row = ManifestRow(**{field: row.get(field, "") for field in ManifestRow.__dataclass_fields__})
        out[(manifest_row.stock_code, manifest_row.doc_type)] = manifest_row
    return out


def is_available(row: ManifestRow | None) -> bool:
    return bool(row and row.status in {"cached", "downloaded"} and row.local_path and Path(row.local_path).exists() and Path(row.local_path).stat().st_size > 0)


def search_stock_documents(stock_id: int, event: EventRow, timeout: int, window_days: int) -> list[SearchDoc]:
    listing_date = parse_date(event.listing_date)
    if listing_date:
        try:
            docs = search_stock_documents_by_window(stock_id, listing_date, timeout, window_days)
            if docs:
                return docs
        except Exception:
            pass
    content = open_url(TITLE_SEARCH_URL.format(stock_id=stock_id), timeout).decode("utf-8", "ignore")
    docs: list[SearchDoc] = []
    for href, label in PDF_LINK_RE.findall(content):
        title = clean_text(label)
        url = absolute_url(href)
        docs.append(SearchDoc(url=url, title=title, doc_date=date_from_url(url), doc_id=doc_id_from_url(url)))
    return docs


def search_stock_documents_by_window(stock_id: int, listing_date: dt.date, timeout: int, window_days: int) -> list[SearchDoc]:
    from_date = listing_date - dt.timedelta(days=window_days)
    to_date = listing_date + dt.timedelta(days=window_days)
    params = {
        "sortDir": "1",
        "sortByOptions": "DateTime",
        "category": "0",
        "market": "SEHK",
        "stockId": str(stock_id),
        "documentType": "-1",
        "fromDate": from_date.strftime("%Y%m%d"),
        "toDate": to_date.strftime("%Y%m%d"),
        "title": "",
        "searchType": "0",
        "t1code": "-2",
        "t2Gcode": "-2",
        "t2code": "-2",
        "rowRange": "500",
        "lang": "ZH",
    }
    url = TITLE_SEARCH_SERVLET_URL + "?" + urllib.parse.urlencode(params)
    payload = json.loads(open_url(url, timeout, accept="application/json,*/*").decode("utf-8", "ignore"))
    result = json.loads(payload.get("result") or "[]")
    docs: list[SearchDoc] = []
    for item in result:
        if item.get("FILE_TYPE") != "PDF":
            continue
        link = item.get("FILE_LINK") or ""
        if not link.endswith("_c.pdf"):
            continue
        title = clean_text(" ".join(str(item.get(key) or "") for key in ("TITLE", "LONG_TEXT", "SHORT_TEXT")))
        url = absolute_url(link)
        docs.append(SearchDoc(url=url, title=title, doc_date=date_from_url(url), doc_id=doc_id_from_url(url)))
    return docs


def select_documents(docs: list[SearchDoc], event: EventRow) -> dict[str, SearchDoc | None]:
    result: dict[str, SearchDoc | None] = {doc_type: None for doc_type in DOC_TYPES}
    result["allotment_result"] = select_document(docs, "allotment_result", event)

    offer_docs = sorted(
        [doc for doc in docs if is_offer_document(doc, event)],
        key=lambda doc: (doc.doc_date, doc.doc_id, doc.url),
        reverse=True,
    )
    if offer_docs:
        # In HKEX Chinese filings the prospectus and new-listing announcement are
        # often both titled "全球發售". The prospectus is usually the later/larger
        # numbered PDF on the prospectus date; the announcement is the preceding
        # smaller filing.
        result["prospectus"] = offer_docs[0]
        for doc in offer_docs[1:]:
            if doc.url != offer_docs[0].url:
                result["new_listing_announcement"] = doc
                break
    result["prospectus"] = result["prospectus"] or select_document(docs, "prospectus", event)
    result["new_listing_announcement"] = result["new_listing_announcement"] or select_document(docs, "new_listing_announcement", event)
    return result


def select_document(docs: list[SearchDoc], doc_type: str, event: EventRow) -> SearchDoc | None:
    scored: list[tuple[int, int, SearchDoc]] = []
    listing_date = parse_date(event.listing_date)
    decision_date = parse_date(event.decision_date)
    for doc in docs:
        title = doc.title.lower()
        score = doc_type_score(doc_type, title)
        if score <= 0:
            continue
        doc_date = parse_date(doc.doc_date)
        if doc_date and listing_date:
            days_from_listing = abs((doc_date - listing_date).days)
            if days_from_listing > 120:
                score -= min(30, days_from_listing // 30)
            score -= min(15, days_from_listing // 10)
        if doc_date and decision_date and doc_type in {"new_listing_announcement", "prospectus"}:
            days_from_decision = abs((doc_date - decision_date).days)
            score -= min(10, days_from_decision // 10)
        if "supplemental" in title or "clarification" in title:
            score -= 20
        if "application proof" in title or "post hearing" in title:
            score -= 30
        if score > 0:
            scored.append((score, doc.doc_id, doc))
    if not scored:
        return None
    scored.sort(key=lambda item: (item[0], item[1], item[2].doc_date, item[2].url), reverse=True)
    return scored[0][2]


def doc_type_score(doc_type: str, title: str) -> int:
    if doc_type == "allotment_result":
        if "配發結果" not in title:
            return 0
        score = 100
        if "發售價" in title:
            score += 20
        return score
    if doc_type == "prospectus":
        if not any(token in title for token in ["招股章程", "上市文件", "全球發售"]):
            return 0
        score = 100
        if any(token in title for token in ["招股章程", "上市文件"]):
            score += 20
        return score
    if doc_type == "new_listing_announcement":
        if any(token in title for token in ["配發結果", "招股章程", "上市文件"]):
            return 0
        if "上市公告" in title or "新上市" in title:
            return 110
        if "正式通告" in title:
            return 100
        if "全球發售" in title:
            return 80
        return 0
    return 0


def is_offer_document(doc: SearchDoc, event: EventRow) -> bool:
    title = doc.title
    if not any(token in title for token in ["全球發售", "招股章程", "上市文件"]):
        return False
    if any(token in title for token in ["配發結果", "穩定價格", "申請版本", "聆訊後資料集"]):
        return False
    if event.decision_date and doc.doc_date and abs((parse_date(doc.doc_date) - parse_date(event.decision_date)).days) <= 3:
        return True
    return False


def document_path(output_dir: Path, event: EventRow, doc_type: str, url: str) -> Path:
    doc_id = Path(urllib.parse.urlparse(url).path).name
    name = f"{event.stock_code}_{event.listing_date}_{doc_type}_{doc_id}"
    return output_dir / event.stock_code / name


def existing_document(output_dir: Path, event: EventRow, doc_type: str) -> Path | None:
    folder = output_dir / event.stock_code
    if not folder.exists():
        return None
    matches = sorted(folder.glob(f"{event.stock_code}_{event.listing_date}_{doc_type}_*_c.pdf"))
    for path in matches:
        if path.exists() and path.stat().st_size > 0:
            return path
    return None


def cached_manifest_row(event: EventRow, doc_type: str, path: Path, status: str) -> ManifestRow:
    return ManifestRow(
        stock_code=event.stock_code,
        name=event.name,
        listing_date=event.listing_date,
        doc_type=doc_type,
        status=status,
        local_path=str(path).replace("\\", "/"),
        bytes=path.stat().st_size,
    )


def download(url: str, path: Path, timeout: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = open_url(url, timeout, accept="application/pdf,*/*")
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(raw)
    tmp.replace(path)


def write_manifest(rows: list[ManifestRow], json_path: Path, tsv_path: Path) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps({
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "document_types": list(DOC_TYPES),
        "rows": [asdict(row) for row in rows],
        "summary": summarize(rows),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tsv_path.parent.mkdir(parents=True, exist_ok=True)
    with tsv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(asdict(rows[0]).keys()) if rows else [field.name for field in ManifestRow.__dataclass_fields__.values()], delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))


def summarize(rows: list[ManifestRow]) -> dict[str, Any]:
    summary: dict[str, Any] = {"total_rows": len(rows), "by_doc_type": {}, "by_status": {}}
    for row in rows:
        summary["by_doc_type"].setdefault(row.doc_type, {"total": 0, "available": 0, "missing": 0, "error": 0})
        bucket = summary["by_doc_type"][row.doc_type]
        bucket["total"] += 1
        if row.status in {"downloaded", "cached"}:
            bucket["available"] += 1
        elif row.status == "missing":
            bucket["missing"] += 1
        else:
            bucket["error"] += 1
        summary["by_status"][row.status] = summary["by_status"].get(row.status, 0) + 1
    return summary


def open_url(url: str, timeout: int, accept: str = "*/*") -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": accept,
            "Accept-Language": "zh-HK,zh;q=0.9,en;q=0.8",
            "Referer": "https://www.hkexnews.hk/",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        },
    )
    last_exc: Exception | None = None
    for attempt in range(1, 6):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as exc:
            last_exc = exc
            if attempt == 5:
                break
            time.sleep(1.5 * attempt)
    raise last_exc


def absolute_url(href: str) -> str:
    if href.startswith("http"):
        return href
    if href.startswith("/"):
        return HKEX_BASE_URL + href
    return f"{HKEX_BASE_URL}/{href}"


def clean_text(value: str) -> str:
    return " ".join(TAG_RE.sub(" ", html.unescape(value)).split())


def normalize_code(value: Any) -> str:
    raw = str(value or "").strip()
    digits = re.sub(r"\D", "", raw)
    return digits.zfill(5) if digits else ""


def ms_date(value: Any) -> str:
    try:
        ms = int(value or 0)
    except (TypeError, ValueError):
        return ""
    if ms <= 0:
        return ""
    return dt.datetime.fromtimestamp(ms / 1000, tz=dt.timezone.utc).date().isoformat()


def date_from_url(url: str) -> str:
    match = DATE_IN_URL_RE.search(url)
    if not match:
        return ""
    return f"{match.group(1)}-{match.group(2)[:2]}-{match.group(2)[2:]}"


def doc_id_from_url(url: str) -> int:
    stem = Path(urllib.parse.urlparse(url).path).stem
    match = re.search(r"(\d{5})(?:_c)?$", stem)
    if not match:
        return 0
    return int(match.group(1))


def parse_date(value: str) -> dt.date | None:
    if not value:
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None


if __name__ == "__main__":
    try:
        main()
    except urllib.error.URLError as exc:
        raise SystemExit(f"network error: {exc}") from exc
