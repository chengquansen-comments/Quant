"""Reuse pinned, unmodified collectors from this repository's cloud main."""
import hashlib
import importlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
UPSTREAM = ROOT / "upstream"


def verify_sources():
    manifest = json.loads((UPSTREAM / "manifest.json").read_text(encoding="utf-8"))
    for item in manifest["files"]:
        data = (UPSTREAM / item["path"]).read_bytes()
        blob = b"blob " + str(len(data)).encode() + b"\0" + data
        if hashlib.sha1(blob).hexdigest() != item["blob_sha"]:
            raise ValueError("upstream source changed: " + item["path"])
    return manifest["snapshot_tree_sha"]


def upstream(name):
    verify_sources()
    for folder in ("us_daily_pipeline", "bitlanglang"):
        path = str(UPSTREAM / folder)
        if path not in sys.path:
            sys.path.insert(0, path)
    return importlib.import_module(name)


# Original 18 symbols from alpaca_collect.py; priority adds to it, never replaces it.
CORE_US = ("SPY", "QQQ", "IWM", "SMH", "IGV", "NVDA", "MSFT", "AAPL", "AMZN", "META",
           "GOOGL", "AVGO", "TSLA", "MU", "TSM", "ESTC", "GCT", "XOM")
PRIORITY_US = ("SOXS", "SOXL", "SOXX", "SMH", "QQQ", "SQQQ", "TQQQ", "SPY", "IWM", "DIA")


def credentials(path):
    import yaml
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return data.get("data_center", {})
