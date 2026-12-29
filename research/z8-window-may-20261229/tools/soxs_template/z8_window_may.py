"""Rebase two frozen R10 proxy series for comparison. No new signals, orders, or tuning."""
import csv
import html
import io
from datetime import date, timedelta
from pathlib import Path
import numpy as np
from . import z8_window as policy
from .z6_k84_r3 import freeze, finish, verify, read_json, digest, atomic_write, writer

ROOT = Path(__file__).resolve().parents[2] / "data/local/soxs_template"
R = ROOT / "research"
A = R / "z8-r10-audit_20261229"
OUT = R / "z8-window-may_20261229"
CAT = ROOT / "backtest_catalog"
BINDING = "eacafa9d6e9ffc495d2467e91ca926ae6daaf3c9fa1525d466fd916987fdd4e6"
IDS = {"B": "Z8.R10-B@0.1.1", "R": "Z8.R10-R@0.1.0"}
END = "2026-12-10"


def fixed(path, text):
    if path.exists():
        assert path.read_bytes() == text.encode()
    else:
        atomic_write(path, text.encode())


def verify_inputs():
    path = CAT / A.name / "R10.binding.json"
    assert digest(path) == BINDING
    seals = read_json(path)["seals"]
    for folder, seal in seals.items():
        assert verify(R / folder) == seal
    return seals


def stats(nav, cal, years):
    draw = 1 - cal / np.maximum.accumulate(cal)
    common = max(1 - nav / np.maximum.accumulate(nav))
    cagr = nav[-1]**(1 / years) - 1
    depths = np.maximum.reduceat(draw, np.flatnonzero(draw < 1.e-12))
    return dict(cagr=float(cagr), dailyDD=float(draw.max()), commonDD=float(common),
                calmar=float(cagr / common), n20=int(sum(depths >= .20)),
                days20=int(sum(draw >= .20)), multiple=float(nav[-1]))


def run():
    if not __debug__:
        raise ValueError("核验必须保留断言")
    seals = verify_inputs()
    with np.load(R / "z8-r10-panel_20261229/market.npz") as px:
        assert policy.first_close(px["times"].tolist()) == "2021-05-01"
    with np.load(R / "z8-r10-semi_20261229/main-cool.npz") as v:
        clock = v["dates"].tolist()
    start = policy.first_close(clock)
    assert start == "2021-05-03" and clock[-1] == END
    days = clock[clock.index(start):]
    assert len(days) == 1410 and days[1] == "2021-05-04"
    src = read_json(A / "protocol.json")
    OUT.mkdir(exist_ok=True)
    freeze(OUT, dict(strategy_id="Z8.window-may", strategy_version="1.0.0",
        baseline=IDS["B"], variants=IDS, costs=src["costs"], capital=src["capital"],
        windows=dict(first=start, end=END, transition="2021-10-06", hype="2025-09-05"),
        data_visibility=dict(source=seals, binding=BINDING,
                             code=digest(Path(__file__)), policy=digest(Path(policy.__file__))),
        parameters=dict(rule=policy.VERSION, rebased_only=True),
        execution="复用原逐期现金与日历估值，承接仓位、在途和交接成本。",
        scoring="首个共同收盘净值为1，自下一期计分。日历回撤含周末，Calmar 分母取共同收盘最大回撤。仅作区间校验。"))
    origin = date.fromisoformat(src["windows"]["all"][0])
    calendar = [(origin + timedelta(days=i)).isoformat()
                for i in range((date.fromisoformat(END) - origin).days + 1)]
    with (A / "ledger.csv").open(encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["decision"] >= start and r["key"] in IDS]
    years = (date.fromisoformat(END) - date.fromisoformat(start)).days / 365.25
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["strategy","cost","decision","settlement","stage","net","index"])
    evidence = []
    for cost in ("main","stress"):
        with np.load(A / (cost + "-curves.npz")) as curves:
            for key, identifier in IDS.items():
                subset = [r for r in rows if r["cost"] == cost and r["key"] == key]
                assert [r["decision"] for r in subset] == days[:-1]
                assert [r["settlement"] for r in subset] == days[1:]
                assert [r["stage"] for r in subset] == ["proxy"]*109 + ["frozen"]*1300
                net = np.array([float(r["net"]) for r in subset])
                amounts = np.array([[float(r[x]) for x in ("crypto","v7","third")] for r in subset])
                np.testing.assert_allclose(net, amounts.sum(1), atol=1.e-10)
                nav = np.r_[1., np.cumprod(1 + net)]
                cal = np.asarray(policy.rebase(calendar, curves[key], start, END))
                offsets = (np.array(days, dtype="datetime64[D]") - np.datetime64(start)).astype(int)
                np.testing.assert_allclose(nav, cal[offsets], rtol=1.e-10)
                for r, point in zip(subset, nav[1:]):
                    out.writerow([identifier, cost, r["decision"], r["settlement"], r["stage"], r["net"], point])
                evidence.append(dict(strategy=identifier, cost=cost, **stats(nav, cal, years)))
    fixed(OUT / "ledger.csv", buf.getvalue())
    finish(OUT, dict(periods=len(days)-1, proxy=109, original=1300, metrics=evidence,
                     forward=0, official_changed=False, orders=False))
    report = ["# 三仓回测起点核验", "",
              "仅半导体独立回测保留十年。其他场景从 2021 年 5 月各自第一个有效收盘起算。加密自然日为 5 月 1 日，纽约共同收盘为 5 月 3 日。",
              "", "本表从 2021-05-03 收盘归一净值和高水位，首期结算 05-04，至 2026-12-10 共 1,409 期。原仓位、仓龄、在途和调拨费用延续，固定 75,000 U 执行规模，指数逐期复利。", "",
              "| 冻结研究版本 | 成本 | 年化 | 日历最大回撤 | 共同收盘最大回撤 | 共同收盘 Calmar | ≥20% 次数 / 天数 |",
              "|---|---|---:|---:|---:|---:|---:|"]
    for a in evidence:
        report.append("| {strategy} | {cost} | {cagr:.2%} | {dailyDD:.2%} | {commonDD:.2%} | {calmar:.2f} | {n20} / {days20} |".format(**a))
    report += ["", "B 对应 JLR96，R 对应 JLC60-R。前 109 期采用历史成交代理，2021-10-06 起承接 1,300 期原冻结路径。早段缺完整挂单与永续资金费。仅重算既有历史的评价区间，未重建交易或重新验收。"]
    text = "\n".join(report) + "\n"
    fixed(OUT / "report.md", text)
    dest = CAT / OUT.name
    dest.mkdir(exist_ok=True)
    fixed(dest / "window.html", '<!doctype html><meta charset="utf-8"><title>三仓回测起点核验</title><pre style="white-space:pre-wrap;line-height:1.8">' + html.escape(text) + '</pre>')
    writer.write_frozen(dest / "window.binding.json", dict(results=verify(OUT), report=digest(OUT / "report.md"),
                                                          html=digest(dest / "window.html")))
    print(text)


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        if (OUT / "protocol.json").exists() and not (OUT / "results.json").exists():
            writer.write_frozen(OUT / "failed_run.json", dict(error=str(exc), protocol_sha256=digest(OUT / "protocol.json")))
        raise
