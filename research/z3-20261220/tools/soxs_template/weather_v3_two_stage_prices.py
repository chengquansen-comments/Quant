"""Verified native contract trade minutes before and after the US regular open."""
import csv
import io
import math
from pathlib import Path
from zipfile import ZipFile

from .candidate_perp_inputs import parse_klines, sha as digest
from .candidate_perp_study import schedule
from .decade_credit_study import verify_hashes
from .outer_research_study import sha
from .weather_two_gauge_followup_study import QUOTES, full, v2
from .weather_v3_kline_extension import ARCHIVES, BASE_END, END
from .weather_v3_limit_prices import valid_ohlc
from .weather_v3_soxl_timing import COHORT


ASSETS = ('SOXS', 'SOXL', 'SPY')
LATEST = 'weather_v3_kline_limits_20261122T024344_872475Z'
MINUTE = 60_000


def trades_with_volume(raw, filename):
    rows = parse_klines(*raw, filename)
    with ZipFile(io.BytesIO(raw[0])) as archive:
        with io.TextIOWrapper(archive.open(filename[:-4] + '.csv'), encoding='utf-8-sig') as stream:
            for row, source in zip(rows, csv.DictReader(stream), strict=True):
                row['volume'] = float(source['volume'])
                row['trades'] = int(source['count'])
                if (row['time'] != int(source['open_time']) or row['trades'] < 0
                        or not math.isfinite(row['volume']) or row['volume'] < 0
                        or bool(row['trades']) != bool(row['volume'])):
                    raise ValueError(f'V3_TWO_STAGE_VOLUME_INVALID:{filename}:{row["time"]}')
    return rows


def load_minutes(bundle, pre_minutes=60):
    """Return session trade minutes and their sealed source hashes."""
    if bundle['end'] != END or not 1 <= pre_minutes <= 240:
        raise ValueError('V3_TWO_STAGE_WINDOW_MISMATCH')
    manifest_path = QUOTES/'manifest.json'
    manifest = v2.three.read(manifest_path)
    if (manifest['start'], manifest['end']) != (full.FIRST, BASE_END):
        raise ValueError('V3_TWO_STAGE_ARCHIVE_WINDOW')
    root = v2.three.ROOT
    protocol_path = root/'research'/LATEST/'protocol.json'
    binding_path = root/'backtest_catalog'/LATEST/'backtest_record.json'
    binding = v2.three.read(binding_path)['artifacts_sha256']['protocol.json']
    verify_hashes({str(protocol_path): binding})
    latest_hashes = v2.three.read(protocol_path)['data_visibility']['hashes']
    evidence = {str(manifest_path): sha(manifest_path), str(protocol_path): binding,
                str(Path(__file__)): sha(__file__)}
    sessions = schedule(full.FIRST, END)
    expected = {t for opening, closing in sessions.values()
                for t in range(opening-pre_minutes*MINUTE, closing, MINUTE)}
    result = {}
    for asset in ASSETS:
        funding_path = root/'research'/COHORT/'inputs'/'binance'/f'{asset}USDT_funding.json'
        evidence[str(funding_path)] = latest_hashes[str(funding_path)]
        verify_hashes({str(funding_path): evidence[str(funding_path)]})
        for row in v2.three.read(funding_path):
            timestamp = row['funding_time']
            rate = float(row['rate'])
            if row['symbol'] != asset + 'USDT' or not math.isfinite(rate):
                raise ValueError(f'V3_TWO_STAGE_FUNDING_INVALID:{asset}:{timestamp}')
            if rate and any(opening-pre_minutes*MINUTE <= timestamp < opening
                            for opening, _ in sessions.values()):
                raise ValueError(f'V3_TWO_STAGE_FUNDING_IN_PRE_WINDOW:{asset}:{timestamp}')
        minutes = {}
        for directory, hashes in ((QUOTES/'raw', manifest['inputs']), (ARCHIVES, latest_hashes)):
            for archive in sorted(directory.glob(f'{asset}USDT-*.zip')):
                checksum = archive.with_name(archive.name + '.CHECKSUM')
                raw = [p.read_bytes() for p in (archive, checksum)]
                for path, content in zip((archive, checksum), raw, strict=True):
                    actual_hash = digest(content)
                    if hashes.get(str(path)) != actual_hash:
                        raise ValueError(f'V3_TWO_STAGE_ARCHIVE_UNSEALED:{path.name}')
                    evidence[str(path)] = actual_hash
                for row in trades_with_volume(raw, archive.name):
                    timestamp = row['time']
                    if timestamp not in expected:
                        continue
                    if timestamp in minutes or not valid_ohlc(row):
                        raise ValueError(f'V3_TWO_STAGE_INVALID_MINUTE:{asset}:{timestamp}')
                    minutes[timestamp] = row
        if minutes.keys() != expected:
            missing = expected - minutes.keys()
            raise ValueError(f'V3_TWO_STAGE_MISSING_MINUTES:{asset}:{len(missing)}:{min(missing)}')
        result[asset] = {}
        for day, (opening, closing) in sessions.items():
            if minutes[opening]['open'] != bundle['native_trades'][asset][day]:
                raise ValueError(f'V3_TWO_STAGE_NATIVE_OPEN_MISMATCH:{asset}:{day}')
            result[asset][day] = {
                'pre': [minutes[t] for t in range(opening-pre_minutes*MINUTE, opening, MINUTE)],
                'regular': [minutes[t] for t in range(opening, closing, MINUTE)],
            }
    return result, evidence
