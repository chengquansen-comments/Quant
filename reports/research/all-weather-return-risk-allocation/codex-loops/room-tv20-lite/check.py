"""核对旧归档或离线摘要，任何数值差异均报错。"""
import argparse
from pathlib import Path
import json, hashlib
import numpy as np
import pandas as pd
import replay
import p07c

ROOT = Path(__file__).resolve().parent
ORDER = [
    "signal",
    "execution",
    "monthly",
    "scale",
    *replay.SY,
    "raw_DBC",
    "stock_rc",
    "limit",
    "vol",
    *["rc_" + x for x in replay.SY],
]
STATES = ["decision", "old_level", "new_level", "scale"]
MONTH = ["signal", *replay.SY, "raw_DBC", "limit"]


def read(p):
    return pd.read_csv(p, float_precision="round_trip", keep_default_na=False)


def projected(data):
    # 只对原归档的同语义列做比较。派生的档位确认标志另做边界测试。
    out = {k: data[k] for k in ["orders", "ledger", "metrics", "returns", "targets", "annual"]}
    out["states"] = data["states"][STATES]
    out["upstream"] = data["upstream"].reset_index(drop=True)
    return out


def reference(old):
    """只有检查程序可读取旧研究。"""

    def original(name):
        frame = read(old / "evidence" / name)
        return frame[frame.key == "P07c"].reset_index(drop=True)

    refs = read(old / "ref_targets.csv")
    up = read(old / "anchors.csv")
    fixed = read(old / "fixed_candidates.csv")
    stages = []
    for name in [*replay.monthly.MENU, "WALK", "L02c"]:
        base = up if name == "FIRST" else refs if name in ("WALK", "L02c") else fixed
        stages.append(base.loc[base.key == name, ["key"] + MONTH])
    r = read(old / "evidence/returns.csv.gz")
    returns = pd.DataFrame(
        {"date": r.date, "L02c_regular": r.L02c_regular, **{m: r["P07c_" + m] for m in replay.FEE}}
    )
    return dict(
        orders=original("orders.csv.gz").drop(columns="key"),
        ledger=original("ledger.csv.gz").drop(columns="key"),
        metrics=original("results.csv").drop(
            columns=["key", "name", "role", "loop", "version", "target", "tail_pass"]
        ),
        returns=returns,
        targets=original("targets.csv")[ORDER],
        annual=read(old / "annual_choices.csv")[["year", "selected"]],
        states=original("states.csv.gz")[STATES],
        upstream=pd.concat(stages, ignore_index=True),
    )


def fingerprint(frame):
    digest = hashlib.sha256()
    for column in frame:
        digest.update((column + "\n").encode())
        x = frame[column].to_numpy()
        if x.dtype.kind in "bifu":
            x = x.astype("<f8")
            x[x == 0] = 0.0  # 比较数值，不区分正负零。
            if not np.isfinite(x).all():
                raise ValueError(column)
            digest.update(x.tobytes())
        else:
            digest.update(("\n".join(map(str, x)) + "\n").encode())
    return dict(rows=len(frame), fields=len(frame.columns), sha256=digest.hexdigest())


def compare(got, expected):
    for k, y in expected.items():
        x = got[k]
        if list(x.columns) != list(y.columns) or x.shape != y.shape:
            raise ValueError((k, list(x.columns), list(y.columns), x.shape, y.shape))
        for col in y:
            if not np.array_equal(x[col].to_numpy(), y[col].to_numpy()):
                diff = x[col].to_numpy() != y[col].to_numpy()
                i = np.flatnonzero(diff)[0]
                raise ValueError((k, col, i, int(diff.sum()), x[col].iloc[i], y[col].iloc[i]))


def test_state():
    # 对三个界限取相邻浮点数、跳过多个门槛、打断恢复确认和未预热。
    count = 0
    for th in [*p07c.LIMITS, *[x - 0.01 for x in p07c.LIMITS]]:
        for value in [np.nextafter(th, -np.inf), th, np.nextafter(th, np.inf), np.nan, 0.001, 0.30]:
            for state in range(4):
                for pending in (False, True):
                    x, y = state, pending
                    if np.isfinite(value):
                        if sum(value >= a for a in (0.08, 0.10, 0.12)) > state:
                            x += 1
                            y = False
                        elif state and value <= (0.08, 0.10, 0.12)[state - 1] - 0.01:
                            x -= int(pending)
                            y = not pending
                        else:
                            y = False
                    if (x, y) != p07c.advance(state, pending, value):
                        raise ValueError((state, pending, value))
                    count += 1
    return count


def prefix(prices, data):
    days, market = prices
    results = []
    for end in ["2013-01-04", "2020-03-19", "2022-09-27", "2026-02-05"]:
        upper = days.searchsorted(end, side="right")
        op, cl, guard, marks, ends = market
        cut = (op[:upper], cl[:upper], guard[:upper], marks[marks < upper - 1], ends[:upper])
        goals, states, *_ = replay.plan(days[:upper], cut)
        stop = days[upper - 1]
        ref = data["targets"].loc[data["targets"].execution <= stop]
        np.testing.assert_array_equal(days[list(goals)], ref.signal)
        np.testing.assert_array_equal(np.stack([q[0] for q in goals.values()]), ref[replay.SY].values)
        np.testing.assert_array_equal(
            [s[2] for s in states], data["states"].new_level.values[: len(states)]
        )
        results.append([stop, len(goals), len(states)])
    return results


def verify(old=None, deep=False):
    px = ROOT / "etf_prices.csv"
    if (
        hashlib.sha256(px.read_bytes()).hexdigest()
        != "1b8dcc92a3f2b816fe107ec9c3615974abc0649ea0598a57b30281f836570a7c"
    ):
        raise ValueError("原始价格摘要不一致")
    prices = replay.inputs(px)
    data = replay.report(*prices)
    got = projected(data)
    calls = test_state()
    if old is not None:
        expected = reference(old)
        compare(got, expected)
        print("原始归档逐项完全相同")
    sealed = json.loads((ROOT / "expected.json").read_text(encoding="utf8"))
    for name, frame in got.items():
        actual = fingerprint(frame)
        if actual != sealed[name]:
            raise ValueError((name, actual, sealed[name]))
    print("PASS", {k: len(v) for k, v in got.items()}, "状态机边界", calls)
    if deep:
        print("历史前缀", prefix(prices, data))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--reference", type=Path)
    cli.add_argument("--deep", action="store_true")
    args = cli.parse_args()
    verify(args.reference, args.deep)
