"""Research replay of the public BTC cycle rules on Binance spot."""
import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean
from urllib.parse import urlencode

from tools.data_center.sources import upstream
from tools.data_center.storage import UTC, atomic_write, canonical
from tools.soxs_template import weather_leg_reset3_champion as semiconductor
from tools.soxs_template.current_independent_monitor import load_active
from tools.soxs_template.weather_mix_study import measure


SYMBOL = 'BTCUSDT'
API = 'https://data-api.binance.vision/api/v3'
DAY = 86_400_000
OFFSET = 20 * 3_600_000
FIRST = 1_503_000_000_000  # 2017-08-17 20:00 UTC
COSTS = {'main': .001, 'stress': .003}
ROOT = Path(__file__).resolve().parents[2] / 'data/local/market_research'


def fetch():
    get = upstream('paper_market')._http_json
    server = int(get(f'{API}/time')['serverTime'])
    end = (server - OFFSET) // DAY * DAY + OFFSET
    rows = []
    for start in range(FIRST, end, 1000 * DAY):
        stop = min(start + 1000 * DAY, end)
        query = urlencode(dict(symbol=SYMBOL, interval='1d', timeZone='+04:00', limit=1000,
                               startTime=start, endTime=stop - 1))
        page = get(f'{API}/klines?{query}')
        if len(page) != (stop - start) // DAY:
            raise ValueError(f'Incomplete Binance kline page starting at {start}')
        rows.extend(page)
    shortened = {}
    for row in rows:
        opened = int(row[0])
        if int(row[6]) < opened + DAY - 1:
            query = urlencode(dict(symbol=SYMBOL, interval='1h', startTime=opened,
                                   endTime=min(opened + 2 * DAY, end) - 1, limit=48))
            shortened[str(opened)] = get(f'{API}/klines?{query}')
    return dict(source=API, market='spot', symbol=SYMBOL, time_zone='+04:00', server_time=server,
                klines=rows, shortened_hours=shortened)


def bars(snapshot):
    if (snapshot['source'], snapshot['market'], snapshot['symbol'], snapshot['time_zone']) != (
            API, 'spot', SYMBOL, '+04:00'):
        raise ValueError('Expected Binance BTCUSDT spot daily bars closing at 20:00 UTC')
    end = (snapshot['server_time'] - OFFSET) // DAY * DAY + OFFSET
    rows = snapshot['klines']
    if not rows or len(rows) != (end - FIRST) // DAY:
        raise ValueError('Incomplete Binance BTCUSDT history')
    for i, (opened, raw) in enumerate(zip(range(FIRST, end, DAY), rows, strict=True)):
        opening, high, low, close = map(float, raw[1:5])
        closed = int(raw[6])
        if (int(raw[0]) != opened or not opened < closed < opened + DAY
                or not all(map(math.isfinite, (opening, high, low, close)))
                or not 0 < low <= min(opening, close) <= max(opening, close) <= high):
            raise ValueError(f'Invalid Binance daily bar at {opened}')
        if closed != opened + DAY - 1:
            hours = snapshot['shortened_hours'][str(opened)]
            traded = [h for h in hours if opened <= int(h[0]) < opened + DAY and float(h[5]) > 0]
            if (not traded or int(traded[-1][6]) > closed or
                    (float(traded[0][1]), max(float(h[2]) for h in traded),
                     min(float(h[3]) for h in traded), float(traded[-1][4])) != (opening, high, low, close)):
                raise ValueError(f'Unverified shortened Binance session at {opened}')
            if i + 1 < len(rows):
                reopened = next((h for h in hours if int(h[0]) >= opened + DAY and float(h[5]) > 0), None)
                if reopened is None or reopened[1] != rows[i + 1][1]:
                    raise ValueError(f'Unverified Binance reopening price after {opened}')
        yield dt.datetime.fromtimestamp((opened + DAY) / 1000, UTC).date(), opening, close


def signals(daily):
    prices, weeks, rows = [], [], []
    ema = band = floor = None
    peak = 0.
    bull = top = deep = False
    for day, _, close in daily:
        prices.append(close)
        peak = max(peak, close)
        if day.weekday() == 6:
            weeks.append(close)
            if len(weeks) >= 21:
                ema = fmean(weeks) if ema is None else ema + (close - ema) * 2 / 22
                band = max(fmean(weeks[-20:]), ema)
            if len(weeks) >= 200:
                floor = fmean(weeks[-200:])
        pi = fmean(prices[-111:]) / fmean(prices[-350:]) if len(prices) >= 350 else None
        if pi is not None:
            if pi > 2:
                top = True
            elif pi < 1.8:
                top = False
        if band is None:
            continue
        if close > band * 1.02:
            bull = True
        elif close < band * .98:
            bull = False
        ma20 = fmean(prices[-20:])
        if bull or top or close < ma20:
            deep = False
        elif close > ma20 and 1 - close / peak > .60:
            deep = True
        if top:
            state = 'pi_cash'
        elif bull:
            state = 'bull_spot'
        elif floor is not None and close < floor:
            state = 'floor_spot'
        elif deep:
            state = 'deep_spot'
        else:
            state = 'bear_cash'
        rows.append(dict(date=day.isoformat(), state=state, support=band, floor=floor, pi=pi))
    return rows


def replay(daily, decisions, cost, hold=False):
    start = next(i for i, row in enumerate(daily) if row[0].isoformat() == decisions[0]['date'])
    cash, btc = 1., 0.
    ledger = [dict(date=decisions[0]['date'], nav=1., btc=0.)]
    fills = []
    for (day, opening, close), signal in zip(daily[start + 1:], decisions[:-1], strict=True):
        date = day.isoformat()
        assert day == dt.date.fromisoformat(signal['date']) + dt.timedelta(days=1)
        want_btc = hold or signal['state'].endswith('_spot')
        if want_btc and btc == 0:
            btc, cash = cash * (1 - cost) / opening, 0.
            fills.append(dict(date=date, signal_date=signal['date'], price=opening, side='buy', state=signal['state']))
        elif not want_btc and btc:
            cash, btc = btc * opening * (1 - cost), 0.
            fills.append(dict(date=date, signal_date=signal['date'], price=opening, side='sell', state=signal['state']))
        nav = cash + btc * close
        assert math.isfinite(nav) and nav > 0 and (cash == 0) != (btc == 0)
        ledger.append(dict(date=date, nav=nav, btc=btc))
    return dict(ledger=ledger, fills=fills)


def run(snapshot, output):
    daily = list(bars(snapshot))
    decisions = signals(daily)
    assert signals(daily[:-180]) == decisions[:-180]
    record, _, record_path = load_active(semiconductor.ACTIVE, version=semiconductor.VERSION)
    reference = json.loads(Path(record['ledger']).read_text(encoding='utf-8'))['ledger']
    anchor = next(row['date'] for row in reference if row['date'] >= decisions[0]['date'])
    joined_start = (dt.date.fromisoformat(anchor) + dt.timedelta(days=1)).isoformat()
    end = decisions[-1]['date']
    shared_end = min(end, reference[-1]['date'])
    btc_windows = dict(full=(decisions[1]['date'], end))
    btc_windows['after_200w'] = (next(row['date'] for row in decisions if row['floor'] is not None), end)
    windows = dict(shared=(joined_start, shared_end), through2023=(joined_start, '2023-12-31'),
                   since2024=('2024-01-01', shared_end))
    windows.update({str(year): (f'{year}-01-01', f'{year}-12-31') for year in range(2019, 2026)})
    windows['2026'] = ('2026-01-01', shared_end)
    results = {'v3': {name: measure(reference, *span) for name, span in windows.items()}}
    for scenario, fee in COSTS.items():
        results[scenario] = {}
        for name, hold in (('cycle', False), ('hold', True)):
            book = replay(daily, decisions, fee, hold)
            assert replay(daily[:-180], decisions[:-180], fee, hold)['ledger'] == book['ledger'][:-180]
            if hold:
                assert len(book['fills']) == 1
                assert math.isclose(book['ledger'][-1]['nav'], (1 - fee) * daily[-1][2] / book['fills'][0]['price'])
            results[scenario][name] = dict(
                metrics={key: measure(book['ledger'], *span) for key, span in (windows | btc_windows).items()},
                fills=len(book['fills']))
            atomic_write(output / f'{scenario}_{name}.json', canonical(book))
    atomic_write(output / 'binance_input.json', canonical(snapshot))
    atomic_write(output / 'signals.json', canonical(decisions))
    atomic_write(output / 'results.json', canonical(dict(windows=windows | btc_windows,
        shared_anchor=anchor, bins=len(daily), costs=COSTS, results=results, v3=record['id'],
        v3_record_sha256=hashlib.sha256(record_path.read_bytes()).hexdigest(),
        input_sha256=hashlib.sha256(canonical(snapshot)).hexdigest(),
        pi_ready=next(row['date'] for row in decisions if row['pi'] is not None),
        first_signal=decisions[0]['date'], last_signal=decisions[-1])))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, help='Replay a previously sealed Binance input')
    args = parser.parse_args()
    source = json.loads(args.input.read_text(encoding='utf-8')) if args.input else fetch()
    folder = ROOT / ('aiyuan_btc_cycle_spot_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    run(source, folder)
    print(folder, flush=True)
