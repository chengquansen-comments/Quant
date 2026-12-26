"""Second, explicitly post-P03 research family. Same data, ledger and costs."""
from pathlib import Path
import argparse
import csv
import gzip
import json
import math
import subprocess
from ..p03 import run as p3
from ..p03.prepare import canonical, digest, ROOT, OUT

HERE = Path(__file__).resolve().parent


def protocol(market, first):
    parent = json.loads((first / "results.json").read_bytes())
    if parent["protocol_sha256"] != digest((first / "protocol.json").read_bytes()):
        raise ValueError("prior protocol changed")
    for name, h in parent["hashes"].items():
        if digest((first / name).read_bytes()) != h:
            raise ValueError("parent evidence changed")
    perp = market == "crypto"
    configs = []
    modes = ["leader", "long", "filter"] + (["short", "two"] if perp else [])
    for cap in [1, 2, 3] if perp else [1]:
        for sigma in [0.015, 0.03, 0.05]:
            for mode in modes:
                identifier = f"P04-{market}-{mode}-V{round(sigma*1000)}-L{cap}@0.1.0"
                for name, (fee, delay, part) in p3.RULES["scenarios"].items():
                    configs.append(
                        dict(
                            ID=identifier,
                            Mode=mode,
                            Perp=perp,
                            Cap=cap,
                            Budget=0,
                            Scale=sigma,
                            Scenario=name,
                            Fee=fee,
                            Delay=delay,
                            Fraction=part,
                        )
                    )
    files = [HERE / "cmd/main.go", HERE / "run.py", ROOT / "internal/saas/p04lab/cycle.go"]
    return dict(
        strategy_id="P04-cycle",
        strategy_version="0.1.0",
        market=market,
        parent_sha256=digest((first / "results.json").read_bytes()),
        initial_equity=100000,
        baseline=[
            "P03 anchor",
            "P03 leader",
            "P03 raw",
            "P04 leader",
            "P04 long",
            "P04 short",
            "P04 two",
        ],
        parameters=dict(
            fast=20,
            slow=60,
            first_fraction=0.5,
            risk="Scale / trailing daily sd; cap at Cap",
            filter="P03 unit-side expected log growth above zero with trend alignment",
            attribution="Match filter gross exposure to unfiltered 20-session relative leader",
            hypothesis="Replacing equity-distance feedback with trailing volatility may restore capacity after losses. Test cost, crash and rebound fragility; high return with excessive intraperiod drawdown fails.",
        ),
        variants=configs,
        controls_extra=[
            "match-" + v["ID"] for v in configs if v["Mode"] == "filter" and v["Scenario"] == "main"
        ],
        execution=p3.RULES["execution"],
        costs=p3.RULES["costs"],
        evidence_class="post_P03_consumed_history",
        from_date="2022-01-01",
        through_date="2025-12-31",
        risk_budgets=[0.2, 0.35, 0.5],
        selection="For each budget, main and stress must pass intraday drawdown. Rank by lower CAGR then lower turnover. Report partial, delay and removal independently. No independent evidence. No more variants after this family.",
        target_net_cagr=10,
        orders_enabled=False,
        code_sha256={
            **p3.sources(),
            **{
                p.relative_to(ROOT).as_posix(): digest(p.read_bytes().replace(b"\r\n", b"\n"))
                for p in files
            },
        },
    )


def execute(market, first, inputs, out, lab):
    if lab:
        from tools.data_center.storage import atomic_write
    else:

        def atomic_write(path, data):
            tmp = path.with_suffix(".part")
            tmp.write_bytes(data)
            tmp.replace(path)

    out.mkdir(parents=True, exist_ok=False)
    plan = protocol(market, first)
    atomic_write(out / "protocol.json", canonical(plan))
    print("frozen", market, digest(canonical(plan)), flush=True)
    try:
        raw = (inputs / (market + ".json.gz")).read_bytes()
        if digest(raw) != p3.RULES["inputs"][market]:
            raise ValueError("source hash mismatch")
        tape = json.loads(gzip.decompress(raw))
        start, sessions, fits, _ = p3.estimate(tape, p3.protocol(market))
        if digest(canonical(fits)) != digest((first / "fits.json").read_bytes()):
            raise ValueError("fit mismatch")
        annual = 365.25 if market == "crypto" else 252
        signals = []
        for t, session in zip(tape, sessions, strict=True):
            signals.append(
                [
                    dict(
                        fast=b["x"]["r20"],
                        slow=b["x"]["r60"],
                        dailyVol=b["x"]["rv20"] / math.sqrt(annual),
                        up=s["long"],
                        down=s["short"],
                    )
                    for b, s in zip(t["assets"], session["scores"])
                ]
            )
        tmp = out / "inputs.tmp"
        tmp.write_bytes(
            canonical(dict(start=start, tape=sessions, signals=signals, configs=plan["variants"]))
        )
        results = []
        with tmp.open("rb") as f, (out / "ledger.jsonl.gz").open("wb") as file:
            with gzip.GzipFile(filename="", mode="wb", fileobj=file, mtime=0) as gz, subprocess.Popen(
                ["go", "run", "./tools/return_distribution/p04/cmd"],
                cwd=ROOT,
                stdin=f,
                stdout=subprocess.PIPE,
            ) as proc:
                for line in proc.stdout:
                    item = json.loads(line)
                    r = p3.metrics(item, start, tape)
                    r["budget"] = None
                    r["eligible"] = {
                        str(k): r["status"] == "ok" and r["stress_dd"] <= k for k in plan["risk_budgets"]
                    }
                    results.append(r)
                    gz.write(line)
                if proc.wait() != 0:
                    raise RuntimeError("replay failed")
        tmp.unlink()
        if len([r for r in results if r["mode"] != "matched"]) != len(plan["variants"]):
            raise ValueError("incomplete family")
        atomic_write(out / "metrics.csv", p3.table(results))
        output = dict(
            protocol_sha256=digest(canonical(plan)),
            results=results,
            orders_enabled=False,
            hashes={a.name: digest(a.read_bytes()) for a in sorted(out.iterdir()) if a.is_file()},
        )
        atomic_write(out / "results.json", canonical(output))
        print("complete", market, len(results), flush=True)
    except Exception as exc:
        atomic_write(out / "failed_run.json", canonical(dict(reason=str(exc))))
        raise


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("market", choices=["crypto", "equity"])
    cli.add_argument("--inputs", type=Path, default=OUT)
    cli.add_argument("--parent", type=Path)
    cli.add_argument("--replay", type=Path)
    a = cli.parse_args()
    first = a.parent or (
        OUT / "crypto_r2" if a.market == "crypto" else p3.ARCHIVE / "p03_equity_20261226_r2"
    )
    out = a.replay or (
        OUT / "p04_crypto" if a.market == "crypto" else p3.ARCHIVE / "p04_equity_20261226"
    )
    execute(a.market, first, a.inputs, out, a.replay is None)
