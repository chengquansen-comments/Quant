"""Execute one isolated P02 market. No model or data is shared between workers."""
import argparse
import sys
from pathlib import Path
import numpy as np

from .engine import (
    HERE,
    RULES,
    PLAN,
    AUDIT,
    IDS,
    GATES,
    sha,
    encoded,
    write,
    read,
    first_round,
    load_market,
)


def checkpoint(root, stage, year, compute):
    name = f"{year}-{stage}.json.gz"
    path = root / name
    receipt = root / (name + ".sha256")
    if receipt.exists():
        if sha(path) != receipt.read_text().strip():
            raise ValueError("checkpoint mismatch")
    else:
        value = compute()
        write(path, value)
        with receipt.open("x") as f:
            f.write(sha(path))
    print(encoded(dict(stage=stage, year=year, file=name, sha256=sha(path))).decode(), flush=True)
    return read(path)


def baseline(root, market, year):
    def l1():
        pre = load_market(market, f"{year-1}-12-31")
        return dict(first_round(p, h, year) for p in pre.values() for h in PLAN["horizons"])

    return checkpoint(root, "L1", year, l1)


def freeze(root, market):
    root.mkdir(parents=True, exist_ok=True)
    meta = dict(
        market=market,
        rules=RULES,
        queue=PLAN,
        models=IDS,
        metrics=GATES,
        inputs=AUDIT["outputs"],
        numpy=np.__version__,
        python=sys.version.split()[0],
        engine=sha(HERE / "engine.py"),
        runner=sha(HERE / "__main__.py"),
    )
    path = root / "protocol.json"
    if not path.exists():
        write(path, meta)
    if read(path) != meta:
        raise ValueError("changed freeze: choose a new run id")


def run(base, market, stage):
    root = base / market
    freeze(root, market)
    if stage == "L1":
        baseline(root, market, 2024)
    else:
        from .research import iterate

        iterate(root, market, baseline, checkpoint)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("market", choices=RULES["markets"])
    parser.add_argument("stage", choices=["L1", "review"])
    run(**vars(parser.parse_args()))
