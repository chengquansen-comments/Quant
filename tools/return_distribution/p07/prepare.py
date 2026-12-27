"""Build frozen, checksum-verified USD-M minute inputs in the historical Lab."""
from pathlib import Path
import datetime as dt
import json, hashlib, csv
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LAB = ROOT / "data/local/return_distribution/p07"
ASSETS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
ZERO = dt.date(2020, 12, 1)
MINUTE = 60000
ORIGIN = int(dt.datetime(2020, 12, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)


def at(year):
    return (dt.date(year, 1, 1) - ZERO).days * 1440


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(symbol):
    from tools.market import crypto_volume_inputs as inp

    n = at(2026)
    tape = np.full((n, 10), np.nan)
    hashes = {}
    for path, kind, left, right in inp.sources(symbol):
        if left >= ORIGIN + n * MINUTE:
            break
        idx, v, digest = inp.read_month(path, kind, left, right)
        hashes[path] = digest
        if kind == "klines":
            tape[idx, :6] = v.T
        else:
            tape[idx, 6:] = v.T
    for path, (expected, asset, kind, left, right) in inp.supplements().items():
        if symbol != asset or left >= ORIGIN + n * MINUTE:
            continue
        idx, v, digest = inp.read_month(path, kind, left, right)
        if digest != expected:
            raise ValueError("supplement hash")
        hashes[path] = digest
        cols = slice(0, 6) if kind == "klines" else slice(6, 10)
        missing = ~np.isfinite(tape[idx, cols.start])
        tape[idx[missing], cols] = v.T[missing]
    info = dict(
        archives=len(hashes),
        missing_trade=int(np.isnan(tape[:, 0]).sum()),
        missing_mark=int(np.isnan(tape[:, 6]).sum()),
        minutes=n,
    )
    funding = np.zeros(n)
    folder = ROOT / "data/local/market_research"
    rates = (
        folder / "aiyuan_btc_cycle_perp_inputs"
        if symbol == ASSETS[0]
        else folder / "eth_sol_roll_inputs" / symbol
    ) / "fundingRate"
    times = set()
    fallback = 0
    for p in sorted(rates.glob("*.json")):
        if int(p.name.split("_")[0]) >= ORIGIN + n * MINUTE:
            continue
        data = p.read_bytes()
        hashes[p.relative_to(folder).as_posix()] = sha(data)
        for event in json.loads(data):
            delta = int(event["fundingTime"]) - ORIGIN
            i = round(delta / MINUTE)
            if not 0 <= i < n:
                continue
            if i % 60 or abs(i * MINUTE - delta) >= 1000 or i in times or event["symbol"] != symbol:
                raise ValueError(event)
            times.add(i)
            fallback += int(not event["markPrice"])
            funding[i] = float(event["fundingRate"]) * float(event["markPrice"] or tape[i, 6])
    if not set(range(0, n, 480)) <= times or not np.all(np.isfinite(funding)):
        raise ValueError("funding gaps")
    info.update(funding_events=len(times), basis_substitutions=fallback)
    np.save(LAB / (symbol + ".npy"), np.column_stack((tape, funding)))
    print(symbol, info, flush=True)
    return dict(info=info, files=hashes)


def matrix(symbol):
    return np.load(LAB / (symbol + ".npy"), mmap_mode="r")


def measures(bars):
    import pandas as pd

    x = bars.reshape(-1, 5, 11)
    high = x[:, :, 1].max(1)
    low = x[:, :, 2].min(1)
    close = x[:, -1, 3]
    prev = np.r_[np.nan, close[:-1]]
    vol = x[:, :, 4].sum(1)
    amplitude = np.log(high / low)

    def past(v):
        return pd.Series(v).shift(1).rolling(288, min_periods=288).median().to_numpy()

    with np.errstate(invalid="ignore", divide="ignore"):
        a = amplitude / past(amplitude)
        b = vol / past(vol)
        up = np.log(high / prev)
        down = np.log(prev / low)
        sign = np.where(up >= down, 1.0, -1.0)
        finish = np.where(sign > 0, np.log(close / low), np.log(high / close)) / amplitude
        ret = np.log(close / prev)
        basis = np.log(close / x[:, -1, 9])
    return np.column_stack([a, b, sign, finish, ret, basis, amplitude, vol])


def support():
    import pandas as pd

    stats = []
    for symbol in ASSETS:
        x = measures(matrix(symbol)[: at(2024)])
        a, b, sign, finish = x.T[:4]
        for year in [2021, 2022, 2023]:
            idx = np.arange(len(a))
            year_ok = (idx >= at(year) // 5) & (idx < at(year + 1) // 5)
            for k in [3, 4, 5, 6]:
                for side in (-1, 1):
                    subset = year_ok & (sign == side) & np.isfinite(x).all(axis=1)
                    for typ, condition in [("rejected", finish <= 0.3), ("extended", finish >= 0.8)]:
                        for tag, mask in [
                            ("both", (a >= k) & (b >= k)),
                            ("range_only", (a >= k) & (b < k)),
                            ("volume_only", (b >= k) & (a < k)),
                            ("neither", (a < k) & (b < k)),
                        ]:
                            ids = np.flatnonzero(subset & condition & mask)
                            count = 0
                            last = -100
                            for j in ids:
                                if j >= last + 12:
                                    count += 1
                                    last = j
                            stats.append((symbol, year, k, side, typ, tag, len(ids), count))
    pd.DataFrame(
        stats, columns=["asset", "year", "k", "direction", "shape", "filter", "bars", "spaced_60m"]
    ).to_csv(LAB / "support.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    LAB.mkdir(parents=True, exist_ok=True)
    result = {s: load(s) for s in ASSETS}
    (LAB / "inputs.json").write_text(json.dumps(result, sort_keys=True))
    support()
