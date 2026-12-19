"""Independent ETF replay against the published AIYuan BTC-cycle chart."""
import csv
import datetime as dt
import hashlib
import json
import math
from statistics import fmean, median

from tools.data_center.storage import UTC, atomic_write, canonical, expected_sessions, xnys_calendar
from tools.soxs_template.weather_mix_study import measure
from .aiyuan_btc_cycle_inputs import ROOT, FIRST, LAST


ASSETS = ('IBIT', 'BITU')
ONE_DAY = dt.timedelta(days=1)
POSITIONS = {'normal': (.60, .40), 'spot': (1., 0.), 'cash': (0., 0.)}
SEED = 100_000.
SLIPPAGE = .001


def from_timestamp(stamp):
    return dt.datetime.fromtimestamp(stamp, UTC).date().isoformat()


def load_prices():
    paths = sorted((ROOT / 'hourly').glob('*.json'))
    hourly = {}
    for path in paths:
        for row in json.loads(path.read_bytes()):
            assert row[0] % 3600 == 0 and 0 < row[1] <= min(row[3:5]) <= max(row[3:5]) <= row[2]
            assert row[0] not in hourly or hourly[row[0]] == row
            hourly[row[0]] = row
    daily, missing_last_hour = {}, []
    for close_time in range(int(FIRST.timestamp()) + 86400, int(LAST.timestamp()) + 1, 86400):
        observed = [hourly[h] for h in range(close_time - 86400, close_time, 3600) if h in hourly]
        assert observed, from_timestamp(close_time)
        day = from_timestamp(close_time)
        daily[day] = (observed[0][3], max(h[2] for h in observed), min(h[1] for h in observed), observed[-1][4])
        if observed[-1][0] != close_time - 3600:
            missing_last_hour.append(day)
    with (ROOT / 'coinmetrics.csv').open(encoding='utf-8', newline='') as handle:
        early = {r['time']: float(r['ReferenceRateUSD'] or r['PriceUSD']) for r in csv.DictReader(handle)
                 if '2013-01-01' <= r['time'] < next(iter(daily))}
    assert len(early) == (dt.date.fromisoformat(next(iter(daily))) - dt.date(2013, 1, 1)).days
    rates = {r['effectiveDate']: r['percentRate'] / 100 for r in
             json.loads((ROOT / 'effr.json').read_bytes())['refRates']}
    return hourly, daily, early, rates, missing_last_hour


def decisions(daily, early):
    prices, floor_prices, out = [], list(early.values()), {}
    ema = None
    peak = 0.
    bull = spot_only = top = after_top = deep = False
    cash_days = 0
    previous = 'cash'
    for day, (_, _, _, close) in daily.items():
        prices.append(close)
        floor_prices.append(close)
        peak = max(peak, close)
        ema = close if ema is None else ema + (close - ema) * 2 / 148
        if len(prices) < 350:
            continue
        band = max(fmean(prices[-140:]), ema)
        if close > band * 1.02:
            bull = True
        elif close < band * .98:
            bull = False
        dd = 1 - close / peak
        spot_only = bull and (dd > .25 or (spot_only and dd >= .22))
        ma20 = fmean(prices[-20:])
        rising = close > prices[-21]
        pi = fmean(prices[-111:]) / fmean(prices[-350:])
        above200 = close > fmean(prices[-200:])
        if not above200 or pi < 1.8:
            top = False
        elif pi > 2:
            top = True
        after_top = above200 and (top or (after_top and close < ma20 and not rising))
        if bull or top or dd <= .60 or close < ma20:
            deep = False
        elif close > ma20 and rising:
            deep = True
        floor = fmean(floor_prices[-1400:]) if len(floor_prices) >= 1400 else None
        reason = 'bear'
        if top or after_top:
            reason = 'pi'
        elif bull:
            reason = 'spot_only' if spot_only else 'normal'
        elif floor is not None and close < floor:
            reason = 'floor'
        elif deep:
            reason = 'deep'
        target = {'normal': 'normal', 'spot_only': 'spot', 'floor': 'spot', 'deep': 'spot'}.get(reason, 'cash')
        if target == 'normal' and previous == 'cash' and (cash_days < 2 or not rising):
            target, reason = 'cash', 'cooldown'
        cash_days = cash_days + 1 if target == 'cash' else 0
        previous = target
        out[day] = dict(target=target, reason=reason, pi=pi, band=band, floor=floor)
    return out


def yahoo_bars(ticker):
    result = json.loads((ROOT / (ticker.replace('-', '') + '.json')).read_bytes())['chart']['result'][0]
    assert result['meta']['symbol'] == ticker and result['meta']['currency'] == 'USD'
    assert not result.get('events', {}).get('splits')
    quote = result['indicators']['quote'][0]
    rows = {from_timestamp(t): tuple(quote[k][i] for k in ('open', 'high', 'low', 'close'))
            for i, t in enumerate(result['timestamp'])}
    dividends = {from_timestamp(d['date']): d['amount'] for d in result.get('events', {}).get('dividends', {}).values()}
    return rows, dividends


def instruments(dates, hourly, daily, rates, archive=None):
    calendar = xnys_calendar()
    ibit, _ = yahoo_bars('IBIT')
    bitu, dividends = yahoo_bars('BITU')
    first_ibit, first_bitu = min(ibit), min(bitu)
    assert (first_ibit, first_bitu) == ('2024-01-11', '2024-04-02') and len(dividends) == 23
    fed_dates = sorted(rates)
    # Use the last rate published before the prior session's close.
    rate_index = 0
    open_fallbacks = []
    anchor = ibit[first_ibit][3] / (archive or daily)[first_ibit][3]
    for day in dates:
        if day >= first_ibit:
            assert day in ibit
            continue
        lag = (dt.date.fromisoformat(first_ibit) - dt.date.fromisoformat(day)).days
        ratio = anchor * math.exp(.0025 * lag / 365.25)
        if archive is not None:
            ibit[day] = tuple(ratio * price for price in archive[day])
            continue
        opening_hour = int(calendar.session_open(day).timestamp()) // 3600 * 3600
        if opening_hour in hourly:
            opening = hourly[opening_hour][3]
        else:
            prior = next(h for h in range(opening_hour - 3600, opening_hour - 86400, -3600) if h in hourly)
            opening = hourly[prior][4]
            open_fallbacks.append(day)
        _, high, low, close = daily[day]
        ibit[day] = tuple(ratio * value for value in (opening, max(high, opening), min(low, opening), close))
    synthetic = {}
    first_bitu_index = dates.index(first_bitu)
    previous_close, index = ibit[dates[0]][3], 1.
    for previous, day in zip(dates, dates[1:first_bitu_index+1]):
        while rate_index + 1 < len(fed_dates) and fed_dates[rate_index+1] < previous:
            rate_index += 1
        span = (dt.date.fromisoformat(day) - dt.date.fromisoformat(previous)).days
        cost = (rates[fed_dates[rate_index]] + .1075 + .0095) * span / 365.25
        path = tuple(index * (1 + 2 * (price / previous_close - 1) - cost) for price in ibit[day])
        assert min(path) > 0, day
        synthetic[day] = path
        index, previous_close = path[3], ibit[day][3]
    synthetic[dates[0]] = tuple(1 + 2 * (price / ibit[dates[0]][3] - 1) for price in ibit[dates[0]])
    scale = bitu[first_bitu][3] / synthetic[first_bitu][3]
    bitu.update({day: tuple(scale * price for price in path) for day, path in synthetic.items() if day < first_bitu})
    for day in dates:
        assert all(0 < row[2] <= min(row[0], row[3]) <= max(row[0], row[3]) <= row[1]
                   for row in (ibit[day], bitu[day])), day
    return dict(IBIT=ibit, BITU=bitu), dividends, open_fallbacks


def replay(dates, prices, dividends, signals, threshold, clock, spot_only=False):
    cash = SEED
    shares = dict.fromkeys(ASSETS, 0)
    ledger, fills = [], []
    last_target, settle = None, False
    calendar = xnys_calendar()
    publication_day = calendar.previous_session(dates[0]).date().isoformat()
    for day in dates:
        at_close = clock == 'close'
        if at_close and calendar.session_close(day).hour >= 20:
            signal_day = day
        elif clock == 'session':
            signal_day = publication_day
        else:
            signal_day = (dt.date.fromisoformat(day) - ONE_DAY).isoformat()
        target = signals[signal_day]['target']
        weights = POSITIONS['spot' if spot_only and target == 'normal' else target]
        assert signal_day < day or at_close
        cash += shares['BITU'] * dividends.get(day, 0.)
        execution = {s: prices[s][day][3 if at_close else 0] for s in ASSETS}
        initial = cash + sum(shares[s] * execution[s] for s in ASSETS)
        low_before = cash + sum(shares[s] * prices[s][day][2] for s in ASSETS)
        high_before = cash + sum(shares[s] * prices[s][day][1] for s in ASSETS)
        desired = {s: initial * weight for s, weight in zip(ASSETS, weights, strict=True)}
        change = target != last_target
        rebalance = target == 'normal' and any(abs(shares[s] * execution[s] - desired[s]) > threshold * desired[s]
                                                for s in ASSETS)

        def fill(symbol, count):
            nonlocal cash
            price = execution[symbol] * (1 + math.copysign(SLIPPAGE, count))
            notional = abs(count) * price
            fee = min(max(.35, .0035 * abs(count)), .01 * notional)
            cash -= count * price + fee
            shares[symbol] += count
            fills.append(dict(date=day, signal_date=signal_day, target=target, symbol=symbol, shares=count,
                              price=price, commission=fee))

        if change or settle or rebalance:
            sold = False
            if change or not settle:
                for s in ASSETS:
                    quantity = min(shares[s], max(0, math.floor(shares[s] - desired[s] / execution[s])))
                    if quantity * execution[s] >= 500:
                        fill(s, -quantity)
                        sold = True
            if not sold:
                for s in ASSETS:
                    p = execution[s] * (1 + SLIPPAGE)
                    tier_size = min((cash - .35) / p, cash / (p + .0035))
                    capped_size = cash / (p * 1.01)
                    quantity = math.floor(min(desired[s] / execution[s] - shares[s], max(tier_size, capped_size)))
                    if quantity * p >= 500:
                        fill(s, quantity)
            settle = sold and target != 'cash'
        last_target, publication_day = target, day
        assert cash >= -1e-8 and min(shares.values()) >= 0
        nav = cash + sum(shares[s] * prices[s][day][3] for s in ASSETS)
        low = min(nav, low_before) if at_close else cash + sum(shares[s] * prices[s][day][2] for s in ASSETS)
        high = max(nav, high_before) if at_close else cash + sum(shares[s] * prices[s][day][1] for s in ASSETS)
        assert 0 < low <= nav <= high
        ledger.append(dict(date=day, nav=nav / SEED, low=low / SEED, high=high / SEED,
                           target=target, shares=dict(shares), cash=cash))
    return dict(ledger=ledger, fills=fills)


def compare(official, ledger):
    dates = official['dates']
    normalized = [row['nav'] / ledger[0]['nav'] for row in ledger]
    reference = official['series']['strategy']
    peak, dd = 1., 0.
    for row in ledger:
        peak = max(peak, row['high'])
        dd = max(dd, 1 - row['low'] / peak)
    errors = [(day, abs(math.log(b / a) - math.log(d / c)))
              for day, a, b, c, d in zip(dates[1:], normalized, normalized[1:], reference, reference[1:])]
    stats = measure(ledger, dates[0], dates[-1])
    residuals = [error for _, error in errors]
    stats.update(intraday_envelope=dd, final=normalized[-1], capital_multiple=ledger[-1]['nav'],
                 mean_daily_log_diff=fmean(residuals), median_daily_log_diff=median(residuals),
                 sessions_within_1bp=sum(error <= .0001 for error in residuals),
                 sessions_over_100bp=[dict(date=day, log_error=error) for day, error in errors if error > .01])
    return stats


def run(output):
    published = json.loads((ROOT / 'brief.json').read_bytes())['data']
    dates = published['dates']
    assert len(dates) == len(set(dates)) == 2430 and sorted(dates) == dates
    assert (dates[0], dates[-1]) == ('2017-01-03', '2026-09-02')
    hourly, daily, early, rates, stale = load_prices()
    signal = decisions(daily, early)
    assert decisions(dict(list(daily.items())[:-90]), early) == {d: v for d, v in signal.items()
                                                                if d <= list(daily)[-91]}
    prices, dividends, open_fallbacks = instruments(dates, hourly, daily, rates)
    archive, _ = yahoo_bars('BTC-USD')
    archive_prices, _, _ = instruments(dates, hourly, daily, rates, archive=archive)
    sessions = expected_sessions('equity', dates[0], dates[-1])
    marks = published['signals']
    closes = [abs(daily[d][3] / close - 1) for d, close in zip(marks['dates'], marks['close'], strict=True)]
    btc = [abs(daily[day][3] / daily[dates[0]][3] - ref)
           for day, ref in zip(dates, published['series']['btc'], strict=True)]
    event_targets = {'lev': 'normal', 'spot': 'spot', 'cash': 'cash'}
    events = [dict(date=e['date'], published=event_targets[e['kind']], replay=signal[e['date']]['target'])
              for e in marks['events']]
    segments = {d: event_targets[s['kind']] for s in marks['segments'] for d in marks['dates']
                if s['from'] <= d < s['to']}
    spot_pairs = [(previous, day) for older, previous, day in zip(dates, dates[1:], dates[2:])
                  if any(s['kind'] == 'spot' and s['from'] < older < day < s['to'] for s in marks['segments'])]
    chart_nav = dict(zip(dates, published['series']['strategy'], strict=True))
    spot_errors = {name: [abs(math.log(chart_nav[b] / chart_nav[a]) - math.log(book['IBIT'][b][3] / book['IBIT'][a][3]))
                          for a, b in spot_pairs] for name, book in (('coinbase_20utc', prices), ('yahoo_00utc', archive_prices))}
    report = dict(published=published['stats'], published_windows=published['windows'],
                  published_chart_final=published['series']['strategy'][-1], published_years=published['yearly'],
                  published_close_drawdown=-min(published['dd']['strategy']), dates=len(dates),
                  dates_missing_from_chart=sorted(set(sessions) - set(dates)),
                  chart_dates_outside_calendar=sorted(set(dates) - set(sessions)), stale_cutoff=stale,
                  synthetic_open_fallbacks=open_fallbacks,
                  btc_exact_close_pairs=sum(error < 1e-10 for error in closes), btc_close_pairs=len(closes),
                  btc_max_ratio_error=max(closes), btc_chart_max_multiple_gap=max(btc),
                  btc_final=daily[dates[-1]][3]/daily[dates[0]][3], events=events,
                  event_targets_matched=sum(e['published'] == e['replay'] for e in events),
                  segment_targets_matched=sum(signal[d]['target'] == v for d, v in segments.items()),
                  segment_dates=len(segments),
                  stable_ibit_samples=len(spot_pairs),
                  stable_ibit_median_log_error={name: median(values) for name, values in spot_errors.items()},
                  archive_seams={s: [archive_prices[s][d][3] for d in pair] for s, pair in
                                 (('IBIT', ('2024-01-10','2024-01-11')), ('BITU', ('2024-04-01','2024-04-02')))},
                  pi_first=[d for d in signal if dates[0] <= d <= dates[-1] and signal[d]['reason'] == 'pi' and
                            signal[(dt.date.fromisoformat(d)-ONE_DAY).isoformat()]['reason'] != 'pi'],
                  cases={})
    for name, marks_prices, clock, threshold, one_times in (
            ('daily_20', prices, 'daily', .20, False), ('daily_10', prices, 'daily', .10, False),
            ('session_20', prices, 'session', .20, False), ('session_10', prices, 'session', .10, False),
            ('close_20', prices, 'close', .20, False), ('close_10', prices, 'close', .10, False),
            ('archive_close_20', archive_prices, 'close', .20, False),
            ('archive_close_10', archive_prices, 'close', .10, False),
            ('archive_close_20_ibit', archive_prices, 'close', .20, True)):
        book = replay(dates, marks_prices, dividends, signal, threshold, clock, one_times)
        prefix = replay(dates[:-100], marks_prices, dividends, signal, threshold, clock, one_times)
        assert prefix['ledger'] == book['ledger'][:-100]
        assert prefix['fills'] == [fill for fill in book['fills'] if fill['date'] <= dates[-101]]
        stats = compare(published, book['ledger'])
        stats['orders'] = len(book['fills'])
        stats['windows'] = {key: measure(book['ledger'], span['from'], span['to'])
                            for key, span in published['windows'].items()}
        stats['fresh_windows'] = {}
        for key, span in published['windows'].items():
            window_days = [d for d in dates if span['from'] <= d <= span['to']]
            window_book = replay(window_days, marks_prices, dividends, signal, threshold, clock, one_times)
            stats['fresh_windows'][key] = measure(window_book['ledger'], *[span[k] for k in ('from', 'to')])
        stats['years'] = {str(y): measure(book['ledger'], f'{y}-01-01', f'{y}-12-31')
                          for y in range(2017, 2027)}
        report['cases'][name] = stats
        atomic_write(output / (name + '.json'), canonical(book))
    sources = sorted((ROOT / 'hourly').glob('*.json')) + [ROOT / name for name in
              ('brief.json', 'guide.html', 'coinmetrics.csv', 'effr.json', 'IBIT.json', 'BITU.json', 'BTCUSD.json')]
    report['input_sha256'] = {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                              for path in sources}
    atomic_write(output / 'results.json', canonical(report))
    print(output, flush=True)


if __name__ == '__main__':
    run(ROOT.parent / ('aiyuan_btc_cycle_aligned_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')))
