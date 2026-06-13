#!/usr/bin/env python3
"""
Build a recent HK IPO research payload from public listing data.

Sources:
- HKEXnews New Listing Report Excel files for issuer/listing/prospectus data.
- Tencent public daily kline endpoint for post-listing day-1/week-1 labels,
  with Eastmoney as a fallback.

The script emits the same JSON accepted by:
  POST /api/v1/research/hkipo/events
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import http.client
import io
import json
import math
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from statistics import median
from typing import Any

from openpyxl import load_workbook


HKEX_NLR_URLS = {
    2025: "https://www2.hkexnews.hk/-/media/HKEXnews/Homepage/New-Listings/New-Listing-Information/New-Listing-Report/Main/NLR2025_Eng.xlsx",
    2026: "https://www2.hkexnews.hk/-/media/HKEXnews/Homepage/New-Listings/New-Listing-Information/New-Listing-Report/Main/NLR2026_Eng.xlsx",
}
HKEX_ACTIVE_STOCK_ZH_URL = "https://www.hkexnews.hk/ncms/script/eds/activestock_sehk_c.json"

AASTOCKS_LISTED_IPO_URL = "https://www.aastocks.com/en/stocks/market/ipo/listedipo.aspx?s=3&o=0&page={page}"
AASTOCKS_COMPANY_SUMMARY_URL = "https://www.aastocks.com/en/stocks/market/ipo/upcomingipo/company-summary?symbol={code}"
AASTOCKS_INDUSTRY_CACHE = Path("data/hkipo/aastocks_industry_cache.json")
INVALID_INDUSTRIES = {"n/a", "na", "--", "data is not available"}
MANUAL_INDUSTRY_OVERRIDES = {
    "01081": "Offshore wind power equipment",
    "01779": "Biotechnology - Biopharmaceuticals",
    "02290": "Beauty & Toiletries Products Retail",
    "02553": "CCUS / Low-carbon products",
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--as-of", default=dt.date.today().isoformat())
    parser.add_argument("--future-days", type=int, default=0, help="also include IPOs with listing date up to N days after --as-of")
    parser.add_argument("--output", default="data/hkipo_recent_events.json")
    parser.add_argument("--api-base", default="")
    parser.add_argument("--token", default="")
    parser.add_argument("--skip-prices", action="store_true")
    parser.add_argument("--skip-aastocks", action="store_true")
    parser.add_argument("--aastocks-pages", type=int, default=15)
    args = parser.parse_args()

    as_of = dt.date.fromisoformat(args.as_of)
    since = as_of - dt.timedelta(days=args.days)
    events = build_events(
        since,
        as_of,
        future_days=max(0, args.future_days),
        should_fetch_prices=not args.skip_prices,
        should_enrich_aastocks=not args.skip_aastocks,
        aastocks_pages=args.aastocks_pages,
    )

    payload = {"events": events}
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {len(events)} HK IPO events to {output_path}")

    if args.api_base:
        if not args.token:
            raise SystemExit("--token is required when --api-base is set")
        post_payload(args.api_base.rstrip("/") + "/api/v1/research/hkipo/events", args.token, payload)
        print("posted payload to research API")

    return 0


def build_events(
    since: dt.date,
    as_of: dt.date,
    future_days: int,
    should_fetch_prices: bool,
    should_enrich_aastocks: bool,
    aastocks_pages: int,
) -> list[dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    listing_cutoff = as_of + dt.timedelta(days=future_days)
    chinese_name_by_code = fetch_hkex_chinese_stock_names()
    for year, url in HKEX_NLR_URLS.items():
        if year < since.year or year > listing_cutoff.year:
            continue
        for row in parse_hkex_new_listing_report(url):
            listing_date = row["listing_date"]
            if listing_date < since or listing_date > listing_cutoff:
                continue
            row["sources"] = ["hkex_new_listing_report"]
            existing = rows.setdefault(row["stock_code"], row)
            existing["offer_size_hkd"] = existing.get("offer_size_hkd", 0) + row.get("offer_size_hkd", 0)

    listing_stats = {}
    if should_enrich_aastocks:
        listing_stats = fetch_aastocks_listed_ipos(since, as_of, aastocks_pages)
        for row in fetch_aastocks_open_ipos(as_of, listing_cutoff):
            row["sources"] = ["aastocks_open_ipo"]
            existing = rows.setdefault(row["stock_code"], row)
            merge_sources(existing, row.get("sources", []))
            existing.update({key: value for key, value in row.items() if key != "sources" and value not in ("", 0, None)})
        industry_by_code = fetch_aastocks_industries(rows.keys())
        for code, industry in industry_by_code.items():
            if industry and code in rows:
                rows[code]["industry"] = industry

    events: list[dict[str, Any]] = []
    for row in sorted(rows.values(), key=lambda item: (item["listing_date"], item["stock_code"])):
        listed_info = listing_stats.get(row["stock_code"], {})
        day1_return = 0.0
        week1_return = 0.0
        price_labels_found = False
        if should_fetch_prices and row["listing_date"] <= as_of:
            prices = fetch_prices(row["stock_code"], row["listing_date"])
            if prices:
                price_labels_found = True
                offer_price = row["offer_price_hkd"]
                day1_return = safe_return(prices[0]["close"], offer_price)
                week_idx = min(4, len(prices) - 1)
                week1_return = safe_return(prices[week_idx]["close"], offer_price)
        if not price_labels_found and listed_info.get("debut_return") is not None:
            day1_return = listed_info["debut_return"]

        sponsor_score = sponsor_score_from_text(row.get("sponsors", ""))
        board_lot_size = int(listed_info.get("board_lot_size") or row.get("board_lot_size") or 1)
        offer_to_market_cap_pct = safe_ratio(row.get("offer_size_hkd", 0), listed_info.get("market_cap_hkd", 0))
        stage = hkipo_stage(listed_info)
        candidate = {
            "stock_code": row["stock_code"],
            "name": row["name"],
            "name_zh": chinese_name_by_code.get(row["stock_code"], ""),
            "industry": row.get("industry", ""),
            "stage": stage,
            "offer_price_hkd": row["offer_price_hkd"],
            "board_lot_size": board_lot_size,
            "days_locked": max(1, (row["listing_date"] - row["prospectus_date"]).days),
            "offer_size_hkd": row.get("offer_size_hkd", 0),
            "market_cap_hkd": listed_info.get("market_cap_hkd", 0),
            "offer_to_market_cap_pct": offer_to_market_cap_pct,
            "public_offer_pct": 0.10,
            "public_subscription_multiple": listed_info.get("public_subscription_multiple", 0),
            "one_lot_success_rate": listed_info.get("one_lot_success_rate", 0),
            "sponsor_score": sponsor_score,
            "underwriter_score": sponsor_score,
        }
        sources = list(dict.fromkeys(row.get("sources") or ["unknown"]))
        if listed_info:
            sources.append("aastocks_listed_ipo")
        if price_labels_found:
            sources.append("tencent_kline")
        events.append({
            "decision_ms": date_ms(row["prospectus_date"]),
            "listing_ms": date_ms(row["listing_date"]),
            "data_as_of_ms": date_ms(row["prospectus_date"]),
            "source": "+".join(sources),
            "sponsors": row.get("sponsors", ""),
            "candidate": candidate,
            "actual_exit_return_pct": day1_return,
            "actual_week1_return_pct": week1_return,
        })
        time.sleep(0.05)

    add_recent_ipo_features(events)
    return events


def merge_sources(row: dict[str, Any], sources: list[str]) -> None:
    merged = list(row.get("sources") or [])
    for source in sources:
        if source and source not in merged:
            merged.append(source)
    if merged:
        row["sources"] = merged


def parse_hkex_new_listing_report(url: str) -> list[dict[str, Any]]:
    with open_url(url, timeout=30) as response:
        workbook = load_workbook(io.BytesIO(response.read()), data_only=True)
    ws = workbook.active
    out: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for cells in ws.iter_rows(min_row=3, values_only=True):
        marker, code, name, prospectus, listing, sponsors, _, _, funds, offer_price, tranche = cells[:11]
        if isinstance(marker, int) and code:
            current = {
                "stock_code": str(code).zfill(5),
                "name": clean_text(name),
                "prospectus_date": cell_date(prospectus),
                "listing_date": cell_date(listing),
                "sponsors": clean_text(sponsors),
                "offer_size_hkd": numeric(funds),
                "offer_price_hkd": numeric(offer_price),
            }
            if current["offer_price_hkd"] > 0 and current["prospectus_date"] and current["listing_date"]:
                out.append(current)
            continue
        if current is not None and tranche == "(b)":
            current["offer_size_hkd"] += numeric(funds)
    return out


def fetch_hkex_chinese_stock_names() -> dict[str, str]:
    try:
        with open_url(HKEX_ACTIVE_STOCK_ZH_URL, timeout=30) as response:
            records = json.loads(response.read().decode("utf-8"))
    except (OSError, json.JSONDecodeError, http.client.RemoteDisconnected, urllib.error.URLError, TimeoutError):
        return {}
    out: dict[str, str] = {}
    if not isinstance(records, list):
        return out
    for record in records:
        if not isinstance(record, dict):
            continue
        code = str(record.get("c", "")).strip().zfill(5)
        name = clean_text(record.get("n", ""))
        if code and name:
            out[code] = name
    return out


def fetch_aastocks_listed_ipos(since: dt.date, as_of: dt.date, pages: int) -> dict[str, dict[str, Any]]:
    try:
        import pandas as pd
    except ImportError:
        return {}

    out: dict[str, dict[str, Any]] = {}
    stop_date = since - dt.timedelta(days=45)
    for page in range(1, max(1, pages) + 1):
        url = AASTOCKS_LISTED_IPO_URL.format(page=page)
        try:
            with open_url(url, timeout=30, referer="https://www.aastocks.com/") as response:
                tables = pd.read_html(io.BytesIO(response.read()))
        except (ValueError, OSError, http.client.RemoteDisconnected, urllib.error.URLError, TimeoutError):
            continue

        table = next((item for item in tables if item.shape[1] >= 13 and "Name" in str(item.columns)), None)
        if table is None:
            continue

        saw_older_row = False
        for _, record in table.iterrows():
            values = [str(value).strip() if not is_missing(value) else "" for value in record.tolist()]
            if len(values) < 13:
                continue
            code = extract_stock_code(values[1])
            listing_date = parse_date(values[2])
            if not code or listing_date is None:
                continue
            if listing_date < stop_date:
                saw_older_row = True
                continue
            if listing_date > as_of + dt.timedelta(days=7):
                continue

            out[code] = {
                "listing_date": listing_date,
                "board_lot_size": int(numeric(values[3])),
                "market_cap_hkd": market_cap_hkd(values[4]),
                "public_subscription_multiple": numeric(values[7]),
                "applied_lots_for_one_lot": numeric(values[8]),
                "one_lot_success_rate": percent_to_ratio(values[9]),
                "debut_return": percent_to_ratio(values[11]),
            }
        if saw_older_row:
            break
        time.sleep(0.1)
    return out


def fetch_aastocks_open_ipos(as_of: dt.date, listing_cutoff: dt.date) -> list[dict[str, Any]]:
    try:
        import pandas as pd
    except ImportError:
        return []

    try:
        with open_url("https://www.aastocks.com/en/stocks/market/ipo/mainpage.aspx", timeout=30, referer="https://www.aastocks.com/") as response:
            tables = pd.read_html(io.BytesIO(response.read()))
    except (ValueError, OSError, http.client.RemoteDisconnected, urllib.error.URLError, TimeoutError):
        return []

    table = next((item for item in tables if {"Closing Date", "Listing Date", "Offer Price4"}.issubset({str(col) for col in item.columns})), None)
    if table is None:
        return []

    fee_factors: list[float] = []
    for _, record in table.iterrows():
        offer_price_hkd = numeric(record.get("Offer Price4", 0))
        lot_size = numeric(record.get("Lot Size", 0))
        entry_fee = numeric(record.get("Entry Fee", 0))
        if offer_price_hkd > 0 and lot_size > 0 and entry_fee > 0:
            fee_factors.append(entry_fee / (offer_price_hkd * lot_size))
    fee_factor = median(fee_factors) if fee_factors else 0.0

    rows: list[dict[str, Any]] = []
    for _, record in table.iterrows():
        raw_name = clean_text(record.get("Name/Code", ""))
        code = extract_stock_code(raw_name)
        closing_date = parse_date(str(record.get("Closing Date", "")))
        listing_date = parse_date(str(record.get("Listing Date", "")))
        if not code or closing_date is None or listing_date is None:
            continue
        if listing_date < as_of or listing_date > listing_cutoff:
            continue
        offer_price_hkd = open_ipo_offer_price(record, fee_factor)
        if offer_price_hkd <= 0:
            continue
        rows.append({
            "stock_code": code,
            "name": clean_open_ipo_name(raw_name, code),
            "industry": clean_text(record.get("Industry", "")),
            "prospectus_date": closing_date,
            "listing_date": listing_date,
            "sponsors": "",
            "offer_size_hkd": 0,
            "offer_price_hkd": offer_price_hkd,
            "board_lot_size": int(numeric(record.get("Lot Size", 0)) or 1),
        })
    return rows


def open_ipo_offer_price(record: Any, fee_factor: float) -> float:
    offer_price_hkd = numeric(record.get("Offer Price4", 0))
    if offer_price_hkd > 0:
        return offer_price_hkd

    lot_size = numeric(record.get("Lot Size", 0))
    entry_fee = numeric(record.get("Entry Fee", 0))
    if fee_factor <= 0 or lot_size <= 0 or entry_fee <= 0:
        return 0.0
    return round(entry_fee / lot_size / fee_factor, 3)


def clean_open_ipo_name(value: str, code: str) -> str:
    text = re.sub(rf"\s*{re.escape(code)}\.HK.*$", "", value).strip()
    return text or code


def fetch_aastocks_industries(stock_codes: Any) -> dict[str, str]:
    cache = load_industry_cache()
    out: dict[str, str] = {}
    changed = False
    for code in sorted({str(item).zfill(5) for item in stock_codes if item}):
        override = MANUAL_INDUSTRY_OVERRIDES.get(code, "")
        if override:
            if cache.get(code) != override:
                cache[code] = override
                changed = True
            out[code] = override
            continue
        cached = cache.get(code, "")
        if cached:
            out[code] = cached
            continue
        industry = fetch_aastocks_industry(code)
        if industry:
            cache[code] = industry
            out[code] = industry
            changed = True
        time.sleep(0.03)
    if changed:
        AASTOCKS_INDUSTRY_CACHE.parent.mkdir(parents=True, exist_ok=True)
        AASTOCKS_INDUSTRY_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return out


def load_industry_cache() -> dict[str, str]:
    if not AASTOCKS_INDUSTRY_CACHE.exists():
        return {}
    try:
        raw = json.loads(AASTOCKS_INDUSTRY_CACHE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return {
        str(code).zfill(5): industry
        for code, value in raw.items()
        if (industry := valid_industry(value))
    }


def fetch_aastocks_industry(stock_code: str) -> str:
    url = AASTOCKS_COMPANY_SUMMARY_URL.format(code=stock_code)
    try:
        with open_url(url, timeout=20, referer="https://www.aastocks.com/") as response:
            text = response.read().decode("utf-8", errors="ignore")
    except (OSError, http.client.RemoteDisconnected, urllib.error.URLError, TimeoutError):
        return ""

    match = re.search(r"<td>\s*Industry\s*</td>\s*<td[^>]*>(.*?)</td>", text, re.I | re.S)
    if not match:
        return ""
    industry = clean_html_text(match.group(1))
    return valid_industry(industry)


def valid_industry(value: Any) -> str:
    industry = clean_text(value)
    if not industry or industry.lower() in INVALID_INDUSTRIES:
        return ""
    return industry


def clean_html_text(value: str) -> str:
    text = re.sub(r"<[^>]+>", " ", value)
    return clean_text(html.unescape(text))


def add_recent_ipo_features(events: list[dict[str, Any]]) -> None:
    history: list[tuple[int, float]] = []
    for event in sorted(events, key=lambda item: (item["listing_ms"], item["candidate"]["stock_code"])):
        decision_ms = event["decision_ms"]
        prior = [ret for listing_ms, ret in history if listing_ms < decision_ms]
        window = prior[-20:]
        short_window = prior[-5:]
        candidate = event["candidate"]
        if window:
            long_avg = mean(window)
            short_avg = mean(short_window) if short_window else long_avg
            candidate["recent_ipo_avg_return"] = long_avg
            candidate["recent_ipo_win_rate"] = sum(1 for value in window if value > 0) / len(window)
            candidate["recent_ipo_break_rate"] = sum(1 for value in window if value < 0) / len(window)
            candidate["recent_ipo_momentum"] = short_avg - long_avg
            candidate["recent_ipo_return_volatility"] = stddev(window)
        recent_cutoff = decision_ms - 30 * 24 * 60 * 60 * 1000
        candidate["recent_ipo_count_30d"] = sum(1 for listing_ms, _ in history if recent_cutoff <= listing_ms < decision_ms)
        history.append((event["listing_ms"], event["actual_exit_return_pct"]))


def fetch_prices(stock_code: str, listing_date: dt.date) -> list[dict[str, Any]]:
    prices = fetch_tencent_prices(stock_code, listing_date)
    if prices:
        return prices
    return fetch_eastmoney_prices(stock_code, listing_date)


def fetch_tencent_prices(stock_code: str, listing_date: dt.date) -> list[dict[str, Any]]:
    begin = listing_date.strftime("%Y-%m-%d")
    end = (listing_date + dt.timedelta(days=14)).strftime("%Y-%m-%d")
    url = (
        "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
        f"?param=hk{stock_code},day,{begin},{end},20,qfq"
    )
    try:
        with open_url(url, timeout=20, referer="https://gu.qq.com/") as response:
            payload = json.load(response)
    except (http.client.RemoteDisconnected, urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return []

    rows = (((payload.get("data") or {}).get(f"hk{stock_code}") or {}).get("day") or [])
    prices = []
    for row in rows:
        if len(row) < 3:
            continue
        prices.append({
            "date": row[0],
            "open": numeric(row[1]),
            "close": numeric(row[2]),
        })
    return prices


def fetch_eastmoney_prices(stock_code: str, listing_date: dt.date) -> list[dict[str, Any]]:
    begin = listing_date.strftime("%Y%m%d")
    end = (listing_date + dt.timedelta(days=14)).strftime("%Y%m%d")
    url = (
        "https://push2his.eastmoney.com/api/qt/stock/kline/get"
        f"?secid=116.{stock_code}&fields1=f1,f2,f3,f4,f5"
        "&fields2=f51,f52,f53,f54,f55,f56,f57,f58"
        f"&klt=101&fqt=0&beg={begin}&end={end}"
    )
    try:
        with open_url(url, timeout=20, referer="https://quote.eastmoney.com/") as response:
            payload = json.load(response)
    except (http.client.RemoteDisconnected, urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return []

    klines = ((payload.get("data") or {}).get("klines") or [])
    prices = []
    for line in klines:
        parts = line.split(",")
        if len(parts) < 3:
            continue
        prices.append({
            "date": parts[0],
            "open": float(parts[1]),
            "close": float(parts[2]),
        })
    return prices


def open_url(url: str, timeout: int, referer: str = "https://www.hkexnews.hk/") -> Any:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": referer,
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        },
    )
    return urllib.request.urlopen(req, timeout=timeout)


def post_payload(url: str, token: str, payload: dict[str, Any]) -> None:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        if response.status >= 300:
            raise RuntimeError(f"unexpected API status {response.status}")


def cell_date(value: Any) -> dt.date | None:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    return None


def clean_text(value: Any) -> str:
    return " ".join(str(value or "").replace("\n", " ").split())


def is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    text = str(value).strip()
    return text == "" or text.lower() in {"nan", "n/a", "na", "--"}


def extract_stock_code(value: str) -> str:
    match = re.search(r"(\d{5})\.HK", value)
    if not match:
        return ""
    return match.group(1)


def parse_date(value: str) -> dt.date | None:
    text = value.strip()
    if not text:
        return None
    try:
        return dt.datetime.strptime(text[:10], "%Y/%m/%d").date()
    except ValueError:
        return None


def numeric(value: Any) -> float:
    if is_missing(value):
        return 0.0
    if isinstance(value, str):
        text = value.replace(",", "")
        match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
        if not match:
            return 0.0
        value = match.group(0)
    try:
        out = float(value)
    except (TypeError, ValueError):
        return 0.0
    if math.isnan(out) or math.isinf(out):
        return 0.0
    return out


def percent_to_ratio(value: Any) -> float | None:
    if is_missing(value):
        return None
    return numeric(value) / 100


def market_cap_hkd(value: Any) -> float:
    if is_missing(value):
        return 0.0
    text = str(value).replace(",", "")
    parts = re.findall(r"\d+(?:\.\d+)?", text)
    if not parts:
        return 0.0
    if len(parts) >= 2 and "-" in text:
        cap_b = (float(parts[0]) + float(parts[1])) / 2
    else:
        cap_b = float(parts[0])
    return cap_b * 1_000_000_000


def safe_return(price: float, offer_price: float) -> float:
    if price <= 0 or offer_price <= 0:
        return 0.0
    return price / offer_price - 1


def safe_ratio(numerator: float, denominator: float) -> float:
    if numerator <= 0 or denominator <= 0:
        return 0.0
    return numerator / denominator


def mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def stddev(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    avg = mean(values)
    return math.sqrt(sum((value - avg) ** 2 for value in values) / len(values))


def sponsor_score_from_text(value: str) -> float:
    text = value.lower()
    tier1 = ["goldman", "morgan stanley", "j.p. morgan", "jp morgan", "cicc", "china international capital", "citic"]
    tier2 = ["huatai", "haitong", "boci", "ubs", "clsa", "guotai", "ping an"]
    if any(token in text for token in tier1):
        return 0.85
    if any(token in text for token in tier2):
        return 0.70
    return 0.50 if text else 0.0


def hkipo_stage(listed_info: dict[str, Any]) -> str:
    if listed_info.get("one_lot_success_rate") or listed_info.get("public_subscription_multiple"):
        return "post_allocation"
    return "pre_subscription"


def date_ms(value: dt.date) -> int:
    return int(dt.datetime(value.year, value.month, value.day, tzinfo=dt.timezone.utc).timestamp() * 1000)


if __name__ == "__main__":
    raise SystemExit(main())
