"""Capture research inputs without writing to the Data Center."""
from concurrent.futures import ThreadPoolExecutor
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request

from tools.data_center.factor_hub import read_panel
from tools.data_center.storage import UTC, atomic_write, day_ms


ROOT = Path("data/local/data_center")
RETAINED = Path("data/local/market_research/aiyuan_btc_cycle_aligned_inputs/coinmetrics.csv")
SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "HYPEUSDT")
CM = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
BN = "https://api.binance.com/api/v3/klines"
HL = "https://api.hyperliquid.xyz/info"
DAY = 86_400_000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def exchange_json(url, run, name, payload=None):
    request = urllib.request.Request(url, headers={"Content-Type": "application/json"},
                                     data=json.dumps(payload).encode() if payload else None)
    with urllib.request.urlopen(request, timeout=25) as response:
        body = response.read()
    atomic_write(run / "raw" / name, body)
    return json.loads(body)


def reference_price(protocol, run, failures):
    def price_rows(rows):
        out = {}
        for date, price in rows:
            if price and protocol["first_session"] <= date <= protocol["last_session"]:
                value = float(price)
                if date in out or not value > 0 or not value < float("inf"):
                    raise ValueError(f"invalid or duplicate Coin Metrics PriceUSD on {date}")
                out[date] = value
        return out

    retained = price_rows((r["time"], r["PriceUSD"]) for r in
                          csv.DictReader(RETAINED.read_text(encoding="utf-8").splitlines()))
    params = dict(assets="btc", metrics="PriceUSD", start_time=protocol["first_session"],
                  end_time=protocol["last_session"], page_size=1000)
    url = CM + "?" + urllib.parse.urlencode(params)
    try:
        rows = []
        for page in range(1, 21):
            data = exchange_json(url, run, f"coinmetrics-{page:02}.json")
            if any(row["asset"] != "btc" for row in data["data"]):
                raise ValueError("Coin Metrics response contains another asset")
            rows.extend((row["time"][:10], row.get("PriceUSD")) for row in data["data"])
            url = data.get("next_page_url")
            if not url:
                break
            if not url.startswith(CM + "?"):
                raise ValueError("unexpected Coin Metrics next page identity")
        else:
            raise ValueError("Coin Metrics pagination did not terminate")
        captured = price_rows(rows)
        if not captured or min(captured) > min(retained) or max(captured) < max(retained):
            raise ValueError("API snapshot does not span the retained archive")
        overlap = sorted(retained.keys() & captured.keys())
        changes = [date for date in overlap if abs(captured[date] / retained[date] - 1) > 1e-9]
        audit = dict(source=CM, mode="full_api_snapshot", overlap_n=len(overlap),
                     changed_n=len(changes), changed_days=changes,
                     max_relative_change=max((abs(captured[d] / retained[d] - 1) for d in overlap), default=None))
    except (OSError, ValueError, KeyError) as err:
        failures.append(dict(source=CM, error=str(err), fallback=str(RETAINED)))
        captured = retained
        audit = dict(source=str(RETAINED), mode="retained_snapshot")
    audit.update(retained_sha256=sha(RETAINED.read_bytes()), actual_publication_tape=False)
    return captured, audit


def valid_candle(start, end, ohlc):
    o, h, l, c = ohlc
    if (start % DAY or end != start + DAY - 1 or not 0 < l <= min(o, c) <= max(o, c) <= h
            or not h < float("inf")):
        raise ValueError(f"invalid completed UTC candle {start}")


def date_key(epoch):
    return dt.datetime.fromtimestamp(epoch / 1000, UTC).date().isoformat()


def binance_rest(symbol, protocol, run):
    params = dict(symbol=symbol, interval="1d", startTime=day_ms("2026-10-01"),
                  endTime=day_ms(protocol["last_session"]) + DAY - 1, limit=1000)
    raw = exchange_json(BN + "?" + urllib.parse.urlencode(params), run, f"binance-{symbol}.json")
    result = {}
    for row in raw:
        date = date_key(row[0])
        if date > protocol["last_session"]:
            continue
        ohlc = tuple(map(float, row[1:5]))
        valid_candle(row[0], row[6], ohlc)
        if date in result or float(row[5]) <= 0 or int(row[8]) <= 0:
            raise ValueError(f"duplicate or nontrading {symbol} candle {date}")
        result[date] = ohlc
    return result


def hyperliquid(protocol, run, failures):
    try:
        meta = exchange_json(HL, run, "hyperliquid-spot-meta.json", dict(type="spotMeta"))
        tokens = {row["index"]:row["name"] for row in meta["tokens"]}
        pair, = [row for row in meta["universe"] if row["name"] == "@107"]
        if [tokens[i] for i in pair["tokens"]] != ["HYPE", "USDC"]:
            raise ValueError("Hyperliquid @107 identity mismatch")
        req = dict(coin="@107", interval="1d", startTime=day_ms("2024-11-29"),
                   endTime=day_ms(protocol["last_session"]) + DAY - 1)
        data = exchange_json(HL, run, "hyperliquid-hype-usdc.json", dict(type="candleSnapshot", req=req))
        out = {}
        for row in data:
            date = date_key(row["t"])
            if not "2024-11-30" <= date <= protocol["last_session"]:
                continue
            price = tuple(float(row[key]) for key in ("o", "h", "l", "c"))
            valid_candle(row["t"], row["T"], price)
            if date in out or row["i"] != "1d" or row["s"] != "@107" or float(row["v"]) <= 0 or row["n"] <= 0:
                raise ValueError(f"duplicate, mismatched or nontrading Hyperliquid candle {date}")
            out[date] = price[-1]
        if not out:
            raise ValueError("empty Hyperliquid archive")
        return out
    except (OSError, ValueError, KeyError, TypeError) as err:
        failures.append(dict(source=HL, error=str(err), fallback="Binance HYPEUSDT spot"))
        return {}


def capture(protocol, run):
    failures = []
    as_of = int(dt.datetime.fromisoformat(protocol["as_of"]).timestamp() * 1000)
    query = dict(dataset="crypto_spot", assets=list(SYMBOLS), start="2017-08-17",
                 end=protocol["last_session"], as_of=as_of, decision_clock="utc_close")
    with ThreadPoolExecutor(max_workers=8) as queue:
        btc = queue.submit(reference_price, protocol, run, failures)
        hype = queue.submit(hyperliquid, protocol, run, failures)
        requests = {s: queue.submit(binance_rest, s, protocol, run) for s in SYMBOLS}
        archive = read_panel(ROOT, dict(query, mode="archive"))
        strict = read_panel(ROOT, dict(query, mode="strict"))
        reference, reference_audit = btc.result()
        hype_prices = hype.result()
        spot, provenance = {}, {}
        for symbol in SYMBOLS:
            local = {}
            missing_volume = []
            for session, row in zip(archive["panel"]["sessions"], archive["panel"]["bars"][symbol], strict=True):
                if not row:
                    continue
                date = session["day"]
                price = tuple(row[key] for key in ("open","high","low","close"))
                valid_candle(row["period_start_at"], row["period_end_at"], price)
                if row.get("quote_volume", 0) <= 0:
                    missing_volume.append(date)
                    continue
                local[date] = price
            transfer = dict(local_n=len(local), zero_or_missing_quote_volume=missing_volume)
            try:
                remote = requests[symbol].result()
                overlap = local.keys() & remote.keys()
                disagreements = sorted(day for day in overlap if local[day] != remote[day])
                transfer.update(rest_n=len(remote), overlap_n=len(overlap), disagreements=disagreements)
                if len(overlap) < 7 or disagreements:
                    raise ValueError(f"{symbol} REST tail lacks seven exactly matching local overlap candles or has conflicts")
                last_local = max(local)
                tail = {date:row for date,row in remote.items() if date > last_local}
                local.update(tail)
                transfer["appended_n"] = len(tail)
            except (OSError, ValueError, KeyError, TypeError) as err:
                failures.append(dict(source=f"{BN} {symbol}", error=str(err), fallback="local archive alone"))
            spot[symbol] = {date:price[-1] for date,price in sorted(local.items())}
            provenance[symbol] = transfer

    sources = {"BTC-REF": reference, **spot}
    if hype_prices:
        sources["HYPE-USDC"] = hype_prices
    return dict(prices=sources, hype_leg="HYPE-USDC" if hype_prices else "HYPEUSDT", failures=failures,
                data_center={key:archive[key] for key in ("data_version","source_policy","coverage")},
                strict_coverage=strict["coverage"], reference=reference_audit, spot=provenance,
                raw_evidence={path.name:sha(path.read_bytes()) for path in sorted((run / "raw").glob("*.json"))})
