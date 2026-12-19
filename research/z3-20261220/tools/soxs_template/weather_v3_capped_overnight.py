"""Audit continuous native overnight marks for the V3 gross-exposure study."""
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from itertools import product
import json
import math
from pathlib import Path

import numpy as np

from tools.data_center.sources import credentials
from tools.data_center.storage import atomic_write
from .backtest_catalog import catalog_lock
from .candidate_perp_inputs import ROOT, parse_klines, sha
from .candidate_perp_study import schedule
from .weather_smh_perp_inputs import ARCHIVE
from .weather_v3_kline_extension import END, fetch_archive
from .weather_v3_leverage_inputs import ASSETS
from .weather_v3_limit_prices import valid_ohlc
from .weather_v3_soxl_timing import COHORT


PREVIOUS = '2026-07-28'
FIRST = '2026-07-29'
MINUTE = 60_000
CACHE = ROOT / 'smh_perp_inputs' / 'overnight_mark_20260728_20261120'
EARLIER = ROOT / 'candidate_perp_inputs' / '20261104T224434_497285Z' / 'markPriceKlines'


def _archive(asset, slot, proxy):
    symbol = asset + 'USDT'
    name = f'{symbol}-1m-{slot}.zip'
    period = 'monthly' if len(slot) == 7 else 'daily'
    folder = EARLIER if (EARLIER / name).is_file() else CACHE
    paths = folder / name, folder / (name + '.CHECKSUM')
    url = f'{ARCHIVE}{period}/markPriceKlines/{symbol}/1m/{name}'
    raw = [p.read_bytes() if p.is_file() else fetch_archive(source, proxy)
           for p, source in zip(paths, (url, url + '.CHECKSUM'), strict=True)]
    rows = parse_klines(*raw, name)
    if not rows or not all(valid_ohlc(r) for r in rows):
        raise ValueError(f'V3_NIGHT_MARK_INVALID:{asset}:{slot}')
    if not all(p.is_file() for p in paths):
        with catalog_lock(CACHE):
            for p, content in zip(paths, raw, strict=True):
                if p.exists():
                    if p.read_bytes() != content:
                        raise ValueError(f'V3_NIGHT_ARCHIVE_CONFLICT:{name}')
                else:
                    atomic_write(p, content)
    return asset, rows, {str(p): sha(content) for p, content in zip(paths, raw, strict=True)}


def _archives(sessions):
    slots = [f'2026-{m:02d}' for m in range(7, 11)] + [f'2026-11-{d:02d}' for d in range(1, 21)]
    jobs = list(product(ASSETS, slots))
    proxy = credentials(Path(__file__).resolve().parents[2] / 'config.agent.yaml').get('proxy')
    CACHE.mkdir(parents=True, exist_ok=True)
    start, stop = sessions[PREVIOUS][1] - MINUTE, sessions[END][0] + MINUTE
    size = (stop - start) // MINUTE
    inputs = {s: np.full((size, 4), np.nan) for s in ASSETS}
    evidence = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for asset, rows, hashes in pool.map(lambda job: _archive(*job, proxy), jobs):
            evidence.update(hashes)
            for row in rows:
                if start <= row['time'] < stop:
                    i = (row['time'] - start) // MINUTE
                    inputs[asset][i] = row['open'], row['low'], row['high'], row['close']
    for asset, bars in inputs.items():
        if not np.isfinite(bars).all():
            first = int(np.flatnonzero(~np.isfinite(bars[:, 0]))[0])
            raise ValueError(f'V3_NIGHT_MISSING_MINUTE:{asset}:{start + first * MINUTE}')
    return start, inputs, evidence


def load(bundle):
    """Load [prior XNYS close,next XNYS open) minute OHLCs and official signed-unit funding."""
    if bundle['end'] != END:
        raise ValueError('V3_NIGHT_WINDOW')
    sessions = schedule(PREVIOUS, END)
    start, inputs, evidence = _archives(sessions)
    funding = {}
    for asset in ASSETS:
        p = ROOT / 'research' / COHORT / 'inputs' / 'binance' / f'{asset}USDT_funding.json'
        data = p.read_bytes()
        if sha(data) != bundle['native_hashes'][str(p)]:
            raise ValueError(f'V3_NIGHT_FUNDING_HASH:{asset}')
        evidence[str(p)] = sha(data)
        events = json.loads(data)
        funding[asset] = [(r['funding_time'], float(r['rate']) * float(r['settlement_mark'])) for r in events]
        if any(r['symbol'] != asset + 'USDT' for r in events):
            raise ValueError(f'V3_NIGHT_FUNDING_ASSET:{asset}')
    nights = {}
    previous = PREVIOUS
    for day, (opening, _) in list(sessions.items())[1:]:
        closing = sessions[previous][1]
        a, b = (closing - start) // MINUTE, (opening - start) // MINUTE
        marks, events = {}, {}
        for asset, bars in inputs.items():
            official = bundle['native_marks'][asset]
            if bars[b, 0] != official[day]['open'] or (previous != PREVIOUS and bars[a-1, 3] != official[previous]['close']):
                raise ValueError(f'V3_NIGHT_MARK_BOUNDARY:{asset}:{day}')
            stream = funding[asset]
            left, right = bisect_left(stream, (closing,)), bisect_left(stream, (opening,))
            subset = stream[left:right]
            if math.fsum(x for _, x in subset) != bundle['native_funding'][asset][day][0]:
                raise ValueError(f'V3_NIGHT_FUNDING_BUCKET:{asset}:{day}')
            marks[asset] = bars[a:b]
            events[asset] = subset
        nights[day] = dict(previous=previous, start=closing, minutes=b-a, marks=marks, funding=events,
                           close_marks={s:float(v[a-1,3]) for s,v in inputs.items()},
                           open_marks={s:float(v[b,0]) for s,v in inputs.items()})
        previous = day
    return nights, evidence


def audit(overnights, market, book, limit=2.0):
    """Bound the ratio within each minute, allowing every adverse asset extreme and funding order."""
    rows = {r['date']:r for r in book['ledger']}
    result = dict(peak=0., date=None, peak_utc=None, days_over=0, minutes=0, days=0, weekends=0,
                  max_open_reconcile_fraction=0., excluded_transition=FIRST)
    for day, night in overnights.items():
        previous = night['previous']
        if previous == PREVIOUS:
            # This closing book still uses ETF marks. Its unobserved conversion cannot anchor a contract night.
            continue
        prior, current = rows[previous], rows[day]
        units, n = prior['units'], night['minutes']
        quantities = market[previous]['close_signed_quantity']
        low_nav = np.full(n, prior['nav'] - current['borrow_cost'])
        gross = np.zeros(n)
        flows = np.zeros(n)
        debits = np.zeros(n)
        recon = prior['nav'] - current['borrow_cost']
        for asset, base_quantity in quantities.items():
            if not math.isclose(base_quantity, market[day]['open_signed_quantity'][asset], rel_tol=1e-10, abs_tol=1e-12):
                raise ValueError(f'V3_NIGHT_QUANTITY_DISCONTINUITY:{asset}:{day}')
            qty = units * base_quantity
            marks, closing = night['marks'][asset], night['close_marks'][asset]
            if qty == 0.:
                continue
            gross += abs(qty) * marks[:,2]
            adverse = marks[:,1] if qty > 0. else marks[:,2]
            low_nav += qty * (adverse - closing)
            recon += qty * (night['open_marks'][asset] - closing)
            for stamp, per_unit in night['funding'][asset]:
                flow = -qty * per_unit
                i = (stamp - night['start']) // MINUTE
                flows[i] += flow
                debits[i] += min(0., flow)
                recon += flow
        error = abs(recon / current['before_open'] - 1.)
        result['max_open_reconcile_fraction'] = max(result['max_open_reconcile_fraction'], error)
        if error > 1e-9:
            raise ValueError(f'V3_NIGHT_NAV_DISCONTINUITY:{day}:{error}')
        low_nav += np.cumsum(flows) - flows + debits
        if np.any(low_nav <= 0.):
            raise ValueError(f'V3_NIGHT_NAV_BOUND_NONPOSITIVE:{day}')
        bounds = gross / low_nav
        i = int(np.argmax(bounds))
        peak = float(bounds[i])
        if peak > result['peak']:
            stamp = night['start'] + i * MINUTE
            result.update(peak=peak, date=day, peak_utc=datetime.fromtimestamp(stamp/1000, timezone.utc).isoformat())
        result['days_over'] += int(peak > limit + 1e-10)
        result['minutes'] += n
        result['days'] += 1
        result['weekends'] += int(date.fromisoformat(day).toordinal() - date.fromisoformat(previous).toordinal() >= 3)
    return result
