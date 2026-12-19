"""Extend frozen V3 limit research through the November 20 verified cohort."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from tools.data_center.sources import credentials
from tools.data_center.storage import atomic_write
from .backtest_catalog import catalog_lock
from .candidate_perp_inputs import parse_klines, sha as digest
from .candidate_perp_study import schedule
from .outer_research_study import sha
from .weather_smh_perp_inputs import ARCHIVE
from .weather_soxs_long_champion import common, full, v2
from .weather_v3_limit_prices import FIELDS, valid_ohlc
from .weather_v3_soxl_timing import COHORT, load_prior


END = '2026-11-20'
BASE_END = '2026-11-13'
ARCHIVES = v2.three.ROOT/'smh_perp_inputs'/'kline_trade_20261116_20261120'


def fetch_archive(url, proxy):
    for handler in (ProxyHandler(), ProxyHandler({'https': proxy}) if proxy else ProxyHandler({}),
                    ProxyHandler({})):
        try:
            with build_opener(handler).open(Request(url, headers={'User-Agent': 'Mozilla/5.0'}),
                                            timeout=8) as response:
                return response.read(12_000_000)
        except OSError as error:
            reason = type(error).__name__
    raise ValueError(f'V3_KLINE_ARCHIVE_UNAVAILABLE:{url}:{reason}')


def load_session(asset, day, timing, frozen_open, proxy):
    symbol = asset + 'USDT'
    name = f'{symbol}-1m-{day}.zip'
    files = ARCHIVES/name, ARCHIVES/(name + '.CHECKSUM')
    url = f'{ARCHIVE}daily/klines/{symbol}/1m/{name}'
    raw = [path.read_bytes() if path.is_file() else fetch_archive(source, proxy)
           for path, source in zip(files, (url, url + '.CHECKSUM'), strict=True)]
    start, end = timing
    rows = [row for row in parse_klines(*raw, name) if start <= row['time'] < end]
    if ([row['time'] for row in rows] != list(range(start, end, 60_000))
            or not all(valid_ohlc(row) for row in rows)):
        raise ValueError(f'V3_KLINE_EXTENSION_TRADE_COVERAGE:{asset}:{day}')
    if rows[0]['open'] != frozen_open:
        raise ValueError(f'V3_KLINE_EXTENSION_OPEN_MISMATCH:{asset}:{day}')
    bar = dict(open=rows[0]['open'], close=rows[-1]['close'],
               high=max(row['high'] for row in rows), low=min(row['low'] for row in rows))
    return asset, day, bar, dict(zip(files, raw, strict=True))


def extend(bundle, trade_bars):
    """Extend a Nov 13 bundle and trade OHLC without changing their shared prefix."""
    path, protocol, _, evidence = load_prior(COHORT)
    if bundle['end'] != BASE_END or protocol['data_visibility']['as_of'] != END:
        raise ValueError('V3_KLINE_EXTENSION_WINDOW_MISMATCH')
    work = path/'inputs'
    updated, captured = v2.observe(common.refresh_bundle, {
        common.refresh_bundle: lambda row: (row['market'], row['distributions'])},
        full.champion.load_bundle(), work)
    etf, dividends = captured[common.refresh_bundle]
    marks, opens, funding, native_hashes = common.load_market(work/'binance', END)
    updated.update(native_marks=marks, native_trades=opens, native_funding=funding,
                   native_hashes=native_hashes, etf_soxs={r['date']: r for r in updated['bars']},
                   etf_soxl=etf['SOXL'], etf_dividends=dividends)
    if updated['end'] != END or updated['sample'][:len(bundle['sample'])] != bundle['sample']:
        raise ValueError('V3_KLINE_EXTENSION_SESSION_PREFIX')
    for field in ('signals', 'relative', 'carry', 'previous'):
        if any(updated[field].get(day) != row for day, row in bundle[field].items()):
            raise ValueError(f'V3_KLINE_EXTENSION_INPUT_PREFIX:{field}')
    for asset, (ordinary, levels) in bundle['schedules'].items():
        new_ordinary, new_levels = updated['schedules'][asset]
        if (any(new_ordinary.get(d) != row for d, row in ordinary.items())
                or any(new_levels.get(d) != row for d, row in levels.items())):
            raise ValueError(f'V3_KLINE_EXTENSION_WEATHER_PREFIX:{asset}')
    forecast_disagreements = sorted(d for d, row in bundle['forecasts'].items()
                                    if updated['forecasts'].get(d) != row)
    # Keep the earlier FRED vintage through the sealed window.
    updated['forecasts'].update(bundle['forecasts'])
    updated['extension_forecast_vintage_differences'] = forecast_disagreements
    for field in ('native_marks', 'native_trades', 'native_funding'):
        for asset, prefix in bundle[field].items():
            if any(updated[field][asset].get(day) != value for day, value in prefix.items()):
                raise ValueError(f'V3_KLINE_EXTENSION_NATIVE_PREFIX:{field}:{asset}')
    etfs = {'SOXS': updated['etf_soxs'], 'SOXL': updated['etf_soxl'], 'SPY': updated['market']['SPY']}
    if trade_bars.keys() != etfs.keys():
        raise ValueError('V3_KLINE_EXTENSION_ASSETS')
    for asset, rows in trade_bars.items():
        if any(r != {field: etfs[asset][day][field] for field in FIELDS}
               for day, r in rows.items() if day < common.FIRST):
            raise ValueError(f'V3_KLINE_EXTENSION_ETF_PREFIX:{asset}')
    sessions = schedule('2026-11-16', END)
    if len(sessions) != 5 or list(sessions) != updated['sample'][len(bundle['sample']):]:
        raise ValueError('V3_KLINE_EXTENSION_SESSIONS')
    config = Path(__file__).resolve().parents[2]/'config.agent.yaml'
    proxy = credentials(config).get('proxy')
    extended = {asset: dict(rows) for asset, rows in trade_bars.items()}
    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = [pool.submit(load_session, a, d, sessions[d], opens[a][d], proxy)
                for a, d in product(extended, sessions)]
        collected = [job.result() for job in jobs]
    evidence.update(protocol['data_visibility']['source_hashes'])
    evidence.update(native_hashes)
    evidence[str(Path(__file__))] = sha(__file__)
    ARCHIVES.mkdir(parents=True, exist_ok=True)
    with catalog_lock(ARCHIVES):
        for asset, day, bar, files in collected:
            extended[asset][day] = bar
            for destination, content in files.items():
                if destination.exists():
                    if destination.read_bytes() != content:
                        raise ValueError(f'V3_KLINE_EXTENSION_ARCHIVE_CONFLICT:{destination.name}')
                else:
                    atomic_write(destination, content)
                evidence[str(destination)] = digest(content)
    return updated, extended, evidence
