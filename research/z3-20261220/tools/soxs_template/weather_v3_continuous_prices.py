"""Verified continuous native trades between US closes, with timed funding."""
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from itertools import product
import math
from pathlib import Path

from tools.data_center.sources import credentials
from tools.data_center.storage import atomic_write
from .backtest_catalog import catalog_lock
from .candidate_perp_inputs import sha as digest
from .candidate_perp_study import schedule
from .decade_credit_study import verify_hashes
from .outer_research_study import sha
from .weather_v3_kline_extension import fetch_archive
from .weather_v3_limit_prices import valid_ohlc
from .weather_v3_two_stage_prices import (
    ARCHIVES, ASSETS, BASE_END, COHORT, END, LATEST, MINUTE, QUOTES, full, trades_with_volume, v2,
)
from .weather_smh_perp_inputs import ARCHIVE


WEEKENDS = ('2026-11-01', '2026-11-07', '2026-11-08', '2026-11-14', '2026-11-15')
CONTINUOUS = ARCHIVES.with_name('continuous_trade_20261101_20261120')


def weekend_archive(asset, day, proxy):
    symbol = asset + 'USDT'
    name = f'{symbol}-1m-{day}.zip'
    url = f'{ARCHIVE}daily/klines/{symbol}/1m/{name}'
    paths = CONTINUOUS/name, CONTINUOUS/(name + '.CHECKSUM')
    raw = [p.read_bytes() if p.is_file() else fetch_archive(u, proxy)
           for p, u in zip(paths, (url, url + '.CHECKSUM'), strict=True)]
    return asset, paths, raw


def load_continuous(bundle):
    """Return asset/day trade minutes, timed funding, and sealed evidence hashes."""
    if bundle['end'] != END:
        raise ValueError('V3_CONTINUOUS_WINDOW_MISMATCH')
    root = v2.three.ROOT
    manifest_path = QUOTES/'manifest.json'
    manifest = v2.three.read(manifest_path)
    if (manifest['start'], manifest['end']) != (full.FIRST, BASE_END):
        raise ValueError('V3_CONTINUOUS_ARCHIVE_WINDOW')
    protocol_path = root/'research'/LATEST/'protocol.json'
    binding_path = root/'backtest_catalog'/LATEST/'backtest_record.json'
    binding = v2.three.read(binding_path)['artifacts_sha256']['protocol.json']
    verify_hashes({str(protocol_path): binding})
    latest_hashes = v2.three.read(protocol_path)['data_visibility']['hashes']
    evidence = {str(manifest_path): sha(manifest_path), str(protocol_path): binding,
                str(Path(__file__)): sha(__file__)}
    sessions = schedule(full.PRIOR, END)
    _, start = sessions.pop(full.PRIOR)
    _, finish = sessions[END]
    expected = set(range(start, finish, MINUTE))
    config = Path(__file__).resolve().parents[2]/'config.agent.yaml'
    proxy = credentials(config).get('proxy')
    with ThreadPoolExecutor(max_workers=8) as pool:
        jobs = [pool.submit(weekend_archive, a, d, proxy) for a, d in product(ASSETS, WEEKENDS)]
        weekends = [job.result() for job in jobs]
    result = {}
    for asset in ASSETS:
        minutes = {}
        archives = [(paths, raw, None) for symbol, paths, raw in weekends if symbol==asset]
        for directory, hashes in ((QUOTES/'raw', manifest['inputs']), (ARCHIVES, latest_hashes)):
            for archive in sorted(directory.glob(f'{asset}USDT-*.zip')):
                paths = archive, archive.with_name(archive.name + '.CHECKSUM')
                archives.append((paths, [p.read_bytes() for p in paths], hashes))
        for paths, raw, hashes in archives:
            for path, content in zip(paths, raw, strict=True):
                actual_hash = digest(content)
                if hashes is not None and hashes.get(str(path)) != actual_hash:
                    raise ValueError(f'V3_CONTINUOUS_ARCHIVE_UNSEALED:{path.name}')
                evidence[str(path)] = actual_hash
            for row in trades_with_volume(raw, paths[0].name):
                timestamp = row['time']
                if timestamp not in expected:
                    continue
                if timestamp in minutes or not valid_ohlc(row):
                    raise ValueError(f'V3_CONTINUOUS_INVALID_MINUTE:{asset}:{timestamp}')
                minutes[timestamp] = row
        if minutes.keys() != expected:
            missing = expected - minutes.keys()
            first_gap = datetime.fromtimestamp(min(missing)/1000, timezone.utc).isoformat()
            raise ValueError(f'V3_CONTINUOUS_MISSING_MINUTES:{asset}:{len(missing)}:{first_gap}')
        funding_path = root/'research'/COHORT/'inputs'/'binance'/f'{asset}USDT_funding.json'
        evidence[str(funding_path)] = latest_hashes[str(funding_path)]
        verify_hashes({str(funding_path): evidence[str(funding_path)]})
        funding = []
        for row in v2.three.read(funding_path):
            timestamp = row['funding_time']
            if not start <= timestamp < finish:
                continue
            mark, rate = float(row['settlement_mark']), float(row['rate'])
            if (row['symbol'] != asset + 'USDT' or not math.isfinite(rate)
                    or not math.isfinite(mark) or mark <= 0):
                raise ValueError(f'V3_CONTINUOUS_FUNDING_INVALID:{asset}:{timestamp}')
            funding.append((timestamp, rate * mark, rate))
        stamps = [t for t, _, _ in funding]
        if stamps != sorted(set(stamps)):
            raise ValueError(f'V3_CONTINUOUS_FUNDING_ORDER:{asset}')
        prior_close = start
        result[asset] = {}
        for day, (opening, closing) in sessions.items():
            if minutes[opening]['open'] != bundle['native_trades'][asset][day]:
                raise ValueError(f'V3_CONTINUOUS_NATIVE_OPEN_MISMATCH:{asset}:{day}')
            a, b, c = (bisect_left(stamps, t) for t in (prior_close, opening, closing))
            buckets = (math.fsum(value for _, value, _ in funding[a:b]),
                       math.fsum(value for _, value, _ in funding[b:c]))
            if buckets != bundle['native_funding'][asset][day]:
                raise ValueError(f'V3_CONTINUOUS_FUNDING_BUCKET_MISMATCH:{asset}:{day}')
            result[asset][day] = {
                'pre': [minutes[t] for t in range(prior_close, opening, MINUTE)],
                'regular': [minutes[t] for t in range(opening, closing, MINUTE)],
                'funding': [(t, value) for t, value, _ in funding[a:c]],
                'rates': [(t, rate) for t, _, rate in funding[a:c]],
            }
            prior_close = closing
    CONTINUOUS.mkdir(parents=True, exist_ok=True)
    with catalog_lock(CONTINUOUS):
        for _, paths, raw in weekends:
            for destination, content in zip(paths, raw, strict=True):
                if destination.exists():
                    if destination.read_bytes() != content:
                        raise ValueError(f'V3_CONTINUOUS_ARCHIVE_CONFLICT:{destination.name}')
                else:
                    atomic_write(destination, content)
    return result, evidence
