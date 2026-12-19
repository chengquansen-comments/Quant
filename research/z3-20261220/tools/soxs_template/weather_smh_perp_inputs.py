"""Collect and check public SMHUSDT execution, mark and funding evidence."""
import argparse
import datetime as dt
import json
import math
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from subprocess import run

from tools.data_center.storage import UTC, atomic_write
from .candidate_perp_inputs import parse_klines, sha as sha_bytes
from .candidate_perp_study import schedule
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .perp_funding import validate_events
from .weather_independent_v2_study import three


SYMBOL = 'SMHUSDT'
FIRST, LAST = '2026-07-29', '2026-11-05'
LAUNCH = int(dt.datetime(2026, 7, 29, 9, 10, tzinfo=UTC).timestamp() * 1000)
INTERVAL = 8 * 3600_000
ARCHIVE = 'https://data.binance.vision/data/futures/um/'


def download(url):
    for _ in range(3):
        p = run(('curl.exe', '-fsS', '--max-time', '50', url), capture_output=True, check=False)
        if p.returncode == 0 and 0 < len(p.stdout) <= 12_000_000:
            return p.stdout
    raise ValueError(f'SMH_PUBLIC_DOWNLOAD_FAILED:{url}:{p.stderr.decode(errors="replace").strip()}')


def collect(folder=None):
    times = schedule('2026-07-28', LAST)
    end = times[LAST][1]
    folder = folder or three.ROOT / 'smh_perp_inputs' / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    assert folder.resolve().parent == (three.ROOT / 'smh_perp_inputs').resolve() and not (folder / 'manifest.json').exists()
    periods = [('monthly', f'2026-{m:02d}') for m in range(7, 11)]
    periods += [('daily', f'2026-11-{d:02d}') for d in range(1, 6)]
    jobs = [(kind, period, slot) for kind in ('klines', 'markPriceKlines') for period, slot in periods]
    funding_url = f'https://fapi.binance.com/fapi/v1/fundingRate?symbol={SYMBOL}&startTime={LAUNCH}&endTime={end-1}&limit=1000'

    def archive(job):
        kind, period, slot = job
        name = f'{SYMBOL}-1m-{slot}.zip'
        url = f'{ARCHIVE}{period}/{kind}/{SYMBOL}/1m/{name}'
        paths = (folder / kind / name, folder / kind / (name + '.CHECKSUM'))
        if all(p.is_file() for p in paths):
            body, checksum = (p.read_bytes() for p in paths)
            rows = parse_klines(body, checksum, name)
        else:
            body, checksum = download(url), download(url + '.CHECKSUM')
            try:
                rows = parse_klines(body, checksum, name)
            except ValueError as exc:
                if str(exc) != 'KLINE_CHECKSUM_MISMATCH':
                    raise
                body, checksum = download(url + '?refresh=1'), download(url + '.CHECKSUM?refresh=1')
                try:
                    rows = parse_klines(body, checksum, name)
                except ValueError as mismatch:
                    raise ValueError(f'SMH_ARCHIVE_CHECK:{kind}:{slot}:{sha_bytes(body)}:{checksum[:100]!r}') from mismatch
            for path, content in zip(paths, (body, checksum), strict=True):
                atomic_write(path, content)
        print(kind, slot, len(rows), flush=True)
        return kind, rows, {str(path): sha(path) for path in paths}

    series = {'klines': {}, 'markPriceKlines': {}}
    hashes = {}
    funding_path = folder / 'funding_rest.json'

    def fetch_funding():
        if funding_path.is_file():
            return funding_path.read_bytes()
        body = download(funding_url)
        validate_events(json.loads(body), SYMBOL, LAUNCH, end - 1)
        atomic_write(funding_path, body)
        return body

    with ThreadPoolExecutor(max_workers=8) as pool:
        fund_job = pool.submit(fetch_funding)
        for kind, rows, checks in pool.map(archive, jobs):
            for row in rows:
                t = row['time']
                if LAUNCH <= t < end:
                    assert t not in series[kind]
                    assert all(math.isfinite(row[k]) for k in ('open', 'close', 'low', 'high'))
                    assert 0 < row['low'] <= min(row['open'], row['close']) <= max(row['open'], row['close']) <= row['high']
                    series[kind][t] = row
            hashes.update(checks)
        funding_raw = fund_job.result()
    hashes[str(funding_path)] = sha(funding_path)
    payload = json.loads(funding_raw)
    funding = validate_events(payload, SYMBOL, LAUNCH, end - 1)
    regular = [r['funding_time'] for r, raw in zip(funding, payload, strict=True) if raw.get('rateType', 'Regular') == 'Regular']
    expected = list(range((LAUNCH // INTERVAL + 1) * INTERVAL, end, INTERVAL))
    assert len(regular) == len(expected) and all(abs(a - b) <= 60_000 for a, b in zip(regular, expected, strict=True))
    assert all(e['settlement_mark'] is not None for e in funding)
    stamps = [e['funding_time'] for e in funding]
    fees = [-float(e['rate']) * float(e['settlement_mark']) for e in funding]
    trade, mark = series['klines'], series['markPriceKlines']
    sessions, fallback, prior_close = {}, [], times['2026-07-28'][1]
    for d, (opening, closing) in times.items():
        if d < FIRST:
            continue
        for kind, required in (('klines', {opening}), ('markPriceKlines', set(range(opening, closing, 60_000)))):
            missing = required - series[kind].keys()
            if missing:
                url = (f'https://fapi.binance.com/fapi/v1/{kind}?symbol={SYMBOL}&interval=1m'
                       f'&startTime={min(missing)}&endTime={max(missing) + 59_999}&limit=1500')
                body = download(url)
                rows = json.loads(body)
                assert isinstance(rows, list)
                for row in rows:
                    t = row[0]
                    if t in missing:
                        values = dict(zip(('open', 'high', 'low', 'close'), map(float, row[1:5]), strict=True))
                        assert row[6] == t + 59_999 and t not in series[kind]
                        assert all(math.isfinite(v) for v in values.values())
                        assert 0 < values['low'] <= min(values['open'], values['close']) <= max(values['open'], values['close']) <= values['high']
                        series[kind][t] = values
                assert missing <= series[kind].keys(), (kind, d, len(missing - series[kind].keys()))
                path = folder / f'{kind}_{d}_rest.json'
                atomic_write(path, body)
                hashes[str(path)] = sha(path)
                fallback.append(dict(kind=kind, date=d, minutes=len(missing), url=url))
        a, b, c = [bisect_left(stamps, t) for t in (prior_close, opening, closing)]
        during = fees[b:c]
        sessions[d] = dict(trade_open=trade[opening]['open'], open=mark[opening]['open'],
            close=mark[closing - 60_000]['close'], low=min(mark[t]['low'] for t in range(opening, closing, 60_000)),
            fund_pre=math.fsum(fees[a:b]), fund_during=math.fsum(during),
            fund_low=min([0., *(math.fsum(during[:j]) for j in range(1, len(during) + 1))]),
            fund_count=c-a)
        prior_close = closing
    assert sum(r['fund_count'] for r in sessions.values()) == len(funding)
    save(folder, 'sessions.json', sessions)
    hashes[str(folder / 'sessions.json')] = sha(folder / 'sessions.json')
    save(folder, 'manifest.json', dict(symbol=SYMBOL, first=FIRST, end=LAST, sessions=len(sessions),
        funding_events=len(funding), nonzero_funding=sum(x != 0 for x in fees), funding_url=funding_url,
        trade_minutes=len(trade), mark_minutes=len(mark), rest_fallback=fallback, inputs=hashes))
    print('INPUT ' + str(folder), flush=True)
    return folder


def load(folder):
    manifest = three.read(folder / 'manifest.json')
    assert (manifest['symbol'], manifest['first'], manifest['end']) == (SYMBOL, FIRST, LAST)
    verify_hashes(manifest['inputs'])
    sessions = three.read(folder / 'sessions.json')
    assert len(sessions) == manifest['sessions'] and list(sessions) == list(schedule(FIRST, LAST))
    return manifest, sessions


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume', type=Path)
    collect(parser.parse_args().resume)
