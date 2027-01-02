"""Cross-stage runner. Exercise every case, keep engineering and venue evidence separate."""
import hashlib
import json
import os
import subprocess
from contextlib import ExitStack
from pathlib import Path

from tools.portfolio_observer.local_pg import cluster

API = "quantsaas/internal/saas/api"
PG_CASES = {
    "TestPortfolioLivePostgresReservations",
    "TestPortfolioLiveEmergencyStopAndRollback",
    "TestPortfolioLiveNextReviewNoDuplicate",
}


def execute(c, root, path, source_sha=None):
    # Always run all discovered cases, including later stages after failed or
    # missing observations. Only server-side evidence can produce live seals.
    names = [n for g in c["gates"] for n in g["cases"]]
    probes = [n for v in c["probes"].values() for n in v]
    packages = ["./" + p for p in c["probes"]]
    params = [
        "go",
        "test",
        "-p",
        "1",
        "-json",
        "-count=1",
        "-timeout=300s",
        "-run",
        "^(" + "|".join(probes + names) + ")$",
        *packages,
    ]
    pg = Path(
        os.getenv(
            "PORTFOLIO_PG_BIN",
            str(
                Path(os.environ.get("LOCALAPPDATA", "."))
                / "QuantSaaS/portfolio-observer-ms275e/pgserver/pginstall/bin"
            ),
        )
    )
    env = dict(os.environ)
    out = {"postgres": False, "recorded": False}
    with ExitStack() as stack:
        if (pg / "initdb.exe").is_file():
            try:
                env = stack.enter_context(cluster(pg, path))
                out["postgres"] = True
            except (RuntimeError, OSError, subprocess.SubprocessError):
                out["pg_error"] = "temporary cluster unavailable"
        for key in (
            "RB_SEALED_OBSERVATION",
            "RB_OBSERVATION_HASH",
            "RB_SOURCE_SHA",
            "RB_EPHEMERAL_PG",
            "TEST_WORKBENCH_FOLDER",
        ):
            env.pop(key, None)
        env.update(
            GOMAXPROCS="2",
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            PORTFOLIO_AUDIT_ONLY="1",
            PYTHONDONTWRITEBYTECODE="1",
            RB_EPHEMERAL_PG="1" if out["postgres"] else "0",
        )
        if source_sha:
            env["RB_SOURCE_SHA"] = source_sha
        obs = root / "data/local/portfolio-live-development/bridge"
        try:
            for p in sorted(obs.glob("observation-*.json"), reverse=True):
                data = p.read_bytes()
                d = json.loads(data)
                if d.get("fresh_capture") and d.get("source_type") == "authenticated_local_read_only":
                    env.update(
                        RB_SEALED_OBSERVATION=str(p), RB_OBSERVATION_HASH=hashlib.sha256(data).hexdigest()
                    )
                    out["recorded"] = True
                    break
        except (OSError, ValueError, AttributeError):
            # Hold L1, but still compile and execute the later stages.
            out["observation_error"] = "invalid source"
        with (path / "guard.log").open("wb") as log:
            run = subprocess.run(
                params, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=500
            )
        out["exit"] = run.returncode
    return out


def engineering(c, text, meta):
    names = [n for g in c["gates"] for n in g["cases"]]
    status = {}
    markers = {}
    bad = set()
    pkg = set()
    for line in text.splitlines():
        if not line.startswith("{"):
            continue
        r = json.loads(line)
        if r.get("Package") != API:
            continue
        name = r.get("Test", "")
        if not name and r["Action"] == "pass":
            pkg.add(API)
        test = name.split("/", 1)[0]
        if test not in names:
            continue
        if r["Action"] in ("skip", "fail"):
            bad.add(test)
        if name != test:
            continue
        if r["Action"] in ("skip", "fail", "pass"):
            if test in status:
                bad.add(test)
            status[test] = r["Action"]
        if r["Action"] == "output":
            for marker in ("RB_ENGINEERING_OK", "RB_POSTGRES_OK", "VERIFIED_RECORDED_OBSERVATION"):
                if r["Output"].strip().split()[-1:] == [marker]:
                    markers.setdefault(test, []).append(marker)
    items = []
    for g in c["gates"]:
        for n in g["cases"]:
            flags = markers.get(n, [])
            if n in bad:
                state = "fail"
            elif status.get(n) != "pass" or flags.count("RB_ENGINEERING_OK") != 1:
                state = "missing"
            elif n in PG_CASES and not (meta["postgres"] and flags.count("RB_POSTGRES_OK") == 1):
                state = "need_postgres"
            elif n == "TestPortfolioLiveReadOnlySource" and not (
                meta["recorded"] and flags.count("VERIFIED_RECORDED_OBSERVATION") == 1
            ):
                state = "need_observation"
            else:
                state = "pass"
            items.append(dict(stage=g["id"], case=n, status=state))
    passed = sum(x["status"] == "pass" for x in items)
    return dict(
        cases=items,
        passed=passed,
        total=len(items),
        ok=bool(pkg) and meta["exit"] == 0 and passed == len(items) == 16,
    )


def browser(path):
    from scripts.portfolio_loop import run as paper

    c = paper.validate(paper.read(paper.SETTINGS))
    r = paper.Round(c, False)
    # A separate private directory under the live run keeps S06 immutable.
    r.path.rename(path / "browser")
    r.path = path / "browser"
    for key in ("RB_AUDIT_READONLY_DSN", "DATABASE_DSN", "JWT_SECRET"):
        r.env.pop(key, None)
    r.web()
    r.frontend("tsc", "-p", "tsconfig.app.json", "--noEmit")
    r.frontend("eslint", "src/features/accounts")
    r.frontend("vite", "build", "--outDir", str(r.path / "production"))
    return r.browser()


def summary(c, text, meta):
    r = engineering(c, text, meta)
    stages = []
    for g in c["gates"][1:]:
        rows = [v for v in r["cases"] if v["stage"] == g["id"]]
        stages.append(
            dict(
                id=g["id"],
                passed=sum(x["status"] == "pass" for x in rows),
                total=len(rows),
                issues=[x for x in rows if x["status"] != "pass"],
            )
        )
    r["stages"] = stages
    r["postgres"] = meta["postgres"]
    r["recorded_replay"] = meta["recorded"]
    r["browser"] = meta.get("browser")
    r["preflight_pass"] = r["ok"] and meta.get("browser") == dict(
        desktop=1360, mobile=390, scope="simulated_loopback"
    )
    r["work_queue"] = [
        dict(stage=x["stage"], reason=x["status"], case=x["case"])
        for x in r["cases"]
        if x["status"] != "pass"
    ]
    if not meta.get("browser"):
        r["work_queue"].append(dict(stage="L2", reason="browser"))
    if not r["ok"] and not r["work_queue"]:
        r["work_queue"].append(dict(stage="L0", reason="go_suite"))
    return r


def verify_browser(path):
    b = path / "browser"
    files = [
        "browser.log",
        "server.log",
        "desktop.png",
        "mobile.png",
        "independent.png",
        "tsc.log",
        "eslint.log",
        "vite.log",
    ]
    if not all((b / f).is_file() for f in files):
        return None
    if (
        b"PASS desktop mobile" not in (b / "browser.log").read_bytes()
        or b"--- PASS: TestWorkbenchBrowserLoopback" not in (b / "server.log").read_bytes()
    ):
        return None
    return {f: hashlib.sha256((b / f).read_bytes()).hexdigest() for f in files}


def collect(c, root, path, seal):
    from scripts.portfolio_loop import run as paper

    paper.free_resources()
    print("跨阶段执行 L1–L6 的 16 个验收场景", flush=True)
    meta = execute(c, root, path, seal)
    # A failed Go case does not prevent the independent browser trial.
    try:
        paper.free_resources()
        print("重新核对桌面、手机与工作台接口", flush=True)
        meta["browser"] = browser(path)
    except Exception as exc:
        meta["browser_error"] = type(exc).__name__
    meta["web_artifacts"] = verify_browser(path)
    if not meta["web_artifacts"]:
        meta.pop("browser", None)
    paper.write(path / "cross-meta.json", meta)
    text = (path / "guard.log").read_text(encoding="utf8")
    result = summary(c, text, meta)
    paper.write(path / "cross.json", result)
    return result


def recheck(c, path):
    meta = json.loads((path / "cross-meta.json").read_bytes())
    if verify_browser(path) != meta.get("web_artifacts") or (
        meta.get("browser") and not meta.get("web_artifacts")
    ):
        raise ValueError("browser evidence changed")
    r = summary(c, (path / "guard.log").read_text(encoding="utf8"), meta)
    if r != json.loads((path / "cross.json").read_bytes()):
        raise ValueError("cross-stage evidence changed")
    return r


def verify_recorded_pair():
    """Recompute the matched account transition. It is never a new order or new market day."""
    from tools.portfolio_observer.agent import BINS
    from tools.portfolio_observer.status import audit_observation, schedule_refs
    from tools.portfolio_observer.current import transition
    from tools.portfolio_observer.fees import check, canonical
    from tools.soxs_template import z8_ms275e_handoff as h

    files = sorted(BINS.glob("paired-observation-*.json"))
    check(bool(files), "missing audited interval")
    proof = h.read_json(files[-1])
    sources = {h.digest(f): f for f in BINS.glob("observation-*.json")}
    previous, latest = sources[proof["manual"]], sources[proof["immediate"]]
    tasks = schedule_refs()
    chain = set(h.BOOK.glob("????-??-??.json"))

    def unpack(p):
        item = audit_observation(p, tasks, chain)
        check(bool(item), "unverified receipt")
        _, _, _, _, ms = item
        raw = h.read_json(h.ROOT / f"live-{ms}.json")
        positions = {row["symbol"]: row["positionAmt"] for row in raw["data"]["positionRisk:"]}
        return item, h.read_json(h.ROOT / f"activity-{ms}.json"), positions

    a, x, left = unpack(previous)
    b, y, right = unpack(latest)
    check(a[0] == "manual" and b[0] == "task_now" and a[1:3] == b[1:3] and a[4] < b[4], "unpaired inputs")
    check(
        files[-1].name == "paired-" + latest.name
        and not proof["orders_enabled"]
        and not proof["real_batch_approved"]
        and not proof["production_verified"]
        and proof["history"] == transition(x, y, left, right),
        "transition differs",
    )
    trial = h.read_json(BINS / ("pg-" + latest.name))
    check(
        trial["source"] == proof["immediate"]
        and trial["scope"] == "isolated_controls_only"
        and hashlib.sha256(canonical(trial)).hexdigest() == proof["postgres"],
        "wrong rehearsal",
    )
    p = trial["result"]
    check(
        p["Database"] == "postgres"
        and p["Winners"] == 1
        and p["ExchangeWrites"] == 0
        and all(
            p[k] is True for k in ("ReplaySafe", "OldWriterBlocked", "StopBlocked", "Canceled", "Rollback")
        )
        and (not b[3] or p["ConflictsHeld"] is True),
        "unguarded reservation",
    )
    return dict(
        source="verified_local_history",
        trade_authority=False,
        account_transition=True,
        scheduler_replay=True,
        postgres_rehearsal=True,
    )
