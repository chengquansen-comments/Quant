"""Temporary, local PostgreSQL acceptance cluster. No production DSN is accepted."""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import tempfile
from contextlib import contextmanager


def command(exe, args, env, stdin=None):
    # PostgreSQL can inherit pg_ctl's output handles on Windows. Direct the child
    # to the cluster log instead of keeping the launcher's capture pipe open.
    start = exe.stem == "pg_ctl" and args[0] == "start"
    streams = (
        {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if start
        else {"capture_output": True}
    )
    p = subprocess.run(
        [str(exe), *map(str, args)],
        env=env,
        input=stdin,
        **streams,
        timeout=65,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    if p.returncode:
        raise RuntimeError(exe.name + " failed: " + (p.stderr or b"").decode(errors="replace")[-320:])
    return p.stdout


@contextmanager
def cluster(binpath, folder):
    pg = Path(binpath).resolve()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith("PG") and k not in ("DATABASE_DSN", "JWT_SECRET")
    }
    pw = secrets.token_hex(24)
    with tempfile.TemporaryDirectory(dir=folder, prefix="pg-observe-") as tmp:
        d = Path(tmp) / "cluster"
        secret = Path(tmp) / "bootstrap"
        secret.write_bytes((pw + "\n").encode())
        try:
            command(
                pg / "initdb.exe",
                [
                    "-D",
                    d,
                    "--username=paper_observer",
                    "--encoding=UTF8",
                    "--locale=C",
                    "--auth=scram-sha-256",
                    "--pwfile=" + str(secret),
                ],
                env,
            )
        finally:
            secret.unlink(missing_ok=True)
        command(
            pg / "pg_ctl.exe",
            [
                "start",
                "-w",
                "-D",
                d,
                "-o",
                f"-p {port} -h 127.0.0.1 -c max_connections=15 -c shared_buffers=16MB",
                "-l",
                Path(tmp) / "pg.log",
            ],
            env,
        )
        try:
            yield dict(
                env,
                PGHOST="127.0.0.1",
                PGPORT=str(port),
                PGUSER="paper_observer",
                PGPASSWORD=pw,
                PGDATABASE="postgres",
                PGSSLMODE="disable",
                OBSERVER_LOCAL_REHEARSAL="1",
            )
        finally:
            command(pg / "pg_ctl.exe", ["stop", "-m", "fast", "-w", "-D", d], env)
