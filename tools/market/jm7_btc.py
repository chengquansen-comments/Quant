"""Freeze and replay the JM7 BTCUSDT research variants on the original account clock."""
import datetime as dt
import json
import math
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from statistics import fmean
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7_btc_book as book
from . import jm7_btc_inputs as btc_inputs
from . import jm7_v1_1 as jm7


ROOT = jm7.ROOT / 'jm7_btc'
BASE = 'jm7-v1.1.0'
CORE = jm7.CORE
ALTS = book.ALTS
BTC = btc_inputs.BTC
RISK_ON = {'normal', 'spot_only', 'floor', 'deep'}
sha = jm7.prior.sha


class Rule(NamedTuple):
    mode: str
    share: float
    days: int = 20
    weakness: float = .05
    scope: str = 'all'
    trend: int = 0

    def label(self):
        return f'{self.mode}-{self.scope}-{self.share:g}-{self.days}-{self.weakness:g}-{self.trend}'


def grid():
    relative = [Rule('relative', share, days, threshold)
                for share, days, threshold in product((.25, .5, .75), (10, 20, 40), (0., .05, .10))]
    gated = [Rule('relative', share, 20, .05, scope, trend)
             for share, scope, trend in product((.25, .5, .75), ('normal', 'defense', 'all'), (0, 20))]
    fixed = [Rule('fixed', share, 0, 0., scope)
             for share, scope in product((.125, .25, .5), ('all', 'normal', 'defense'))]
    vacancy = [Rule('vacancy', cap, 0, 0., scope, trend)
               for cap, scope, trend in product((.25, .5), ('all', 'normal'), (10, 20, 50))]
    return {r.label(): r for r in (*relative, *gated, *fixed, *vacancy)}


def build_targets(parent, states, prices, rule):
    out = {}
    for day, raw in parent.items():
        row = out[day] = {**raw, BTC: 0.}
        state = states[day]
        if state not in RISK_ON or not any(raw.values()):
            continue
        if rule.scope != 'all' and (state == 'normal') != (rule.scope == 'normal'):
            continue
        today = dt.date.fromisoformat(day)
        if rule.trend:
            history = [prices[BTC].get((today - dt.timedelta(days=i)).isoformat()) for i in range(rule.trend)]
            if None in history or history[0] <= fmean(history):
                continue
        if rule.mode == 'vacancy':
            if max(raw.values()) >= .7:
                row[BTC] = min(rule.share, max(raw.values()) - min(raw.values()), 3. - math.fsum(raw.values()))
            continue
        yesterday = (today - dt.timedelta(days=rule.days)).isoformat()
        for s in ALTS:
            if rule.mode == 'relative':
                if yesterday not in prices[s] or today.isoformat() not in prices[s]:
                    continue
                relative = (prices[s][day] / prices[s][yesterday]) / (prices[BTC][day] / prices[BTC][yesterday])
                if relative >= 1. - rule.weakness:
                    continue
            moved = raw[s] * rule.share
            row[s] -= moved
            row[BTC] += moved
    return out


def read_inputs():
    parent = jm7.load_active()
    source = jm7.SOURCE / 'protocol.json'
    target_file = jm7.jm7.SOURCE / 'targets.json'
    checked = {source: parent, target_file: parent}
    jm6_record = json.loads(jm7.jm6.REGISTRATION.read_bytes())
    state_file = jm7.jm6.INTEGRATED / 'states.json'
    checked[state_file] = jm6_record
    for path, record in checked.items():
        if sha(path) != record['evidence'][path.relative_to(jm7.ROOT).as_posix()]:
            raise ValueError(f'Frozen evidence changed: {path}')
    frozen = json.loads(source.read_bytes())
    targets = json.loads(target_file.read_bytes())[jm7.jm7.CASE]
    states = json.loads(state_file.read_bytes())['integrated']
    four, funding_hashes = jm7.prior.inputs.load_market()
    alt_hours, hourly_hashes, _ = jm7.hourly.inputs.load_markets(four)
    spot = jm7.prior.btc.SPOT
    if (hourly_hashes != frozen['hourly_input_sha256'] or funding_hashes != frozen['funding_input_sha256']
            or sha(spot) != frozen['btc_spot_sha256']):
        raise ValueError('Frozen JM7 market data changed')
    btc_hours, btc_four, btc_hashes = btc_inputs.load()
    anchors = jm7.hourly.daily_anchors(four)
    prices = {s: {d: row[s] for stamp, row in anchors['daily_mark_closes'].items()
                  for d in (book.original._date(stamp),)} for s in ALTS}
    prices[BTC] = {day.isoformat(): close for day, _, close in jm7.prior.btc.spot.bars(json.loads(spot.read_bytes()))}
    anchors_three = jm7.hourly.daily_anchors({**four, BTC: btc_four})
    opts = {k: parent[k] for k in ('fee', 'maintenance', 'drift')}
    opts.update(seed=parent['seed_usdt'], drop=parent['joint_hourly_drop'])
    evidence = {p.relative_to(jm7.ROOT).as_posix(): sha(p) for p in (*checked, jm7.ACTIVE, jm7.REGISTRATION,
                                                               jm7.jm6.REGISTRATION, spot)}
    return parent, targets, states, prices, {**alt_hours, BTC: btc_hours}, opts, anchors, anchors_three, evidence, btc_hashes


def stats(account, start, stop):
    measured = jm7.three.shared.account_stats(account, start, stop)
    if account['status'] == 'complete' and len(account['ledger']) != 1 + (stop - start) // book.original.DAY:
        raise ValueError('Replay dropped daily account marks')
    return measured


def play(markets, parent, plan, slip, opts, start, stop, engine):
    account, trace = engine(markets, plan, slip, parent_targets=parent, **opts)
    measured = stats(account, start, stop)
    measured['btc_fills'] = sum(f['symbol'] == BTC for f in account['fills'])
    measured['btc_funding_paid'] = account['funding_by_symbol'][BTC]
    return measured, account, trace


def verify_baseline(rows, parent, original, window, cost, slip, opts, start, stop, two, three):
    reference = jm7.SOURCE / f'{window}_{cost}_{jm7.CASE}.json'
    digest = original['evidence'][reference.relative_to(jm7.ROOT).as_posix()]
    control, trace = jm7.intraday.make_replay(jm7.RULE)({s: rows[s] for s in ALTS}, parent, slip, **opts, **two)
    payload = canonical(control)
    if sha(reference) != digest or payload != reference.read_bytes():
        raise ValueError(f'Frozen JM7 ledger did not reproduce: {window}/{cost}')
    zero = {d: {**raw, BTC: 0.} for d, raw in parent.items()}
    control_three, trace_three = book.make_replay()(rows, zero, slip, parent_targets=parent, **opts, **three)
    if any(r['positions'].pop(BTC) or r['leverage'].pop(BTC) for r in control_three['ledger']):
        raise ValueError('The zero-weight control held BTC')
    if (control_three['funding_by_symbol'].pop(BTC) or canonical(control_three) != payload or trace != trace_three
            or stats(control, start, stop) != original['metrics'][window][cost]):
        raise ValueError(f'Three-leg account changed the frozen JM7 control: {window}/{cost}')
    return control


def screen(rows, parent, plans, costs, opts, start, stop):
    engine = book.make_replay()
    return {name: play(rows, parent, plan, costs, opts, start, stop, engine)[0]
            for name, plan in plans.items()}


def episodes(plan, days):
    groups = []
    previous = None
    for day in days[:-1]:
        active = plan[day][BTC] > 0.
        if active:
            if not previous:
                groups.append([])
            groups[-1].append(day)
        previous = active
    return groups


def largest_stage(control, variant, stays):
    relative = {a['date']: math.log(d['nav'] / c['nav']) - math.log(b['nav'] / a['nav'])
                for a, b, c, d in zip(control, control[1:], variant, variant[1:])}
    return max(stays, key=lambda group: math.fsum(relative[d] for d in group))


def run(folder, *, cases=None, build=build_targets, extra_evidence=None, extra_code=()):
    original, parent, states, prices, hourly, opts, two, three, evidence, btc_hashes = read_inputs()
    cases = cases or grid()
    evidence.update(extra_evidence or {})
    windows = {w: tuple(map(jm7.jm6.bollinger.to_stamp, dates)) for w, dates in original['windows'].items()}
    costs = original['slippage']
    rows = {w: {s: [row for row in bars if start <= row[0] < stop] for s, bars in hourly.items()}
            for w, (start, stop) in windows.items()}
    protocol = dict(id='jm7-btc', baseline=BASE, windows=original['windows'], slippage=costs, **opts,
                    data_visibility='All windows are previously seen. Completed 20:00 UTC bars for daily decisions.',
                    execution='Shared linear USDT account; UTC 20:00 daily orders and unchanged hour guards; opening funding on prior inventory.',
                    selection='Require full gains >= 0.10 and core gains > 0 at each cost. Rank by minimum core gain; prefer finalists with positive gains in both later windows.',
                    candidate_parameters=cases_to_dict(cases), source_sha256=evidence, btc_input_sha256=btc_hashes,
                    code_sha256={p.name: sha(p) for p in map(Path, (__file__, book.__file__, btc_inputs.__file__,
                                 book.original.__file__, jm7.hourly_risk.__file__, jm7.intraday.__file__, jm7.__file__, *extra_code))})
    folder.mkdir(parents=True, exist_ok=False)
    save = lambda filename, data: atomic_write(folder / filename, canonical(data))
    save('protocol.json', protocol)
    plans = {n: build(parent, states, prices, rule) for n, rule in cases.items()}
    for plan in plans.values():
        for day, row in plan.items():
            if (min(row.values()) < 0 or math.fsum(row.values()) > 3. + 1e-12
                    or (states[day] == 'cooldown' and any(row.values()))):
                raise ValueError(f'BTC budget breached at {day}')
    controls, evaluation = {}, {}
    engine = book.make_replay()
    trade_opts = {**opts, **three}

    for w, interval in windows.items():
        controls[w], evaluation[w] = {}, {}
        for c, slip in costs.items():
            controls[w][c] = verify_baseline(rows[w], parent, original, w, c, slip, opts, *interval, two, three)
            evaluation[w][c] = {BASE: original['metrics'][w][c]}
    print('Frozen JM7 reproduced in all 8 runs, including the zero-BTC control.', flush=True)
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = {(w, c): pool.submit(screen, rows[w], parent, plans, slip, trade_opts, *windows[w])
                for w in ('full', CORE) for c, slip in costs.items()}
        for (w, c), result in jobs.items():
            evaluation[w][c].update(result.result())
            print(f'{w}/{c} screened {len(plans)} configurations', flush=True)

    def delta(window, cost, name):
        all_ = evaluation[window][cost]
        candidate = all_[name].get('metrics')
        return candidate['calmar'] - all_[BASE]['metrics']['calmar'] if candidate else -math.inf

    def floor(window, name):
        return min(delta(window, c, name) for c in costs)

    order = sorted(cases, key=lambda n: (floor('full', n) >= jm7.jm7.MIN_GAIN, floor(CORE, n), floor('full', n)),
                   reverse=True)
    eligible = [n for n in order if floor('full', n) >= jm7.jm7.MIN_GAIN and floor(CORE, n) > 0.]
    finalists = (eligible or order)[:8]
    for w in ('since2024', 'since2025'):
        for c, slip in costs.items():
            evaluation[w][c].update(screen(rows[w], parent, {n: plans[n] for n in finalists}, slip,
                                              trade_opts, *windows[w]))
    robust = [n for n in finalists if n in eligible and min(floor('since2024', n), floor('since2025', n)) > 0.]
    selected = (robust or finalists)[0]
    rule, plan = cases[selected], plans[selected]
    print(f'Selected {selected}', flush=True)
    cutoff = original['windows'][CORE][0][:10]
    truncate = lambda data: {d: value for d, value in data.items() if d < cutoff}
    if build(truncate(parent), states, {s: truncate(p) for s, p in prices.items()}, rule) != truncate(plan):
        raise ValueError('Future prices changed the BTC targets')
    save('targets.json', plan)
    nearby = [name for name, case in cases.items() if sum(a != b for a, b in zip(case, rule)) == 1]
    gains = {w: {c: delta(w, c, selected) for c in costs} for w in windows}
    neighbors = {n: {c: delta('full', c, n) for c in costs} for n in nearby if math.isfinite(floor('full', n))}
    audits = {}
    for c, slip in costs.items():
        for w, interval in windows.items():
            measured, account, trace = play(rows[w], parent, plan, slip, trade_opts, *interval, engine)
            if measured != evaluation[w][c][selected]:
                raise ValueError(f'Selected ledger failed repeat: {w}/{c}')
            save(f'{w}_{c}_selected.json', dict(account=account, risk=trace))
            if w != 'full':
                continue
            start, stop = interval
            cut = windows[CORE][0]
            prefix_rows = {s: [r for r in bars if r[0] < cut] for s, bars in rows[w].items()}
            _, prefix, prefix_risk = play(prefix_rows, parent, plan, slip, trade_opts, start, cut, engine)
            if (prefix['fills'] != [f for f in account['fills'] if f['timestamp'] < cut]
                    or prefix['ledger'] != [r for r in account['ledger'] if r['date'] <= cutoff]
                    or prefix_risk['alerts'] != [r for r in trace['alerts'] if r['execution_timestamp'] < cut]):
                raise ValueError(f'Truncated market changed prior account history: {c}')
            stays = episodes(plan, [r['date'] for r in account['ledger']])
            largest = largest_stage(controls[w][c]['ledger'], account['ledger'], stays)
            removed = {d: {**parent[d], BTC: 0.} if d in largest else raw for d, raw in plan.items()}
            cash_only = {d: {**raw, BTC: 0.} for d, raw in plan.items()}
            ablated, ablated_book, _ = play(rows[w], parent, removed, slip, trade_opts, start, stop, engine)
            cash_metrics, _, _ = play(rows[w], parent, cash_only, slip, trade_opts, start, stop, engine)
            audits[c] = dict(target_days=sum(map(len, stays)), target_episodes=len(stays), restored_dates=largest,
                             restored=ablated, same_alt_targets_without_btc=cash_metrics)
            save(f'full_{c}_restored.json', ablated_book)
    result = dict(selected=selected, parameters=rule._asdict(), finalists=finalists, eligible=eligible, evaluation=evaluation,
                  gains=gains, neighbors=neighbors, audits=audits, independent_validation='pending',
                  evidence_sha256={p.name: sha(p) for p in folder.glob('*.json')})
    save('results.json', result)
    print(folder, gains, flush=True)


def cases_to_dict(cases):
    return {name: rule._asdict() for name, rule in cases.items()}


if __name__ == '__main__':
    folder = ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    try:
        run(folder)
    except Exception as error:
        if folder.is_dir():
            atomic_write(folder / 'failed_run.json', canonical(dict(error=repr(error))))
        raise
