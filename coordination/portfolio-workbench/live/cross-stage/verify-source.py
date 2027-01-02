"""Run the cross-stage scenarios from the frozen S06 source package plus this increment.
This is an independent replay, never a production evidence producer.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
ARCHIVE = HERE.parents[1] / "release" / "paper-source.zip"


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--paper-install", type=Path, required=True)
    parser.add_argument("--pg-bin", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    target = args.target.resolve()
    paper = args.paper_install.resolve()
    target.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((HERE / "inputs.json").read_bytes())
    check(hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == manifest["base"], "S06 source changed")
    check(
        json.loads((paper / "verified.json").read_bytes())["archive"] == manifest["base"],
        "unverified S06 dependencies",
    )
    with zipfile.ZipFile(ARCHIVE) as src:
        src.extractall(target)
    for f, h in manifest["overlay"].items():
        raw = (REPO / f).read_bytes().replace(b"\r\n", b"\n")
        check(
            hashlib.sha256(raw).hexdigest() == h and (target / f).resolve().is_relative_to(target),
            "source drift " + f,
        )
        (target / f).parent.mkdir(parents=True, exist_ok=True)
        (target / f).write_bytes(raw)
    node = target / "web-frontend"
    ts = manifest["typescript"]
    package = {
        "name": "isolated-parity",
        "version": "1.0.0",
        "dependencies": {"typescript": ts["version"]},
    }
    (node / "package.json").write_text(json.dumps(package))
    (node / "package-lock.json").write_text(
        json.dumps(
            {
                "name": package["name"],
                "version": "1.0.0",
                "lockfileVersion": 3,
                "packages": {"": package, "node_modules/typescript": ts},
            }
        )
    )
    subprocess.run(
        [shutil.which("npm.cmd"), "ci", "--ignore-scripts", "--no-audit", "--no-fund"]
        + (["--offline"] if args.offline else []),
        cwd=node,
        check=True,
    )
    spec = importlib.util.spec_from_file_location(
        "pg_local", REPO / "tools/portfolio_observer/local_pg.py"
    )
    pg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pg)
    cases = {
        n
        for g in json.loads((REPO / "coordination/portfolio-workbench/live/criteria.json").read_bytes())[
            "gates"
        ]
        for n in g["cases"]
    }
    scratch = target / "test-temp"
    scratch.mkdir()
    with pg.cluster(args.pg_bin, target) as original:
        allowed = {
            "SYSTEMROOT",
            "SYSTEMDRIVE",
            "WINDIR",
            "COMSPEC",
            "PATHEXT",
            "NUMBER_OF_PROCESSORS",
            "PGPORT",
            "PGHOST",
            "PGDATABASE",
            "PGUSER",
            "PGPASSWORD",
            "PGSSLMODE",
            "OBSERVER_LOCAL_REHEARSAL",
        }
        env = {k: v for k, v in original.items() if k.upper() in allowed}
        deps = paper / "dependencies"
        go = Path(shutil.which("go")).resolve()
        path = [
            deps / "python/Scripts",
            go.parent,
            Path(shutil.which("node")).parent,
            Path(os.environ["SystemRoot"]) / "System32",
            Path(os.environ["SystemRoot"]),
        ]
        env.update(
            PATH=os.pathsep.join(map(str, path)),
            USERPROFILE=str(scratch),
            HOME=str(scratch),
            TEMP=str(scratch),
            TMP=str(scratch),
            GOWORK="off",
            GOENV="off",
            GOTOOLCHAIN="local",
            GOPROXY="off",
            GOCACHE=str(deps / "compiled"),
            GOMODCACHE=str(deps / "modules"),
            GOPATH=str(deps / "go"),
            GOFLAGS="-buildvcs=false -mod=readonly",
            CGO_ENABLED="0",
            GOMAXPROCS="2",
            OPENBLAS_NUM_THREADS="1",
            PYTHONNOUSERSITE="1",
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONIOENCODING="utf-8",
            RB_EPHEMERAL_PG="1",
            PORTFOLIO_AUDIT_ONLY="1",
        )
        log = target / "isolated.log"
        with log.open("wb") as stream:
            p = subprocess.run(
                [
                    go,
                    "test",
                    "-p",
                    "1",
                    "-count=1",
                    "-trimpath",
                    "-json",
                    "-timeout=600s",
                    "-run",
                    "^TestPortfolioLive",
                    "./internal/saas/api",
                ],
                cwd=target,
                env=env,
                stdout=stream,
                stderr=subprocess.STDOUT,
                timeout=720,
            )
        check(p.returncode == 0, "test failed: see isolated.log")
        rows = [json.loads(x) for x in log.read_bytes().splitlines() if x.startswith(b"{")]
        check(
            not any(
                r["Action"] in ("skip", "fail") or "PORTFOLIO_AUDIT_SHA256=" in r.get("Output", "")
                for r in rows
            ),
            "unsafe or skipped",
        )
        passed = [
            r["Test"] for r in rows if r.get("Test") and r["Action"] == "pass" and "/" not in r["Test"]
        ]
        check(len(passed) == 16 and set(passed) == cases, "incomplete scenario set")
        check(sum("RB_POSTGRES_OK" in r.get("Output", "") for r in rows) == 3, "database not exercised")
    print("PASS 16 isolated scenarios, 3 PostgreSQL checks, no live data or authority")


if __name__ == "__main__":
    main()
