"""Export relative minute paths for all candidates, before direction and account selection."""
import gzip, json
import numpy as np
from .prepare import ASSETS, HERE, LAB, ZERO, MINUTE, ORIGIN, at, matrix, measures, sha
from datetime import datetime, timezone


def build():
    plan = json.loads((HERE / "plan.json").read_bytes())
    patch = json.loads((LAB / "repair.json").read_bytes())
    evidence = json.loads((LAB / "inputs.json").read_bytes())
    events = []
    for index, symbol in enumerate(ASSETS):
        tape = matrix(symbol).copy()
        for fix in patch.values():
            if fix["asset"] == symbol:
                for i, v in fix["filled"].items():
                    tape[int(i), 6:10] = v
        rows = measures(tape)
        idx = np.arange(len(rows))
        eligible = (
            (rows[:, 0] >= min(plan["neighbors"]))
            & (rows[:, 1] >= min(plan["neighbors"]))
            & np.isfinite(rows).all(1)
        )
        eligible &= (idx + 1) * 5 >= at(2021)
        evidence[symbol]["research_missing_mark"] = int(np.isnan(tape[at(2021) :, 6]).sum())
        eligible &= np.isfinite(tape[:, 6].reshape(-1, 5)).all(1)
        for j in np.flatnonzero(eligible):
            t = int((j + 1) * 5)
            if t < at(2021) or t + 45 >= len(tape):
                continue
            date = datetime.fromtimestamp((ORIGIN + t * MINUTE) / 1000, timezone.utc)
            if t + 45 >= at(date.year + 1):
                continue
            a, b, sign, finish, _, basis, amp, vol = rows[j]
            reference = tape[t - 1, 3]
            # Funding is signed cost per long unit. Zero open is a no-fill flag.
            path = tape[t : t + 40]
            v = path[:, [0, 6, 7, 8, 10]] / reference
            v[path[:, 4] <= 0, 0] = 0
            v[~np.isfinite(v)] = 0
            events.append(
                dict(
                    t=t,
                    day=date.strftime("%Y-%m-%dT%H:%MZ"),
                    asset=index,
                    year=date.year,
                    a=a,
                    b=b,
                    sign=int(sign),
                    finish=finish,
                    basis=basis,
                    amp=amp,
                    volume=vol,
                    bars=np.round(v, 11).tolist(),
                )
            )
        print(symbol, len(events), flush=True)
    events.sort(key=lambda r: (r["t"], -min(r["a"], r["b"]), r["asset"]))
    raw = json.dumps(events, separators=(",", ":"), allow_nan=False).encode()
    with (LAB / "events.json.gz").open("wb") as f, gzip.GzipFile(
        filename="", mode="wb", fileobj=f, mtime=0
    ) as z:
        z.write(raw)
    summary = dict(
        assets=ASSETS,
        events=len(events),
        sha256=sha(raw),
        schema=["open", "markOpen", "markHigh", "markLow", "funding_per_unit"],
        metadata=evidence,
        repairs=patch,
    )
    (LAB / "evidence.json").write_text(json.dumps(summary, sort_keys=True), encoding="utf8")


if __name__ == "__main__":
    build()
