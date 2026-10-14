#!/usr/bin/env python3
"""Compact, audited, read-only SOXS snapshot for manual upload or synced folder."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path


def make_snapshot(root):
    root = Path(root)
    def read(name):
        return json.loads((root / name).read_text(encoding="utf-8"))
    alpaca = read("alpaca_audit.json")
    bridge = read("soxs_forward_audit.json")
    monitor = read("soxs_monitor_indicators.json")
    for name, item in (("alpaca", alpaca), ("bridge", bridge), ("monitor", monitor)):
        if item.get("status") != "PASS":
            raise ValueError("UNVERIFIED_SNAPSHOT_SOURCE:" + name)
    if (alpaca.get("feed"), alpaca.get("adjustment")) != ("sip", "split"):
        raise ValueError("SIP_SPLIT_REQUIRED")
    if bridge.get("feed") != "sip" or bridge.get("adjustment") != "split":
        raise ValueError("BRIDGE_SIP_SPLIT_REQUIRED")
    latest = bridge.get("last")
    if (monitor.get("latest_daily_session") != latest
            or set(x.get("date") for x in alpaca.get("symbols", [])) != {latest}):
        raise ValueError("SOURCE_SESSION_MISMATCH")
    if (monitor.get("source_raw_sha256") != bridge.get("raw_sha256")
            or not bridge.get("frozen_overlap_verified")
            or not bridge.get("first_new_anchor_verified")):
        raise ValueError("SOURCE_HASH_OR_ANCHOR_MISMATCH")
    if set(monitor.get("metrics", {})) != {"SOXS", "SOXX", "QQQ"}:
        raise ValueError("MISSING_MONITOR_METRICS")
    return {
        "schema": "SOXS_CHATGPT_READONLY_SNAPSHOT_V1",
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "status": "PASS",
        "latest_daily_session": latest,
        "latest_complete_week": monitor["metrics"]["SOXX"]["last_complete_week"],
        "data_source": {"provider": "Alpaca", "feed": "sip", "adjustment": "split",
                        "source_bridge_sha256": bridge["in_memory_snapshot_sha256"],
                        "raw_sha256": bridge["raw_sha256"],
                        "missing_sessions": bridge.get("missing_sessions")},
        "market_metrics": monitor["metrics"],
        "relative_strength": monitor.get("relative_strength"),
        "strategy_signal": "BLOCKED_FROZEN_V19_ENGINE_NOT_DEPLOYED",
        "broker_positions": "UNKNOWN_NOT_CONNECTED",
        "orders_enabled": False,
        "research_only": True,
        "not_a_trade_instruction": True,
    }


def run(root, sync_dir=None):
    root = Path(root)
    snapshot = make_snapshot(root)
    payload = json.dumps(snapshot, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    dest = root / "soxs_chatgpt_snapshot.json"
    tmp = root / "soxs_chatgpt_snapshot.json.tmp"
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(dest)
    if sync_dir:
        folder = Path(sync_dir).expanduser()
        if not folder.is_dir():
            raise ValueError("SYNC_DIR_MUST_EXIST")
        target = folder / dest.name
        staging = folder / (dest.name + ".tmp")
        staging.write_text(payload, encoding="utf-8")
        staging.replace(target)
    print(json.dumps({"status": "PASS", "session": snapshot["latest_daily_session"],
                      "output": str(dest), "sync": bool(sync_dir),
                      "orders_enabled": False}), flush=True)
    return snapshot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default=str(Path(__file__).resolve().parent / "output" / "soxs"))
    parser.add_argument("--sync-dir", default=os.getenv("SOXS_CHATGPT_SYNC_DIR"))
    args = parser.parse_args()
    run(args.input_dir, args.sync_dir)


if __name__ == "__main__":
    main()
