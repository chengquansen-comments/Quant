"""Test whether the BTC rotation and bear sleeve can beat JM7-BTC outside its largest episode."""
import datetime as dt
import json
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7_btc as study
from . import jm7_btc_bear as bear
from . import jm7_btc_rotation as rotation
from . import jm7_btc_trend as trend


ROTATION = study.ROOT / 'rotation_20261129T100705_030116Z'
ASYMMETRIC = study.ROOT / 'asymmetric_20261129T100828_990671Z'
EARLY = ('2021-01-09', '2021-01-13')
BASE, CORE, BTC = rotation.BASE, rotation.CORE, study.BTC


def cases():
    caps = (.5, .625, .75)
    regular = [(distance, shift, .5, cap)
               for distance, shift, cap in product((.16, .18, .20, .22, .24, .26), (.10, .15, .20), caps)]
    lower_btc = [(distance, shift, .25, cap)
                 for distance, shift, cap in product((.18, .20, .22), (.15, .20), caps)]
    configurations = [*regular, *lower_btc, *((0., 0., 0., cap) for cap in caps if cap != .5)]
    return {f'excess{x:g}-cut{shift:g}-transfer{fraction:g}-bear{cap:g}':
            (rotation.Rule('froth', 10, x, 1.4, shift, fraction), bear.Rule(90, .03, cap))
            for x, shift, fraction, cap in configurations}


def run(folder):
    original, parent, states, prices, hourly, opts, _, anchors, inputs, btc_hashes = study.read_inputs()
    blocked, more = trend.top_protection()
    config = cases()
    archive = json.loads((rotation.FROZEN / 'candidate.json').read_bytes())
    old = json.loads((rotation.FROZEN / 'results.json').read_bytes())
    for name, digest in {**archive['evidence_sha256'], **old['evidence_sha256']}.items():
        if study.sha(rotation.FROZEN / name) != digest:
            raise ValueError(f'Frozen JM7-BTC evidence changed: {name}')
    baseline = bear.build_targets(parent, states, prices, bear.Rule(**archive['parameters']), blocked=blocked)
    if canonical(baseline) != (rotation.FROZEN / 'targets.json').read_bytes():
        raise ValueError('Frozen baseline targets changed')
    controls = (rotation.FROZEN / 'candidate.json', rotation.FROZEN / 'results.json',
                ROTATION / 'results.json', ASYMMETRIC / 'results.json')
    costs = original['slippage']
    windows = {w: tuple(map(study.jm7.jm6.bollinger.to_stamp, limits)) for w, limits in original['windows'].items()}
    frame = {w: {s: [r for r in seq if start <= r[0] < stop] for s, seq in hourly.items()}
             for w, (start, stop) in windows.items()}
    parameters = {n: dict(rotation=r._asdict(), bear=b._asdict()) for n, (r, b) in config.items()}
    protocol = dict(id='jm7-btc-refine', baselines=[BASE, study.BASE], sample='Previously seen history only',
                    windows=original['windows'], slippage=costs, **opts, parameters=parameters,
                    frozen_omission=EARLY,
                    selection='Full dual-cost Calmar gain >= 0.10; core gain >= 0; positive gain after fixed omission and in both recent windows. Rank by the smaller core gain.',
                    btc_input_sha256=btc_hashes,
                    source_sha256={**inputs, **more, **{p.relative_to(study.jm7.ROOT).as_posix(): study.sha(p) for p in controls}},
                    code_sha256={Path(p).name: study.sha(Path(p)) for p in
                                 (__file__, study.__file__, rotation.__file__, bear.__file__, trend.__file__, study.book.__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    save = lambda n, obj: atomic_write(folder / n, canonical(obj))
    save('protocol.json', protocol)
    observations = rotation.readings(prices, parent)
    reserves = {rule: bear.build_targets(parent, states, prices, rule, blocked=blocked)
                for rule in {b for _, b in config.values()}}
    plans = {n: rotation.build_targets(parent, reserves[b], states, observations, r) for n, (r, b) in config.items()}
    if any(min(row.values()) < 0 or sum(row.values()) > 3. + 1e-12
           for plan in plans.values() for row in plan.values()):
        raise ValueError('A refined target exceeds its account bounds')
    engine = study.book.make_replay()
    trade_opts = {**opts, **anchors}

    def play(w, c, plan):
        return study.play(frame[w], parent, plan, costs[c], trade_opts, *windows[w], engine)

    scores, base_books = {}, {}
    for w in windows:
        scores[w], base_books[w] = {}, {}
        for c in costs:
            metrics, account, trace = play(w, c, baseline)
            if canonical(dict(account=account, risk=trace)) != (rotation.FROZEN / f'{w}_{c}_selected.json').read_bytes():
                raise ValueError(f'JM7-BTC control replay differs: {w}/{c}')
            base_books[w][c] = account
            scores[w][c] = {BASE: metrics, study.BASE: original['metrics'][w][c]}

    def batch(pool, window_names, batch_plans):
        jobs = {(w, c): pool.submit(study.screen, frame[w], parent, batch_plans, slip, trade_opts, *windows[w])
                for w in window_names for c, slip in costs.items()}
        return {(w, c): job.result() for (w, c), job in jobs.items()}

    def difference(w, c, n, reference=BASE):
        observed = scores[w][c][n].get('metrics')
        return observed['calmar'] - scores[w][c][reference]['metrics']['calmar'] if observed else float('-inf')

    def floor(w, n):
        return min(difference(w, c, n) for c in costs)

    with ProcessPoolExecutor(max_workers=4) as pool:
        for (w, c), result in batch(pool, ('full', CORE), plans).items():
            scores[w][c].update(result)
        order = sorted(config, key=lambda n: (floor(CORE, n), floor('full', n)), reverse=True)
        eligible = [n for n in order if floor(CORE, n) >= 0. and floor('full', n) >= study.jm7.jm7.MIN_GAIN]
        print('Historical screen', len(eligible), '/', len(config), flush=True)
        omitted = {n: {d: baseline[d] if EARLY[0] <= d <= EARLY[1] else row for d, row in plans[n].items()}
                   for n in eligible}
        early = {c: result for (_, c), result in batch(pool, ('full',), omitted).items()}
        stable = [n for n in eligible if all(early[c][n].get('metrics', {}).get('calmar', float('-inf'))
                                            > scores['full'][c][BASE]['metrics']['calmar'] for c in costs)]
        print('After restoring January', len(stable), '/', len(eligible), flush=True)
        finalists = list(dict.fromkeys([*stable, *eligible[:4], *order[:3]]))
        for (w, c), result in batch(pool, rotation.SHORT, {n: plans[n] for n in finalists}).items():
            scores[w][c].update(result)
        winners = [n for n in stable if all(floor(w, n) > 0. for w in rotation.SHORT)]
        selected = (winners or stable or eligible or order)[0]
        targets = plans[selected]
        changed = {d for d in baseline if targets[d] != baseline[d]}
        days = [row['date'] for row in base_books['full']['main']['ledger']]
        episodes = study.episodes({d: {BTC: float(d in changed)} for d in targets}, days)
        removals = {str(i): {d: baseline[d] if d in span else row for d, row in targets.items()}
                    for i, span in enumerate(episodes)} if winners else {}
        restored = {c: out for (_, c), out in batch(pool, ('full',), removals).items()}
    print('Selected', selected, 'strict screen', bool(winners), flush=True)

    cutoff = original['windows'][CORE][0][:10]
    truncate = lambda series: {d: v for d, v in series.items() if d < cutoff}
    before = {s: truncate(p) for s, p in prices.items()}
    r, b = config[selected]
    before_parent = truncate(parent)
    before_reserve = bear.build_targets(before_parent, states, before, b, blocked=blocked)
    if rotation.build_targets(before_parent, before_reserve, states, rotation.readings(before, before_parent), r) != truncate(targets):
        raise ValueError('Future prices changed the historical target path')
    for w, (start, _) in windows.items():
        for c in costs:
            metrics, book, trace = play(w, c, targets)
            if metrics != scores[w][c][selected]:
                raise ValueError(f'Candidate ledger changed on repeat: {w}/{c}')
            save(f'{w}_{c}_selected.json', dict(account=book, risk=trace))
            if w != 'full':
                continue
            cut = windows[CORE][0]
            shortened = {s: [row for row in seq if row[0] < cut] for s, seq in frame[w].items()}
            _, partial, partial_risk = study.play(shortened, parent, targets, costs[c], trade_opts, start, cut, engine)
            if (partial['ledger'] != [x for x in book['ledger'] if x['date'] <= cutoff]
                    or partial['fills'] != [x for x in book['fills'] if x['timestamp'] < cut]
                    or partial_risk['alerts'] != [x for x in trace['alerts'] if x['execution_timestamp'] < cut]):
                raise ValueError(f'Truncated replay differs: {c}')
    save('targets.json', targets)
    neighbors = [n for n in parameters if n != selected and sum(a != b for a, b in
                 zip((*config[n][0], *config[n][1]), (*r, *b))) == 1]
    gains = lambda base: {w: {c: difference(w, c, selected, reference=base) for c in costs} for w in windows}
    result = dict(selected=selected, parameters=parameters[selected], eligible=eligible, january_stable=stable, winners=winners,
                  gains=gains(BASE), gains_against_jm7=gains(study.BASE), evaluation=scores,
                  neighbors={n: {c: difference('full', c, n) for c in costs} for n in neighbors},
                  january_restored=early, episodes=episodes, episode_restorations=restored,
                  evidence_sha256={p.name: study.sha(p) for p in folder.glob('*.json')})
    save('results.json', result)
    print(folder, result['gains'], flush=True)


if __name__ == '__main__':
    folder = study.ROOT / ('refine_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    try:
        run(folder)
    except Exception as error:
        if folder.is_dir():
            atomic_write(folder / 'failed_run.json', canonical(dict(error=repr(error))))
        raise
