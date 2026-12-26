"""Finite P05 trials. Replay the public derived panel with the P04 step and P03 ledger."""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
from .source import CACHE, CORE, ROOT, sha
from ..p03.prepare import canonical
from ..p03.run import metrics, table

HERE = Path(__file__).parent.resolve()
P = json.loads((HERE / "plan.json").read_bytes())


def configs():
    for pool in P["pools"]:
        for mode in P["modes"]:
            for risk in P["daily_sigma"]:
                strategy = f"P05-{pool}-{mode}-V{int(10000*risk)}@0.1.0"
                for name, (fee, delay, part) in P["costs"].items():
                    yield dict(
                        ID=strategy,
                        Mode=mode,
                        Scenario=name,
                        Pool=pool,
                        Fee=fee,
                        Delay=delay,
                        Fraction=part,
                        Scale=risk,
                        Perp=True,
                        Cap=P["cap"],
                    )


def panel(src):
    rows = json.loads(gzip.decompress((src / "panel.json.gz").read_bytes()))
    names = json.loads((src / "audit.json").read_bytes())["symbols"]
    if len(rows) != 1462 or names[:3] != CORE:
        raise ValueError("calendar, core")
    stub = dict(px=1.0, mark=1.0, low=1.0, high=1.0, peak=1.0, funding=0.0, valid=False)
    tape = []
    signals = []
    for r in rows:
        quotes = [r["quotes"].get(s, stub) for s in names]
        flags = []
        for s in names:
            fast, slow, vol, _ = r["sig"].get(s, [0, 0, 1, 0])
            flags.append(dict(fast=fast, slow=slow, dailyVol=vol))
        tape.append(dict(day=r["day"], assets=quotes))
        signals.append(flags)
    return names, tape, signals


def invalid(item, tape):
    previous = -1
    for j, r in enumerate(item["Rows"], 1):
        if r["Day"] != tape[j]["day"]:
            raise ValueError("date mismatch")
        asset = r["Asset"]
        quotes = tape[j]["assets"]
        if previous >= 0 and "n" not in quotes[previous] and not quotes[previous]["valid"]:
            return j, previous
        if asset >= 0 and not quotes[asset]["valid"]:
            return j, asset
        previous = asset
    return None


def measure(item, tape, names):
    problem = invalid(item, tape)
    c = item["Config"]
    if problem:
        i, a = problem
        return dict(
            id=c["ID"],
            scenario=c["Scenario"],
            mode=c["Mode"],
            status="unverified_exit",
            last=tape[i]["day"],
            instrument=names[a],
        )
    result = metrics(item, 1, tape)
    result.pop("budget", None)
    result.pop("eligible", None)
    result["noncore_days"] = sum(v["Asset"] >= 3 for v in item["Rows"])
    result["distinct_assets"] = len(set(v["Asset"] for v in item["Rows"] if v["Asset"] >= 0))
    return result


def run(src, out):
    names, tape, signals = panel(src)
    conf = list(configs())
    files = [
        *HERE.glob("*.py"),
        HERE / "cmd/main.go",
        ROOT / "internal/saas/p04lab/cycle.go",
        ROOT / "internal/saas/p03lab/step.go",
        ROOT / "internal/saas/p03lab/replay.go",
        HERE.parent / "p03/run.py",
    ]
    protocol = dict(
        P,
        variants=conf,
        matched=[
            "match-" + c["ID"] for c in conf if c["Scenario"] == "main" and c["Pool"] in ("ten", "scaled")
        ],
        inputs={p.name: sha(p.read_bytes()) for p in sorted(src.iterdir())},
        code={p.relative_to(ROOT).as_posix(): sha(p.read_bytes().replace(b"\r\n", b"\n")) for p in files},
    )
    out.mkdir(exist_ok=False, parents=True)

    def save(file, raw):
        path = out / file
        part = out / (file + ".part")
        part.write_bytes(raw)
        part.replace(path)

    save("protocol.json", canonical(protocol))
    print("frozen", sha(canonical(protocol)), len(conf), flush=True)
    payload = canonical(
        dict(
            Tape=[dict(day=p["day"], quotes=p["assets"]) for p in tape],
            Signals=signals,
            Configs=conf,
            BNB=names.index("BNBUSDT"),
        )
    )
    records = []
    try:
        tmp = out / "payload.tmp"
        tmp.write_bytes(payload)
        with tmp.open("rb") as f, (out / "ledger.jsonl.gz").open("wb") as file:
            with gzip.GzipFile(filename="", mode="wb", fileobj=file, mtime=0) as gz, subprocess.Popen(
                ["go", "run", "./tools/return_distribution/p05/cmd"],
                cwd=ROOT,
                stdin=f,
                stdout=subprocess.PIPE,
            ) as proc:
                for line in proc.stdout:
                    result = json.loads(line)
                    problem = invalid(result, tape)
                    row = measure(result, tape, names)
                    if problem:
                        result["Rows"] = result["Rows"][: problem[0] - 1]
                        result["Status"] = "unverified_exit"
                    gz.write(canonical(result) + b"\n")
                    records.append(row)
                if proc.wait() != 0:
                    raise RuntimeError("simulation failed")
        tmp.unlink()
        if len([r for r in records if r["mode"] != "matched"]) != len(conf):
            raise ValueError("missing run")
        save("metrics.csv", table(records))
        save(
            "results.json",
            canonical(
                dict(records=records, hashes={p.name: sha(p.read_bytes()) for p in sorted(out.iterdir())})
            ),
        )
        print("complete", len(records))
    except Exception as exc:
        save("failed_run.json", canonical(dict(reason=str(exc))))
        raise


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, default=CACHE / "frozen")
    p.add_argument("--out", type=Path, default=CACHE / "results")
    args = p.parse_args()
    run(args.input, args.out)
