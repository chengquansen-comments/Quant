"""Read-only input audit. Run from H:/Quant with PYTHONPATH=H:/Quant."""

import argparse
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import math
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from tools.data_center.raw_io import read_raw_bytes
from tools.data_center.storage import atomic_write


DC = Path("data/local/data_center")
PARENT = Path("data/local/market_research/crypto_position_trend_surface/v2.0-m012-20261210")
CHAIN = Path("data/local/market_research/aiyuan_btc_cycle_aligned_inputs/coinmetrics.csv")
DFF = Path("data/local/market_research/classic_all_weather/risk-parity-v5_0_0/fred_dff.csv")
OUT = Path(__file__).resolve().parents[2]
LIMIT = "2026-12-10T00:15:00Z"
DAY_MS = 86_400_000
UTC = dt.timezone.utc
ALFRED = "honghao2027_alfred"
MACRO = {
    ALFRED: ["HH2027__M2SL", "HH2027__WALCL", "HH2027__DTWEXBGS", "HH2027__DGS10", "HH2027__BAMLH0A0HYM2"],
    "fred": ["NFCI", "DTWEXBGS", "DGS10", "BAMLH0A0HYM2"],
    "cboe": ["VIX"],
    "honghao2027_ecb_money": ["HH2027__EUR_M3"],
    "honghao2027_ecb_assets": ["HH2027__EUROSYSTEM_ASSETS"],
    "honghao2027_boj_md02": ["HH2027__JPY_M2"],
    "honghao2027_boj_bs01": ["HH2027__BOJ_TOTAL_ASSETS"],
    "honghao2027_pbc_money": ["HH2027__CN_M2"],
    "honghao2027_pbc_assets": ["HH2027__PBOC_TOTAL_ASSETS"],
    "honghao2027_h1_edition": ["HH2027__CN_M2", "HH2027__EUR_M3", "HH2027__JPY_M2",
                              "HH2027__EUROSYSTEM_ASSETS", "HH2027__BOJ_TOTAL_ASSETS", "HH2027__PBOC_TOTAL_ASSETS"],
}


def serialize(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def file_record(path):
    return {"path": path.as_posix(), "sha256": sha(path.read_bytes())}


def iso(ms):
    return dt.datetime.fromtimestamp(ms / 1000, UTC).isoformat().replace("+00:00", "Z")


def day_ms(day):
    return int(dt.date.fromisoformat(day).toordinal() - dt.date(1970, 1, 1).toordinal()) * DAY_MS


def coverage(days, clock="calendar"):
    dates = sorted(set(days))
    if not dates:
        return {"day_count": 0, "first": None, "last": None}
    out = {"day_count": len(dates), "first": dates[0], "last": dates[-1]}
    if clock == "calendar":
        out["internal_gap_days"] = (day_ms(dates[-1]) - day_ms(dates[0])) // DAY_MS + 1 - len(dates)
    elif clock == "monthly":
        a, b = (dt.date.fromisoformat(day) for day in (dates[0], dates[-1]))
        out["internal_gap_months"] = 12 * (b.year - a.year) + b.month - a.month + 1 - len(dates)
    elif clock == "weekly_wednesday":
        out["internal_gap_weeks"] = (day_ms(dates[-1]) - day_ms(dates[0])) // (7 * DAY_MS) + 1 - len(dates)
    return out


def chain_audit(price_days):
    rows = list(csv.DictReader(io.StringIO(CHAIN.read_text(encoding="utf-8"))))
    fields = ["CapMVRVCur", "CapMrktCurUSD", "CapRealUSD", "CapMVRVZ", "SplyCur", "NUPL", "SplyPrft",
              "AdrActCnt", "AdrBalCnt", "TxCnt", "HashRate", "FlowInExNtv", "FlowOutExNtv", "SplyExNtv",
              "AssetCompletionTime", "AssetEODCompletionTime"]
    by_metric = {}
    for key in fields:
        dates = [row["time"] for row in rows if row.get(key) not in ("", None)]
        by_metric[key] = {
            **coverage(dates), "source_field": key in rows[0],
            "btc_reference_common_dates": len(price_days.intersection(dates)),
        }
    implied = [row for row in rows if all(float(row.get(key) or 0) > 0
                                         for key in ("CapMVRVCur", "CapMrktCurUSD", "SplyCur"))]
    completion = [int(row["AssetEODCompletionTime"]) * 1000 for row in implied]
    theoretical_limit = [day_ms(row["time"]) + DAY_MS + 15 * 60 * 1000 for row in implied]
    delays = [fact - (cut - 15 * 60 * 1000) for fact, cut in zip(completion, theoretical_limit, strict=True)]
    prices = [float(row["CapMrktCurUSD"]) / float(row["SplyCur"]) for row in implied]
    residual = [abs(implied_px / float(row["PriceUSD"]) - 1) for implied_px, row in zip(prices, implied, strict=True)
                if row["PriceUSD"] and float(row["PriceUSD"]) > 0]
    assert len(residual) == len(implied) and all(math.isfinite(x) for x in residual)
    return {
        **file_record(CHAIN), "source": "Coin Metrics Community CSV BTC snapshot",
        "source_url": "https://github.com/coinmetrics/data", "license": "CC BY-NC 4.0",
        "frequency": "1d UTC", "grade": "archive / E1", "point_in_time_rows_proven": 0,
        "historical_publication": "Unknown first MVRV release and revision history. AssetEODCompletionTime does not identify this row's first published value.",
        "revision_mechanism": "Latest-version Community archive. On-chain reorganizations and changes to price/coverage or exchange labels can revise history.",
        "observed_snapshot_file_mtime": iso(CHAIN.stat().st_mtime_ns // 1_000_000),
        "metrics": by_metric,
        "completion_audit": {
            "scope": "Coin Metrics rows with all three positive component values for the stated proxy",
            "count": len(implied),
            "distinct_completion_timestamps": len(set(completion)),
            "first_row_observation_day": implied[0]["time"],
            "first_row_asset_eod_completion": iso(completion[0]),
            "latest_row_asset_eod_completion": iso(completion[-1]),
            "completed_on_or_before_0015_utc": sum(x <= y for x, y in zip(completion, theoretical_limit, strict=True)),
            "completed_over_one_day_after_observation_close": sum(x > DAY_MS for x in delays),
            "note": "Clock comparison is descriptive only. Completion timestamp is not a receipt or an attestation of that value's first release.",
        },
        "ready_for_archive": {
            "R_MVRV": "log(CapMVRVCur). Use as one independent archive candidate and compare on identical BTC dates.",
            "T_IMPLIED_REALCAP": "CapMrktCurUSD / CapMVRVCur, then a fixed lag log change. Implied Realized Price divides by SplyCur from the same file/vintage.",
            "joint_input_date_coverage": coverage([row["time"] for row in implied]),
            "max_relative_error_price_vs_marketcap_div_supply": max(residual),
            "redundancy": "log MVRV = log market cap minus log implied realized cap; do not count these equivalent representations as independent.",
        },
    }


def load_data_center():
    path = DC / "normalized/manifest.json"
    manifest_bytes = path.read_bytes()
    manifest = json.loads(manifest_bytes)
    files = [str(DC / x) for x in manifest["files"]["observations"]]
    with duckdb.connect(":memory:") as db:
        db.read_parquet(files).create_view("obs")
        summary = dict(db.execute("select source,count(*) from obs group by source order by source").fetchall())
        fields = ",".join(("source", "series", "instrument_id", "observation_time", "value", "unit", "vintage_start",
                           "vintage_end", "published_at", "collected_at", "available_at", "visibility", "quality",
                           "version", "revision", "raw_ref"))
        groups = {}
        by_source = " or ".join("source=? and series in (select unnest(?))" for _ in MACRO)
        filters = [value for item in MACRO.items() for value in item]
        query = db.execute(f"""select {fields} from obs where {by_source}
            order by source,series,observation_time,vintage_start,collected_at,revision,raw_ref""", filters)
        names = [d[0] for d in query.description]
        for row in query.fetchall():
            groups.setdefault((row[0], row[1]), []).append(dict(zip(names, row, strict=True)))
    if sha(path.read_bytes()) != sha(manifest_bytes):
        raise ValueError("Data Center manifest changed while auditing")
    stop = DC / "checkpoints/scheduler_stop.json"
    control = DC / "control.json"
    receipts = DC / "checkpoints/honghao2027/committed.json"
    status = {
        "path": path.as_posix(), "sha256": sha(manifest_bytes), "generation": manifest["generation"],
        "observation_file_count": len(files), "observation_row_count": sum(summary.values()),
        "counts_by_source": summary, "collection_control": file_record(control), "scheduler_stop": file_record(stop),
        "scheduler_stop_present": True, "committed_receipts": file_record(receipts),
        "acquisition": "Read-only active manifests and source archives. No collector, repair, external observation pulls or production writes.",
    }
    return status, groups, json.loads(receipts.read_bytes())


def macro_audit(groups, receipts, price_days, out):
    asof_ms = int(dt.datetime.fromisoformat(LIMIT).timestamp() * 1000)
    details = []
    evidence = {}
    frozen = {}
    date_only = ZoneInfo("America/Chicago")
    modes = {"HH2027__M2SL": ("monthly", 90), "HH2027__WALCL": ("weekly_wednesday", 14)}
    monthly = {"HH2027__EUR_M3", "HH2027__JPY_M2", "HH2027__CN_M2", "HH2027__BOJ_TOTAL_ASSETS",
               "HH2027__PBOC_TOTAL_ASSETS"}
    for (source, series), rows in sorted(groups.items()):
        valid = [row for row in rows if row["quality"] == "PASS" and row["value"] is not None]
        points = sorted({iso(row["observation_time"])[:10] for row in valid})
        release = sorted({row["published_at"] for row in valid if row["published_at"] is not None})
        strict = []
        available_rule_ok = []
        for row in rows:
            commit = receipts.get(row["raw_ref"])
            if commit is not None:
                row["system_committed_at"] = commit
                row["operational_visible_at"] = max(row["available_at"], row["collected_at"], commit)
                if row["quality"] == "PASS" and row["value"] is not None:
                    strict.append(row["operational_visible_at"])
            if source == ALFRED:
                vintage = dt.date.fromisoformat(row["vintage_start"]) + dt.timedelta(days=1)
                expected = int(dt.datetime.combine(vintage, dt.time(), date_only).timestamp() * 1000)
                available_rule_ok.append(expected == row["published_at"] and row["observation_time"] <= expected)
        if series in modes:
            cadence = modes[series][0]
        elif series in monthly:
            cadence = "monthly"
        elif series in {"NFCI", "HH2027__EUROSYSTEM_ASSETS"}:
            cadence = "weekly"
        else:
            cadence = "business_daily"
        stats = {
            "source": source, "series": series, "frequency": cadence, "unit": rows[0]["unit"], "row_count": len(rows),
            "valid_rows": len(valid), "missing_value_rows": len(rows) - len(valid),
            "observation": coverage(points, cadence), "visibility_values": sorted({row["visibility"] for row in rows}),
            "vintages": len({row["vintage_start"] for row in rows if row["vintage_start"]}),
            "schema_versions": sorted({row["version"] for row in rows}), "row_sha256": sha(serialize(rows)),
            "first_publication_utc": iso(release[0]) if release else None,
            "last_publication_utc": iso(release[-1]) if release else None,
            "first_collection_utc": iso(min(row["collected_at"] for row in rows)),
            "last_collection_utc": iso(max(row["collected_at"] for row in rows)),
            "first_commit_gated_visibility_utc": iso(min(strict)) if strict else None,
            "archived_commit_gated_rows": len(strict),
        }
        if source == ALFRED:
            if not all(available_rule_ok):
                raise ValueError(f"ALFRED publication rule failed for {series}")
            stats["publication_rule"] = "ALFRED attested vintage date as 00:00 America/Chicago on following day"
            stats["grade"] = "public-vintage reconstructed; local historical operational coverage begins separately at first commit"
            stats["series_url"] = "https://fred.stlouisfed.org/series/" + series.removeprefix("HH2027__")
            stats["rights"] = "See FRED series and original provider terms. Board of Governors M2SL/WALCL attribution required in outputs."
            if series in {"HH2027__M2SL", "HH2027__WALCL", "HH2027__DTWEXBGS"}:
                stats["license_label"] = "Public Domain: Citation Requested"
            elif series == "HH2027__BAMLH0A0HYM2":
                stats["license_label"] = "ICE underlying series. Confirm provider terms before redistribution."
        else:
            stats["grade"] = "edition-specific audit only" if release else "archived latest/observed, first release unknown"
            if source == "fred" and series == "NFCI":
                stats["license_label"] = "Copyrighted: Citation Required"
        if source == ALFRED and series in modes:
            if not every_raw_reference_is_verified(rows, evidence):
                raise ValueError(f"ALFRED content address mismatch for {series}")
            frozen[series] = rows
            stats["candidate_coverage"] = common_prices(valid, price_days, asof_ms, modes[series][1])
        details.append(stats)
    evidence_bytes = serialize({"limit": LIMIT, "source": ALFRED, "series": frozen, "raw_evidence": evidence})
    path = out / "artifacts/data_audit/alfred_public_vintages.json.gz"
    atomic_write(path, gzip.compress(evidence_bytes, compresslevel=6, mtime=0))
    return details, {
        "path": path.relative_to(out).as_posix(), "sha256": sha(path.read_bytes()),
        "uncompressed_sha256": sha(evidence_bytes), "raw_verified_files": len(evidence),
        "selection_rule": "Keep all vintages. For each origin and each observation retain latest vintage with published_at <= signal, skipping MISSING. Use observation_time <= signal and explicit max age. In operational replay also require receipt-gated availability <= signal."
    }


def every_raw_reference_is_verified(rows, evidence):
    for raw in sorted({row["raw_ref"] for row in rows}):
        if raw in evidence:
            continue
        body = read_raw_bytes(DC, raw)
        digest = sha(body)
        if digest != Path(raw).name.split(".", 1)[0]:
            return False
        request = json.loads(body)["request"]
        evidence[raw] = {"sha256": digest, "source": ALFRED, "query": request}
    return True


def common_prices(rows, price_days, asof_ms, max_age):
    public = sorted((row["published_at"], row["observation_time"]) for row in rows)
    strict = sorted((row["operational_visible_at"], row["observation_time"]) for row in rows
                    if row.get("operational_visible_at") is not None)

    def common(chronology):
        days = []
        newest = 0
        at = 0
        for day in sorted(price_days):
            cutoff = day_ms(day) + DAY_MS + 15 * 60 * 1000
            if cutoff > asof_ms:
                break
            while at < len(chronology) and chronology[at][0] <= cutoff:
                newest = max(newest, chronology[at][1])
                at += 1
            if 0 <= cutoff - newest <= max_age * DAY_MS:
                days.append(day)
        return coverage(days)

    return {
        "schedule": "BTC date key + one UTC day + 15 min",
        "max_observation_age_days": max_age, "purpose": "coverage probe, no model or endpoint evaluated",
        "public_vintage": common(public), "local_operational": common(strict),
    }


def run(out):
    v2_inputs = PARENT / "inputs.json"
    payload = json.loads(v2_inputs.read_bytes())
    v2_results = json.loads((PARENT / "results.json").read_bytes())
    price_days = set(payload["prices"]["BTC-REF"])
    assert sha(v2_inputs.read_bytes()) == v2_results["inputs_sha256"]
    v2_pages = sorted((PARENT / "raw").glob("coinmetrics-*.json"))
    v2_rows = [row for page in v2_pages for row in json.loads(page.read_bytes())["data"]]
    keyset = sorted({key for row in v2_rows for key in row})
    assert keyset == ["PriceUSD", "asset", "time"] and len(v2_rows) == len(price_days) == 5989
    status, groups, receipts = load_data_center()
    macro, artifact = macro_audit(groups, receipts, price_days, out)
    dff_obs = list(csv.DictReader(io.StringIO(DFF.read_text(encoding="utf-8"))))
    dff_dates = [row["observation_date"] for row in dff_obs if row["DFF"] not in ("", ".")]
    manifest = {
        "audit_id": "crypto-cycle-risk-recovery-m2-data@3.0",
        "cutoff_utc": LIMIT,
        "price_anchor": {
            **file_record(v2_inputs), "coverage": coverage(price_days), "grade": "archive",
            "license": "Coin Metrics Community data documentation, noncommercial Creative Commons terms",
            "asset": "BTC-REF", "frequency": "1d UTC",
            "v2_coinmetrics_payload_fields": keyset, "raw_pages": [file_record(page) for page in v2_pages],
        },
        "active_data_center": status,
        "chain": chain_audit(price_days), "macro": macro,
        "other_archival_rates": {
            **file_record(DFF), "coverage": coverage(dff_dates), "source_url": "https://fred.stlouisfed.org/series/DFF",
            "grade": "Latest CSV only, no vintage/receipt; nominal not real rate",
        },
        "deferred": {
            "google_trends": {"category": "unreliable historical visibility", "missing": "No local frozen-query vintage tape",
                              "reason": "Sampled and normalized to query scope, with relative scales and low-volume censoring",
                              "source_url": "https://support.google.com/trends/answer/4365533"},
            "fear_greed": {"category": "new source and observation receipts", "missing": "No local captured version tape",
                           "reason": "Historical API timestamp alone cannot evidence revisions or actual first availability",
                           "source_url": "https://alternative.me/crypto/fear-and-greed-index/"},
            "social_retail": {"category": "new source", "missing": "Historical dataset, source terms, platform methodology and release record"},
            "stablecoin_supply": {"category": "new source", "missing": "Time-vintaged issuer/chain coverage, bridge and depeg methodology"},
            "g4_global_liquidity": {"category": "incomplete public vintages",
                                    "missing": "Continuous historical as-of EUR/JPY/CNY public editions and same-clock currency conversion vintages"},
            "real_rate": {"category": "new source or authorized data fill",
                          "missing": "TIPS/DFII10 real rate vintages. Nominal DGS10 and DFF are outside the stated definition."},
            "holder_profit_lth_whale": {"category": "new source",
                                       "missing": "Definition-stable holder cohorts, address/label revisions and separate publication vintages"},
        },
        "artifacts": [artifact, file_record(Path(__file__).resolve().relative_to(Path.cwd()))],
    }
    atomic_write(out / "data_manifest.json", serialize(manifest))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=OUT)
    run(cli.parse_args().out)
