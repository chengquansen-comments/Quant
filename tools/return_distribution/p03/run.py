"""P03 isolated research. Freeze before evaluating any market. No exchange connectivity."""
import argparse
import csv
from datetime import date
import gzip
import io
import json
import math
from pathlib import Path
import subprocess
import numpy as np
from .prepare import ROOT, OUT, SYMBOLS, digest, canonical
from .predict import estimate, hindsight

HERE = Path(__file__).resolve().parent
RULES = json.loads((HERE / "design.json").read_bytes())
ARCHIVE = ROOT / "data/local/soxs_template/research"


def configs(market):
    perp = market == "crypto"
    for mode in [*RULES["baseline"], *RULES["controls"], *RULES["models"]]:
        if not perp and mode in ("short", "signed"):
            continue
        simple = mode in ("anchor", "leader", "signed", "raw", "flat")
        for b in [0.0] if simple else RULES["risk_budgets"]:
            for cap in [1] if simple else RULES["leverage_caps"][market]:
                strategy = f"P03-{market}-{mode}-D{int(100*b)}-L{cap}@0.1.0"
                for name, (fee, delay, part) in RULES["scenarios"].items():
                    yield dict(
                        ID=strategy,
                        Mode=mode,
                        Scenario=name,
                        Budget=b,
                        Cap=cap,
                        Scale=1,
                        Perp=perp,
                        Fee=fee,
                        Delay=delay,
                        Fraction=part,
                    )


def sources():
    files = [
        *HERE.glob("*.py"),
        HERE / "design.json",
        HERE / "cmd/main.go",
        *(ROOT / "internal/saas/p03lab").glob("*.go"),
    ]
    return {
        p.relative_to(ROOT).as_posix(): digest(p.read_bytes().replace(b"\r\n", b"\n"))
        for p in files
        if not p.name.startswith("test") and not p.name.endswith("_test.go")
    }


def protocol(market):
    c = list(configs(market))
    return dict(
        RULES,
        market=market,
        symbols=SYMBOLS[market],
        configurations=c,
        code_sha256=sources(),
        controls_extra=[
            "match-" + v["ID"]
            for v in c
            if v["Mode"] in ("forecast", "confirm") and v["Scenario"] == "main"
        ],
        source_sha256=RULES["inputs"][market],
    )


def table(rows):
    buf = io.StringIO(newline="")
    columns = list(dict.fromkeys(k for r in rows for k in r))
    w = csv.DictWriter(buf, columns, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode()


def metrics(result, start, tape):
    cfg = result["Config"]
    rows = result["Rows"]
    nav = np.array([r["Equity"] for r in rows], dtype=float)
    stress = np.array([r["Stress"] for r in rows])

    def require(condition):
        if not condition:
            raise ValueError("inconsistent ledger")

    fee = np.array([r["Fees"] for r in rows], dtype=float)
    fund = np.array([r["Funding"] for r in rows], dtype=float)
    pnl = np.array([r["LongPnL"] + r["ShortPnL"] for r in rows])
    traded = np.array([r["Traded"] for r in rows])
    basis = []
    pos = np.zeros(len(tape[0]["assets"]))
    for i, r in enumerate(rows):
        bars = tape[start + i]["assets"]
        after = np.zeros_like(pos)
        if r["Asset"] >= 0:
            after[r["Asset"]] = r["Nominal"] / bars[r["Asset"]]["mark"]
        basis.append(sum((new - old) * (b["px"] - b["mark"]) for b, new, old in zip(bars, after, pos)))
        require(
            abs(traded[i] - sum(abs(new - old) * b["px"] for b, new, old in zip(bars, after, pos)))
            < 1e-8 * max(1, abs(nav[i]))
        )
        pos = after
    require(np.allclose(nav, 1 + np.cumsum(np.r_[0, pnl[:-1]] - fee - basis), atol=1e-8, rtol=1e-8))
    dates = [r["Day"] for r in rows]
    years = (date.fromisoformat(tape[-1]["day"]) - date.fromisoformat(tape[start]["day"])).days / 365.25
    peak = np.maximum.accumulate(np.maximum(nav, 1))
    dd = 1 - nav / peak
    intraday = 1 - stress / peak
    valid = result["Status"] == "ok"
    stats = dict(
        id=cfg["ID"],
        scenario=cfg["Scenario"],
        mode=cfg["Mode"],
        budget=cfg["Budget"],
        cap=cfg["Cap"],
        status=result["Status"],
        last=dates[-1],
        max_drawdown=float(dd.max()),
        stress_dd=float(intraday.max()),
        stress_day=dates[int(intraday.argmax())],
        margin_buffer=min(r["MarginBuffer"] for r in rows) if cfg["Perp"] else None,
    )
    if not valid:
        return dict(stats, eligible=False)
    require(rows[-1]["Asset"] == -1 and nav.min() > 0)
    changes = nav / np.r_[1, nav[:-1]] - 1
    duration = current = 0
    for x in dd:
        current = current + 1 if x > 1e-12 else 0
        duration = max(duration, current)
    months = {}
    for day, v in zip(dates, np.log1p(changes)):
        months[day[:7]] = months.get(day[:7], 0.0) + v
    initial = RULES["initial_equity"]
    active = np.array([r["Nominal"] for r in rows]) / nav
    cagr = nav[-1] ** (1 / years) - 1
    days = np.array([date.fromisoformat(d).toordinal() for d in dates])
    idx = np.searchsorted(days, days - 365, side="right") - 1
    rolling = nav[idx >= 0] / nav[idx[idx >= 0]] - 1
    rolling_peak = 1.0
    annual = {}
    for year in range(2022, 2026):
        last = max(j for j, d in enumerate(dates) if d.startswith(str(year)))
        annual[str(year)] = nav[last] / rolling_peak - 1
        rolling_peak = nav[last]
    rate = int((traded > 1e-12).sum())
    benchmark = np.array([s["assets"][0]["mark"] for s in tape[start:]])
    bench = benchmark[1:] / benchmark[:-1] - 1
    selected = bench > 0
    best = max(months, key=months.get)
    return dict(
        stats,
        eligible=bool(not cfg["Budget"] or intraday.max() <= cfg["Budget"]),
        final_equity=nav[-1] * initial,
        cagr=cagr,
        calmar=cagr / dd.max() if dd.max() else None,
        annual_trades=rate / years,
        trades=rate,
        turnover=float((traded / nav).sum()),
        fees=fee.sum() * initial,
        net_funding_paid=fund.sum() * initial,
        basis_paid=sum(basis) * initial,
        pnl_long_after_funding=initial * sum(r["LongPnL"] for r in rows),
        pnl_short_after_funding=initial * sum(r["ShortPnL"] for r in rows),
        avg_gross=np.abs(active).mean(),
        max_gross=np.abs(active).max(),
        long_days=int((active > 0).sum()),
        short_days=int((active < 0).sum()),
        time_below_minus10=int((dd >= 0.1).sum()),
        dd10_episodes=int(((dd >= 0.1) & (np.r_[0, dd[:-1]] < 0.1)).sum()),
        max_underwater_sessions=duration,
        unrecovered=bool(dd[-1] > 1e-12),
        worst=float(changes.min()),
        expected_shortfall=float(np.sort(changes)[: math.ceil(0.05 * len(changes))].mean()),
        upside_capture=changes[1:][selected].sum() / bench[selected].sum(),
        best_month=best,
        cagr_without_best_month=math.exp((math.log(nav[-1]) - months[best]) / years) - 1,
        worst_rolling_year=float(rolling.min()),
        best_rolling_year=float(rolling.max()),
        **annual,
    )


def forecast_audit(forecasts):
    out = []
    for symbol in sorted(set(r["symbol"] for r in forecasts)):
        for year in ["all", "2022", "2023", "2024", "2025"]:
            rows = [
                r
                for r in forecasts
                if r["symbol"] == symbol
                and r["actual"] is not None
                and not r["phase"]
                and (year == "all" or r["execution"].startswith(year))
            ]
            for side, sgn in [("up", 1), ("down", -1)]:
                y = np.array([sgn * r["actual"] > 0 for r in rows])
                p = np.array([r["p_" + side] for r in rows])
                b = np.array([r["base_p_" + side] for r in rows])
                out.append(
                    dict(
                        symbol=symbol,
                        year=year,
                        side=side,
                        n=len(y),
                        predicted=p.mean(),
                        actual=y.mean(),
                        brier=np.mean((p - y) ** 2),
                        base_brier=np.mean((b - y) ** 2),
                    )
                )
    return out


def run(market, location, inputs, lab):
    if lab:
        from tools.data_center.storage import atomic_write
    else:

        def atomic_write(p, data):
            temp = p.with_suffix(p.suffix + ".part")
            temp.write_bytes(data)
            temp.replace(p)

    location.mkdir(exist_ok=False, parents=True)

    def save(name, data):
        atomic_write(location / name, data)

    p = protocol(market)
    raw = (inputs / (market + ".json.gz")).read_bytes()
    if digest(raw) != p["source_sha256"]:
        raise ValueError("input digest")
    save("protocol.json", canonical(p))
    try:
        print(market, "frozen", digest(canonical(p)), flush=True)
        tape = json.loads(gzip.decompress(raw))
        start, sessions, fits, forecast = estimate(tape, p)
        save("fits.json", canonical(fits))
        save("forecasts.csv.gz", gzip.compress(table(forecast), mtime=0))
        save("direction.csv", table(forecast_audit(forecast)))
        save("hindsight.csv", table(hindsight(tape, market, p["parameters"]["ex_post_scenario_h"])))
        with (location / "input.tmp").open("wb") as inp:
            inp.write(canonical(dict(start=start, tape=sessions, configs=p["configurations"])))
        results = []
        with (location / "input.tmp").open("rb") as inp, (location / "ledger.jsonl.gz").open(
            "wb"
        ) as fout:
            with gzip.GzipFile(filename="", mode="wb", fileobj=fout, mtime=0) as gz, subprocess.Popen(
                ["go", "run", "./tools/return_distribution/p03/cmd"],
                cwd=ROOT,
                stdin=inp,
                stdout=subprocess.PIPE,
            ) as proc:
                for line in proc.stdout:
                    item = json.loads(line)
                    results.append(metrics(item, start, tape))
                    gz.write(line)
                if proc.wait() != 0:
                    raise RuntimeError("SaaS Lab replay failed")
        (location / "input.tmp").unlink()
        if len([v for v in results if v["mode"] != "matched"]) != len(p["configurations"]):
            raise ValueError("missing results")
        save("metrics.csv", table(results))
        output = dict(
            protocol_sha256=digest(canonical(p)),
            results=results,
            orders_enabled=False,
            hashes={a.name: digest(a.read_bytes()) for a in sorted(location.iterdir()) if a.is_file()},
        )
        save("results.json", canonical(output))
        print(market, "complete", len(results), flush=True)
    except Exception as exc:
        save("failed_run.json", canonical(dict(reason=str(exc), kind=type(exc).__name__)))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("market", choices=SYMBOLS)
    parser.add_argument("--inputs", type=Path, default=OUT)
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    location = (
        args.replay
        if args.replay
        else (
            ARCHIVE / ("p03_" + args.market + "_20261226_r2")
            if args.market == "equity"
            else OUT / "crypto_r2"
        )
    )
    run(args.market, location, args.inputs, args.replay is None)
