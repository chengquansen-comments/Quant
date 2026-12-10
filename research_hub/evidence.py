"""Read the explicit publication allowlist and bind a package to a frozen task."""
import csv
import hashlib
import io
import re

from .contracts import FILES, SCHEMAS, decode, document, validate

LIMIT = 256 * 1024
SECRET = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"
    r"|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}"
    r"|(?:api[\s_-]*key|api[\s_-]*secret|access[\s_-]*token|password|client[\s_-]*secret)"
    r"""['"]?\s*[:=]\s*['"]?[A-Za-z0-9/+_=-]{8,}|https?://[^/\s:@]+:[^/\s@]+@""", re.I,
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(files):
    return sha(document({name: sha(raw) for name, raw in files.items()}))


def screen(name, raw):
    if not raw.strip() or len(raw) > LIMIT:
        raise ValueError(f"{name}: empty or exceeds {LIMIT} bytes")
    prose = raw.decode("utf-8-sig")
    if any(ord(char) < 32 and char not in "\t\n\r" for char in prose) or SECRET.search(prose):
        raise ValueError(f"{name}: binary data or potential credential")
    return prose


def bundle(task, files, seal=False):
    if set(files) != set(FILES):
        raise ValueError("evidence package requires the eight declared files")
    files = dict(files)
    for name, raw in files.items():
        screen(name, raw)
    if decode(files["protocol.json"]) != task:
        raise ValueError("protocol.json differs from the frozen task")
    result = decode(files["results.json"])
    manifest = decode(files["data_manifest.json"])
    if not isinstance(result, dict) or result.get("data_manifest") != manifest:
        raise ValueError("results and data manifest disagree")
    rows = list(csv.reader(io.StringIO(screen("evidence.csv", files["evidence.csv"])), strict=True))
    if len(rows) < 2 or len(set(rows[0])) < 2 or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError("evidence.csv requires a header and rectangular data")
    if any(cell.lstrip().startswith(("=", "+", "@")) or re.match(r"^\s*-[^0-9.]", cell)
           for row in rows for cell in row):
        raise ValueError("evidence.csv contains a spreadsheet formula")
    result_body = {key: value for key, value in result.items() if key != "output_hash"}
    hashes = {
        "input_hash": digest({key: files[key] for key in ("protocol.json", "data_manifest.json")}),
        "output_hash": digest({**{key: val for key, val in files.items() if key != "results.json"},
                               "results.json": document(result_body if not seal else {
                                   **result_body,
                                   "input_hash": digest({key: files[key] for key in ("protocol.json", "data_manifest.json")}),
                               })}),
    }
    if seal:
        result.update(hashes)
        files["results.json"] = document(result)
    elif any(result.get(key) != val for key, val in hashes.items()):
        raise ValueError("evidence package hash mismatch")
    validate("result", result)
    if any(result[key] != task[key] for key in ("project_id", "task_id", "task_version")):
        raise ValueError("result identity differs from frozen task")
    actual = [item["experiment_id"] for item in result["experiment_results"]]
    expected = [item["experiment_id"] for item in task["experiments"]]
    if sorted(actual) != sorted(expected):
        raise ValueError("result must account for each frozen experiment once, including failures")
    return files, result
