"""Native Windows scheduled entry. Never append to the official strategy journal."""
from datetime import datetime, timezone, timedelta
import json
import hashlib
import time
import os
from pathlib import Path
import sys
import site

if __name__ == "__main__" and not __package__:
    root = Path(__file__).resolve().parents[2]
    if Path.cwd().resolve() != root:
        raise SystemExit(3)
    folder = root / "data/local/portfolio-live-development/bridge"
    config = json.loads((folder / "read-only-install.json").read_text(encoding="utf-8-sig"))
    allowed = Path(config["python"]).resolve()
    if Path(sys.executable).resolve() not in (allowed, allowed.with_name("pythonw.exe")):
        raise SystemExit(4)
    sources = config["files"]
    if len(sources) < 17 or "tools/portfolio_observer/daily.py" not in sources:
        raise SystemExit(5)
    for name, expected in sources.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest().upper() != expected:
            raise SystemExit(6)
    os.environ.update(
        OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", GOMAXPROCS="2", PYTHONIOENCODING="utf-8"
    )
    os.environ["PYTHONPATH"] = str(Path.home() / "AppData/Local/QuantSaaS/research/numpy126-jlv")
    sys.path[:0] = [str(root), os.environ["PYTHONPATH"], site.getusersitepackages()]
    __package__ = "tools.portfolio_observer"
    if sys.argv[1:] == ["--check"]:
        from tools.portfolio_observer.observe import identified

        identified()
        print("Observer hashes, runtime and registration verified")
        raise SystemExit(0)
from .agent import BINS, ROOT
from .fees import check, canonical

ZONE = timezone(timedelta(hours=8))


def eligible(now):
    t = now.astimezone(ZONE)
    return t.hour == 5 and t.minute == 20


def checkpoint(folder, record):
    file = folder / ("attempt-" + str(record["start_ms"]) + ".json")
    with file.open("xb") as f:
        f.write(canonical(record))


def take_request(folder, now_ms):
    # Only a recent, single-use local trigger is valid. Neither the clock nor
    # account/market inputs are accepted from the requesting process.
    pending = []
    if not folder.exists():
        return None
    for p in sorted(folder.glob("request-*.json")):
        if p.is_symlink() or p.stat().st_size > 512:
            raise ValueError("invalid observer request")
        raw = json.loads(p.read_bytes().decode("utf-8-sig"))
        stamp = raw["requested_ms"]
        check(
            set(raw) == {"requested_ms", "orders_enabled"}
            and type(stamp) is int
            and p.name == f"request-{stamp}.json"
            and raw["orders_enabled"] is False,
            "read-only request required",
        )
        if (folder / f"claim-{stamp}").exists() or now_ms - stamp > 90000:
            continue
        check(now_ms >= stamp, "future request")
        pending.append(stamp)
    if not pending:
        return None
    check(len(pending) == 1, "ambiguous request")
    token = pending[0]
    with (folder / f"claim-{token}").open("xb") as f:
        f.write(str(now_ms).encode())
    return token


def immediate(start):
    folder = BINS / "now"
    trigger = int(start.timestamp() * 1000)
    token = take_request(folder, trigger)
    check(token is not None, "missing one-use request")
    event = dict(
        requested_ms=token,
        trigger_ms=trigger,
        start_ms=int(time.time() * 1000),
        kind="task_now",
        orders_enabled=False,
    )
    try:
        from .observe import observe

        p = observe(trigger="task_now")
        event.update(
            status="RECORDED", record=p.name, checksum=hashlib.sha256(p.read_bytes()).hexdigest()
        )
    except Exception as exc:
        event.update(status="BLOCKED", reason=type(exc).__name__)
    event["end_ms"] = int(time.time() * 1000)
    with (folder / f"result-{token}.json").open("xb") as f:
        f.write(canonical(event))
    return 0 if event["status"] == "RECORDED" else 2


def daily():
    start = datetime.now(ZONE)
    if not eligible(start):
        return immediate(start)
    journal = BINS / "scheduled"
    journal.mkdir(exist_ok=True, parents=True)
    day = start.strftime("%Y-%m-%d")
    claim = journal / (day + ".start")
    with claim.open("xb") as f:
        f.write(start.isoformat().encode())
    # A late ledger can be verified again. Each attempt retains its actual
    # collection timestamp; no catch-up outside this run may claim 05:20.
    for i in range(3):
        stamp = int(time.time() * 1000)
        event = dict(
            day=day,
            scheduled_ms=int(start.replace(second=0, microsecond=0).timestamp() * 1000),
            start_ms=stamp,
            trigger_ms=int(start.timestamp() * 1000),
            attempt=i + 1,
            orders_enabled=False,
        )
        try:
            from .observe import observe

            evidence = observe(trigger="05:20")
            event.update(
                status="RECORDED",
                record=evidence.name,
                checksum=hashlib.sha256(evidence.read_bytes()).hexdigest(),
            )
        except Exception as e:
            event.update(status="BLOCKED", reason=type(e).__name__)
        event["end_ms"] = int(time.time() * 1000)
        checkpoint(journal, event)
        if event["status"] == "RECORDED":
            return 0
        if i < 2:
            time.sleep(180)
    return 2


if __name__ == "__main__":
    raise SystemExit(daily())
