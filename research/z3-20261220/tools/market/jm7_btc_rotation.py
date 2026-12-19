"""Compare high-exposure BTC rotations against the frozen JM7-BTC candidate."""
import datetime as dt
import json
import math
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from statistics import stdev
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7_btc as study
from . import jm7_btc_bear as bear
from . import jm7_btc_trend as trend


FROZEN = study.ROOT / 'bear_20261129T095818_782127Z'
BASE, CORE, ALTS, BTC = 'jm7-btc', study.CORE, study.ALTS, study.BTC
SHORT = ('since2024', 'since2025')
ORIGINAL_PEAK, ORIGINAL_TROUGH = '2021-01-09', '2021-01-11'


class Rule(NamedTuple):
    signal: str
    days: int
    threshold: float
    minimum: float
    shift: float
    btc_fraction: float

    def label(self):
        return f'{self.signal}-{self.days}-{self.threshold:g}-{self.minimum:g}-{self.shift:g}-{self.btc_fraction:g}'


def grid():
    signals = ([(s, 1, x) for s, xs in [('btc_loss', (.04, .06, .08)), ('fade', (.04, .07))] for x in xs]
               + [(s, n, x) for s, xs in [('froth', (.10, .20)), ('vol', (.018, .028))]
                  for n, x in product((5, 10), xs)]
               + [('leader_loss', n, x) for n, x in product((5, 10), (.025, .04))])
    cases = [Rule(*signal, minimum, shift, fraction)
             for signal, minimum, shift, fraction in product(signals, (1.4, 2.2), (.20, .35), (.5, 1.))]
    return {rule.label(): rule for rule in cases}


def readings(prices, parent):
    values = {s: {d: math.log(close) for d, close in closes.items()} for s, closes in prices.items()}
    features = {}
    for day, raw in parent.items():
        total = sum(raw.values())
        if not total:
            continue
        t = dt.date.fromisoformat(day)
        keys = [(t - dt.timedelta(days=i)).isoformat() for i in range(11)]
        for n in (1, 5, 10):
            if any(k not in values[s] for s, k in product(values, keys[:n+1])):
                continue
            closes = {s: [values[s][k] for k in keys[:n+1]] for s in values}
            alt = [sum(raw[s] * closes[s][i] for s in ALTS) / total for i in range(n+1)]
            btc = closes[BTC]
            a, b = alt[0] - alt[-1], btc[0] - btc[-1]
            sigma_alt = stdev(x-y for x, y in zip(alt, alt[1:])) if n > 1 else 0.
            sigma_btc = stdev(x-y for x, y in zip(btc, btc[1:])) if n > 1 else 0.
            features[day, n] = a, b, sigma_alt, sigma_btc
    return features


def build_targets(parent, base, states, features, rule):
    plan = base.copy()
    for day, raw in parent.items():
        if states[day] != 'normal' or sum(raw.values()) < rule.minimum or (day, rule.days) not in features:
            continue
        alt, btc, alt_sigma, btc_sigma = features[day, rule.days]
        if rule.signal == 'btc_loss':
            active = btc <= math.log1p(-rule.threshold)
        elif rule.signal == 'fade':
            active = alt-btc <= math.log1p(-rule.threshold)
        elif rule.signal == 'froth':
            active = alt >= math.log1p(.14) and alt-btc >= math.log1p(rule.threshold)
        elif rule.signal == 'vol':
            active = alt_sigma >= .045 and alt_sigma-btc_sigma >= rule.threshold
        else:
            active = (features[day, 1][1] <= math.log1p(-rule.threshold)
                      and alt-btc >= math.log1p(.10))
        if active:
            plan[day] = {**{s: raw[s] * (1. - rule.shift) for s in ALTS},
                         BTC: min(.75, sum(raw.values()) * rule.shift * rule.btc_fraction)}
    return plan


def peak_section(account):
    marks = {p['date']: p['nav'] for p in account['ledger']
             if ORIGINAL_PEAK <= p['date'] <= ORIGINAL_TROUGH}
    return 1. - min(marks.values()) / marks[ORIGINAL_PEAK]


def run(folder, cases=None, evidence=None, extra_code=()):
    candidate_file, parent_results = (FROZEN / n for n in ('candidate.json', 'results.json'))
    candidate, old = (json.loads(p.read_bytes()) for p in (candidate_file, parent_results))
    for name, digest in {**candidate['evidence_sha256'], **old['evidence_sha256']}.items():
        if study.sha(FROZEN / name) != digest:
            raise ValueError(f'Frozen JM7-BTC evidence changed: {name}')
    original, parent, states, prices, hourly, opts, two, three, inputs, btc_hashes = study.read_inputs()
    blocked, top_evidence = trend.top_protection()
    parent_rule = bear.Rule(**candidate['parameters'])
    base = bear.build_targets(parent, states, prices, parent_rule, blocked=blocked)
    if canonical(base) != (FROZEN / 'targets.json').read_bytes():
        raise ValueError('Frozen JM7-BTC targets failed to reproduce')
    cases = cases or grid()
    costs = original['slippage']
    windows = {w: tuple(map(study.jm7.jm6.bollinger.to_stamp, limits)) for w, limits in original['windows'].items()}
    data_root = study.jm7.ROOT
    protocol = dict(id='jm7-btc-rotation', baselines=[BASE, study.BASE], baseline_profile=candidate['profile'],
                    changes='Bull normal high-exposure daily rotation with a fixed bear sleeve; no change to the execution clock.',
                    sample='Previously seen history only. All windows stop before the registered validation start.',
                    selection='Require dual-cost full +0.10 and nonnegative core. Prefer positive gains in all windows, then worst-cost core gain and report full drawdown.',
                    windows=original['windows'], slippage=costs, **opts,
                    fixed_settings=dict(btc_cap=.75, froth_positive_return=.14, vol_min=.045, leader_excess=.10),
                    parameters={n: r._asdict() for n, r in cases.items()}, btc_input_sha256=btc_hashes,
                    source_sha256={**inputs, **top_evidence, **(evidence or {}),
                                   **{p.relative_to(data_root).as_posix(): study.sha(p) for p in (candidate_file, parent_results)}},
                    code_sha256={Path(path).name: study.sha(Path(path)) for path in
                                 (__file__, study.__file__, bear.__file__, trend.__file__, study.book.__file__, *extra_code)})
    folder.mkdir(parents=True, exist_ok=False)
    save = lambda name, value: atomic_write(folder / name, canonical(value))
    save('protocol.json', protocol)
    observed = readings(prices, parent)
    plans = {name: build_targets(parent, base, states, observed, rule) for name, rule in cases.items()}
    if any(sum(weights.values()) > sum(base[d].values()) + 1e-12 for plan in plans.values() for d, weights in plan.items()):
        raise ValueError('A rotation exceeded the frozen portfolio target')
    rows = {w: {s: [r for r in bars if a <= r[0] < b] for s, bars in hourly.items()} for w, (a, b) in windows.items()}
    trade_opts = {**opts, **three}
    engine = study.book.make_replay()

    def play(w, c, plan):
        return study.play(rows[w], parent, plan, costs[c], trade_opts, *windows[w], engine)

    controls, evaluation = {}, {}
    for w, interval in windows.items():
        controls[w], evaluation[w] = {}, {}
        for c, slip in costs.items():
            study.verify_baseline(rows[w], parent, original, w, c, slip, opts, *interval, two, three)
            stats, book, trace = play(w, c, base)
            if (stats != old['evaluation'][w][c][old['selected']]
                    or canonical(dict(account=book, risk=trace)) != (FROZEN / f'{w}_{c}_selected.json').read_bytes()):
                raise ValueError(f'Frozen JM7-BTC ledger failed to reproduce: {w}/{c}')
            controls[w][c] = book
            evaluation[w][c] = {BASE: stats, study.BASE: original['metrics'][w][c]}
    print('Both frozen controls reproduced in 8 paired replays', flush=True)
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = {(w, c): pool.submit(study.screen, rows[w], parent, plans, slip, trade_opts, *windows[w])
                for w in ('full', CORE) for c, slip in costs.items()}
        for (w, c), job in jobs.items():
            evaluation[w][c].update(job.result())
            print(w, c, len(plans), 'configurations screened', flush=True)

    def delta(w, c, name, metric='calmar', reference=BASE):
        group = evaluation[w][c]
        values = group[name].get('metrics')
        return values[metric] - group[reference]['metrics'][metric] if values else -math.inf

    def floor(w, name):
        return min(delta(w, c, name) for c in costs)

    complete = [n for n in cases if math.isfinite(floor('full', n)) and math.isfinite(floor(CORE, n))]
    if not complete:
        raise ValueError('No rotation completed both historical windows')
    full_order = sorted(complete, key=lambda n: floor('full', n), reverse=True)
    core_order = sorted(complete, key=lambda n: floor(CORE, n), reverse=True)
    eligible = [n for n in core_order if floor('full', n) >= study.jm7.jm7.MIN_GAIN and floor(CORE, n) >= 0.]
    conservative = sorted(complete, key=lambda n: (max(delta('full', c, n, 'drawdown') for c in costs), -floor('full', n)))
    finalists = list(dict.fromkeys([*eligible[:10], *full_order[:4], *core_order[:4], *conservative[:2]]))
    for w in SHORT:
        for c, slip in costs.items():
            evaluation[w][c].update(study.screen(rows[w], parent, {n: plans[n] for n in finalists}, slip,
                                                 trade_opts, *windows[w]))
    robust = [n for n in finalists if n in eligible and min(floor(w, n) for w in SHORT) > 0.]
    pick = (robust or eligible or full_order)[0]
    plan, rule = plans[pick], cases[pick]
    changes = {d for d in plan if plan[d] != base[d]}
    if not changes:
        raise ValueError('Selected candidate has no additions')
    split = original['windows'][CORE][0][:10]
    prefix = lambda series: {d: v for d, v in series.items() if d < split}
    prefix_prices = {s: prefix(series) for s, series in prices.items()}
    if build_targets(prefix(parent), prefix(base), states, readings(prefix_prices, prefix(parent)), rule) != prefix(plan):
        raise ValueError('Truncating future prices changed earlier targets')
    print('Selected', pick, 'with', len(changes), 'changed target days', flush=True)
    save('targets.json', plan)
    nearby = {n: {c: delta('full', c, n) for c in costs} for n in complete
              if sum(a != b for a, b in zip(cases[n], rule)) == 1}
    audits = {}
    for c in costs:
        for w in windows:
            stats, book, trace = play(w, c, plan)
            if stats != evaluation[w][c][pick]:
                raise ValueError(f'Repeated candidate replay changed: {w}/{c}')
            save(f'{w}_{c}_selected.json', dict(account=book, risk=trace))
            if w != 'full':
                continue
            start, _ = windows[w]
            cut = windows[CORE][0]
            short = {s: [r for r in bars if r[0] < cut] for s, bars in rows[w].items()}
            _, before, history = study.play(short, parent, plan, costs[c], trade_opts, start, cut, engine)
            if (before['ledger'] != [r for r in book['ledger'] if r['date'] <= split]
                    or before['fills'] != [r for r in book['fills'] if r['timestamp'] < cut]
                    or history['alerts'] != [r for r in trace['alerts'] if r['execution_timestamp'] < cut]):
                raise ValueError(f'Truncated replay changed account history: {c}')
            episodes = study.episodes({d: {BTC: float(d in changes)} for d in plan}, [r['date'] for r in book['ledger']])
            control = controls[w][c]
            largest = study.largest_stage(control['ledger'], book['ledger'], episodes)
            early = {d for d in changes if ORIGINAL_PEAK <= d < ORIGINAL_TROUGH}
            cash = {d: {**row, BTC: 0.} if d in changes else row for d, row in plan.items()}
            audits[c] = dict(episodes=episodes, original_peak_to_trough=peak_section(control),
                             rotation_peak_to_trough=peak_section(book), cash_control=play(w, c, cash)[0])
            for label, days in (('largest_stage', largest), ('original_peak_stage', sorted(early))):
                restored = {d: base[d] if d in days else row for d, row in plan.items()}
                metrics, account, _ = play(w, c, restored)
                audits[c][label] = dict(dates=days, restored=metrics)
                save(f'full_{c}_{label}.json', account)
    compare = lambda reference: {w: {c: delta(w, c, pick, reference=reference) for c in costs} for w in windows}
    result = dict(selected=pick, parameters=rule._asdict(), eligible=eligible, all_window_winners=robust,
                  finalists=finalists, best_full=full_order[0], best_core=core_order[0], lowest_drawdown=conservative[0],
                  gains=compare(BASE), gains_against_jm7=compare(study.BASE), evaluation=evaluation, neighbors=nearby,
                  audits=audits, independent_validation='pending',
                  evidence_sha256={p.name: study.sha(p) for p in folder.glob('*.json')})
    save('results.json', result)
    print(folder, result['gains'], flush=True)


if __name__ == '__main__':
    folder = study.ROOT / ('rotation_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    try:
        run(folder)
    except Exception as error:
        if folder.is_dir():
            atomic_write(folder / 'failed_run.json', canonical(dict(error=repr(error))))
        raise
