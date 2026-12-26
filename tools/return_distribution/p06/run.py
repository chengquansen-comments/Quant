"""Post-P05, bounded and retrospective; keep trading inside BTC, ETH, SOL."""
import argparse, json, subprocess, gzip
from pathlib import Path
from ..p05.run import panel, measure, sha, canonical, table, CACHE, ROOT, P


def configs():
    for mode in ("route", "any", "breadth", "short", "two"):
        for threshold in (
            [0.4, 0.5, 0.6] if mode == "breadth" else [0.6] if mode in ("two", "short") else [0]
        ):
            for risk in (0.0075, 0.015):
                key = f"P06-{mode}-T{int(100*threshold)}-V{int(10000*risk)}@0.1.0"
                for scenario, (fee, delay, part) in P["costs"].items():
                    yield dict(
                        ID=key,
                        Mode=mode,
                        Route=mode,
                        Scenario=scenario,
                        Threshold=threshold,
                        Fee=fee,
                        Delay=delay,
                        Fraction=part,
                        Scale=risk,
                        Perp=True,
                        Cap=2,
                    )


def run(src, prior, out):
    variants = list(configs())
    names, tape, signals = panel(src)
    for t in signals:
        for s in t:
            if s["fast"] == s["slow"] == 0 and s["dailyVol"] == 1:
                s["dailyVol"] = 0
    parent = json.loads((prior / "results.json").read_bytes())
    for key, digest in parent["hashes"].items():
        if sha((prior / key).read_bytes()) != digest:
            raise ValueError("P05 evidence changed")
    protocol = json.loads((prior / "protocol.json").read_bytes())
    for key, digest in protocol["inputs"].items():
        if sha((src / key).read_bytes()) != digest:
            raise ValueError("changed inputs")
    for key, digest in protocol["code"].items():
        if sha((ROOT / key).read_bytes().replace(b"\r\n", b"\n")) != digest:
            raise ValueError("changed dependency")
    files = [
        "tools/return_distribution/p06/run.py",
        "tools/return_distribution/p06/cmd/main.go",
        "internal/saas/p06lab/step.go",
    ]
    plan = dict(
        strategy="P06-core-route@0.1.0",
        parent_sha256=sha((prior / "results.json").read_bytes()),
        baseline="P05-core-leader and P05-ten-leader, corresponding risk settings",
        inherited="P05 data, time, 2x upper bound, friction, partial exits and acceptance budgets",
        start=P["start"],
        end=P["end"],
        capital_usdt=P["capital_usdt"],
        variants=variants,
        hypothesis="Test whether daily breadth or only borrowing broad rank timing and size helps the three majors. Compare identical gross, resize on core, independent positive and negative breadth routes.",
        selection="Use both costs, worst CAGR then turnover. Report all; breadth neighbors diagnostics; remove best month. Stop after scoring; consumed development only.",
        code={k: sha((ROOT / k).read_bytes().replace(b"\r\n", b"\n")) for k in files},
        orders=False,
    )
    out.mkdir(parents=True, exist_ok=False)
    (out / "protocol.json").write_bytes(canonical(plan))
    print("frozen", sha(canonical(plan)), flush=True)
    payload = canonical(
        dict(
            Tape=[dict(day=p["day"], quotes=p["assets"][:3]) for p in tape],
            Signals=signals,
            Configs=variants,
        )
    )
    res = subprocess.run(
        ["go", "run", "./tools/return_distribution/p06/cmd"],
        cwd=ROOT,
        input=payload,
        capture_output=True,
        check=True,
    )
    core = [dict(day=t["day"], assets=t["assets"][:3]) for t in tape]
    records = [measure(json.loads(row), core, names[:3]) for row in res.stdout.splitlines()]
    if len(records) != len(variants):
        raise ValueError("missing variants")
    (out / "metrics.csv").write_bytes(table(records))
    (out / "ledger.jsonl.gz").write_bytes(gzip.compress(res.stdout, mtime=0))
    (out / "results.json").write_bytes(
        canonical(
            dict(records=records, hashes={p.name: sha(p.read_bytes()) for p in sorted(out.iterdir())})
        )
    )
    print("completed", len(records))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--input", type=Path, default=CACHE / "frozen")
    cli.add_argument("--prior", type=Path, default=CACHE / "results")
    cli.add_argument("--out", type=Path, default=CACHE / "p06")
    a = cli.parse_args()
    run(a.input, a.prior, a.out)
