#!/usr/bin/env python3
"""Run an existing SOXS v11.2 frozen engine on shared Alpaca bars in memory.

No intermediate price CSV is written. The frozen research engine and its
versioned upstream model must be supplied explicitly; never silently
reimplement it or fall back to a different data source.
"""
import argparse
import importlib.util
import json
import pathlib
import sys

from soxs_forward_bridge import audit_direct, load_verified_alpaca_frame


def run(input_dir, frozen_engine_file):
    raw_dir = pathlib.Path(input_dir).resolve()
    path = pathlib.Path(frozen_engine_file).resolve()
    if not path.is_file() or path.name != "v112_forward_engine.py":
        raise ValueError("REQUIRE_EXACT_V112_FROZEN_ENGINE_FILE")
    # Strictly validate the original collector results first.
    bars = load_verified_alpaca_frame(raw_dir)
    if bars.empty or "date" not in bars or bars["date"].iloc[0] != "2026-08-07":
        raise ValueError("ALPACA_REPLAY_DATA_NOT_VERIFIED")
    spec = importlib.util.spec_from_file_location("v112_forward_engine", path)
    if spec is None or spec.loader is None:
        raise ImportError("FROZEN_ENGINE_LOAD_FAILED")
    sys.path.insert(0, str(path.parent))
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    # The original output_replay obtains its prices through load_data(...).
    # Inject the verified in-memory frame at that single I/O seam.
    original_load = engine.load_data
    try:
        engine.load_data = lambda *args, **kwargs: bars.copy(deep=True)
        engine.output_replay(None)
    finally:
        engine.load_data = original_load
    metadata = audit_direct(raw_dir)
    print("SOXS_V112_DIRECT_ALPACA_REPLAY " + json.dumps({
        "source": "Alpaca SIP", "data_status": metadata["status"],
        "sessions": metadata["sessions"], "frozen_engine": path.name,
        "new_price_csv_created": False, "orders_enabled": False,
    }, ensure_ascii=False), flush=True)
    return metadata


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input-dir", default=str(pathlib.Path(__file__).resolve().parent / "output" / "soxs"))
    p.add_argument("--engine-file", required=True,
                   help="Exact v112_forward_engine.py from the frozen SOXS research pack")
    args = p.parse_args()
    run(args.input_dir, args.engine_file)


if __name__ == "__main__":
    main()
