"""Local SIP backfill/refresh, preserving inactive identities and immutable revisions."""
from __future__ import annotations
import datetime as dt
import json
import hashlib
import urllib.parse
import urllib.error
import time
from zoneinfo import ZoneInfo

from .sources import CORE_US, PRIORITY_US, upstream
from .controls import CollectionPaused
from .storage import UTC, canonical, coverage, day_ms, now_ms, xnys_calendar, failure_reason, is_resource_error


def latest_session(now):
    local = now.astimezone(ZoneInfo("America/New_York"))
    day = local.date() if local.hour >= 18 else local.date() - dt.timedelta(days=1)
    return xnys_calendar().date_to_session(day.isoformat(), direction="previous").date().isoformat()


def bar_row(symbol, asset_id, row, collected, raw_ref):
    session = row[0]
    cal = xnys_calendar()
    # Upstream bars are session dates. Preserve exchange hours separately, including early closes and DST.
    opened = int(cal.session_open(session).timestamp() * 1000)
    closed = int(cal.session_close(session).timestamp() * 1000)
    return dict(source="alpaca", market="us_equity", instrument_id=asset_id, symbol=symbol,
                interval="1d", adjustment="split", session=session, open_time=opened, close_time=closed,
                open=row[1], high=row[2], low=row[3], close=row[4], volume=row[5], quote_volume=None,
                available_at=collected, collected_at=collected, visibility="FIRST_OBSERVED",
                quality="PASS", raw_ref=raw_ref)


def asset_coverage(rows, asset, start, end):
    """Observed endpoints are not evidence of listing or delisting dates."""
    sessions = sorted(r["session"] for r in rows if start <= r["session"] <= end)
    first = max(start, sessions[0]) if sessions else start
    last = min(end, sessions[-1]) if sessions and asset["status"] != "active" else end
    audit = coverage(rows, "us_equity", first, last)
    expected = xnys_calendar().sessions_in_range(start, end)
    full_start = expected[0].date().isoformat()
    full_end = expected[-1].date().isoformat()
    unknown = not sessions or first > full_start or last < full_end
    audit["lifecycle_status"] = "UNKNOWN_BOUNDARIES" if unknown else "TARGET_WINDOW_COVERED"
    audit["observed_window_status"] = audit["status"]
    if unknown and audit["status"] == "PASS":
        audit["status"] = "BLOCKED_LIFECYCLE_UNKNOWN"
    if unknown:
        audit["reason"] = "UNVERIFIED_ASSET_LIFECYCLE_BOUNDARIES"
    audit["unverified_prefix"] = first > full_start
    audit["unverified_suffix"] = last < full_end
    return audit


def result_summary(result, checkpoint):
    # Full gap lists live once in the per-asset checkpoint, not in every progress report.
    return {**{k: v for k, v in result.items() if k != "gaps"},
            "gap_count": len(result.get("gaps", [])), "checkpoint": checkpoint}


def collect(store, keys, budget, *, repair=False, now=None, request=None):
    if not keys.get("APCA_API_KEY_ID") or not keys.get("APCA_API_SECRET_KEY"):
        return {"status": "WAIT_CREDENTIALS", "missing": [k for k in
                ("APCA_API_KEY_ID", "APCA_API_SECRET_KEY") if not keys.get(k)], "orders_enabled": False}
    history = upstream("history_shard_batch")
    api = upstream("broad_universe")
    now = now or dt.datetime.now(UTC)
    end = latest_session(now)
    repair_day = now.astimezone(ZoneInfo('Asia/Shanghai')).date()
    repair_cycle = (repair_day - dt.timedelta(days=repair_day.weekday())).isoformat() if repair else None
    start = (dt.date.fromisoformat(end).replace(year=dt.date.fromisoformat(end).year - 10)
             if not end.endswith("02-29") else dt.date(int(end[:4]) - 10, 2, 28)).isoformat()
    key, secret = keys["APCA_API_KEY_ID"], keys["APCA_API_SECRET_KEY"]
    request = request or api.request_json
    def fetch(url, key, secret):
        for attempt in range(3):
            budget.take()
            try:
                payload = request(url, key, secret)
                break
            except (urllib.error.URLError, TimeoutError):
                if attempt == 2:
                    raise
                if getattr(budget, "log", None) is not None:
                    budget.log.event("WARNING", "retry", f"网络请求失败，准备第 {attempt+2} 次尝试")
                time.sleep(2 ** attempt)
        ref = store.raw("alpaca", {"url": url}, payload)
        return payload
    # Do not use upstream prepare_universe: it intentionally excludes inactive assets.
    assets = None
    errors = []
    for base in api.ASSET_BASES:
        try:
            active = fetch(base + "/v2/assets?asset_class=us_equity&status=active", key, secret)
            inactive = fetch(base + "/v2/assets?asset_class=us_equity&status=inactive", key, secret)
            if not isinstance(active, list) or not active or not isinstance(inactive, list):
                raise ValueError("empty or invalid asset metadata")
            assets = active + inactive
            break
        except PermissionError as exc:
            errors.append(str(exc))
    if assets is None:
        raise RuntimeError("asset metadata permission failed: " + ",".join(errors))
    collected = now_ms()
    ref = store.raw("alpaca", {"endpoint": "assets", "status": "all"}, assets)
    metadata = []
    for asset in assets:
        if asset.get("class", asset.get("asset_class")) != "us_equity":
            continue
        symbol = asset.get("symbol", "")
        if not symbol or not asset.get("id"):
            raise ValueError("missing Alpaca identity")
        metadata.append(dict(source="alpaca", market="us_equity", instrument_id=asset["id"],
                             symbol=symbol, status=asset.get("status", "unknown"), metadata=canonical(asset).decode(),
                             available_at=collected, collected_at=collected, raw_ref=ref))
    store.write("assets", metadata)
    all_assets = store.rows("assets", "source='alpaca'")
    eligible = [a for a in all_assets if api.SYMBOL_REGEX.fullmatch(a["symbol"])]
    # Union of every observed asset and fixed pools. A removed listing never deletes its historical rows.
    priority = list(dict.fromkeys(PRIORITY_US + CORE_US))
    by_symbol = {}
    for asset in eligible:
        by_symbol.setdefault(asset["symbol"], []).append(asset)
    missing_priority = sorted(set(priority) - set(by_symbol))
    ordered = sorted(eligible, key=lambda a: (priority.index(a["symbol"]) if a["symbol"] in priority else len(priority),
                                             a["status"] != "active", a["symbol"], a['instrument_id']))
    active_count = sum(a['status'] == 'active' for a in all_assets)
    unsupported = sorted(a['symbol'] for a in all_assets if not api.SYMBOL_REGEX.fullmatch(a['symbol']))
    progress_name = 'alpaca_' + ('repair' if repair else 'daily') + '_progress'
    progress_path = store.root / 'checkpoints' / (progress_name + '.json')
    progress = json.loads(progress_path.read_text(encoding='utf-8')) if progress_path.exists() else {}
    fingerprint = hashlib.sha256(canonical({'assets': sorted((a['instrument_id'], a['symbol'], a['status']) for a in all_assets),
        'order': [a['instrument_id'] for a in ordered], 'priority': priority})).hexdigest()
    window = {'target_start': start, 'target_end': end, 'repair_cycle': repair_cycle, 'universe_fingerprint': fingerprint}
    counts = ('seen_count', 'active_pass_count', 'repair_scan_count', 'history_pass_count', 'lifecycle_unknown_count')
    valid_progress = (all(progress.get(k) == v for k, v in window.items())
        and all(isinstance(progress.get(k), int) and 0 <= progress[k] <= len(ordered) for k in counts)
        and all(progress[k] <= progress['seen_count'] for k in counts))
    if valid_progress:
        expected_next = ordered[progress['seen_count']]['instrument_id'] if progress['seen_count'] < len(ordered) else None
        valid_progress = progress.get('next_instrument_id') == expected_next
    goal_complete = valid_progress and bool(ordered) and progress['seen_count'] == len(ordered) and not missing_priority and (
        progress['repair_scan_count'] == len(ordered) and not unsupported if repair
        else active_count > 0 and progress['active_pass_count'] == active_count)
    if not valid_progress or (progress['seen_count'] == len(ordered) and not goal_complete):
        progress = {**window, **dict.fromkeys(counts, 0),
                    'next_instrument_id': ordered[0]['instrument_id'] if ordered else None}
    priors = {}
    def previous(asset):
        ident = asset['instrument_id']
        if ident not in priors:
            path = store.root / 'checkpoints' / ('alpaca_' + hashlib.sha256(ident.encode()).hexdigest() + '.json')
            priors[ident] = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        return priors[ident]
    def reusable(asset, prior):
        if (prior.get('target_start') != start or prior.get('target_end') != end
                or prior.get('asset_status') != asset['status'] or prior.get('symbol') != asset['symbol']):
            return False
        if repair:
            return prior.get('repair_cycle') == repair_cycle and prior.get('repair_scan_complete', False)
        return prior.get('daily_status') == 'PASS' or prior.get('status') == 'PASS' or (
            prior.get('status') == 'BLOCKED_LIFECYCLE_UNKNOWN' and prior.get('observed_window_status') == 'PASS')
    def refresh_start(prior, latest):
        first = start if repair or not latest or not prior.get('backfill_attempted') else (
            dt.date.fromisoformat(latest) - dt.timedelta(days=65)).isoformat()
        if prior.get('gaps'):
            first = min(first, prior['gaps'][0])
        elif prior.get('status') == 'BLOCKED' and 'lifecycle_status' not in prior:
            first = start
        return max(start, first)
    def advance(position, result):
        nonlocal progress
        if position != progress['seen_count']:
            raise RuntimeError('ALPACA_PROGRESS_OUT_OF_ORDER')
        updated = {**progress, 'seen_count': position + 1,
            'next_instrument_id': ordered[position + 1]['instrument_id'] if position + 1 < len(ordered) else None}
        updated['active_pass_count'] += int(result.get('asset_status') == 'active' and result.get('daily_status') == 'PASS')
        updated['repair_scan_count'] += int(bool(result.get('repair_scan_complete') and result.get('repair_cycle') == repair_cycle))
        updated['history_pass_count'] += int(result['status'] == 'PASS')
        updated['lifecycle_unknown_count'] += int(result.get('lifecycle_status') == 'UNKNOWN_BOUNDARIES')
        store.save_report(progress_name, updated, 'checkpoints')
        progress = updated
        priors.pop(ordered[position]['instrument_id'], None)
        for cache_key in tuple(fetched_groups):
            if cache_key[1] == ordered[position]['symbol']:
                fetched_groups.pop(cache_key)
    report = {"status": "PARTIAL", "target_start": start, "target_end": end, "asset_count": len(all_assets),
              "inactive_assets": sum(a["status"] != "active" for a in all_assets), "priority_missing_metadata": missing_priority,
              "unsupported_symbols": unsupported,
              "results": [], "orders_enabled": False, 'repair_cycle': repair_cycle,
              'daily_status': 'PARTIAL', 'repair_sweep_complete': False, 'results_scope': 'CURRENT_BATCH'}
    fetched_groups = {}
    def fetch_group(group, begin, finish):
        try:
            return history.historical_group(group, key, secret, begin, finish,
                                             dt.date.fromisoformat(end), fetcher=fetch)
        except RuntimeError as exc:
            if str(exc) != "ALPACA_HTTP_400":
                raise
            # One unsupported old symbol must not invalidate a shared batch of valid symbols.
            if len(group) == 1:
                return {group[0]: exc}, 1
            middle = len(group) // 2
            left, calls_left = fetch_group(group[:middle], begin, finish)
            right, calls_right = fetch_group(group[middle:], begin, finish)
            return {**left, **right}, calls_left + calls_right + 1
    def save_summary():
        report['processed_assets'] = progress['seen_count']
        report['batch_processed_assets'] = len(report['results'])
        report["completed_assets"] = progress['history_pass_count']
        report['sweep_complete'] = progress['seen_count'] == len(ordered)
        report['daily_completed_assets'] = progress['active_pass_count']
        report['daily_asset_count'] = active_count
        report['daily_status'] = 'PASS' if report['sweep_complete'] and active_count and report['daily_completed_assets'] == active_count and not missing_priority else 'PARTIAL'
        report['repair_scanned_assets'] = progress['repair_scan_count']
        report['repair_sweep_complete'] = bool(repair and report['sweep_complete'] and not missing_priority
            and ordered and not unsupported and progress['repair_scan_count'] == len(ordered))
        report['pending_budget'] = budget.exhausted and not report['sweep_complete']
        report["lifecycle_unknown_assets"] = progress['lifecycle_unknown_count']
        report['priority_results'] = []
        batch = {r['instrument_id']: r for r in report['results']}
        for asset in ordered:
            if asset['symbol'] not in PRIORITY_US:
                continue
            result = batch.get(asset['instrument_id']) or previous(asset)
            if (asset['instrument_id'] in batch or (result.get('target_start') == start and result.get('target_end') == end
                    and result.get('asset_status') == asset['status'] and result.get('symbol') == asset['symbol'])):
                report['priority_results'].append(result_summary(result, 'alpaca_' + hashlib.sha256(asset['instrument_id'].encode()).hexdigest()))
        report["status"] = "PASS" if report["completed_assets"] == len(all_assets) and not missing_priority else "PARTIAL"
        store.save_report("alpaca_collection", report)

    save_summary()
    # Persist each symbol before advancing. Interrupted runs resume without losing already captured history.
    for position in range(progress['seen_count'], len(ordered)):
        asset = ordered[position]
        try:
            if budget.exhausted:
                break
            if getattr(budget, "on_request", None) is not None:
                budget.on_request()
        except RuntimeError as exc:
            if not str(exc).startswith("REQUEST_BUDGET_"):
                raise
            break
        symbol, ident = asset["symbol"], asset["instrument_id"]
        if len(by_symbol[symbol]) != 1:
            result = {"symbol": symbol, 'instrument_id': ident, 'asset_status': asset['status'],
                      "status": "BLOCKED_AMBIGUOUS_ID", 'daily_status': 'BLOCKED'}
            report["results"].append(result)
            advance(position, result)
            continue
        checkpoint_name = "alpaca_" + hashlib.sha256(ident.encode()).hexdigest()
        prior = previous(asset)
        if reusable(asset, prior):
            if 'daily_status' not in prior:
                # Old verified checkpoints still need an explicit current-session check before daily completion.
                latest_rows = store.rows('bars', "source='alpaca' AND instrument_id=? AND adjustment='split' AND session=?",
                                         (ident, end), columns=['session', 'quality'])
                prior = {**prior, 'daily_status': coverage(latest_rows, 'us_equity', end, end)['status']
                         if asset['status'] == 'active' else 'NOT_APPLICABLE'}
            report["results"].append(result_summary(prior, checkpoint_name))
            advance(position, prior)
            continue
        try:
            existing = store.rows("bars", "source='alpaca' AND market='us_equity' AND instrument_id=? AND adjustment='split'", (ident,))
            existing.sort(key=lambda r: r["session"])
            # Daily refresh reuses 65-day authoritative overlap; weekend performs the complete target range.
            first = refresh_start(prior, existing[-1]['session'] if existing else None)
            begin = dt.datetime.combine(dt.date.fromisoformat(first), dt.time(), UTC)
            finish = now - dt.timedelta(minutes=30)
            cache_key = (first, symbol)
            if cache_key not in fetched_groups:
                group = [symbol]
                for candidate in ordered[position + 1:position + 35]:
                    saved = previous(candidate)
                    if len(by_symbol[candidate['symbol']]) != 1 or reusable(candidate, saved):
                        continue
                    # A legacy checkpoint has no trustworthy latest stored session for overlap planning.
                    if not repair and saved.get('backfill_attempted') and 'latest_session' not in saved:
                        continue
                    if refresh_start(saved, saved.get('latest_session')) == first:
                        group.append(candidate['symbol'])
                gathered, calls = fetch_group(group, begin, finish)
                fetched_groups.update({(first, s): rows for s, rows in gathered.items()})
            else:
                calls = 0
            bars = {symbol: fetched_groups.pop(cache_key)}
            if isinstance(bars[symbol], Exception):
                raise bars[symbol]
            fresh = [bars[symbol][d] for d in sorted(bars[symbol])]
            old = {r["session"]: r for r in existing}
            # Splits can revise the entire prior series. Never append new-adjustment prices onto old-adjustment history.
            price_revision = any(day in old and any(abs(old[day][name] / row[i] - 1) > 1e-7
                                 for i, name in enumerate(("open", "high", "low", "close"), 1))
                                 for day, row in bars[symbol].items())
            if first != start and (price_revision or any(first <= d <= end and d not in bars[symbol] for d in old)):
                bars, extra = history.historical_group([symbol], key, secret,
                    dt.datetime.combine(dt.date.fromisoformat(start), dt.time(), UTC), finish,
                    dt.date.fromisoformat(end), fetcher=fetch)
                fresh = [bars[symbol][d] for d in sorted(bars[symbol])]
                calls += extra
                first = start
            observed = now_ms()
            raw_ref = store.raw("alpaca", {"symbol": symbol, "start": first, "end": end,
                                           "feed": "sip", "adjustment": "split"}, fresh)
            store.write("bars", [bar_row(symbol, ident, row, observed, raw_ref) for row in fresh])
            missing_prior = []
            for row in existing:
                if first <= row["session"] <= end and row["session"] not in bars[symbol]:
                    missing_prior.append({**row, "quality": "MISSING_FROM_OFFICIAL_REFRESH",
                                          "collected_at": observed, "available_at": observed, "raw_ref": raw_ref})
            store.write("bars", missing_prior)
            current = store.rows("bars", "source='alpaca' AND instrument_id=? AND adjustment='split'", (ident,),
                                 columns=['session', 'quality'])
            audit = asset_coverage(current, asset, start, end)
            latest_rows = [row for row in current if row['session'] == end]
            result = {"symbol": symbol, "instrument_id": ident, "asset_status": asset["status"],
                      "target_start": start, "target_end": end, "backfill_attempted": True,
                      "api_calls": calls, **audit, 'latest_session': max((r['session'] for r in current), default=None),
                      'daily_status': coverage(latest_rows, 'us_equity', end, end)['status']
                      if asset['status'] == 'active' else 'NOT_APPLICABLE',
                      'repair_cycle': repair_cycle, 'repair_scan_complete': repair}
        except CollectionPaused:
            raise
        except Exception as exc:
            if is_resource_error(exc):
                raise
            if isinstance(exc, RuntimeError) and str(exc).startswith("REQUEST_BUDGET_"):
                break
            result = {"symbol": symbol, 'instrument_id': ident, 'asset_status': asset['status'],
                      "status": "FAILED", "reason": failure_reason(exc), 'daily_status': 'FAILED'}
        else:
            # Commit the durable asset checkpoint before counting it; replay after either write is idempotent.
            store.save_report(checkpoint_name, result, "checkpoints")
        report['results'].append(result_summary(result, checkpoint_name))
        advance(position, result)
        if position % 35 == 0:
            save_summary()
            print(json.dumps({"source": "alpaca", "processed": progress['seen_count'],
                              "total": len(ordered), "symbol": symbol, "status": result["status"]}), flush=True)
        if budget.exhausted:
            break
    save_summary()
    return report
