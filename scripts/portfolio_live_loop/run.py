"""Read-only verifier. No submit, cancel, approval, promotion, account capture or deployment commands."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

from scripts.portfolio_loop import run as paper
from tools.soxs_template import z8_official_review as registry
from . import audit

ROOT = paper.ROOT
DIR = Path(__file__).resolve().parent
POLICY = ROOT / "coordination/portfolio-workbench/live/criteria.json"
HOME = ROOT / "data/local/portfolio-live-development"
SOURCE = ROOT / "data/local/soxs_template/private/portfolio-acceptance/current.json"
API = "internal/saas/api"
BASELINE = paper.SETTINGS
EXPECTED_POLICY = "3faece8950a7c5d2e64e50a313d6150a54f7edf8c24d8268f08a4ab29ffb008f"


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def read(p):
    return json.loads(
        p.read_bytes(),
        object_pairs_hook=registry.unique,
        parse_constant=lambda _: audit.need(False, "NON_FINITE"),
    )


def contract():
    c = read(POLICY)
    audit.need(
        digest(POLICY) == EXPECTED_POLICY
        and c["authorization"] == "per_batch"
        and not any(c["runner"].values()),
        "CONTRACT_CHANGED",
    )
    audit.need([g["id"] for g in c["gates"]] == ["L" + str(i) for i in range(7)], "GATE_MISSING")
    cases = [n for g in c["gates"] for n in g["cases"]]
    audit.need(
        len(cases) == len(set(cases))
        and all(re.fullmatch("TestPortfolioLive[A-Za-z0-9]+", n) for n in cases),
        "CASE_LIST",
    )
    return c


def snapshot():
    h = hashlib.sha256()
    h.update(paper.fingerprint().encode())
    paths = [
        POLICY,
        ROOT / "scripts/ms275e-readonly-observer.ps1",
        ROOT / "scripts/check-portfolio-now.ps1",
        ROOT / "scripts/observe_pg_rehearsal.py",
        ROOT / "AGENTS.md",
        ROOT / "scripts/check-portfolio-live.ps1",
        registry.ROLE,
        *DIR.glob("*.py"),
        *ROOT.glob("docs/*.md"),
        *ROOT.glob("runbooks/*ms275e*"),
        *ROOT.glob("runbooks/official-portfolio-review.md"),
    ]
    for pat in (
        "tools/portfolio_observer/*.py",
        "cmd/observer-account/*.go",
        "cmd/observer-auth/*.go",
        "cmd/review-observer/*.go",
        "cmd/review-pg-probe/*.go",
        "internal/saas/reviewobserver/*.go",
        "internal/saas/api/*manual*.go",
        "internal/saas/instance/*trading*.go",
        "internal/saas/cron/*.go",
        "internal/saas/ws/*manual*.go",
        "internal/saas/store/*portfolio*.go",
        "internal/saas/**/*portfolio*.go",
        "internal/agent/**/*portfolio*.go",
        "internal/protocol/*manual*.go",
        "internal/protocol/*portfolio*.go",
        "tools/soxs_template/z8_official_review.py",
    ):
        paths.extend(ROOT.glob(pat))
    for p in sorted(set(paths)):
        h.update(p.relative_to(ROOT).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def previous(c):
    r = paper.fresh(paper.validate(paper.read(BASELINE)))
    audit.need(
        r
        and r["version"] == c["baseline"]
        and r["dev_pass"]
        and r["system_pass"]
        and len(r["development"]) == 10
        and len(r["system"]) == 6
        and len(r["stats"]["install:clean"]["cases"]) == 16
        and not r["orders_enabled"]
        and not r["live_authorized"],
        "S06",
    )
    return r["run"]


def official(c, native=None):
    r = registry.verify()
    a = r["account_ledger"]
    v = r["verification"]
    audit.need(
        r["strategy"] == c["strategy"]
        and r["registration"] == c["registration"]
        and r["read_only"] is True
        and r["orders_enabled"] is False
        and r["default_review"]
        and r["daily_review"]
        and r["auto_promote"] is False
        and v["cost"] == c["cost"]
        and a["strategy"] == c["branch"]
        and a["orders_enabled"] is False,
        "ROLE",
    )
    audit.wait_for(
        r["receipts_current"] and a["complete"] and a["recorded"] == v["asof"] == v["upstream"],
        "LEDGER_STALE",
    )
    from tools.soxs_template import z8_ms275e_pipe as pipe, z8_ms275e_native_review as bridge

    clock = bridge.h.clock
    audit.need(clock.CLOCK == c["clock"], "CLOCK")
    count = 0
    if native:
        pipe.EXE = native
        count = bridge.verify()
        audit.need(count > 0 and a["checksum"] == bridge.h.receipts()[1], "NATIVE")

    def sessions(start, end):
        return list(clock.model.x.PH.F.schedule(start, end))

    def closed(ms):
        d = datetime.fromtimestamp(ms / 1000, timezone.utc).date().isoformat()
        return not sessions(d, d)

    def next_close(ms):
        d = datetime.fromtimestamp(ms / 1000, timezone.utc).date()
        cal = clock.model.x.PH.F.schedule(str(d), str(d + timedelta(days=15)))
        return min(end for _, end in cal.values() if end > ms)

    return dict(
        day=a["recorded"],
        ledger=a["checksum"],
        count=count,
        sessions=sessions,
        latest=clock.latest,
        decision=lambda d: clock.times(d)[2],
        is_closed=closed,
        next_close=next_close,
    )


def proofs(c, log, seal):
    tests = {("quantsaas/" + pkg, name): name for pkg, group in c["probes"].items() for name in group}
    for g in c["gates"]:
        for name in g["cases"]:
            tests["quantsaas/" + API, name] = name
    evidence = {}
    origins = {}
    stopped = set()
    for line in log.splitlines():
        if not line.startswith("{"):
            continue
        x = json.loads(line)
        name = x.get("Test", "")
        root = name.split("/", 1)[0]
        if (x["Package"], root) not in tests:
            continue
        action = x["Action"]
        if action in ("skip", "fail"):
            stopped.add(root)
        if root != name:
            continue
        if action in ("pass", "fail", "skip"):
            audit.need(root not in evidence, "DUPLICATE_TEST")
            evidence[root] = action
        if action == "output" and "PORTFOLIO_AUDIT_SHA256=" in x["Output"]:
            m = re.search("PORTFOLIO_AUDIT_SHA256=([a-f0-9]{64})\\s*$", x["Output"])
            audit.need(m and root not in origins, "PROOF_REFERENCE")
            origins[root] = m.group(1)
    for k in stopped:
        evidence[k] = "fail"
    probes = [n for group in c["probes"].values() for n in group]
    audit.need(all(evidence.get(n) == "pass" for n in probes), "GUARD_SUITE")
    for g in c["gates"]:
        for n in g["cases"]:
            if evidence.get(n) == "pass" and (not seal or origins.get(n) != seal):
                evidence[n] = "unbound"
    return evidence


def guards(c, path):
    env = dict(
        os.environ,
        GOMAXPROCS="2",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        PORTFOLIO_AUDIT_ONLY="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    packages = list(c["probes"])
    names = [name for names in c["probes"].values() for name in names] + [
        n for g in c["gates"] for n in g["cases"]
    ]

    def execute(label, cmd):
        with (path / (label + ".log")).open("wb") as out:
            result = subprocess.run(
                cmd, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, env=env, timeout=420
            )
        return result.returncode

    paper.free_resources()
    code = execute(
        "guard",
        [
            "go",
            "test",
            "-p",
            "1",
            "-json",
            "-count=1",
            "-run",
            "^(" + "|".join(names) + ")$",
            *["./" + p for p in packages],
        ],
    )
    text = (path / "guard.log").read_text(encoding="utf8")
    audit.need(code == 0, "GUARD_PROCESS")
    native = path / ("saas-ms275e.exe" if os.name == "nt" else "saas-ms275e")
    audit.need(
        execute("build", ["go", "build", "-p", "1", "-o", str(native), "./cmd/saas-ms275e"]) == 0,
        "NATIVE_BUILD",
    )
    return text, native


def source():
    if not SOURCE.exists():
        return None
    audit.need(
        not SOURCE.is_symlink()
        and SOURCE.resolve() == SOURCE
        and SOURCE.stat().st_size <= 32 * 1024 * 1024,
        "EVIDENCE_PATH",
    )
    return hashlib.sha256(SOURCE.read_bytes()).hexdigest()


def local_observations():
    # Supplemental only: this is never passed to evaluate as production evidence.
    from tools.portfolio_observer.status import progress

    report = progress()
    audit.need(not report["orders_enabled"] and not report["production_verified"], "LOCAL_SCOPE")
    return report


def observation_digest():
    h = hashlib.sha256()
    # A console log in the working folder must not invalidate its own check.
    # Bind only immutable observation evidence, including each one-use claim.
    for pat in (
        "bridge/observation-*.json",
        "bridge/scheduled/attempt-*.json",
        "bridge/now/request-*.json",
        "bridge/now/claim-*",
        "bridge/now/result-*.json",
        "bridge/now/scheduler-*.json",
        "bridge/paired-observation-*.json",
        "bridge/pg-observation-*.json",
    ):
        for p in sorted(HOME.glob(pat)):
            h.update(p.name.encode() + b"\0" + p.read_bytes())
    return h.hexdigest()


def evaluate(c, data, tests, identity, now):
    def gate(g):
        ident = g["id"]
        absent = [n for n in g["cases"] if n not in tests]
        wrong = [n for n in g["cases"] if n in tests and tests[n] != "pass"]
        if wrong:
            return "fail", "CASE_FAILED_OR_UNBOUND", wrong + absent
        if ident == "L0":
            return "pass", "VERIFIED", []
        if data is None:
            return "pending", "NO_PLATFORM_EVIDENCE", absent
        payload = {
            "L1": "observations",
            "L3": "rehearsal",
            "L4": "approval",
            "L5": "orders",
            "L6": "settlement",
        }.get(ident)
        if payload and isinstance(data, dict) and not data.get(payload):
            return "pending", "WAIT_" + payload.upper(), absent
        try:
            if ident == "L1":
                audit.inputs(data, c, identity, now)
            elif ident == "L2":
                audit.dual(data, c, identity)
            elif ident == "L3":
                audit.rehearsal(data, c)
            elif ident == "L4":
                audit.approval(data, c, now)
            elif ident == "L5":
                audit.broker(data, c, now, identity)
            elif ident == "L6":
                audit.settlement(data, c, now, identity)
        except audit.Pending as gap:
            return "pending", str(gap), absent
        except audit.Gap as gap:
            return "fail", str(gap), absent
        except (KeyError, IndexError, ValueError, TypeError, ArithmeticError, OverflowError, OSError):
            return "fail", "INVALID_RECORD", absent
        if absent:
            return "pending", "MISSING_VERIFIER", absent
        return "pass", "VERIFIED", []

    rows = []
    for g in c["gates"]:
        if rows and rows[-1]["status"] != "pass":
            status, reason, missing = "blocked", "PREREQUISITE", [n for n in g["cases"] if n not in tests]
        else:
            status, reason, missing = gate(g)
        rows.append(dict(id=g["id"], title=g["title"], status=status, reason=reason, unverified=missing))
    return rows


def make(c, rows, run_id, stamp, unittest_count, registered=None):
    remaining = [x for x in rows if x["status"] != "pass"]
    first = next((g for g in c["gates"] if any(x["id"] == g["id"] for x in remaining)), None)
    return dict(
        run=run_id,
        protocol=c["version"],
        policy_sha256=digest(POLICY),
        source=stamp,
        strategy=c["strategy"],
        mode=c["authorization"],
        goal=c["goal"],
        local_checks=unittest_count,
        baseline=registered or {},
        gates=rows,
        remaining=len(remaining),
        next=first["id"] if first else None,
        task=first["task"] if first else "验收证据齐备。后续每批仍须重新授权。",
        final_pass=not remaining,
        runner_orders_enabled=False,
        production_switch=False,
    )


def run():
    c = contract()
    rid = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    dest = HOME / rid
    dest.mkdir(parents=True, exist_ok=False)
    stamp = snapshot()
    tested = 0
    base = {}
    try:
        suite = subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "scripts.portfolio_live_loop.test_checks"],
            cwd=ROOT,
            capture_output=True,
            timeout=90,
        )
        log = suite.stdout + suite.stderr
        (dest / "checks.log").write_bytes(log)
        match = re.search(rb"Ran (\d+) tests? ", log)
        audit.need(
            suite.returncode == 0
            and match
            and int(match[1]) >= 33
            and b"skipped" not in log
            and b"OK" in log,
            "SELF_CHECK",
        )
        tested = int(match[1])
        base["s06"] = previous(c)
        print("核对独立接管账本及当前工作区的只读服务", flush=True)
        raw = source()
        code, exe = guards(c, dest)
        result = official(c, exe)
        tests = proofs(c, code, raw)
        base.update(
            dict(
                day=result["day"],
                native_receipts=result["count"],
                guard_checks=sum(map(len, c["probes"].values())),
            )
        )
        seen = observation_digest()
        base["read_only_observer"] = local_observations()
        data = read(SOURCE) if raw else None
        now = int(time.time() * 1000)
        audit.need(
            source() == raw and stamp == snapshot() and seen == observation_digest(), "INPUT_CHANGED"
        )
        rows = evaluate(c, data, tests, result, now)
        paper.write(
            dest / "binding.json",
            dict(
                source=stamp,
                s06=base["s06"],
                ledger=result["ledger"],
                real=raw,
                observations=seen,
                go=paper.digest(dest / "guard.log"),
                unit=paper.digest(dest / "checks.log"),
                native=paper.digest(exe),
                at=now,
            ),
        )
    except Exception as exc:
        code = str(exc) if isinstance(exc, audit.Gap) else type(exc).__name__
        rows = [
            dict(
                id=g["id"],
                title=g["title"],
                status=("fail" if i == 0 else "blocked"),
                reason=code if i == 0 else "PREREQUISITE",
                unverified=g["cases"],
            )
            for i, g in enumerate(c["gates"])
        ]
    r = make(c, rows, rid, stamp, tested, base)
    paper.write(dest / "report.json", r)
    paper.write(HOME / "latest.json", r)
    return r


def latest():
    c = contract()
    r = read(HOME / "latest.json")
    rid = r["run"]
    audit.need(re.fullmatch(r"\d{8}T\d{6}\.\d{6}Z", rid), "RUN_ID")
    d = HOME / rid
    audit.need(
        r == read(d / "report.json")
        and r["source"] == snapshot()
        and r["policy_sha256"] == digest(POLICY),
        "STALE",
    )
    if r["gates"][0]["status"] != "pass":
        audit.need(not r["final_pass"], "NOT_VALID")
        return r
    b = read(d / "binding.json")
    exe = d / ("saas-ms275e.exe" if os.name == "nt" else "saas-ms275e")
    unit = (d / "checks.log").read_bytes()
    audit.need(
        b["native"] == paper.digest(exe)
        and ("Ran " + str(r["local_checks"]) + " tests").encode() in unit
        and r["local_checks"] >= 33
        and b"skipped" not in unit
        and b"OK" in unit,
        "INVALID_BASELINE",
    )
    audit.need(
        b["source"] == snapshot()
        and b["real"] == source()
        and b["go"] == paper.digest(d / "guard.log")
        and b["unit"] == paper.digest(d / "checks.log")
        and b["s06"] == previous(c),
        "STALE",
    )
    current = official(c)
    audit.need(
        b["observations"] == observation_digest()
        and local_observations() == r["baseline"]["read_only_observer"],
        "OBSERVER_CHANGED",
    )
    audit.need(
        current["ledger"] == b["ledger"]
        and b["s06"] == r["baseline"]["s06"]
        and current["day"] == r["baseline"]["day"]
        and r["baseline"]["native_receipts"] > 0
        and r["baseline"]["guard_checks"] == sum(map(len, c["probes"].values())),
        "STALE_LEDGER",
    )
    tests = proofs(c, (d / "guard.log").read_text(encoding="utf8"), b["real"])
    rows = evaluate(c, read(SOURCE) if b["real"] else None, tests, current, b["at"])
    audit.need(
        make(c, rows, rid, r["source"], r["local_checks"], r["baseline"]) == r and b["real"] == source(),
        "RECHECK",
    )
    return r


def output(r, action):
    if action != "next":
        for x in r["gates"]:
            print(x["id"], x["status"], x["title"], x["reason"])
        a = r["baseline"].get("read_only_observer")
        if a:
            print(
                "仅本机只读观察",
                "手动",
                a["manual"],
                "当前触发",
                a["task_now"],
                "定时",
                a["scheduled"],
                "共同日",
                a["distinct_days"],
                "旧单阻断",
                a["latest_held"],
            )
    print(r["next"] or "DONE", r["task"])
    print("final_pass", r["final_pass"], "runner_orders_enabled", False)


def main():
    p = argparse.ArgumentParser(description="只读核对，永不启用实盘、发送委托或修改定时任务")
    p.add_argument("action", choices=["run", "status", "next", "final", "watch"])
    p.add_argument("--minutes", type=int, default=30)
    args = p.parse_args()
    audit.need(__debug__ and ROOT == Path.cwd() and 1 <= args.minutes <= 480, "ENV")
    try:
        if args.action in ("status", "next", "final"):
            r = latest()
            output(r, args.action)
            return 2 if args.action == "final" and not r["final_pass"] else 0
        # Share the original loop lock. The two suites must not compile concurrently.
        end = time.monotonic() + args.minutes * 60

        def observed():
            p = paper.HOME / "latest.json"
            return (snapshot(), source(), observation_digest(), paper.digest(p) if p.is_file() else None)

        while True:
            # Release the shared lock while idle so a developer can run the S06 suite.
            with paper.lock():
                key = observed()
                r = run()
            output(r, args.action)
            if args.action == "run" or r["final_pass"]:
                return 1 if any(g["status"] == "fail" for g in r["gates"]) else 0
            while time.monotonic() < end:
                time.sleep(5)
                if key != observed():
                    break
            if time.monotonic() >= end:
                return 2
            audit.need(
                digest(POLICY) == EXPECTED_POLICY
                and not any(p.stat().st_mtime > START for p in DIR.glob("*.py")),
                "RESTART_RUNNER",
            )
    except Exception as e:
        print("待复核", str(e) if isinstance(e, audit.Gap) else type(e).__name__, "请重新运行 run。")
        return 2


START = time.time()
if __name__ == "__main__":
    sys.exit(main())
