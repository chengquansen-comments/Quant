"""Offline development loop for portfolio review. No exchange or service launch."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from .evidence import digest, read, require, verify_parity
from .install import inspect_archive

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SETTINGS = ROOT / "coordination/portfolio-workbench/success-criteria.json"
ARCHIVE = SETTINGS.parent / "release/paper-source.zip"
INSTALL_CASE = "system:TestPortfolioSystemIsolatedInstall"
HOME = ROOT / "data/local/portfolio-development"
WEB = ROOT / "web-frontend"
PACKAGES = [
    "./internal/" + p
    for p in (
        "quant/positionbasis",
        "strategies/ms275e",
        "saas/strategyregistry",
        "adapters/backtest",
        "saas/api",
        "saas/portfoliopaper",
        "saas/instance",
        "saas/ws",
        "agent/exchange",
    )
]
MODULES = [
    "tools.soxs_template.test_" + s
    for s in (
        "z8_core_order_guard",
        "manual_crypto_expiry",
        "z8_position_basis_export",
        "z8_ms275e_official",
        "z8_ms275e_handoff",
        "z8_ms275e_native",
        "z8_portfolio_review_inputs",
        "z8_official_review",
    )
]


def validate(c):
    ids = set()
    scenarios = set()
    for group in ("gates", "system"):
        for item in c[group]:
            k = item["id"]
            require(k not in ids and item["expect"].strip(), "重复编号或空标准")
            ids.add(k)
            require(item["checks"], "验收项必须有检查入口")
            if group == "system":
                require(
                    all(re.fullmatch("system:TestPortfolioSystem[A-Za-z0-9_]+", n) for n in item["checks"]),
                    "系统验收必须绑定独立场景",
                )
                require(not scenarios.intersection(item["checks"]), "不同系统验收项不得共用场景")
                scenarios.update(item["checks"])
            require(len(set(item["checks"])) == len(item["checks"]), "重复检查")
    require(
        {f"D{i:02}" for i in range(1, 11)} <= (ids) and {f"S{i:02}" for i in range(1, 7)} <= ids, "未覆盖既定目标"
    )
    return c


def inspect_result(c, events, full):
    def gate(item):
        missing = [n for n in item["checks"] if n not in events]
        failed = [n for n in item["checks"] if n in events and events[n] != "pass"]
        verdict = "fail" if failed else "pending" if missing or not item["checks"] else "pass"
        return dict(id=item["id"], title=item["title"], status=verdict, failed=failed, missing=missing)

    dev = [gate(x) for x in c["gates"]]
    system = [gate(x) for x in c["system"]]
    bad = sorted(k for k, v in events.items() if v != "pass")
    ok = full and not bad and all(t["status"] == "pass" for t in dev)
    tasks = [x["id"] for x in dev + system if x["status"] == "fail"]
    if bad and not tasks:
        tasks = ["RUNNER"]
    if not tasks:
        tasks = [x["id"] for x in dev + system if x["status"] != "pass"]
    return dict(
        development=dev,
        system=system,
        failed_checks=bad,
        dev_pass=ok,
        system_pass=ok and all(t["status"] == "pass" for t in system),
        next=tasks[0] if tasks else None,
        orders_enabled=False,
        live_authorized=False,
    )


def fingerprint():
    # The workspace contains untracked development files. HEAD alone is insufficient.
    h = hashlib.sha256()
    globs = (
        "coordination/portfolio-workbench/success-criteria.json",
        "coordination/portfolio-workbench/release/paper-source.*",
        "cmd/portfolio-paper/*.go",
        "scripts/portfolio_loop/*",
        "scripts/check-portfolio-loop.ps1",
        "web-frontend/src/features/accounts/*",
        "web-frontend/tests/portfolio-loop.html",
        "web-frontend/src/index.css",
        "web-frontend/package*.json",
        "web-frontend/vite.config.ts",
        "internal/quant/positionbasis/*.go",
        "internal/saas/api/handler_*portfolio*go",
        "internal/saas/api/*portfolio*test.go",
        "internal/saas/cron/*.go",
        "internal/saas/instance/trading*.go",
        "internal/saas/portfolio*/*.go",
        "internal/protocol/*portfolio*.go",
        "internal/agent/**/*portfolio*.go",
        "web-frontend/src/**/*[Pp]ortfolio*.ts*",
        "internal/saas/api/*position_basis*.go",
        "internal/saas/store/portfolio_review.go",
        "internal/saas/api/routes.go",
        "internal/saas/store/models.go",
        "internal/strategies/ms275e/*.go",
        "internal/saas/strategyregistry/*275*.go",
        "internal/saas/strategyregistry/registry.go",
        "internal/saas/ms275ereview/*.go",
        "internal/adapters/backtest/*275*.go",
        "cmd/saas-ms275e/*.go",
        "internal/agent/exchange/binance*.go",
        "internal/saas/ws/manual*.go",
        "internal/protocol/manual*.go",
        "tools/soxs_template/*275e*.py",
        "tools/soxs_template/*portfolio_review*.py",
        "tools/soxs_template/*position_basis*.py",
        "tools/soxs_template/*manual_crypto_expiry*.py",
        "tools/soxs_template/*core_order*.py",
        "runbooks/official-portfolio-review.json",
        "go.mod",
        "go.sum",
    )
    for p in sorted({f for pattern in globs for f in ROOT.glob(pattern) if f.is_file()}):
        h.update(p.relative_to(ROOT).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def free_resources():
    import psutil

    deadline = time.monotonic() + 300
    while True:
        busy = []
        for proc in psutil.process_iter(["pid", "name"]):
            if proc.pid == os.getpid():
                continue
            name = (proc.info["name"] or "").lower().removesuffix(".exe")
            if name in {"go", "compile", "link", "7z", "zstd", "cargo", "rustc"} or "backtest" in name:
                busy.append(name)
            elif name.startswith(("python", "pypy")):
                try:
                    cmd = " ".join(proc.cmdline()).lower()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
                if any(
                    x in cmd
                    for x in ("research", "multiprocessing.spawn", "backtest", "tools.soxs_template")
                ):
                    busy.append("python-job")
        ram = psutil.virtual_memory().available // (1024**2)
        free = int(shutil.disk_usage(ROOT).free / (1024**3))
        cpu = psutil.cpu_percent(interval=0.25)
        io1 = psutil.swap_memory().sin
        time.sleep(0.25)
        paging = psutil.swap_memory().sin - io1
        if not busy and ram >= 3900 and free >= 5 and cpu < 80 and paging < 16 * 1024 * 1024:
            return dict(memory_mib=ram, free_gib=free, cpu=cpu, swap_in_bytes=paging)
        if time.monotonic() > deadline:
            raise RuntimeError("resources busy; resume from next after load decreases")
        time.sleep(5)


@contextmanager
def lock():
    HOME.mkdir(parents=True, exist_ok=True)
    with (HOME / "loop.lock").open("a+b") as f:
        f.seek(0)
        if os.name == "nt":
            import msvcrt

            if not f.read(1):
                f.write(b"0")
                f.flush()
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def write(path, obj):
    data = (json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def consume_go(output, expected):
    results = {}
    incomplete = {}
    for line in output.splitlines():
        if not line.startswith("{"):
            continue
        row = json.loads(line)
        if row.get("Test") and row["Action"] in ("pass", "skip", "fail"):
            k = ("system:" if row["Test"].startswith("TestPortfolioSystem") else "go:") + row["Test"]
            if "/" in k and row["Action"] != "pass":
                parent = k.split("/", 1)[0]
                if parent in expected and incomplete.get(parent) != "fail":
                    incomplete[parent] = row["Action"]
            if k in expected:
                require(k not in results, "ambiguous duplicate test " + k)
                results[k] = row["Action"]
    for parent, action in incomplete.items():
        if results.get(parent) != "fail":
            results[parent] = action
    return results


def isolated_proof(c, receipt, log):
    lock, checksum = inspect_archive(ARCHIVE, ROOT)
    require(
        receipt["archive"] == checksum
        and receipt["strategy"] == c["strategy"]
        and receipt["clean"] is True
        and receipt["orders_enabled"] is False
        and receipt["go"] == lock["go"]
        and receipt["platform"] == lock["platform"],
        "isolated release mismatch",
    )
    require(receipt["system_log"] == digest(log), "isolated log changed")
    expected = {key for item in c["system"] for key in item["checks"]}
    require(sorted(receipt["cases"]) == sorted(k.split(":", 1)[1] for k in expected), "isolated coverage")
    text = log.read_text(encoding="utf-8")
    require(consume_go(text, expected) == dict.fromkeys(expected, "pass"), "incomplete installed cases")
    results = [json.loads(line) for line in text.splitlines() if line.startswith("{")]
    require(all(r["Action"] not in ("fail", "skip") for r in results), "installed case failed or skipped")
    require(
        {r["Package"] for r in results if r["Action"] == "pass" and "Test" not in r}
        == {"quantsaas/internal/saas/api", "quantsaas/internal/saas/portfoliopaper"},
        "incomplete packages",
    )
    return lock


class Round:
    def __init__(self, c, full):
        self.c = c
        self.full = full
        self.before = fingerprint()
        self.must = {k for g in c["gates"] + c["system"] for k in g["checks"]}
        self.events = {}
        self.stats = {}
        self.attempts = []
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        self.path = HOME / stamp
        self.path.mkdir()
        self.env = dict(
            os.environ,
            GOMAXPROCS="2",
            RAYON_NUM_THREADS="2",
            OPENBLAS_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            PYTHONIOENCODING="utf-8",
            PYTHONDONTWRITEBYTECODE="1",
            GIT_TERMINAL_PROMPT="0",
        )
        self.env.pop("TEST_WORKBENCH_FOLDER", None)
        self.gocmd = ["go", "test", "-p", "1", "-count=1"]
        self.native = self.path / ("saas-ms275e.exe" if os.name == "nt" else "saas-ms275e")

    def check(self, tag, fn):
        print("checking", tag, flush=True)
        now = time.monotonic()
        try:
            result = fn()
            if result is not None:
                self.stats[tag] = result
            self.events[tag] = "pass"
        except Exception as exc:
            self.events[tag] = "fail"
            # Only exception types are published. Keep local diagnostic outputs private.
            (self.path / (tag.replace(":", "-") + ".error")).write_text(
                type(exc).__name__ + ": " + str(exc)[:800], encoding="utf-8"
            )
            print("failed", tag, type(exc).__name__, flush=True)
        self.attempts.append(dict(check=tag, seconds=round(time.monotonic() - now, 2)))
        write(self.path / "progress.json", dict(events=self.events, attempts=self.attempts))

    def run(self, label, cmd, cwd=ROOT, timeout=420, env=None):
        log = self.path / (label + ".log")
        with log.open("wb") as f:
            p = subprocess.run(
                cmd, cwd=cwd, env=env or self.env, stdout=f, stderr=subprocess.STDOUT, timeout=timeout
            )
        return p.returncode, log.read_text(encoding="utf-8", errors="replace")

    def execute(self, label, cmd, cwd=ROOT, timeout=420, marker=None):
        rc, out = self.run(label, cmd, cwd, timeout)
        require(rc == 0, label + " failed, see local log")
        if marker:
            require(marker in out, label + " missing completion evidence")
        return out

    def go(self):
        names = {k[3:].split("/")[0] for k in self.must if k.startswith("go:")}
        scenarios = {k.split(":", 1)[1] for k in self.must if k.startswith("system:")}
        require(all(re.fullmatch(r"Test[A-Za-z0-9_]+", n) for n in names), "invalid test selector")
        rc, out = self.run(
            "go",
            self.gocmd
            + [
                "-json",
                *PACKAGES,
                "-run",
                "^(TestPortfolioLoop.*|" + "|".join(sorted(names | scenarios)) + ")$",
            ],
        )
        self.events.update(consume_go(out, self.must))
        extra = [
            json.loads(line)
            for line in out.splitlines()
            if line.startswith("{") and "TestPortfolioLoop" in line
        ]
        loop_cases = {
            r["Test"]
            for r in extra
            if r.get("Test", "").startswith("TestPortfolioLoop")
            and r["Action"] == "pass"
            and "/" not in r["Test"]
        }
        require(
            loop_cases and not any(r["Action"] == "skip" for r in extra),
            "portfolio loop case absent or skipped",
        )
        require(rc == 0, "targeted go tests failed")
        require({k for k in self.must if k.startswith("go:")} <= self.events.keys(), "missing Go tests")
        return dict(
            tests=len(names),
            loop_cases=sorted(loop_cases),
            system_cases_run=sum(k.startswith("system:") for k in self.events),
        )

    def python(self):
        import unittest
        import importlib

        loader = unittest.TestLoader()
        pipe = importlib.import_module("tools.soxs_template.z8_ms275e_pipe")
        pipe.EXE = self.native
        suite = loader.loadTestsFromNames(MODULES)
        seen = {}

        class Observe(unittest.TextTestResult):
            def log(self, test, res):
                k = "py:" + test.id().rsplit(".", 1)[-1]
                if k in seen:
                    raise ValueError("duplicate test name " + k)
                seen[k] = res

            def addSuccess(self, t):
                super().addSuccess(t)
                self.log(t, "pass")

            def addSkip(self, t, r):
                super().addSkip(t, r)
                self.log(t, "skip")

            def addFailure(self, t, e):
                super().addFailure(t, e)
                self.log(t, "fail")

            def addError(self, t, e):
                super().addError(t, e)
                self.log(t, "fail")

        with (self.path / "python.log").open("w", encoding="utf8") as log:
            result = unittest.TextTestRunner(stream=log, resultclass=Observe, verbosity=2).run(suite)
        self.events.update(seen)
        require(
            result.wasSuccessful() and not result.skipped and result.testsRun > 0,
            "unittest failure or skip",
        )
        require({k for k in self.must if k.startswith("py:")} <= seen.keys(), "missing Python tests")
        return dict(tests=result.testsRun, skipped=len(result.skipped))

    def web(self):
        for i, script in enumerate(("accountHoldings", "positionBasis", "portfolioReview")):
            self.execute("contract" + str(i), ["node", f"src/features/accounts/{script}.test.mjs"], WEB)
        require(
            "PortfolioWorkbench"
            in (WEB / "src/features/accounts/AccountHoldingsPage.tsx").read_text(encoding="utf8"),
            "workbench not mounted",
        )
        return {"contracts": 3}

    def frontend(self, tool, *args):
        js = {"tsc": "typescript/bin/tsc", "eslint": "eslint/bin/eslint.js", "vite": "vite/bin/vite.js"}[
            tool
        ]
        self.execute(tool, ["node", str(WEB / "node_modules" / js), *args], WEB)
        if tool == "vite":
            require(
                any(
                    b"/api/v1/portfolio-review" in x.read_bytes()
                    for x in (self.path / "production/assets").glob("*.js")
                ),
                "built UI missing API",
            )
            # Build a separately isolated Vite entry, never a production test account.
            self.execute("fixture", ["node", str(HERE / "browser.mjs"), "build", str(self.path)])

    def browser(self):
        if not (HERE / "node_modules/playwright-core/package.json").is_file():
            raise FileNotFoundError("run npm ci --prefix scripts/portfolio_loop --ignore-scripts")
        require((self.path / "dist/tests/portfolio-loop.html").is_file(), "fixture build absent")
        overlay = {
            "Replace": {
                str(ROOT / "internal/saas/api/workbench_browser_test.go"): str(
                    HERE / "loopback_test.go.txt"
                )
            }
        }
        write(self.path / "overlay.json", overlay)
        env = dict(self.env, TEST_WORKBENCH_FOLDER=str(self.path))
        proc_cmd = self.gocmd + [
            "-vet=off",
            "-overlay",
            str(self.path / "overlay.json"),
            "./internal/saas/api",
            "-run",
            "^TestWorkbenchBrowserLoopback$",
            "-v",
        ]
        with (self.path / "server.log").open("wb") as log:
            proc = subprocess.Popen(proc_cmd, env=env, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT)
            try:
                deadline = time.monotonic() + 120
                while not (self.path / "url").exists():
                    require(proc.poll() is None and time.monotonic() < deadline, "isolated API unavailable")
                    time.sleep(0.2)
                self.execute(
                    "browser",
                    ["node", str(HERE / "browser.mjs"), "test", str(self.path)],
                    timeout=70,
                    marker="PASS desktop mobile",
                )
            finally:
                (self.path / "stop").touch()
                proc.wait(timeout=130)
        require(
            proc.returncode == 0
            and "--- PASS: TestWorkbenchBrowserLoopback"
            in (self.path / "server.log").read_text(encoding="utf8", errors="replace"),
            "test server missing confirmation",
        )
        return dict(desktop=1360, mobile=390, scope="simulated_loopback")

    def isolated(self):
        # An explicitly supplied cold-install checkpoint can resume a run.
        # It must contain the binary, exact input tree and real Go JSON event log.
        external = self.env.get("PORTFOLIO_CLEAN_CHECKPOINT")
        if external:
            target = Path(external).resolve(strict=True)
        else:
            target = Path(os.environ["LOCALAPPDATA"]) / "QuantSaaS" / "paper-lab" / self.path.name
            require(target.anchor and Path(target.anchor).is_dir(), "missing install drive")
            self.execute(
                "installer",
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(HERE / "install.py"),
                    "--archive",
                    str(ARCHIVE),
                    "--target",
                    str(target),
                ],
                timeout=1500,
                marker="CLEAN PAPER PASS 16",
            )
        proof = read(target / "verified.json")
        private_log = self.path / "isolated.log"
        shutil.copyfile(target / "system.log", private_log)
        lock = isolated_proof(self.c, proof, private_log)
        require(digest(target / "app/portfolio-paper.exe") == proof["executable"], "paper binary changed")
        for name, sha in lock["release"].items():
            require(digest(target / "app" / name) == sha, "installed file changed " + name)
        require((target / "acceptance-state/isolated.db").is_file(), "missing persistent test state")
        # Never substitute installed tests for missing source tests.
        for case in proof["cases"]:
            key = "system:" + case
            if key != INSTALL_CASE:
                require(self.events.get(key) == "pass", "missing workspace case " + case)
        self.events[INSTALL_CASE] = "pass"
        return proof

    def fullgo(self):
        packages = set(self.execute("list", ["go", "list", "./..."]).splitlines())
        require(
            packages.issuperset({"quantsaas/internal/saas/api", "quantsaas/internal/quant/positionbasis"}),
            "missing packages",
        )
        self.events["full:list"] = "pass"
        lines = self.execute("all", ["go", "test", "-p", "1", "./..."], timeout=1500).splitlines()
        tested = {r.split()[1] for r in lines if len(r.split()) >= 2 and r.split()[0] in ("ok", "?")}
        require(packages == tested, "full Go result did not cover listed packages")
        return {"packages": len(tested)}

    def cycle(self):
        self.check(
            "loop:self",
            lambda: self.execute(
                "self",
                [sys.executable, "-B", "-m", "unittest", "scripts.portfolio_loop.test_runner"],
                marker="OK",
            )
            and None,
        )
        self.check("native:sealed", lambda: verify_parity(ROOT, self.c))
        self.check("resources:go", free_resources)
        if self.events["resources:go"] == "pass":
            self.check("suite:go", self.go)
            self.check(
                "build:native",
                lambda: self.execute(
                    "native", ["go", "build", "-p", "1", "-o", str(self.native), "./cmd/saas-ms275e"]
                )
                and None,
            )
            if self.native.is_file():
                self.check("suite:python", self.python)
            self.check("web:contract", self.web)
            self.check("resources:web", free_resources)
            if self.events["resources:web"] == "pass":
                self.check("web:types", lambda: self.frontend("tsc", "-p", "tsconfig.app.json", "--noEmit"))
                self.check("web:lint", lambda: self.frontend("eslint", "src/features/accounts"))
                self.check(
                    "web:build",
                    lambda: self.frontend("vite", "build", "--outDir", str(self.path / "production")),
                )
                self.check("ui:loopback", self.browser)
            if self.full and not any(v != "pass" for v in self.events.values()):
                self.check("resources:all", free_resources)
                if self.events["resources:all"] == "pass":
                    self.check("install:clean", self.isolated)
                    self.check("full:test", self.fullgo)
        if fingerprint() != self.before:
            self.events["sources:changed"] = "fail"
        result = inspect_result(self.c, self.events, self.full)
        result.update(
            run=self.path.name,
            version=self.c["version"],
            profile="full" if self.full else "dev",
            criteria_sha=digest(SETTINGS),
            source=self.before,
            stats=self.stats,
            events=self.events,
        )
        write(self.path / "result.json", result)
        queue = dict(
            run=result["run"],
            source=self.before,
            objective=self.c["objective"],
            current=next_task(self.c, result),
            active=result["next"],
            remaining=[x for x in result["development"] + result["system"] if x["status"] != "pass"],
            orders_enabled=False,
        )
        write(self.path / "queue.json", queue)
        write(HOME / "queue.json", queue)
        write(HOME / "latest.json", result)
        return result


def summary(c, result):
    if not result:
        print("UNVERIFIED: run dev")
        return
    print(
        result["run"],
        result["profile"],
        "dev_pass",
        result["dev_pass"],
        "system_pass",
        result["system_pass"],
    )
    for group in ("development", "system"):
        for v in result[group]:
            print(v["id"], v["status"], v["title"], *(v["failed"] + v["missing"]))
    if result["failed_checks"]:
        print("failed", *result["failed_checks"])


def next_task(c, result):
    if not result:
        return "先运行 dev。没有有效的本轮证据。"
    if result["next"] == "RUNNER":
        return "先修复执行器或缺失依赖：" + ", ".join(result["failed_checks"])
    for item in c["gates"] + c["system"]:
        if item["id"] == result["next"]:
            return " · ".join(
                [item["id"], item["title"], item.get("task", "先复现失败，修改后用同一验收标准复测。"), item["expect"]]
            )
    return "已达到定义范围。保持只读，不自动开放真实交易。"


def fresh(c):
    path = HOME / "latest.json"
    if not path.exists():
        return None
    try:
        r = read(path)
    except (OSError, ValueError):
        return None
    if (
        not isinstance(r, dict)
        or r.get("source") != fingerprint()
        or r.get("criteria_sha") != digest(SETTINGS)
    ):
        return None
    if (
        r.get("version") != c["version"]
        or r.get("profile") not in ("dev", "full")
        or not isinstance(r.get("events"), dict)
    ):
        return None
    verified = inspect_result(c, r["events"], r["profile"] == "full")
    if any(k not in r or r[k] != v for k, v in verified.items()):
        return None
    if r["events"].get("native:sealed") == "pass":
        try:
            verify_parity(ROOT, c)
        except (OSError, ValueError, KeyError):
            return None
    if r["system_pass"]:
        try:
            if r["events"].get("install:clean") != "pass" or Path(r["run"]).name != r["run"]:
                return None
            isolated_proof(c, r["stats"]["install:clean"], HOME / r["run"] / "isolated.log")
        except (OSError, ValueError, KeyError, TypeError):
            return None
    return r


def main():
    parser = argparse.ArgumentParser(description="组合调仓开发循环。仅本机合成账户，无真实交易权限。")
    parser.add_argument("action", choices=["dev", "full", "status", "next", "system", "watch"])
    parser.add_argument("--minutes", type=int, default=30)
    a = parser.parse_args()
    require(__debug__ and Path.cwd().resolve() == ROOT, "从项目根目录启用断言运行")
    require(1 <= a.minutes <= 480, "监听期限须为 1 至 480 分钟")
    c = validate(read(SETTINGS))
    config = (digest(SETTINGS), digest(HERE / "run.py"), digest(HERE / "evidence.py"))
    if a.action in ("status", "next", "system"):
        r = fresh(c)
        if a.action != "next":
            summary(c, r)
        print(next_task(c, r))
        if a.action == "system" and not (r and r["system_pass"]):
            return 2
        return 0 if r else 2
    import psutil

    if os.name == "nt":
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    else:
        os.nice(5)
    until = time.monotonic() + a.minutes * 60
    with lock():
        while True:
            require(
                config == (digest(SETTINGS), digest(HERE / "run.py"), digest(HERE / "evidence.py")),
                "验收清单或执行器已更新，请重新启动循环",
            )
            r = Round(c, a.action in ("full", "watch")).cycle()
            summary(c, r)
            print(next_task(c, r), flush=True)
            if a.action != "watch" or r["system_pass"]:
                return 1 if r["failed_checks"] else 0
            while time.monotonic() < until and r["source"] == fingerprint():
                time.sleep(5)
            if time.monotonic() >= until:
                return 2
            time.sleep(1)


if __name__ == "__main__":
    sys.exit(main())
