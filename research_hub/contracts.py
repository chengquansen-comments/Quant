"""Version 1.0.0 wire contracts. Only these fields belong to each envelope."""
import json
import re
from datetime import datetime, timezone

VERSION = "1.0.0"
TERMINAL = ("ACCEPTED", "REJECTED", "CONDITIONAL", "BLOCKED", "STOPPED")
CATEGORIES = (
    "economic_hypothesis", "historical_description", "seen_rolling_validation",
    "frozen_holdout", "independent_forward", "falsified_hypothesis", "insufficient_evidence",
)
FILES = (
    "README.md", "results.json", "protocol.json", "evidence.csv",
    "data_manifest.json", "reproduction.md", "limitations.md", "research_ledger.md",
)
TEXT = {"type": "string", "minLength": 1, "maxLength": 12000}
ID = {"type": "string", "pattern": r"^[a-z0-9][a-z0-9._-]{0,79}(?![\s\S])"}
TIME = {"type": "string", "format": "date-time"}
URI = {"type": "string", "pattern": r"^https://github\.com/[^/\s]+/[^/\s]+/(?:blob|tree|commit)/[a-f0-9]{40}(?:/[^\s]+)?(?![\s\S])"}
HASH = {"type": "string", "pattern": r"^[a-f0-9]{64}(?![\s\S])"}
SHA = {"type": "string", "pattern": r"^[a-f0-9]{40}(?![\s\S])"}


def array(items, minimum=0):
    return {"type": "array", "items": items, "minItems": minimum, "uniqueItems": True}


def obj(fields, optional=()):
    return {
        "type": "object", "properties": fields,
        "required": [key for key in fields if key not in optional],
        "additionalProperties": False,
    }


def envelope(kind, fields):
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": f"Research {kind.title()} v{VERSION}",
        **obj({"protocol_version": {"const": VERSION}, "project_id": ID, **fields}),
    }


DEPENDENCY = obj({"project_id": ID, "task_id": ID, "task_version": ID})
MANIFEST = obj({
    "sources": array(obj({"ref": URI, "sha256": HASH, "scope": TEXT}), 1),
    "data_window": TEXT, "assets": array(TEXT, 1), "visibility": TEXT,
})
SCHEMAS = {
    "objective": envelope("objective", {
        "objective_id": ID, "objective_version": ID, "title": TEXT,
        "goal": TEXT, "hypotheses": array(TEXT, 1), "roadmap": array(TEXT, 1),
        "dependency": array(URI), "evidence_refs": array(URI), "author": ID,
    }),
    "task": envelope("task", {
        "task_id": ID, "task_version": ID, "objective_version": ID,
        "dependency": array(DEPENDENCY), "source_refs": array(URI), "author": ID,
        "hypothesis": TEXT, "experiments": array(obj({"experiment_id": ID, "method": TEXT}), 1),
        "primary_metric": TEXT, "baseline": TEXT, "acceptance_criteria": array(TEXT, 1),
        "stop_condition": TEXT, "deliverables": {"const": list(FILES)}, "expires_at": TIME,
        "lease_seconds": {"type": "integer", "minimum": 30, "maximum": 86400},
        "max_attempts": {"type": "integer", "minimum": 1, "maximum": 10},
    }),
    "result": envelope("result", {
        "task_id": ID, "task_version": ID, "run_id": ID, "code_commit": SHA,
        "data_manifest": MANIFEST, "input_hash": HASH, "output_hash": HASH,
        "experiment_results": array(obj({
            "experiment_id": ID, "outcome": TEXT, "metrics": {"type": "object", "minProperties": 1},
        }), 1),
        "baseline_results": array(TEXT, 1), "failed_experiments": array(TEXT),
        "robustness_results": array(TEXT), "limitations": array(TEXT, 1),
        "evidence_refs": array(URI, 1), "reproduction_command": TEXT,
    }),
    "review": envelope("review", {
        "review_id": ID, "task_id": ID, "task_version": ID, "run_id": ID, "reviewer": ID,
        "evidence_refs": array(URI, 1), "verdict": {"enum": list(TERMINAL)},
        "findings": array(TEXT, 1), "blockers": array(TEXT),
        "next_task": {"oneOf": [DEPENDENCY, {"type": "null"}]},
    }),
    "knowledge": envelope("knowledge", {
        "knowledge_id": ID, "knowledge_version": ID,
        "category": {"enum": list(CATEGORIES)}, "claim": TEXT, "sources": array(URI, 1),
        "data_window": TEXT, "assets": array(TEXT, 1), "experiment_version": ID,
        "evidence_grade": TEXT, "conditions": array(TEXT, 1), "counterexamples": array(TEXT),
        "dependency": array(URI),
    }),
}


def document(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON property: {key}")
        result[key] = value
    return result


def decode(raw):
    value = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_pairs)
    document(value)  # Reject NaN, infinities and unpaired surrogates.
    return value


def epoch(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value):
        raise ValueError("use whole-second UTC timestamps ending in Z")
    return int(datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


def validate(kind, value):
    from jsonschema import Draft202012Validator, FormatChecker
    validator = Draft202012Validator(SCHEMAS[kind], format_checker=FormatChecker())
    error = next(validator.iter_errors(value), None)
    if error:
        # Schema errors can echo an entire input, including unreviewed content.
        raise ValueError(f"{kind}: schema violation at {error.json_path} ({error.validator})")
    if kind == "task":
        epoch(value["expires_at"])
        ids = [item["experiment_id"] for item in value["experiments"]]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate experiment_id")
    return value


def identifier(value):
    if not re.fullmatch(ID["pattern"], value) or value.endswith(".") or ".." in value:
        raise ValueError("invalid identifier")
    return value
