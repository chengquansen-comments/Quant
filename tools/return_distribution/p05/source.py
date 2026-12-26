"""As-of historical spot screen and read-only public Binance USD-M archive intake."""
import csv, io, json, hashlib, time, gzip, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "data/local/return_distribution/p05"
URL = "https://data.binance.vision/data/futures/um/monthly/"
CORE = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
EXCLUDED = "BUSD USDC FDUSD TUSD USDP DAI USDE USD1 EUR UST PAX USDS AEUR EURI XUSD USDJ".split()
MULTI = "SHIB PEPE BONK FLOKI LUNC".split()
MONTHS = [f"{y}-{m:02d}" for y in range(2022, 2026) for m in range(1, 13)]


def symbol(s):
    return ("1000" if s.removesuffix("USDT") in MULTI else "") + s


def sha(b):
    return hashlib.sha256(b).hexdigest()


def screen():
    from tools.data_center.storage import Store

    store = Store(ROOT / "data/local/data_center", read_only=True)
    try:
        rows = store.db.execute(
            """select symbol,session,close,quote_volume,revision from bars_versions
         where source='binance' and market='spot' and interval='1d' and session between '2021-08-01' and '2025-12-31'
          and symbol like '%USDT' and available_at<=1798246800000 and collected_at<=1798246800000
         qualify row_number() over(partition by symbol,session order by available_at,collected_at,revision)=1
            and quality='PASS' order by session,symbol"""
        ).fetchall()
    finally:
        store.close()
    supplement = {}
    for month in ["2021-08", "2021-09", "2021-10", "2021-11", "2021-12"] + MONTHS[: 51 - 5]:
        key = f"spot-XRPUSDT-1d-{month}.zip"
        path = CACHE / key
        if not path.exists():
            with urllib.request.urlopen(
                "https://data.binance.vision/data/spot/monthly/klines/XRPUSDT/1d/" + key[5:], timeout=25
            ) as r:
                path.write_bytes(r.read())
        with ZipFile(path) as z:
            for v in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="ascii")):
                if not v[0].isdigit():
                    continue
                day = date(1970, 1, 1) + timedelta(
                    days=int(v[0]) // (86400000000 if len(v[0]) > 14 else 86400000)
                )
                supplement[day.isoformat()] = (float(v[4]), float(v[7]), sha(path.read_bytes()))
    for s, d, c, v, _ in rows:
        if s == "XRPUSDT" and d in supplement:
            price, vol, _ = supplement.pop(d)
            assert abs(price - c) < 1e-7 and abs(vol / v - 1) < 1e-5
    rows.extend(("XRPUSDT", d, *values) for d, values in sorted(supplement.items()))
    from statistics import median

    by = {}
    for s, d, c, v, _ in rows:
        if s[:-4] not in EXCLUDED and c > 0 and v and v > 0:
            by.setdefault(s, {})[date.fromisoformat(d)] = (c, v)
    ranks = {}
    for month in MONTHS:
        first = date.fromisoformat(month + "-01")
        window = [first - timedelta(days=i) for i in range(2, 32)]
        pool = [
            (s, median(t[d][1] for d in window)) for s, t in by.items() if all(d in t for d in window)
        ]
        ranks[month] = sorted(pool, key=lambda pair: (-pair[1], pair[0]))
        assert set(CORE).issubset(k for k, _ in ranks[month][:10])
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / "ranks.json").write_text(json.dumps(ranks, sort_keys=True))
    (CACHE / "spot.json.gz").write_bytes(gzip.compress(json.dumps(rows).encode(), mtime=0))


def name(s, m, kind):
    return f"{kind}/{s}/" + (
        f"{s}-fundingRate-{m}.zip" if kind == "fundingRate" else f"1h/{s}-1h-{m}.zip"
    )


def tasks(ranks):
    result = set()
    for i, m in enumerate(MONTHS):
        for s, _ in ranks[m][:10]:
            if s in CORE:
                continue
            for stamp in MONTHS[i : i + 2]:
                for kind in ["klines", "markPriceKlines", "fundingRate"]:
                    result.add(name(symbol(s), stamp, kind))
            result.add(name(symbol(s), MONTHS[i - 1] if i else "2021-12", "klines"))
    return sorted(result)


def download(key):
    file = CACHE / key
    if file.exists():
        return "cached"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(URL + key, timeout=15) as resp:
                data = resp.read()
            with ZipFile(io.BytesIO(data)) as z:
                if z.testzip() is not None:
                    raise ValueError(key)
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_bytes(data)
            return "ok"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return "404"
            msg = str(e)
        except Exception as e:
            msg = str(e)
        time.sleep(1 + attempt)
    return msg


if __name__ == "__main__":
    if not (CACHE / "ranks.json").exists():
        screen()
    jobs = tasks(json.loads((CACHE / "ranks.json").read_bytes()))
    print("pages", len(jobs), flush=True)
    missing = {}
    with ThreadPoolExecutor(10) as pool:
        fut = {pool.submit(download, k): k for k in jobs}
        for i, f in enumerate(as_completed(fut)):
            status = f.result()
            if status not in ("ok", "cached"):
                missing[fut[f]] = status
            if i % 200 == 199:
                print(i + 1, "missing", len(missing), flush=True)
    (CACHE / "absent.json").write_text(json.dumps(missing, sort_keys=True))
    print("unavailable", len(missing), list(missing.items())[:8])
