"""Macroeconomic vintages. Observation dates never stand in for publication times."""
from __future__ import annotations
import csv
import datetime as dt
import gzip
import io
import json
import math
from functools import lru_cache
from itertools import groupby
import urllib.parse
import urllib.request
import urllib.error
import time
from zoneinfo import ZoneInfo
from .controls import CollectionPaused

from .storage import UTC, day_ms, now_ms, failure_reason, coverage, is_resource_error

SERIES = {
    "DGS2": ("Federal Reserve", "percent"),
    "DGS10": ("Federal Reserve", "percent"),
    "DGS30": ("Federal Reserve", "percent"),
    "BAMLH0A0HYM2": ("ICE BofA HY OAS", "percent"),
    "NFCI": ("Chicago Fed", "index"),
    "DCOILWTICO": ("EIA WTI", "USD/barrel"),
    "DCOILBRENTEU": ("EIA Brent", "USD/barrel"),
    "DTWEXBGS": ("Federal Reserve broad dollar", "index"),
    "GOLDAMGBD228NLBM": ("LBMA gold AM fixing", "USD/ounce"),
}
VIX_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
SOURCE_CAPABILITIES = {
    "BAMLH0A0HYM2": {"source_capability": "HISTORY_LIMITED", "source_history_years": 3,
        "capability_evidence": "https://fred.stlouisfed.org/series/BAMLH0A0HYM2"},
    "GOLDAMGBD228NLBM": {"source_capability": "SOURCE_REMOVED", "removed_since": "2022-01-31",
        "capability_evidence": "https://fred.stlouisfed.org/news/2022/01/ice-benchmark-administration-ltd-iba-data-to-be-removed-from-fred"},
}
OBSERVATION_COLUMNS = ("observation_time", "vintage_start", "collected_at", "value", "quality")


def fred_json(url, log=None, before_request=None):
    for attempt in range(3):
        if before_request is not None:
            before_request()
        try:
            with urllib.request.urlopen(url, timeout=40) as stream:
                return json.load(stream)
        except (urllib.error.URLError, TimeoutError) as exc:
            if isinstance(exc, urllib.error.HTTPError) and exc.code not in (429, 500, 502, 503, 504):
                raise
            if attempt == 2:
                raise
            if log is not None:
                log.event("WARNING", "retry", f"宏观网络请求失败，准备第 {attempt+2} 次尝试")
            time.sleep(2 ** attempt)


def observation(source, series, day, value, unit, collected, ref, start="", end=""):
    return dict(source=source, series=series, instrument_id=series,
                observation_time=day_ms(day), value=value, unit=unit,
                vintage_start=start, vintage_end=end, published_at=None,
                available_at=collected, collected_at=collected,
                visibility="FIRST_OBSERVED_PUBLICATION_TIME_UNKNOWN",
                quality="PASS" if value is not None else "MISSING", raw_ref=ref)


def latest_observations(rows):
    current = {}
    for row in rows:
        previous = current.get(row["observation_time"])
        if previous is None or (row["vintage_start"], row["collected_at"]) > (previous["vintage_start"], previous["collected_at"]):
            current[row["observation_time"]] = row
    return current


def write_fred_observations(store, rows, request):
    """Keep source vintages intact; omit only proven clipping aliases or unchanged snapshots."""
    if not rows:
        return 0
    semantic = ("value", "quality", "unit", "instrument_id", "published_at", "visibility")
    columns = (*OBSERVATION_COLUMNS, "vintage_end", "raw_ref", "unit", "instrument_id", "published_at", "visibility")
    columns = tuple(dict.fromkeys(columns))
    rows = sorted(rows, key=lambda r: (r["observation_time"], r["vintage_start"]))
    existing = store.iter_rows("observations", "source='fred' AND series=? AND observation_time>=? AND observation_time<=?",
        (rows[0]["series"], rows[0]["observation_time"], rows[-1]["observation_time"]),
        columns=columns, order_by=("observation_time", "vintage_start"))

    @lru_cache(maxsize=None)
    def raw_end(ref):
        raw_root = (store.root / "raw").resolve()
        path = (store.root / ref).resolve()
        if not raw_root.is_relative_to(store.root) or not path.is_relative_to(raw_root):
            raise ValueError("FRED raw reference outside raw root")
        if not path.is_file():
            return None
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8") as stream:
            payload = json.load(stream)
        return payload["request"].get("realtime_end") or payload["payload"].get("realtime_end")

    def actual_end(row, boundary):
        end = row["vintage_end"]
        return "" if end in ("", "9999-12-31") or (boundary and end >= boundary) else end

    accepted = []
    groups = iter(groupby(existing, key=lambda r: r["observation_time"]))
    stored_day, stored_rows = next(groups, (None, ()))
    try:
        for day, incoming in groupby(rows, key=lambda r: r["observation_time"]):
            while stored_day is not None and stored_day < day:
                stored_day, stored_rows = next(groups, (None, ()))
            known = list(stored_rows) if stored_day == day else []
            for row in incoming:
                snapshot = "realtime_start" not in request
                predecessors = [r for r in known if snapshot or r["vintage_start"] <= row["vintage_start"]]
                previous = max(predecessors, key=lambda r: (r["vintage_start"], r["collected_at"]), default=None)
                if previous is not None and all(row[k] == previous[k] for k in semantic):
                    if snapshot:
                        continue
                    old_end = actual_end(previous, raw_end(previous["raw_ref"]))
                    new_end = actual_end(row, request.get("realtime_end"))
                    same_period = row["vintage_start"] == previous["vintage_start"]
                    clipped_start = row["vintage_start"] == request["realtime_start"]
                    continuous = not old_end or old_end >= row["vintage_start"]
                    if (same_period or (clipped_start and continuous)) and new_end == old_end:
                        continue
                    if same_period and new_end and not old_end and row["vintage_end"] == previous["vintage_end"]:
                        # Equal dates can gain real closure evidence; raw_ref alone is excluded from the storage revision.
                        row["version"] = "1.1/fred-confirmed-end"
                accepted.append(row)
                known.append(row)
    finally:
        existing.close()
    return store.write("observations", accepted)


def fred_history_coverage(rows, series, start, end):
    first_time, last_time = day_ms(start), day_ms(end)
    current = latest_observations(row for row in rows if first_time <= row["observation_time"] <= last_time)
    observed = {dt.datetime.fromtimestamp(ts / 1000, UTC).date().isoformat(): row for ts, row in current.items()}
    # Check through the last official observation; release lag is checked separately, not filled with invented records.
    finish = max(observed, default=end)
    begin, last = dt.date.fromisoformat(start), dt.date.fromisoformat(finish)
    days = [begin + dt.timedelta(days=i) for i in range(max(0, (last - begin).days + 1))]
    expected = {d.isoformat() for d in days if d.weekday() == 4} if series == "NFCI" else {
        d.isoformat() for d in days if d.weekday() < 5}
    extra = sorted(set(observed) - expected)
    expected.update(extra)  # Official series can include additional dates, such as HY month-end weekends.
    gaps = sorted(expected - set(observed))
    missing = sorted(day for day, row in observed.items() if row["value"] is None and row["quality"] == "MISSING")
    invalid = sorted(day for day, row in observed.items() if not (
        (row["quality"] == "PASS" and row["value"] is not None and math.isfinite(row["value"])) or
        (row["quality"] == "MISSING" and row["value"] is None)))
    valid = [row["observation_time"] for row in observed.values() if row["quality"] == "PASS" and row["value"] is not None]
    return {"history_status": "PASS" if observed and not gaps and not invalid else "BLOCKED_HISTORY_GAPS",
            "frequency": "WEEKLY_ENDING_FRIDAY" if series == "NFCI" else "DAILY_BUSINESS_DAYS",
            "target_start": start, "history_target_end": finish, "expected": len(expected),
            "present": len(expected & set(observed)), "coverage": len(expected & set(observed)) / len(expected) if expected else 0,
            "gaps": gaps, "invalid": invalid, "additional_publication_dates": extra,
            "declared_missing": missing, "declared_missing_count": len(missing), "latest": max(valid, default=None)}


def collect(store, keys, budget, *, now=None, json_request=None, bytes_request=None):
    now = now or dt.datetime.now(UTC)
    # FRED rejects future real-time dates while UTC is already on the next day.
    today = now.astimezone(ZoneInfo("America/Chicago")).date()
    end = today.isoformat()
    first = (today - dt.timedelta(days=3660)).isoformat()
    report = {"status": "PARTIAL", "results": [], "orders_enabled": False,
              "historical_intraday_release_visibility": "BLOCKED_WITHOUT_OFFICIAL_PUBLICATION_TIMESTAMPS"}
    try:
        budget.take()
        if bytes_request is None:
            with urllib.request.urlopen(VIX_URL, timeout=30) as stream:
                payload = stream.read()
        else:
            payload = bytes_request(VIX_URL)
        text = payload.decode("utf-8-sig")
        ref = store.raw("cboe", {"endpoint": "VIX_History.csv"}, {"csv": text})
        observed = now_ms()
        rows = []
        for item in csv.DictReader(io.StringIO(text)):
            day = dt.datetime.strptime(item["DATE"], "%m/%d/%Y").date().isoformat()
            if first <= day <= end:
                value = float(item["CLOSE"])
                if not math.isfinite(value) or value <= 0:
                    raise ValueError("invalid CBOE VIX close: " + day)
                rows.append(observation("cboe", "VIX", day, value, "index", observed, ref))
        if not rows:
            raise ValueError("empty CBOE series")
        count = store.write("observations", rows)
        from .alpaca import latest_session
        target = latest_session(now)
        audit = coverage([{"session": dt.datetime.fromtimestamp(r["observation_time"] / 1000, UTC).date().isoformat(),
                           "quality": r["quality"]} for r in rows], "us_equity", first, target)
        # CBOE publishes some holiday values too; XNYS is a minimum required calendar, not an exclusion list.
        published = audit.pop("unexpected_sessions")
        audit.update(additional_publication_dates=published, calendar="CBOE_OFFICIAL_DATES_WITH_XNYS_MINIMUM")
        audit["expected"] += len(published)
        audit["present"] += len(published)
        audit["coverage"] = audit["present"] / audit["expected"] if audit["expected"] else 0
        audit["status"] = "PASS" if not audit["gaps"] and not audit["invalid"] and not audit["insufficient_history"] else "BLOCKED"
        latest = max(r["observation_time"] for r in rows)
        status = "BLOCKED_STALE_OR_DISCONTINUED" if latest < day_ms(target) else (
            "PASS" if audit["status"] == "PASS" else "BLOCKED_HISTORY_GAPS")
        report["results"].append({**audit, "series": "VIX", "source": "CBOE", "status": status,
                                  "written": count, "latest": latest, "target_end": target,
                                  "update_status": "COMPLETE" if latest >= day_ms(target) else "INCOMPLETE"})
    except CollectionPaused:
        raise
    except Exception as exc:
        if is_resource_error(exc):
            raise
        yielded = isinstance(exc, RuntimeError) and str(exc).startswith('REQUEST_BUDGET_')
        report["results"].append({"series": "VIX", "status": "DEFERRED_REQUEST_BUDGET" if yielded else "FAILED", "reason": failure_reason(exc)})
    if not keys.get("FRED_API_KEY"):
        report["results"] += [{"series": s, "status": "BLOCKED_SOURCE_REMOVED", "update_status": "SOURCE_LIMIT",
                              **SOURCE_CAPABILITIES[s]} if SOURCE_CAPABILITIES.get(s, {}).get("source_capability") == "SOURCE_REMOVED"
                             else {"series": s, "status": "WAIT_CREDENTIALS", "missing": "FRED_API_KEY"} for s in SERIES]
    else:
        for series, (origin, unit) in SERIES.items():
            capability = SOURCE_CAPABILITIES.get(series, {})
            if capability.get("source_capability") == "SOURCE_REMOVED":
                report["results"].append({"series": series, "origin": origin, "status": "BLOCKED_SOURCE_REMOVED",
                    "update_status": "SOURCE_LIMIT", "reason": "OFFICIAL_SERIES_REMOVED; same-basis source required", **capability})
                continue
            try:
                checkpoint = store.root / "checkpoints" / ("macro_" + series + ".json")
                progress = json.loads(checkpoint.read_text(encoding="utf-8")) if checkpoint.exists() else {}
                vintage_supported = progress.get("vintage_history_available", True)
                pending = progress.get("pending_page", {})
                # Ask for vintage changes since our last observation, with a one-day overlap.
                if pending:
                    realtime = pending["realtime_start"]
                elif not progress:
                    realtime = first
                elif not progress.get("complete"):
                    realtime = (dt.date.fromisoformat(progress["completed_realtime_end"]) + dt.timedelta(days=1)).isoformat()
                else:
                    realtime = (dt.date.fromisoformat(progress["completed_realtime_end"]) - dt.timedelta(days=1)).isoformat()
                offset, written, fetched_first = pending.get("offset", 0), 0, pending.get("source_observation_start")
                count = offset + 1
                realtime_end = pending.get("realtime_end") or min(dt.date.fromisoformat(realtime) + dt.timedelta(days=729), today).isoformat()
                observation_start, observation_end = pending.get("observation_start", first), pending.get("observation_end", end)
                while offset < count:
                    params = dict(series_id=series, api_key=keys["FRED_API_KEY"], file_type="json",
                                  observation_start=observation_start, observation_end=observation_end,
                                  realtime_start=realtime, realtime_end=realtime_end, output_type=1,
                                  sort_order="asc", offset=offset, limit=5000)
                    if not vintage_supported:
                        params.pop("realtime_start")
                        params.pop("realtime_end")
                        realtime_end = observation_end
                    budget.take()
                    url = "https://api.stlouisfed.org/fred/series/observations?" + urllib.parse.urlencode(params)
                    fetch = json_request or (lambda url: fred_json(url, getattr(budget, "log", None), getattr(budget, 'on_request', None)))
                    try:
                        payload = fetch(url)
                    except urllib.error.HTTPError as exc:
                        if exc.code != 400:
                            raise
                        detail = json.loads(exc.read())
                        if "does not exist in ALFRED" not in detail.get("error_message", ""):
                            raise
                        vintage_supported = False
                        if getattr(budget, "log", None) is not None:
                            budget.log.event("WARNING", "snapshot", f"{series} 不支持历史版本，改取同一官方序列的当前快照")
                        params.pop("realtime_start", None)
                        params.pop("realtime_end", None)
                        realtime_end = observation_end
                        offset = params["offset"] = 0
                        budget.take()
                        url = "https://api.stlouisfed.org/fred/series/observations?" + urllib.parse.urlencode(params)
                        payload = fetch(url)
                    if not isinstance(payload.get("observations"), list):
                        raise ValueError("invalid FRED observations")
                    safe = {k: v for k, v in params.items() if k != "api_key"}
                    ref = store.raw("fred", safe, payload)
                    observed = now_ms()
                    rows = []
                    for item in payload["observations"]:
                        value = None if item["value"] == "." else float(item["value"])
                        rows.append(observation("fred", series, item["date"], value, unit, observed, ref,
                                                item["realtime_start"], item["realtime_end"]))
                    written += write_fred_observations(store, rows, safe)
                    if rows:
                        fetched_first = min(fetched_first or rows[0]["observation_time"], min(r["observation_time"] for r in rows))
                    count = int(payload["count"])
                    if not rows and offset < count:
                        raise ValueError("nonadvancing FRED page")
                    offset += len(rows)
                    # FRED caps the number of vintage dates per request (2000 for JSON).
                    # Nonoverlapping 730-day real-time windows preserve all returned versions.
                    if offset >= count:
                        progress = {"complete": realtime_end == end,
                            "completed_realtime_end": realtime_end,
                            "vintage_history_available": vintage_supported, "normalization_version": 2}
                    else:
                        progress = {**progress, "complete": False, "normalization_version": 2,
                            "vintage_history_available": vintage_supported,
                            "pending_page": {"realtime_start": realtime, "realtime_end": realtime_end,
                                "observation_start": observation_start, "observation_end": observation_end,
                                "offset": offset, "source_observation_start": fetched_first}}
                    store.save_report("macro_" + series, progress, "checkpoints")
                    if offset >= count and realtime_end < end:
                        realtime = (dt.date.fromisoformat(realtime_end) + dt.timedelta(days=1)).isoformat()
                        realtime_end = min(dt.date.fromisoformat(realtime) + dt.timedelta(days=729), today).isoformat()
                        offset, count = 0, 1
                        observation_start, observation_end = first, end
                current = latest_observations(store.iter_rows("observations", "source='fred' AND series=?", (series,),
                                                             columns=OBSERVATION_COLUMNS))
                dates = [r["observation_time"] for r in current.values() if r["value"] is not None and r["quality"] == "PASS"]
                vintages_available = bool(dates) and vintage_supported
                if not dates:
                    vintage_supported = False
                    # Some official series have current history but no ALFRED vintage observations.
                    # Capture that snapshot as first-observed data, never as a historical release.
                    params = dict(series_id=series, api_key=keys["FRED_API_KEY"], file_type="json",
                                  observation_start=first, observation_end=end, limit=100000)
                    budget.take()
                    url = "https://api.stlouisfed.org/fred/series/observations?" + urllib.parse.urlencode(params)
                    payload = json_request(url) if json_request else fred_json(url, getattr(budget, "log", None), getattr(budget, 'on_request', None))
                    ref = store.raw("fred", {k: v for k, v in params.items() if k != "api_key"}, payload)
                    observed = now_ms()
                    snapshots = [observation("fred", series, item["date"],
                        None if item["value"] == "." else float(item["value"]), unit, observed, ref,
                        item["realtime_start"], item["realtime_end"]) for item in payload["observations"]]
                    written += write_fred_observations(store, snapshots, params)
                    dates = [r["observation_time"] for r in snapshots if r["value"] is not None]
                    if snapshots:
                        fetched_first = min(r["observation_time"] for r in snapshots)
                    store.save_report("macro_" + series, {"complete": True,
                        "completed_realtime_end": end, "vintage_history_available": False, "normalization_version": 2}, "checkpoints")
                    current = latest_observations(store.iter_rows("observations", "source='fred' AND series=?", (series,),
                                                                 columns=OBSERVATION_COLUMNS))
                audit = fred_history_coverage(current.values(), series, first, end)
                if capability.get("source_capability") == "HISTORY_LIMITED":
                    audit["source_unavailable_history_gap_count"] = sum(day_ms(d) < fetched_first for d in audit["gaps"]) if fetched_first else 0
                    audit["source_observation_start"] = fetched_first
                last = audit["latest"]
                max_age = 14 if series == "NFCI" else 7
                stale = last is None or day_ms(end) - last > max_age * 86400000
                report["results"].append({**audit, "series": series, "origin": origin, "transport": "FRED/ALFRED",
                    "status": "BLOCKED_STALE_OR_DISCONTINUED" if stale else audit["history_status"], "written": written,
                    "freshness_status": "BLOCKED_STALE_OR_DISCONTINUED" if stale else "PASS",
                    "update_status": "INCOMPLETE" if stale else "COMPLETE",
                    "latest": last, "vintage_history_available": vintages_available,
                    "publication_time": "UNKNOWN; first observed only", **capability})
            except CollectionPaused:
                raise
            except Exception as exc:
                if is_resource_error(exc):
                    raise
                yielded = isinstance(exc, RuntimeError) and str(exc).startswith('REQUEST_BUDGET_')
                report["results"].append({"series": series, "origin": origin, "status": "DEFERRED_REQUEST_BUDGET" if yielded else "FAILED",
                                           "reason": failure_reason(exc)})
                if budget.exhausted:
                    break
    if len(report["results"]) == len(SERIES) + 1 and all(r["status"] == "PASS" for r in report["results"]):
        report["status"] = "PASS_OBSERVED_ONLY"
    report['sweep_complete'] = len(report['results']) == len(SERIES) + 1
    report['pending_budget'] = any(r['status'] == 'DEFERRED_REQUEST_BUDGET' for r in report['results'])
    updated = report['sweep_complete'] and all(r.get('update_status') in ('COMPLETE', 'SOURCE_LIMIT') for r in report['results'])
    report['update_status'] = ('COMPLETE_WITH_SOURCE_LIMITS' if any(r.get('source_capability') for r in report['results'])
                               else 'COMPLETE') if updated else 'INCOMPLETE'
    store.save_report("macro_collection", report)
    return report


def load_macro(store, series, as_of, *, maximum_age_days):
    from .storage import DataGateError
    rows = store.iter_rows("observations", "series=? AND observation_time<=?", (series, as_of), as_of=as_of)
    good = [r for r in latest_observations(rows).values()
            if r["quality"] == "PASS" and r["value"] is not None and math.isfinite(r["value"])]
    if not good:
        raise DataGateError("no macro observation visible as of decision time")
    latest = max(good, key=lambda r: (r["observation_time"], r["vintage_start"], r["collected_at"]))
    if as_of - latest["observation_time"] > maximum_age_days * 86400000:
        raise DataGateError("macro series stale")
    return latest
