"""Build and exercise the locked paper-only service on a clean Windows/amd64 host."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
import sys
import zipfile


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inspect_archive(archive, workspace=None):
    digest = sha(archive.read_bytes())
    ensure(archive.with_suffix(".sha256").read_text().split() == [digest, archive.name], "archive digest")
    with zipfile.ZipFile(archive) as z:
        lock = json.loads(z.read("MANIFEST.json"))
        ensure(
            lock["schema"] == "quant-portfolio-paper@1" and lock["orders_enabled"] is False,
            "wrong identity",
        )
        ensure(sorted(z.namelist()) == sorted(["MANIFEST.json", *lock["release"]]), "unknown files")
        for name, expected in lock["release"].items():
            p = PurePosixPath(name)
            ensure(
                not p.is_absolute()
                and p.as_posix() == name
                and not set(p.parts).intersection({"..", ".git", "data", "private", "node_modules"})
                and ":" not in name
                and "\\" not in name,
                "unsafe path",
            )
            ensure(
                p.suffix in {".go", ".py", ".json", ".mod", ".sum", ".html", ".css", ".js", ".txt"},
                "unexpected file type",
            )
            ensure(sha(z.read(name)) == expected, "release file changed " + name)
        if workspace is not None:
            for k, h in lock["source"].items():
                ensure(
                    k in lock["release"] and sha((workspace / k).read_bytes().replace(b"\r\n", b"\n")) == h,
                    "repackage " + k,
                )
    return lock, digest


def install(archive, target, offline=False, wheels=None):
    lock, digest = inspect_archive(archive)
    ensure(
        sys.platform == "win32"
        and sys.version_info[:2] == (3, 11)
        and platform.machine().upper() == "AMD64",
        "requires CPython 3.11 on Windows amd64",
    )
    go = Path(shutil.which("go") or "").resolve()
    ensure(go.is_file(), "install Go 1.26.4")
    target.mkdir(parents=True, exist_ok=False)
    app, deps, tmp = target / "app", target / "dependencies", target / "build-temp"
    for folder in (app, deps, tmp):
        folder.mkdir()
    with zipfile.ZipFile(archive) as z:
        z.extractall(app)
    # Isolate the Python environment, Go modules, compilation, home and temp files.
    user = target / "empty-profile"
    user.mkdir()
    env = {
        k: os.environ[k]
        for k in (
            "SYSTEMROOT",
            "WINDIR",
            "SYSTEMDRIVE",
            "COMSPEC",
            "PATHEXT",
            "PROCESSOR_ARCHITECTURE",
            "NUMBER_OF_PROCESSORS",
        )
        if k in os.environ
    }
    py = deps / "python" / "Scripts" / "python.exe"
    path = [
        py.parent,
        go.parent,
        Path(os.environ["SYSTEMROOT"]) / "System32",
        Path(os.environ["SYSTEMROOT"]),
    ]
    env.update(
        PATH=os.pathsep.join(map(str, path)),
        USERPROFILE=str(user),
        HOME=str(user),
        LOCALAPPDATA=str(user / "Local"),
        APPDATA=str(user / "Roaming"),
        TEMP=str(tmp),
        TMP=str(tmp),
        TMPDIR=str(tmp),
        GOWORK="off",
        GOENV="off",
        GOTOOLCHAIN="local",
        GOFLAGS="-mod=readonly -buildvcs=false",
        CGO_ENABLED="0",
        GOCACHE=str(deps / "compiled"),
        GOMODCACHE=str(deps / "modules"),
        GOPATH=str(deps / "go"),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONNOUSERSITE="1",
        PYTHONIOENCODING="utf-8",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        GOMAXPROCS="2",
        GIT_TERMINAL_PROMPT="0",
        PAPER_INSTALLED_ROOT=str(app),
    )
    if offline:
        mirror = (
            Path(subprocess.check_output([go, "env", "GOMODCACHE"], text=True).strip())
            / "cache"
            / "download"
        )
        ensure(mirror.is_dir() and wheels and wheels.is_dir(), "offline dependency cache absent")
        env["GOPROXY"] = mirror.resolve().as_uri()
    else:
        env["GOPROXY"] = "https://proxy.golang.org"

    def run(args, timeout=750, capture=False):
        print("install", Path(args[0]).name, args[1], flush=True)
        r = subprocess.run(
            args, cwd=app, env=env, timeout=timeout, stdout=subprocess.PIPE if capture else None
        )
        if r.returncode and capture:
            (target / "failed.log").write_bytes(r.stdout)
        r.check_returncode()
        return r.stdout

    ensure(
        run([go, "version"], capture=True).split()[2:] == [lock["go"].encode(), lock["platform"].encode()],
        "unexpected toolchain",
    )
    run([sys.executable, "-I", "-m", "venv", str(deps / "python")])
    pip = [
        py,
        "-I",
        "-m",
        "pip",
        "--isolated",
        "install",
        "--disable-pip-version-check",
        "--no-deps",
        "--require-hashes",
        "--only-binary=:all:",
        "-r",
        "requirements.txt",
    ]
    if wheels:
        pip += ["--no-index", "--find-links", str(wheels)]
    run(pip)
    run(
        [
            py,
            "-I",
            "-c",
            "import numpy,sys;assert numpy.__version__=='1.26.4' and sys.prefix!=sys.base_prefix",
        ]
    )
    run(
        [
            go,
            "build",
            "-p",
            "1",
            "-trimpath",
            "-tags",
            "portfolio_install",
            "-o",
            "portfolio-paper.exe",
            "./cmd/portfolio-paper",
        ]
    )
    run([go, "mod", "verify"])
    expected = {
        case.split(":", 1)[1]
        for group in json.loads(
            (app / "coordination/portfolio-workbench/success-criteria.json").read_bytes()
        )["system"]
        for case in group["checks"]
    }
    # A rotating disk may take several minutes for 15 independent SQLite schema upgrades.
    raw = run(
        [
            go,
            "test",
            "-p",
            "1",
            "-json",
            "-trimpath",
            "-tags",
            "portfolio_install",
            "-count=1",
            "-timeout=600s",
            "-run",
            "^TestPortfolioSystem",
            "./internal/saas/portfoliopaper",
            "./internal/saas/api",
        ],
        capture=True,
    )
    (target / "system.log").write_bytes(raw)
    passed = []
    for line in raw.splitlines():
        event = json.loads(line)
        if "Test" not in event:
            continue
        ensure(event["Action"] not in ("fail", "skip"), "failed or skipped case")
        if event["Action"] == "pass" and "/" not in event["Test"]:
            passed.append(event["Test"])
    ensure(sorted(passed) == sorted(expected) and len(passed) == 16, "missing or duplicate cases")
    ensure((app / "paper-state/isolated.db").is_file(), "restart persistence")
    # Keep the installed test database for inspection. The interactive demo starts fresh.
    (app / "paper-state").rename(target / "acceptance-state")
    ensure(
        not (app / "data").exists() and not (app / "config.agent.yaml").exists(), "unexpected private data"
    )
    for f, h in lock["release"].items():
        ensure(sha((app / f).read_bytes()) == h, "mutated release file")
    launcher = """$ErrorActionPreference = 'Stop'
$env:PATH = (Join-Path $PSScriptRoot 'dependencies/python/Scripts') + ';' + $env:SystemRoot + '/System32;' + $env:SystemRoot
Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
$env:PYTHONNOUSERSITE = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
& (Join-Path $PSScriptRoot 'app/portfolio-paper.exe')
"""
    (target / "start-paper.ps1").write_text(launcher, encoding="ascii")
    result = dict(
        archive=digest,
        executable=sha((app / "portfolio-paper.exe").read_bytes()),
        strategy=lock["strategy"],
        go=lock["go"],
        python=sys.version.split()[0],
        platform=lock["platform"],
        numpy="1.26.4",
        files=len(lock["release"]),
        cases=sorted(passed),
        clean=True,
        orders_enabled=False,
        system_log=sha(raw),
        offline=offline,
    )
    (target / "verified.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("CLEAN PAPER PASS", len(passed), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--target", type=Path, required=True)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--wheels", type=Path)
    opt = p.parse_args()
    install(
        opt.archive.resolve(),
        opt.target.resolve(),
        opt.offline,
        opt.wheels.resolve() if opt.wheels else None,
    )
