#!/usr/bin/env python3
import argparse
import csv
import json
import re
import sys
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

try:
    from pypdf import PdfReader
except Exception as exc:
    raise SystemExit(f"pypdf is required for PDF extraction: {exc}")


@dataclass
class Extraction:
    stock_code: str
    stock_name: str
    listing_date: str
    source_note: str
    pdf_url: str
    pdf_path: str
    text_path: str
    downloaded: bool = False
    public_subscription_multiple: float | None = None
    initial_public_offer_shares: int | None = None
    final_public_offer_shares: int | None = None
    pool_public_offer_shares: int | None = None
    public_final_pct: float | None = None
    margin_subscription_multiple: float | None = None
    margin_found: bool = False
    warnings: list[str] = field(default_factory=list)
    snippets: list[str] = field(default_factory=list)


def hkex_url(source_note: str) -> str | None:
    match = re.search(r"(20\d{11})", source_note or "")
    if not match:
        return None
    doc_id = match.group(1)
    return f"https://www1.hkexnews.hk/listedco/listconews/sehk/{doc_id[:4]}/{doc_id[4:8]}/{doc_id}.pdf"


def int_from_match(pattern: str, text: str) -> int | None:
    m = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    return int(m.group(1).replace(",", ""))


def float_from_match(pattern: str, text: str) -> float | None:
    m = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    return float(m.group(1).replace(",", ""))


def extract_snippets(text: str, patterns: list[str], limit: int = 8) -> list[str]:
    lines = [ln.strip() for ln in text.splitlines()]
    out = []
    for i, line in enumerate(lines):
        if any(re.search(p, line, re.IGNORECASE) for p in patterns):
            start = max(0, i - 2)
            end = min(len(lines), i + 4)
            snippet = " / ".join(x for x in lines[start:end] if x)
            if snippet not in out:
                out.append(snippet)
        if len(out) >= limit:
            break
    return out


def parse_text(text: str) -> dict:
    norm = re.sub(r"[ \t]+", " ", text)
    public_section = norm
    starts = list(re.finditer(r"HONG KONG PUBLIC OFFERING", norm, re.IGNORECASE))
    start = next((m for m in starts if re.search(r"Subscription level|Final number|Number of Offer Shares", norm[m.start():m.start()+2500], re.IGNORECASE)), None)
    if not start:
        start = re.search(r"PUBLIC OFFER", norm, re.IGNORECASE)
    if start:
        public_section = norm[start.start(): start.start() + 5000]

    final_public = int_from_match(r"Final no\. of Offer Shares under the Public Offer\s*([0-9,]+)", public_section)
    if final_public is None:
        final_public = int_from_match(r"Final number of Offer Shares under the Hong Kong Public Offering\s*([0-9,]+)", public_section)
    if final_public is None:
        final_public = int_from_match(r"Number of Offer Shares in Hong Kong Public Offering\s*([0-9,]+)", public_section)
    if final_public is None:
        final_public = int_from_match(r"Number of Offer Shares in Hong Kong Public Offering\s*([0-9,]+)", norm)
    if final_public is None:
        final_public = int_from_match(r"final number of Offer Shares under the Hong Kong Public Offering\s+is\s+([0-9,]+)", norm)

    initial_public = int_from_match(r"No\. of Offer Shares initially available under the\s+Public Offer\s*([0-9,]+)", public_section)
    if initial_public is None:
        initial_public = int_from_match(r"Number of Offer Shares in Hong Kong Public Offering\s*([0-9,]+)", public_section)
    if initial_public is None:
        initial_public = int_from_match(r"Number of Offer Shares in Hong Kong Public Offering\s*([0-9,]+)", norm)
    public_sub = float_from_match(r"Subscription level\s*([0-9,.]+)\s*times", public_section)
    public_pct = float_from_match(r"% of Offer Shares under the Public Offer to the\s+Global Offering\s*([0-9,.]+)%", public_section)
    if public_pct is not None:
        public_pct = public_pct / 100.0
    if public_pct is None:
        public_pct = float_from_match(r"representing approximately\s+([0-9,.]+)%\s+of the total number of Offer Shares", norm)
        if public_pct is not None:
            public_pct = public_pct / 100.0

    margin_patterns = [r"margin", r"孖展", r"financing application", r"financing subscription"]
    margin_snippets = extract_snippets(norm, margin_patterns, limit=5)
    useful_margin = [s for s in margin_snippets if re.search(r"margin|孖展", s, re.IGNORECASE)]

    return {
        "public_subscription_multiple": public_sub,
        "initial_public_offer_shares": initial_public,
        "final_public_offer_shares": final_public,
        "pool_public_offer_shares": final_public // 2 if final_public and final_public % 2 == 0 else None,
        "public_final_pct": public_pct,
        "margin_subscription_multiple": None,
        "margin_found": bool(useful_margin),
        "snippets": extract_snippets(norm, [r"PUBLIC OFFER", r"Subscription level", r"Final no\. of Offer Shares", r"final number of Offer Shares under the Hong Kong Public Offering"], limit=8) + useful_margin,
    }


def load_template(path: Path, limit: int) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    out = []
    for row in rows:
        note = row.get("source_note", "")
        if "HKEX" not in note:
            continue
        out.append(row)
        if limit and len(out) >= limit:
            break
    return out


def download(url: str, path: Path) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > 0:
        return False
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        path.write_bytes(resp.read())
    return True


def pdf_text(pdf_path: Path, text_path: Path) -> str:
    text_path.parent.mkdir(parents=True, exist_ok=True)
    if text_path.exists() and text_path.stat().st_size > 0:
        return text_path.read_text(encoding="utf-8")
    reader = PdfReader(str(pdf_path))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    text_path.write_text(text, encoding="utf-8")
    return text


def render_md(report: dict) -> str:
    lines = [
        "# HKIPO Allocation HKEX Source Extraction",
        "",
        f"- generated_at: `{report['generated_at']}`",
        f"- template: `{report['template_path']}`",
        f"- rows: `{report['rows']}`",
        f"- downloaded: `{report['downloaded']}`",
        f"- final_public_suggestions: `{report['final_public_suggestions']}`",
        f"- margin_suggestions: `{report['margin_suggestions']}`",
        "",
        "## Conclusion",
        "",
        "- HKEX allotment result PDFs can support final/pool public offer share backfill when the text pattern is present.",
        "- HKEX allotment result PDFs do not provide broker margin subscription multiples in the sampled rows, so margin_subscription_multiple is intentionally left blank.",
        "",
        "## Suggestions",
        "",
        "| stock | source | public_sub_pdf | final_public | pool_public | public_pct | margin_found | warnings |",
        "|---|---|---:|---:|---:|---:|---|---|",
    ]
    for item in report["extractions"]:
        lines.append(
            "| {stock_code} | {source_note} | {public_subscription_multiple} | {final_public_offer_shares} | {pool_public_offer_shares} | {public_final_pct} | {margin_found} | {warnings} |".format(
                stock_code=item["stock_code"],
                source_note=item["source_note"],
                public_subscription_multiple="" if item.get("public_subscription_multiple") is None else f"{item['public_subscription_multiple']:.4f}",
                final_public_offer_shares="" if item.get("final_public_offer_shares") is None else item["final_public_offer_shares"],
                pool_public_offer_shares="" if item.get("pool_public_offer_shares") is None else item["pool_public_offer_shares"],
                public_final_pct="" if item.get("public_final_pct") is None else f"{item['public_final_pct']:.6f}",
                margin_found=str(item.get("margin_found", False)).lower(),
                warnings="; ".join(item.get("warnings") or []),
            )
        )
    lines.extend(["", "## Snippets", ""])
    for item in report["extractions"]:
        lines.append(f"### {item['stock_code']} {item['source_note']}")
        for snippet in item.get("snippets") or []:
            lines.append(f"- {snippet[:500]}")
        lines.append("")
    return "\n".join(lines)


def write_suggestions(path: Path, template_path: Path, extractions: list[Extraction]) -> None:
    with template_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
        fieldnames = f.readline if False else rows[0].keys() if rows else []
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    by_code = {e.stock_code: e for e in extractions}
    out_rows = []
    for row in rows:
        e = by_code.get(row.get("stock_code", ""))
        if not e:
            continue
        suggested = dict(row)
        if not (row.get("current_final_public_offer_shares") or "").strip() and e.final_public_offer_shares:
            suggested["fill_final_public_offer_shares"] = str(e.final_public_offer_shares)
        if not (row.get("current_pool_public_offer_shares") or "").strip() and e.pool_public_offer_shares:
            suggested["fill_pool_public_offer_shares"] = str(e.pool_public_offer_shares)
        if not (row.get("current_public_final_pct") or "").strip() and e.public_final_pct is not None:
            suggested["fill_public_final_pct"] = f"{e.public_final_pct:.8f}"
        if any((suggested.get(c) or "").strip() for c in ["fill_final_public_offer_shares", "fill_pool_public_offer_shares", "fill_public_final_pct"]):
            out_rows.append(suggested)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(out_rows)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--template", default="data/hkipo/allocation_feature_backfill_template.tsv")
    parser.add_argument("--pdf-dir", default="data/hkipo/source_pdfs")
    parser.add_argument("--text-dir", default="data/hkipo/source_text")
    parser.add_argument("--json", default="data/hkipo/allocation_hkex_source_extraction.json")
    parser.add_argument("--md", default="data/hkipo/allocation_hkex_source_extraction.md")
    parser.add_argument("--suggestions", default="data/hkipo/allocation_feature_backfill_hkex_suggestions.tsv")
    parser.add_argument("--limit", type=int, default=40)
    args = parser.parse_args()

    template_path = Path(args.template)
    rows = load_template(template_path, args.limit)
    extractions: list[Extraction] = []
    downloaded_count = 0
    for row in rows:
        url = hkex_url(row.get("source_note", ""))
        if not url:
            continue
        doc_id = re.search(r"(20\d{11})", row.get("source_note", "")).group(1)
        pdf_path = Path(args.pdf_dir) / f"{doc_id}.pdf"
        text_path = Path(args.text_dir) / f"{doc_id}.txt"
        ext = Extraction(
            stock_code=row.get("stock_code", ""),
            stock_name=row.get("stock_name", ""),
            listing_date=row.get("listing_date", ""),
            source_note=row.get("source_note", ""),
            pdf_url=url,
            pdf_path=str(pdf_path),
            text_path=str(text_path),
        )
        try:
            ext.downloaded = download(url, pdf_path)
            if ext.downloaded:
                downloaded_count += 1
            parsed = parse_text(pdf_text(pdf_path, text_path))
            for key, value in parsed.items():
                setattr(ext, key, value)
            if ext.final_public_offer_shares is None:
                ext.warnings.append("missing_final_public_offer_shares_pattern")
            if ext.margin_subscription_multiple is None:
                ext.warnings.append("margin_subscription_multiple_not_in_hkex_pdf")
        except Exception as exc:
            ext.warnings.append(f"extract_failed:{exc}")
        extractions.append(ext)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "template_path": str(template_path),
        "rows": len(extractions),
        "downloaded": downloaded_count,
        "final_public_suggestions": sum(1 for e in extractions if e.final_public_offer_shares),
        "margin_suggestions": sum(1 for e in extractions if e.margin_subscription_multiple),
        "extractions": [asdict(e) for e in extractions],
    }
    Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(args.md).write_text(render_md(report), encoding="utf-8")
    write_suggestions(Path(args.suggestions), template_path, extractions)
    print(f"hkex_source_extraction rows={len(extractions)} downloaded={downloaded_count} final_public_suggestions={report['final_public_suggestions']} margin_suggestions={report['margin_suggestions']}")
    print(f"wrote {args.json}\nwrote {args.md}\nwrote {args.suggestions}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
