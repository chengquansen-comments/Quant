#!/usr/bin/env python3
"""Pinned GitHub-API hydration of the entire US research subtree on Windows.

No Git checkout or codeload. A durable local cache is keyed by verified Git
blob SHA, so 64 history shards and immutable journals are not downloaded again.
"""
import base64
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request

API = "https://api.github.com/repos/chengquansen-comments/Quant"
PREFIX = "us_daily_pipeline"
MAX_WORKERS = 4

def request(path, token, payload=None, method=None):
    url = API + path
    body = None if payload is None else json.dumps(payload, separators=(",", ":")).encode()
    headers = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "unified-us-soxs-sip",
               "Content-Type": "application/json"}
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, data=body, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=90) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 4:
                raise RuntimeError("GITHUB_API_HTTP_%d path=%s" % (exc.code, path)) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt == 4:
                raise RuntimeError("GITHUB_API_NETWORK_EXHAUSTED path=%s" % path) from exc
        time.sleep(min(2 ** attempt, 12))
    raise RuntimeError("GITHUB_API_RETRY_EXHAUSTED")

def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def fetch_tree(sha, token):
    commit_tree = request("/git/trees/" + sha, token)
    item = next((x for x in commit_tree["tree"] if x["path"] == PREFIX and x["type"] == "tree"), None)
    if not item:
        raise ValueError("UNIFIED_SOURCE_TREE_MISSING")
    subtree = request("/git/trees/" + item["sha"] + "?recursive=1", token)
    if subtree.get("truncated"):
        raise ValueError("UNIFIED_SOURCE_TREE_TRUNCATED")
    files = {x["path"]: x["sha"] for x in subtree["tree"] if x["type"] == "blob"}
    if not files or "history_daily_incremental.py" not in files:
        raise ValueError("UNIFIED_SOURCE_INCOMPLETE")
    return files

def sync(root, sha, token):
    root = Path(root).resolve()
    if not (len(sha) == 40 and all(c in "0123456789abcdef" for c in sha)):
        raise ValueError("UNIFIED_COMMIT_SHA_REQUIRED")
    files = fetch_tree(sha, token)
    base = root / PREFIX
    base.mkdir(parents=True, exist_ok=True)
    def one(item):
        relative, expected = item
        dest = base / relative
        if dest.is_file() and blob_sha(dest.read_bytes()) == expected:
            return False
        obj = request("/git/blobs/" + expected, token)
        if obj.get("encoding") != "base64":
            raise ValueError("UNIFIED_BLOB_ENCODING " + relative)
        raw = base64.b64decode(obj["content"])
        if blob_sha(raw) != expected:
            raise ValueError("UNIFIED_BLOB_SHA_MISMATCH " + relative)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".pinned.tmp")
        tmp.write_bytes(raw)
        tmp.replace(dest)
        return True
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        changed = sum(pool.map(one, sorted(files.items())))
    audit = {"status": "PASS", "commit_sha": sha, "tracked_files": len(files),
             "downloaded_or_changed": changed, "orders_enabled": False}
    (root / "unified_source_audit.json").write_text(json.dumps(audit, indent=2))
    print("UNIFIED_API_PINNED_SOURCE_PASS " + json.dumps(audit), flush=True)
    return audit

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: us_unified_source_sync.py ROOT")
    sync(sys.argv[1], os.environ["GITHUB_SHA"], os.environ["GITHUB_TOKEN"])
