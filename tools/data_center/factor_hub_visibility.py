"""Provenance checks and time contracts for the historical factor reader."""
from collections import defaultdict
from pathlib import Path
import datetime as dt
import gzip
import hashlib
import json
import re

from .storage import UTC, expected_sessions, xnys_calendar

DAY_MS = 86400000
BINANCE_GRACE_MS = 5000
RECORDED_BUFFER_MS = 900000
MODES = {"strict": "recorded", "reconstructed": "reconstructed", "archive": "exploratory"}
SOURCES = {
    "spot": "/api/v3/klines",
    "mark": "/fapi/v1/markPriceKlines",
}
POLICIES = {
    "exchange_spot": {
        "reconstructed": "verified-raw-binance-completed-interval/v1",
        "evidence": "https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams#klinecandlestick-streams-for-utc",
    },
    "exchange_mark": {
        "reconstructed": "verified-raw-binance-mark-completed-interval/v1",
        "evidence": "https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Mark-Price-Kline-Candlestick-Data",
    },
    "equity_price": {
        "reconstructed": "blocked-split-history-no-vintage-tape",
        "evidence": "https://docs.alpaca.markets/us/reference/stockbars",
    },
    "equity_distributions": {
        "reconstructed": "blocked-no-verified-first-release-and-correction-record",
        "evidence": "https://docs.alpaca.markets/us/reference/corporateactions",
    },
    "macro": {"reconstructed": "recorded-only-no-inferred-release-time"},
    "funding": {"reconstructed": "recorded-only-settlement-is-not-publication"},
    "fundamental": {"reconstructed": "blocked-no-reviewed-release-and-restatement-series"},
    "on_chain": {"reconstructed": "blocked-no-reviewed-confirmation-reorg-vintage"},
}


def date_ms(day):
    return int(dt.datetime.combine(day, dt.time(), UTC).timestamp() * 1000)


def natural_clock(market):
    if market=="z2_native":
        return "z2_utc20"
    if market=="z2_common":
        return "z2_xnys_close"
    return "xnys_close" if market == "us_equity" else "utc_close"


def sessions_for(market, from_day, to_day, as_of, clock="", decision_at=0, delay=0, detailed=False):
    clock = clock or natural_clock(market)
    calendar = "us_equity" if clock in ("xnys_close", "z2_xnys_close") else "spot"
    cal = xnys_calendar() if calendar == "us_equity" else None
    week_first = from_day - dt.timedelta(days=from_day.weekday())
    week_last = to_day + dt.timedelta(days=6-to_day.weekday())
    # Include enough calendar beyond the query end to resolve next eligible execution.
    schedule_end = week_last + dt.timedelta(days=(delay or 1)*3+8) if detailed else week_last
    full = expected_sessions(calendar, week_first.isoformat(), schedule_end.isoformat())
    dates = [dt.date.fromisoformat(day) for day in full]
    weeks = [day.isocalendar()[:2] for day in dates]
    result = []
    limit = min(as_of, decision_at) if decision_at else as_of
    for i, (day, iso_day) in enumerate(zip(dates, full)):
        if not from_day <= day <= to_day:
            continue
        if cal:
            opening = int(cal.session_open(iso_day).timestamp() * 1000)
            close = int(cal.session_close(iso_day).timestamp() * 1000)
        elif clock == "z2_utc20":
            close = date_ms(day) + 20 * 3600000
            opening = close - DAY_MS
        else:
            opening = date_ms(day)
            close = opening + DAY_MS - 1
        native = clock.startswith("z2_")
        cutoff = close if native else close + RECORDED_BUFFER_MS
        if close > limit:
            continue
        session = {"day": iso_day, "close_at": close,
                   "week_end": i+1 == len(full) or weeks[i+1] != weeks[i],
                   "week_start": i == 0 or weeks[i-1] != weeks[i]}
        if detailed:
            target = full[i+(delay or 1)]
            if cal:
                boundary = cal.session_close(target) if native else cal.session_open(target)
                execute = int(boundary.timestamp() * 1000)
            else:
                execute = date_ms(dates[i+(delay or 1)]) + (20 * 3600000 if native else DAY_MS - 1)
            session.update(period_start_at=opening, decision_at=close, information_cutoff_at=min(cutoff, limit),
                           execution_at=execute)
        result.append(session)
    return result


def evidence_view(market, mode, clock, basis):
    return {"data_mode": mode, "evidence_grade": MODES[mode], "decision_clock": clock,
            "return_basis": basis, "source_models": POLICIES,
            "bar_model": ("latest-complete-crypto-visible-by-xnys-close-with-equity-archive/v1" if market=="z2_common" else
                          "verified-z2-native-frozen-exchange-input/v1" if clock=="z2_utc20" and mode!="strict" else
                          "verified-sip-cash-distribution-archive/v1" if basis=="total_return" else
                          POLICIES["exchange_"+market]["reconstructed"]
                          if mode == "reconstructed" and market in SOURCES else
                          "recorded-first-local-observation" if mode == "strict" else
                          "exploratory-frozen-archive" if mode == "archive" else
                          POLICIES["equity_price"]["reconstructed"]),
            "reconstruction_limitation": "Official OHLC can be corrected by its source. First publication and original revisions are unknown unless a recorded tape is present."}


class BinanceRawProof:
    """Verify the retained raw REST payload and its content-addressed identity once per page."""
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.pages = {}

    def verify(self, row):
        ref = row.get("raw_ref") or ""
        if ref not in self.pages:
            self.pages[ref] = self._read(ref)
        request, rows = self.pages[ref]
        if request.get("endpoint") != SOURCES[row["market"]] or request.get("symbol") != row["symbol"]:
            return False
        source = rows.get(row["open_time"])
        return source == (row["close_time"], row["open"], row["high"], row["low"], row["close"],
                          row["volume"], row["quote_volume"])

    def _read(self, ref):
        path = (self.root / ref).resolve()
        parent = (self.root / "raw" / "binance").resolve()
        if not parent.is_relative_to(self.root) or path.parent != parent or not re.fullmatch(r"[0-9a-f]{64}\.json(?:\.gz)?", path.name):
            return {}, {}
        try:
            content = path.read_bytes()
            payload = gzip.decompress(content) if path.suffix == ".gz" else content
            if hashlib.sha256(payload).hexdigest() != path.name.split(".")[0]:
                return {}, {}
            doc = json.loads(payload)
            request = doc["request"]
            if doc["source"] != "binance" or request.get("endpoint") not in SOURCES.values():
                return {}, {}
            spot = request["endpoint"] == SOURCES["spot"]
            rows = {}
            for row in doc["payload"]:
                start, end = int(row[0]), int(row[6])
                if start in rows:
                    return {}, {}
                rows[start] = (end, *(float(v) for v in row[1:6]), float(row[7]) if spot else None)
            return request, rows
        except (OSError, ValueError, TypeError, KeyError, IndexError, EOFError):
            return {}, {}
