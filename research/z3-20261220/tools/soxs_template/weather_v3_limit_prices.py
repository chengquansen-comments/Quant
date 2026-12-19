"""Session trade prices for V3 limit fills, with sealed Binance archive coverage."""
import math
from pathlib import Path

from .candidate_perp_inputs import parse_klines
from .candidate_perp_study import schedule
from .decade_credit_study import verify_hashes
from .outer_research_study import sha
from .weather_two_gauge_followup_study import QUOTES, full, v2


FIELDS = ('open', 'high', 'low', 'close')


def valid_ohlc(bar):
    return (all(math.isfinite(bar[field]) for field in FIELDS)
            and 0 < bar['low'] <= min(bar['open'], bar['close'])
            <= max(bar['open'], bar['close']) <= bar['high'])


def load_trade_bars(bundle):
    """Return trade bars, their evidence hashes, and the prior native close by asset."""
    manifest_path = QUOTES / 'manifest.json'
    manifest = v2.three.read(manifest_path)
    if (manifest['start'], manifest['end']) != (full.FIRST, bundle['end']):
        raise ValueError('V3_LIMIT_ARCHIVE_WINDOW_MISMATCH')
    evidence = dict(manifest['inputs'])
    evidence[str(manifest_path)] = sha(manifest_path)
    evidence[str(Path(__file__))] = sha(__file__)
    verify_hashes(evidence)
    sessions = schedule(full.FIRST, bundle['end'])
    _, prior_close = schedule(full.PRIOR, full.PRIOR)[full.PRIOR]
    prior_last_minute = prior_close - 60_000
    minutes = {stamp for opening, closing in sessions.values()
               for stamp in range(opening, closing, 60_000)}
    minutes.add(prior_last_minute)
    etfs = {'SOXS': bundle['etf_soxs'], 'SOXL': bundle['etf_soxl'], 'SPY': bundle['market']['SPY']}
    result = {}
    native_prior_close = {}
    for asset, historical in etfs.items():
        bars = {}
        for day, source in historical.items():
            if day < full.FIRST:
                bar = {field: source[field] for field in FIELDS}
                if not valid_ohlc(bar):
                    raise ValueError(f'V3_LIMIT_ETF_OHLC:{asset}:{day}')
                bars[day] = bar
        trades = {}
        for archive in sorted((QUOTES/'raw').glob(f'{asset}USDT-*.zip')):
            checksum = archive.with_name(archive.name + '.CHECKSUM')
            if str(archive) not in evidence or str(checksum) not in evidence:
                raise ValueError(f'V3_LIMIT_ARCHIVE_NOT_SEALED:{archive.name}')
            for bar in parse_klines(archive.read_bytes(), checksum.read_bytes(), archive.name):
                stamp = bar['time']
                if stamp not in minutes:
                    continue
                if stamp in trades or not valid_ohlc(bar):
                    raise ValueError(f'V3_LIMIT_TRADE_OHLC:{asset}:{stamp}')
                trades[stamp] = bar
        if trades.keys() != minutes:
            raise ValueError(f'V3_LIMIT_NATIVE_MINUTE_COVERAGE:{asset}:{len(trades)}/{len(minutes)}')
        native_prior_close[asset] = trades[prior_last_minute]['close']
        for day, (opening, closing) in sessions.items():
            rows = [trades[stamp] for stamp in range(opening, closing, 60_000)]
            first = rows[0]['open']
            if first != bundle['native_trades'][asset][day]:
                raise ValueError(f'V3_LIMIT_NATIVE_OPEN_MISMATCH:{asset}:{day}:{first}')
            bars[day] = dict(open=first, high=max(r['high'] for r in rows),
                             low=min(r['low'] for r in rows), close=rows[-1]['close'])
        if not set(bundle['sample']) <= bars.keys():
            raise ValueError(f'V3_LIMIT_ETF_SESSION_COVERAGE:{asset}')
        result[asset] = bars
    return result, evidence, native_prior_close
