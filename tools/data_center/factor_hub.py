"""Read-only, version-pinned daily bars for the QuantSaaS factor service."""
import argparse
from collections import Counter
import datetime as dt
import hashlib
import json
import math
import re
import sys

from .factor_hub_visibility import (BINANCE_GRACE_MS, DAY_MS, MODES, RECORDED_BUFFER_MS,
                                    BinanceRawProof, date_ms, evidence_view, natural_clock, sessions_for)
from .storage import Store, canonical, validate_bar

DATASETS = {
    "crypto_spot": ("binance", "spot", "raw", 365.25),
    "crypto_mark": ("binance", "mark", "raw", 365.25),
    "us_equity": ("alpaca", "us_equity", "split", 252),
    "z2_native": ("binance", "z2_native", "raw", 365.25),
    "z2_common": ("mixed", "z2_common", "raw-and-split", 252),
}
DAY_LIMIT = 7500
SOURCE_POLICY = "first-archive-or-15m-pit/v1"
EXTENDED_POLICY = "factor-clock-visibility-v2"
MACRO_SERIES = {"DGS10", "DGS2", "BAMLH0A0HYM2", "DTWEXBGS"}


def read_panel(root, query):
    dataset, assets, mode = (query[key] for key in ("dataset", "assets", "mode"))
    source, market, adjustment, periods = DATASETS[dataset]
    first, last = (dt.date.fromisoformat(query[key]) for key in ("start", "end"))
    as_of = query["as_of"]
    if not 0 <= (last-first).days < DAY_LIMIT or not 1 <= len(assets) <= 8:
        raise ValueError("out of bounds")
    if mode not in MODES or len(set(assets)) != len(assets) or any(
            not re.fullmatch(r"[A-Z0-9][A-Z0-9.-]{0,19}", asset) for asset in assets):
        raise ValueError("invalid assets or visibility mode")
    clock = query.get("decision_clock") or natural_clock(market)
    delay = query.get("execution_delay_periods", 0)
    decision_at = query.get("decision_at", 0)
    basis = query.get("return_basis") or "price"
    supported_clocks = {natural_clock(market), "z2_xnys_close"} if market == "us_equity" else {"utc_close", "z2_utc20"}
    if market=="z2_native":
        supported_clocks = {"z2_utc20"}
    if market=="z2_common":
        supported_clocks = {"z2_xnys_close"}
        if mode!="archive":
            raise ValueError("z2_common requires archive mode for cross-market latest completed prices")
    if clock not in supported_clocks or type(delay) is not int or not 0 <= delay <= 30:
        raise ValueError("unsupported decision clock or execution delay")
    if type(decision_at) is not int or decision_at and not date_ms(first) <= decision_at <= as_of:
        raise ValueError("decision_at must be within the request and cannot follow as_of")
    if basis not in ("price", "total_return") or basis == "total_return" and (market != "us_equity" or mode != "archive"):
        raise ValueError("ETF total return requires archived verified distribution and split data")
    detailed = bool(mode=="reconstructed" or market in ("z2_native","z2_common") or any(query.get(k) for k in
                    ("decision_clock", "execution_delay_periods", "decision_at", "return_basis")))
    legacy_sessions = sessions_for(market, first, last, as_of) if not detailed else None
    sessions = sessions_for(market, first, last, as_of, clock, decision_at, delay, True)
    cutoff = min(as_of, decision_at) if decision_at else as_of
    policy = EXTENDED_POLICY if detailed else SOURCE_POLICY
    rows_for = {asset: {} for asset in assets}
    observations = {}
    if sessions:
        store = Store(root, read_only=True)
        try:
            store.db.execute("SET enable_progress_bar=false")
            if market=="z2_common":
                rows_for = common_rows(store, root, assets, sessions, first, last, as_of, cutoff)
            elif basis == "total_return" or clock == "z2_utc20":
                from .factor_hub_research_inputs import staged_bars
                rows_for = staged_bars(root, sessions, assets, market, mode, as_of, basis)
            else:
                rows_for = select_daily_bars(store, source, market, adjustment, assets, sessions,
                                             mode, as_of, cutoff, clock)
            observations = read_observations(store, sessions, cutoff, assets, query.get("observation_inputs", []))
        finally:
            store.close()

    bars = {}
    coverage = []
    header = [policy, dataset, mode, assets, sessions if detailed else legacy_sessions]
    if detailed:
        header.extend([basis, clock, BINANCE_GRACE_MS])
    digest = hashlib.sha256(canonical(header))
    proof = BinanceRawProof(root) if mode == "reconstructed" and market in ("spot", "mark") and clock != "z2_utc20" else None
    for asset in assets:
        valid, observed_after_close, first_valid, last_valid = 0, 0, "", ""
        reasons = Counter()
        bars[asset] = []
        for session in sessions:
            day = session["day"]
            row = rows_for[asset].get(day)
            reason, observed, available = classify_bar(row, session, market, mode, clock, proof)
            if reason:
                reasons[reason] += 1
                bars[asset].append({})
                digest.update(canonical(row["revision"] if row else None))
                continue
            bar = {field: row[field] for field in ("open", "high", "low", "close", "revision")}
            bar.update(available_at=available, observed_at=observed)
            if not detailed:
                digest.update(canonical(bar))
            bar.update(event_at=row.get("event_at",row["close_time"]), period_start_at=row["open_time"],
                       period_end_at=row.get("period_end_at",row["close_time"]))
            if row.get("collected_at"):
                bar.update(collected_at=row["collected_at"], revision_observed_at=row["collected_at"],
                           recorded_available_at=row["available_at"])
            for key in ("quote_volume", "raw_close", "split_close", "distribution_per_share",
                        "split_multiplier", "source_published_at", "payable_distributions", "theoretical_available_at",
                        "snapshot_known_at", "price_open", "price_close"):
                if row.get(key) is not None:
                    bar[key] = row[key]
            if mode == "reconstructed":
                bar["theoretical_available_at"] = available
            if detailed:
                digest.update(canonical(bar))
            bars[asset].append(bar)
            valid += 1
            observed_after_close += observed > row["close_time"] + RECORDED_BUFFER_MS
            first_valid = first_valid or day
            last_valid = day
        coverage.append({"asset": asset, "present": valid, "expected": len(sessions),
                         "late_first_observed": observed_after_close, "first": first_valid, "last": last_valid,
                         "reasons": dict(reasons)})
    for key, values in observations.items():
        dates = [session["day"] for session, value in zip(sessions, values) if value.get("value") is not None]
        coverage.append({"asset": key, "present": len(dates), "expected": len(sessions),
                         "late_first_observed": 0, "first": dates[0] if dates else "", "last": dates[-1] if dates else ""})
    if observations:
        digest.update(canonical(observations if detailed else legacy_observations(observations)))
    visibility = evidence_view(market, mode, clock, basis)
    return {"panel": {"sessions": sessions, "bars": bars, "periods_per_year": periods, "frequency": "1d",
                      "observations": observations},
            "coverage": coverage, "data_version": digest.hexdigest(), "source_policy": policy,
            "data_mode": mode, "evidence_grade": MODES[mode], "visibility_policy": visibility}


def select_daily_bars(store, source, market, adjustment, assets, sessions, mode, as_of, cutoff, clock):
    placeholders = ",".join("?" for _ in assets)
    limit = cutoff if mode == "strict" else as_of
    visibility = "AND greatest(available_at,collected_at)<=close_time+?" if mode == "strict" else ""
    buffer = 0 if clock == "z2_xnys_close" else RECORDED_BUFFER_MS
    order = "available_at DESC,collected_at DESC,revision DESC" if mode == "strict" else "available_at,collected_at,revision"
    change_count = (", count(DISTINCT (open_time,close_time,open,high,low,close,volume,quote_volume,quality)) OVER "
                    "(PARTITION BY symbol,instrument_id,session) AS variants" if mode=="reconstructed" else "")
    params = (source, market, adjustment, *assets, sessions[0]["day"], sessions[-1]["day"], limit, limit, cutoff)
    query_rows = store.db.execute(f"""
        SELECT source,market,instrument_id,symbol,interval,adjustment,session,
               open_time,close_time,open,high,low,close,volume,quote_volume,
               available_at,collected_at,quality,revision,raw_ref {change_count}
        FROM bars_versions
        WHERE source=? AND market=? AND adjustment=? AND interval='1d'
            AND symbol IN ({placeholders}) AND session BETWEEN ? AND ?
            AND available_at<=? AND collected_at<=? AND close_time<=?
            {visibility}
        QUALIFY row_number() OVER (PARTITION BY symbol,instrument_id,session ORDER BY {order})=1
        ORDER BY symbol,session,instrument_id
        """, (*params, buffer) if visibility else params)
    names = [col[0] for col in query_rows.description]
    rows_for = {asset: {} for asset in assets}
    identities = {asset: set() for asset in assets}
    for values in query_rows.fetchall():
        row = dict(zip(names, values))
        sym = row["symbol"]
        identities[sym].add(row["instrument_id"])
        rows_for[sym][row["session"]] = row
    if any(len(ids) > 1 for ids in identities.values()):
        raise ValueError("ambiguous symbol identity in selected interval")
    return rows_for


def classify_bar(row, session, market, mode, clock, proof):
    if mode == "reconstructed" and market == "us_equity":
        return "split_adjusted_history_without_release_vintages", 0, 0
    if row is None:
        if clock=="z2_utc20" and mode=="strict":
            return "native_session_without_recorded_arrival_log", 0, 0
        return "no_record_in_requested_information_window", 0, 0
    if row["quality"] != "PASS" or row["close_time"] != session["close_at"] or (
            not row.get("staged") and row["open_time"] != session["period_start_at"]):
        return "invalid_or_incomplete_source_period", 0, 0
    if row.get("staged"):
        observed = row.get("collected_at",0)
    else:
        try:
            validate_bar(row)
        except ValueError:
            return "invalid_bar_fields", 0, 0
        observed = max(row["available_at"], row["collected_at"])
    if mode == "strict":
        return ("outside_decision_cutoff" if observed > session["information_cutoff_at"] else ""), observed, observed
    if mode == "archive":
        return "", observed, row.get("period_end_at",row["close_time"])
    if row.get("variants", 1) != 1:
        return "conflicting_source_revisions", 0, 0
    if proof is not None and not proof.verify(row):
        return "raw_exchange_payload_not_verified", 0, 0
    modeled = (row["close_time"] if clock == "z2_utc20" else row["close_time"]+1+BINANCE_GRACE_MS)
    if modeled > session["information_cutoff_at"]:
        return "outside_reconstructed_decision_cutoff", 0, 0
    return "", observed, modeled


def legacy_observations(observations):
    keys = {"observation_time", "available_at", "revision", "value"}
    return {key: [{k:v for k,v in row.items() if k in keys} for row in rows] for key,rows in observations.items()}


def common_rows(store, root, assets, sessions, first, last, as_of, cutoff):
    from .factor_hub_research_inputs import NATIVE_SNAPSHOT_DATES, staged_bars
    native_assets = [symbol for symbol in assets if symbol in NATIVE_SNAPSHOT_DATES]
    equity = [symbol for symbol in assets if symbol not in NATIVE_SNAPSHOT_DATES and not symbol.endswith("USDT")]
    rows = {asset:{} for asset in assets}
    if equity:
        equity_rows = select_daily_bars(store,"alpaca","us_equity","split",equity,sessions,
                                        "archive",as_of,cutoff,"z2_xnys_close")
        rows.update(equity_rows)
    if native_assets:
        start = first - dt.timedelta(days=1)
        native_sessions = sessions_for("z2_native",start,last,cutoff,"z2_utc20",detailed=True)
        native = staged_bars(root,native_sessions,native_assets,"z2_native","archive",as_of,"price")
        for session in sessions:
            close = session["close_at"]
            day = dt.datetime.fromtimestamp((close-20*3600000)/1000,dt.timezone.utc).date().isoformat()
            for asset in native_assets:
                value = native[asset].get(day)
                if value is None or value["close_time"] > close:
                    continue
                # Retain the real source interval. Only the panel valuation clock is NYSE.
                rows[asset][session["day"]] = dict(value,period_end_at=value["close_time"],close_time=close)
    return rows


def read_observations(store, sessions, as_of, assets, keys):
    def align(source, series, instrument, max_age):
        rows = store.db.execute("""
            SELECT observation_time, vintage_start, greatest(available_at,collected_at) AS known,
                   collected_at, revision, quality, value,
                   CASE WHEN source='binance' THEN NULL ELSE published_at END AS released
            FROM observations_versions WHERE source=? AND series=? AND instrument_id=?
                AND greatest(available_at,collected_at)<=?
                AND observation_time BETWEEN ? AND ?
                AND observation_time<=greatest(available_at,collected_at)
                AND (published_at IS NULL OR published_at<=greatest(available_at,collected_at))
            """, (source, series, instrument, as_of, sessions[0]["close_at"]-max_age,
                  sessions[-1]["close_at"])).fetchall()
        dated = []
        for row in rows:
            observed, vintage, known, collected, revision, quality, value, published = row
            effective = max(known, date_ms(dt.date.fromisoformat(vintage))) if vintage else known
            dated.append((effective, observed, vintage or "", collected, revision, quality, value, published))
        dated.sort(key=lambda row: row[:5])
        result, index, latest, pending = [], 0, None, []
        for session in sessions:
            close = session["close_at"]
            cutoff = session.get("information_cutoff_at", min(close+900000, as_of))
            while index < len(dated) and dated[index][0] <= cutoff:
                pending.append(dated[index])
                index += 1
            future = []
            for candidate in pending:
                if candidate[1] > close:
                    future.append(candidate)
                elif latest is None or candidate[1:5] > latest[1:5]:
                    latest = candidate
            pending = future
            if latest is None:
                result.append({})
                continue
            known, observed, vintage, collected, revision, quality, value, published = latest
            good = quality == "PASS" and value is not None and math.isfinite(value) and close-max_age <= observed <= close
            result.append({"observation_time": observed, "available_at": known, "revision": revision,
                           "source_published_at": published, "collected_at": collected,
                           "revision_observed_at": collected, "vintage_date": vintage,
                           "value": value if good else None})
        return result

    output = {}
    for key in keys:
        kind, name = key.split(":", 1)
        if kind == "macro" and name in MACRO_SERIES:
            output[key] = align("fred", name, name, 10*DAY_MS)
        elif key == "funding:rate":
            for asset in assets:
                output[key+":"+asset] = align("binance", "funding_rate", "binance:usdm:"+asset, DAY_MS)
        else:
            raise ValueError("unknown observation input")
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    try:
        result = read_panel(args.root, json.load(sys.stdin))
    except (KeyError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=True))
        return
    print(json.dumps(result, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
