"""Audit alternative BTC-cycle state transitions against the public ledger."""
import datetime as dt
import inspect
import json

from tools.data_center.storage import UTC, atomic_write, canonical
from tools.soxs_template.outer_research_study import sha
from tools.soxs_template.weather_v2_long_search import local_variant
from . import aiyuan_btc_cycle_aligned as aligned


FROZEN = aligned.ROOT.parent / 'aiyuan_btc_cycle_aligned_20261120T004436_372342Z'
TARGETS = {'lev': 'normal', 'spot': 'spot', 'cash': 'cash'}
CASES = {
    'baseline': (.60, False, False, False),
    'ma20_exit': (.60, True, False, False),
    'depth_and_ma20': (.57, True, False, False),
    'floor_clears_deep': (.57, True, True, False),
    'floor_reentry_wait': (.57, True, True, True),
    'floor_reentry_weight_10pp': (.57, True, True, True),
    'floor_reentry_weight_20pp': (.57, True, True, True),
}


def decision_variant(depth, ma20_exit, floor_reset, floor_wait):
    baseline = aligned.decisions
    if (depth, ma20_exit, floor_reset, floor_wait) == CASES['baseline']:
        return baseline
    source = inspect.getsource(baseline)
    start = source.index('        if bull or top or dd <= .60 or close < ma20:')
    end = source.index("        reason = 'bear'", start)
    floor_guard = 'floor is not None and close < floor' if floor_reset else 'False'
    price_exit = 'close < ma20 and not rising' if ma20_exit else 'close < ma20'
    revised = source[:start] + f'''        floor = fmean(floor_prices[-1400:]) if len(floor_prices) >= 1400 else None
        if bull or top or ({floor_guard}) or dd <= {depth!r} or ({price_exit}):
            deep = False
        elif dd > .60 and close > ma20 and rising:
            deep = True
''' + source[end:]
    if floor_wait:
        original = "        if target == 'normal' and previous == 'cash' and (cash_days < 2 or not rising):"
        assert revised.count(original) == 1
        revised = revised.replace(original, "        if previous == 'cash' and (\n"
            "                (reason == 'floor' and cash_days < 2)\n"
            "                or (target == 'normal' and (cash_days < 2 or not rising))):")
    return local_variant(baseline, source, revised)


def run(folder):
    brief = aligned.ROOT / 'brief.json'
    public = json.loads(brief.read_bytes())['data']
    dates = public['dates']
    hour, daily, early, rates, _ = aligned.load_prices()
    archive, _ = aligned.yahoo_bars('BTC-USD')
    quotes, dividends, _ = aligned.instruments(dates, hour, daily, rates, archive=archive)
    original = json.loads((FROZEN / 'archive_close_20.json').read_bytes())
    segments = {d: TARGETS[s['kind']] for s in public['signals']['segments'] for d in public['signals']['dates']
                if s['from'] <= d < s['to']}
    chart = public['series']['strategy']
    indices = {d: i for i, d in enumerate(dates)}
    drift_replay = local_variant(aligned.replay, '> threshold * desired[s]', '> threshold * initial')
    results = {}
    for name, args in CASES.items():
        decision = decision_variant(*args)
        signals = decision(daily, early)
        last = dates[-101]
        assert decision({d: row for d, row in daily.items() if d <= last}, early) == {
            d: row for d, row in signals.items() if d <= last}
        weight_points = name.endswith('pp')
        replay = drift_replay if weight_points else aligned.replay
        threshold = .10 if name.endswith('10pp') else .20
        book = replay(dates, quotes, dividends, signals, threshold, 'close')
        if name == 'baseline':
            assert book == original
        stats = aligned.compare(public, book['ledger'])
        for error in stats['sessions_over_100bp']:
            day = error['date']
            i = indices[day]
            error.update(public_return=chart[i] / chart[i - 1] - 1,
                         replay_return=book['ledger'][i]['nav'] / book['ledger'][i - 1]['nav'] - 1,
                         target=signals[day]['target'], reason=signals[day]['reason'])
        mismatches = [e['date'] for e in public['signals']['events'] if signals[e['date']]['target'] != TARGETS[e['kind']]]
        stats.update(orders=len(book['fills']), event_mismatches=mismatches,
                     segment_matches=sum(signals[d]['target'] == target for d, target in segments.items()),
                     focus_trades=[fill for fill in book['fills'] if fill['date'] in (
                         '2022-06-14', '2023-08-29', '2023-08-30', '2023-08-31', '2023-10-02',
                         '2023-10-03', '2023-10-04', '2023-10-16', '2023-10-17', '2023-10-19')])
        results[name] = stats
        if name == 'floor_reentry_weight_10pp':
            assert not mismatches
            assert all(signals[d]['target'] == 'cash' for d in ('2023-10-02', '2023-10-16'))
            atomic_write(folder / 'weight_10pp_ledger.json', canonical(book))
    atomic_write(folder / 'results.json', canonical(dict(cases=results, official=public['stats']['strategy'],
        official_event_count=len(public['signals']['events']), segment_days=len(segments),
        reference_sha256=sha(FROZEN / 'archive_close_20.json'), public_sha256=sha(brief))))
    print(folder, flush=True)


if __name__ == '__main__':
    stamp = dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    run(aligned.ROOT.parent / ('aiyuan_btc_cycle_handoff_' + stamp))
