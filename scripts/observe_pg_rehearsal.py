"""Run only the isolated PostgreSQL controls against an authenticated local observation."""
import argparse
import json
from pathlib import Path
from tools.portfolio_observer.agent import BINS, pipe
from tools.portfolio_observer.fees import check, canonical
from tools.portfolio_observer.local_pg import cluster
from tools.portfolio_observer.status import audit_observation, schedule_refs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pg-bin", required=True, type=Path)
    args = parser.parse_args()
    from tools.soxs_template import z8_ms275e_handoff as h
    from tools.portfolio_observer.observe import identified

    current = identified()
    files = sorted(BINS.glob("observation-*.json"))
    check(files, "no read-only input")
    path = files[-1]
    doc = h.read_json(path)
    observation = audit_observation(path, schedule_refs(), set(h.BOOK.glob("????-??-??.json")))
    check(observation and doc["request"]["Frame"]["receipt"] == current["checksum"], "source")
    check(0 <= h.rv.account.now() - observation[-1] < 900000, "expired source")
    # Pass only the read-only request, never a login, Agent profile or production DSN.
    with cluster(args.pg_bin, BINS) as env:
        output = json.loads(pipe("review-pg-probe", canonical(doc["request"]), env=env))
        check(
            output["Database"] == "postgres" and output["Winners"] == 1 and output["ExchangeWrites"] == 0,
            "isolation",
        )
        check(
            all(
                output[k] is True
                for k in ("ReplaySafe", "OldWriterBlocked", "StopBlocked", "Canceled", "Rollback")
            ),
            "controls",
        )
        check(not observation[3] or output["ConflictsHeld"] is True, "held")
    h.write_frozen(
        BINS / ("pg-" + path.name),
        dict(scope="isolated_controls_only", source=h.digest(path), result=output),
    )
    print("PASS local PostgreSQL contention and recovery, no live authorization")


if __name__ == "__main__":
    main()
