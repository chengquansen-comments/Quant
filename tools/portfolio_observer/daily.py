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


def daily():
    start = datetime.now(ZONE)
    check(eligible(start), "outside 05:20")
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
