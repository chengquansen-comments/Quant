#!/usr/bin/env python3
"""Apply prospectus feature backfill values to recent HK IPO events.

The default mode is fill-only: existing non-zero event values are left intact.
Use --overwrite when a verified backfill table should replace current event
values.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


SYNC_FIELDS = [
    "sponsor_score",
    "underwriter_score",
    "offer_size_hkd",
    "market_cap_hkd",
    "offer_to_market_cap_pct",
    "cornerstone_pct",
    "old_share_pct",
    "price_to_sales",
    "price_to_earnings",
    "revenue_growth",
    "gross_margin",
    "net_margin",
    "operating_cash_flow_margin",
    "float_pressure",
    "scarcity_adjusted_float",
    "old_share_pressure",
    "use_of_proceeds_growth_pct",
    "quality_x_demand",
]

STRING_SYNC_FIELDS = [
    "sponsors",
]

POSITIVE_ONLY_FIELDS = {
    "offer_size_hkd",
    "market_cap_hkd",
    "offer_to_market_cap_pct",
    "float_pressure",
    "scarcity_adjusted_float",
    "quality_x_demand",
}

ZERO_ALLOWED_WITH_MANUAL_NOTE = {
    "cornerstone_pct",
    "old_share_pct",
    "price_to_sales",
    "price_to_earnings",
    "revenue_growth",
    "gross_margin",
    "net_margin",
    "operating_cash_flow_margin",
    "old_share_pressure",
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", default="data/hkipo_recent_events.json")
    parser.add_argument("--backfill", default="data/hkipo/prospectus_feature_backfill.tsv")
    parser.add_argument("--output", default="data/hkipo_recent_events.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    events_path = Path(args.events)
    data = json.loads(events_path.read_text(encoding="utf-8-sig"))
    backfill = load_backfill(Path(args.backfill))

    updates: dict[str, int] = {field: 0 for field in SYNC_FIELDS}
    updates.update({field: 0 for field in STRING_SYNC_FIELDS})
    touched_codes: set[str] = set()
    for event in data.get("events", []):
        candidate = event.get("candidate") or {}
        code = normalize_code(candidate.get("stock_code"))
        row = backfill.get(code)
        if not row:
            continue
        sponsors = str(row.get("sponsors", "")).strip()
        if sponsors and (args.overwrite or string_event_value_is_missing(candidate.get("sponsors"))):
            candidate["sponsors"] = sponsors
            event["sponsors"] = sponsors
            updates["sponsors"] += 1
            touched_codes.add(code)
        elif sponsors and string_event_value_is_missing(event.get("sponsors")) and not string_event_value_is_missing(candidate.get("sponsors")):
            event["sponsors"] = str(candidate.get("sponsors", "")).strip()
        for field in SYNC_FIELDS:
            if field in {"sponsor_score", "underwriter_score"}:
                ensure_sponsor_score(row, field)
            if not backfill_value_is_usable(row, field):
                continue
            if not args.overwrite and not event_value_is_missing(candidate.get(field)):
                continue
            candidate[field] = parse_number(row.get(field))
            updates[field] += 1
            touched_codes.add(code)

    output_path = Path(args.output)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"updated {len(touched_codes)} stock codes in {output_path}")
    for field, count in updates.items():
        if count:
            print(f"{field}: {count}")
    return 0


def load_backfill(path: Path) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            code = normalize_code(row.get("stock_code"))
            if code:
                out[code] = row
    return out


def backfill_value_is_usable(row: dict[str, str], field: str) -> bool:
    text = str(row.get(field, "")).strip()
    if text == "":
        return False
    value = parse_number(text)
    if value is None:
        return False
    if field in POSITIVE_ONLY_FIELDS:
        return value > 0
    if value == 0 and field in ZERO_ALLOWED_WITH_MANUAL_NOTE:
        return "manual_prospectus_parse:" in str(row.get("notes", ""))
    return True


def ensure_sponsor_score(row: dict[str, str], field: str) -> None:
    if str(row.get(field, "")).strip():
        return
    sponsors = str(row.get("sponsors", "")).strip()
    if not sponsors:
        return
    score = sponsor_score_from_text(sponsors)
    if score > 0:
        row[field] = str(score)


def event_value_is_missing(value: Any) -> bool:
    parsed = parse_number(value)
    return parsed is None or parsed == 0


def string_event_value_is_missing(value: Any) -> bool:
    return str(value or "").strip() == ""


def parse_number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def normalize_code(value: Any) -> str:
    text = str(value or "").strip()
    return text.zfill(5) if text else ""


def sponsor_score_from_text(value: str) -> float:
    text = value.lower()
    tier1 = ["goldman", "morgan stanley", "j.p. morgan", "jp morgan", "cicc", "china international capital", "citic"]
    tier2 = ["huatai", "haitong", "boci", "ubs", "clsa", "guotai", "ping an"]
    if any(token in text for token in tier1):
        return 0.85
    if any(token in text for token in tier2):
        return 0.70
    return 0.50 if text else 0.0


if __name__ == "__main__":
    raise SystemExit(main())
