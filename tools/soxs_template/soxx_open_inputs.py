"""Point-in-time SOXX stock roster and aligned split-only SIP opens and closes."""
from bisect import bisect_right
from dataclasses import dataclass
import gzip
import json
from pathlib import Path

import numpy as np

from tools.data_center.storage import expected_sessions
from . import weather_direction_breadth_inputs as breadth
from .decade_credit_study import verify_hashes
from .outer_research_study import sha


# SOXX is complete on page one of the decade SIP archive (page two is SPY).
# Check all SOXX dates, including the overlap with the Nov 20 cohort.
DECADE_SHA = "594aa5e28ed804787f0fe561133adfacd721748809b42467156f2e58c1931b8d"
RECENT = ("data/local/soxs_template/research/weather_v3_extreme_soxl_cohort_20261121T031029_153605Z/"
          "inputs/recent_bounded/20261120T232724_937971Z/raw/")
ETF_SOURCES = {
    f"data/local/soxs_template/decade_inputs/20261029T022049_846745Z/raw/{DECADE_SHA}.json": DECADE_SHA,
    RECENT + "raw.json": "a220fdb572a3c6338db141d2c76695b435deb9dd5a6ae71500b9470fc37765b6",
}
ACTIONS = breadth.PROJECT / RECENT / "actions.json"


@dataclass(frozen=True)
class Inputs:
    days: tuple[str, ...]
    symbols: tuple[str, ...]
    opens: np.ndarray
    closes: np.ndarray
    members: np.ndarray
    audit: dict
    evidence: dict


def _membership(days, symbols, reports):
    """Activate each report strictly after filing, without conditioning on quotes."""
    columns = {s: j for j, s in enumerate(symbols)}
    mask = np.zeros((len(days), len(symbols)), dtype=bool)
    disclosures = []
    for k, report in enumerate(reports):
        start = bisect_right(days, report["filed"])
        if start >= len(days):
            break
        stop = bisect_right(days, reports[k + 1]["filed"]) if k + 1 < len(reports) else len(days)
        tickers = sorted(report["weights"])
        mask[start:stop, [columns[s] for s in tickers]] = True
        disclosures.append(dict(as_of=report["as_of"], filed=report["filed"],
                                accepted=report["accepted"], accession=report["accession"],
                                effective=days[start], tickers=tickers))
    return mask, disclosures


def _bars(path):
    raw = path.read_bytes()
    data = json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)
    if "request" in data:
        req = data["request"]
        if req["feed"] != "sip" or req["adjustment"] != "split":
            raise ValueError(f"SOXX_OPEN_ADJUSTMENT:{path.name}")
        for day, op, _, _, close, _ in data["payload"]:
            yield req["symbol"], day, op, close
    else:
        if data["next_page_token"] and path.stem != DECADE_SHA:
            raise ValueError(f"SOXX_OPEN_TRUNCATED:{path.name}")
        for symbol, rows in data["bars"].items():
            for row in rows:
                day = row["t"][:10]
                # Keep the October archive units across the verified 3-for-1 split.
                scale = 3 if symbol == "SOXX" and day >= "2026-11-05" else 1
                yield symbol, day, row["o"] * scale, row["c"] * scale


def _prices(days, symbols, history, paths):
    # Match each opening print to its sealed close. Missing prints remain NaN.
    rows = {d: i for i, d in enumerate(days)}
    columns = {s: j for j, s in enumerate(symbols)}
    opens = np.full((len(days), len(symbols)), np.nan)
    closes = np.full_like(opens, np.nan)
    for symbol, bars in history.items():
        if len({ident for _, ident in bars.values()}) > 1:
            raise ValueError(f"SOXX_OPEN_IDENTITY_CHANGE:{symbol}")
        for day, (close, _) in bars.items():
            if day in rows:
                closes[rows[day], columns[symbol]] = close
    for path in paths:
        for symbol, day, op, close in _bars(path):
            if day not in rows or symbol not in columns:
                continue
            i, j = rows[day], columns[symbol]
            if j and not np.isfinite(closes[i, j]):
                continue
            if (not np.isfinite(op) or op <= 0 or not np.isfinite(close) or close <= 0
                    or (np.isfinite(closes[i, j]) and closes[i, j] != close)
                    or (np.isfinite(opens[i, j]) and opens[i, j] != op)):
                raise ValueError(f"SOXX_OPEN_PRICE_CONFLICT:{symbol}:{day}")
            opens[i, j], closes[i, j] = op, close
    if not np.isfinite(opens[:, 0]).all() or not np.array_equal(np.isnan(opens), np.isnan(closes)):
        raise ValueError("SOXX_OPEN_COVERAGE")
    return opens, closes


def load_inputs():
    """Read frozen archives only. Membership excludes column zero (the SOXX ETF)."""
    reports, hashes = breadth.dated_rosters()
    seal = breadth.read(breadth.SEAL)
    paths = list(map(Path, seal["source_hashes"]))
    hashes.update(seal["source_hashes"])
    hashes[str(ACTIONS)] = "2cf76a7c69679162c7639147e11cfe2ad0c8421a14c7fd54e5541c2e36498329"
    hashes.update({str(breadth.PRICE_FILE): seal["price_sha256"],
                   str(breadth.SEAL): sha(breadth.SEAL),
                   str(Path(breadth.__file__)): sha(breadth.__file__),
                   str(Path(__file__)): sha(__file__)})
    for rel, digest in ETF_SOURCES.items():
        path = breadth.PROJECT / rel
        paths.append(path)
        hashes[str(path)] = digest
    verify_hashes(hashes)
    actions = breadth.read(ACTIONS)["corporate_actions"]["forward_splits"]
    if [(s["ex_date"], s["old_rate"], s["new_rate"]) for s in actions
            if s["symbol"] == "SOXX"] != [("2026-11-05", 1, 3)]:
        raise ValueError("SOXX_OPEN_SPLIT")
    history = json.loads(gzip.decompress(breadth.PRICE_FILE.read_bytes()))
    days = tuple(expected_sessions("us_equity", breadth.FIRST_DAY, breadth.END))
    symbols = ("SOXX", *sorted({s for r in reports for s in r["weights"]}))
    members, disclosures = _membership(days, symbols, reports)
    opens, closes = _prices(days, symbols, history, paths)
    gaps = {}
    for j, symbol in enumerate(symbols):
        missing = np.flatnonzero(members[:, j] & np.isnan(closes[:, j]))
        if missing.size:
            gaps[symbol] = dict(first=days[missing[0]], last=days[missing[-1]], n=int(missing.size))
    covered = (members & np.isfinite(closes)).sum(axis=1)
    audit = dict(
        first=days[0], last=days[-1], sessions=len(days), stocks=len(symbols) - 1,
        source="TickerInside N-PORT 镜像，逐期核验 SEC 披露时点，未核实原始证券标识与每日真实成分",
        visibility="披露日之后首个纽约交易日生效，下一份生效前沿用已披露名单",
        pricing="Alpaca SIP 拆股调整开收盘，不含股息，不拼接更名或并购，不补缺价",
        disclosures=disclosures, member_quote_gaps=gaps,
        min_covered=int(covered[members.any(axis=1)].min()),
        missing_disclosure_sessions=int((~members.any(axis=1)).sum()),
        stock_bars=int(np.isfinite(closes[:, 1:]).sum()))
    evidence = {Path(path).relative_to(breadth.PROJECT).as_posix(): digest
                for path, digest in sorted(hashes.items())}
    return Inputs(days, symbols, opens, closes, members, audit, evidence)
