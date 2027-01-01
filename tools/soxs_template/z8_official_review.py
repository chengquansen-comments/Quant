"""Resolve the single read-only strategy for both scheduled and manual reviews."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
ROLE = ROOT / "runbooks" / "official-portfolio-review.json"
REG = ROOT / "data" / "local" / "soxs_template" / "research_champions"
SAFETY = {"read_only": True, "orders_enabled": False, "auto_promote": False}


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("正式检阅登记含重复字段")
    return obj


def check_identity(obj, role):
    if (obj["strategy"] != role["strategy"]
            or obj["status"] != "USER_DESIGNATED_OFFICIAL_READ_ONLY"
            or any(obj[k] is not v for k, v in SAFETY.items())):
        raise ValueError("策略身份或只读权限不符")


def resolve(role_file=ROLE, registry=REG):
    role = json.loads(role_file.read_bytes(), object_pairs_hook=unique)
    if not isinstance(role, dict) or set(role) != {
        "strategy", "pointer", "registration", "runbook", "entry_point"
    }:
        raise ValueError("手动与每日检阅须共用唯一指定版本")
    if not re.fullmatch(r"active_[a-z0-9_]+\.json", role["pointer"]):
        raise ValueError("登记文件名无效")
    if not re.fullmatch(r"[a-z0-9_-]+\.md", role["runbook"]) or not (
            role_file.parent / role["runbook"]).is_file():
        raise ValueError("检阅手册无效")
    if not re.fullmatch(r"tools\.soxs_template\.z8_[a-z0-9_]+_official", role["entry_point"]):
        raise ValueError("核验模块无效")
    pointer = json.loads((registry / role["pointer"]).read_bytes(), object_pairs_hook=unique)
    check_identity(pointer, role)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+\.json", pointer["record"]):
        raise ValueError("版本文件名无效")
    data = (registry / pointer["record"]).read_bytes()
    if not role["registration"] == pointer["sha256"] == sha256(data).hexdigest():
        raise ValueError("正式策略登记摘要不符")
    record = json.loads(data, object_pairs_hook=unique)
    check_identity(record, role)
    if not role["entry_point"] == pointer["entry_point"] == record["entry_point"]:
        raise ValueError("登记入口不符")
    return role


def review_ledger(role, report):
    # A user-authorized account handoff is distinct from the immutable registration.
    if role["strategy"] == "Z8.MS275E@0.1.0":
        # A frozen record alone carries no account state. Resolve the independent
        # handoff only after verification of the selected registration.
        if not report:
            return None
        if report.get("registration") != role["registration"] or report.get("strategy") != role["strategy"]:
            raise ValueError("接管登记或策略不匹配")
        from . import z8_ms275e_handoff as branch
    elif role["strategy"] == "Z8.MS185EM@0.1.0":
        from . import z8_ms185em_handoff as branch
    else:
        return None
    if report["independent_records"] != 0:
        raise ValueError("原版账本已有收据，须先核实独立账本的唯一性")
    last, checksum = branch.receipts()
    if resolve() != role:
        raise ValueError("接管核验期间正式版本切换")
    recorded = last["day"] if last else None
    return dict(strategy=branch.ID, recorded=recorded, checksum=checksum if last else None,
                complete=bool(recorded and recorded == report["asof"] == report["upstream"]
                              == branch.clock.latest(branch.rv.account.now())),
                orders_enabled=False)


def verify():
    role = resolve()
    process = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", "-m", role["entry_point"], "verify"],
        cwd=ROOT, stdout=subprocess.PIPE, check=True,
    )
    report = json.loads(process.stdout, object_pairs_hook=unique)
    check_identity(report, role)
    if (role != resolve() or report["registration"] != role["registration"]
            or report["cost"] != "main"):
        raise ValueError("检阅期间版本改变或主成本核验不符")
    current = (report["complete"] is True and bool(report["asof"])
               and report["asof"] == report["recorded"] == report["upstream"]
               and report["independent_records"] > 0)
    ledger = review_ledger(role, report)
    return dict(**role, **SAFETY, default_review=True, daily_review=True,
                receipts_current=ledger["complete"] if ledger else current,
                account_ledger=ledger, verification=report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="核验唯一正式检阅版本和本版收据，不采集账户或委托")
    parser.add_argument("action", choices=["verify"])
    parser.parse_args()
    print(json.dumps(verify(), ensure_ascii=False, allow_nan=False))
