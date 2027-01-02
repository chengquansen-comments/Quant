"""Verify the sealed simulation only. This code never imports the live account."""
import csv
from hashlib import sha256
import json
import math
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return sha256_stream(stream)


def sha256_stream(stream):
    h = sha256()
    for part in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(part)
    return h.hexdigest()


def verify_parity(root, contract):
    data = root / "data/local/soxs_template"
    name = "z8-ms275e-native_20270102"
    source = data / "research" / name
    catalog = data / "backtest_catalog" / name
    active = read(root / "runbooks/official-portfolio-review.json")
    require(
        active["strategy"] == contract["strategy"] and active["registration"] == contract["registration"],
        "正式版本已变更，需要新版验收清单",
    )
    pointer = read(data / "research_champions" / active["pointer"])
    require(
        pointer["strategy"] == active["strategy"]
        and pointer["read_only"] is True
        and pointer["orders_enabled"] is False
        and pointer["sha256"] == active["registration"]
        and digest(data / "research_champions" / pointer["record"]) == active["registration"],
        "登记身份、权限或摘要不符",
    )
    binding = catalog / "native.binding.json"
    require(digest(binding) == contract["parity"], "双成本证据绑定变更")
    links = read(binding)
    for key, path in {
        "report": source / "report.md",
        "state": source / "state.json",
        "html": catalog / "native.html",
        "code": root / "tools/soxs_template/z8_ms275e_native_report.py",
    }.items():
        require(digest(path) == links[key], "报告绑定不符 " + key)
    state = read(source / "state.json")
    require(
        state["strategy"] == active["strategy"]
        and state["matched"] is True
        and state["orders"] is False
        and state["seals"] == links["seals"]
        and len(links["seals"]) == 5,
        "核验状态不符",
    )
    codes = {}
    for stage, checksum in links["seals"].items():
        folder = source / stage
        require(digest(folder / "results.json") == checksum, stage + " 结果摘要变化")
        data = read(folder / "results.json")
        require(data["protocol_sha256"] == digest(folder / "protocol.json"), stage + " 协议不符")
        for file, h in data["artifacts_sha256"].items():
            require(digest(folder / file) == h, stage + " 证据变更 " + file)
        info = read(folder / "protocol.json")["data_visibility"]
        for file, h in info["code"].items():
            require(codes.setdefault(file, h) == h, "版本间源文件不一致")
    for file, h in codes.items():
        require(digest(root / file) == h, "源文件与封存版本不符 " + file)

    def rows(file):
        with (source / "05-diff" / file).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    checks = rows("checks.csv")
    expected = {"main", "stress"}
    require(len(checks) == 74 and {r["cost"] for r in checks} == expected, "双成本对照项缺失")
    for cost in expected:
        fields = {r["field"]: r for r in checks if r["cost"] == cost}
        require(
            len(fields) == 37
            and int(fields["calendar_return"]["rows"]) == 2048
            and int(fields["common_return"]["rows"]) == 1410,
            "历史范围不足",
        )
    for r in checks:
        a, b = float(r["max_abs"]), float(r["tolerance"])
        require(
            not int(r["failed"])
            and int(r["rows"]) > 0
            and math.isfinite(a)
            and math.isfinite(b)
            and 0 <= a <= b,
            "冻结容差未通过 " + r["field"],
        )
    summary = rows("overview.csv")
    require(
        len(summary) == 2
        and {r["cost"] for r in summary} == expected
        and all(int(r["failed"]) == 0 and int(r["fills"]) > 0 for r in summary),
        "缺少成交核对",
    )
    return {
        "checks": len(checks),
        "failures": 0,
        "costs": sorted(expected),
        "calendar_points_each": 2048,
        "common_closes_each": 1410,
        "scope": "sealed_offline_only",
        "through": "2026-12-10",
    }


if __name__ == "__main__":
    root = Path.cwd()
    print(
        json.dumps(verify_parity(root, read(root / "coordination/portfolio-workbench/success-criteria.json")))
    )
