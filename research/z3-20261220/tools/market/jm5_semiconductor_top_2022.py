"""Tune the cash overlay on a 2022-onward account, with full-history comparisons."""
import datetime as dt
import hashlib
import itertools
import json
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm5_semiconductor_top as study
from .jm5_semiconductor_top import BASE, BTC, COSTS, anchors, bollinger, hourly, jm5, prior, three


ROOT = study.ROOT / 'core_2022'
SOURCE = study.ROOT / 'refine_20261127T074626_050038Z'
SOURCE_SHA = '51dce8341c080021ec60435767ee1e19a8bcaf884081b3253f339fb3ddba5048'
CORE, CORE_START = 'since2022', '2022-01-01 20:00'
SHORT, LONG = 'original_90', 'original_252'
ORIGINAL_NAMES = {SHORT: 'high90', LONG: 'drop8_vol1.5'}
WINDOWS = (90, 120, 150, 180, 210, 252, 300, 365)


def score(rows, name):
    if not all('metrics' in rows[c][name] for c in COSTS):
        return -math.inf, -math.inf
    return (
        min(three.calmar(rows, name, c) - three.calmar(rows, BASE, c) for c in COSTS),
        min(rows[c][BASE]['metrics']['drawdown'] - rows[c][name]['metrics']['drawdown'] for c in COSTS),
    )


def distinct_ranked(names, plans, scores):
    seen = set()
    winners = []
    for name in sorted(names, key=lambda n: (-scores[n][0], -scores[n][1], n)):
        if not math.isfinite(scores[name][0]):
            continue
        digest = hashlib.sha256(canonical({d: row for d, row in plans[name].items() if d >= CORE_START[:10]})).digest()
        if digest not in seen:
            winners.append(name)
            seen.add(digest)
    return winners


def run(folder):
    protocol, baseline_results = study.read_reference()
    if prior.sha(SOURCE / 'results.json') != SOURCE_SHA:
        raise ValueError('Frozen 90/252-day research changed')
    source = json.loads((SOURCE / 'results.json').read_bytes())
    for n in ('protocol.json', 'targets.json'):
        if prior.sha(SOURCE / n) != source['evidence_sha256'][n]:
            raise ValueError(f'Frozen prior research evidence differs: {n}')
    archive = json.loads((SOURCE / 'protocol.json').read_bytes())
    if any(prior.sha(Path(__file__).with_name(n)) != h for n, h in archive['code_sha256'].items()):
        raise ValueError('Frozen research implementation changed')
    if prior.sha(prior.btc.SPOT) != protocol['btc_spot_sha256']:
        raise ValueError('Frozen BTC tape changed')
    four, funding = prior.inputs.load_market()
    markets, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen permanent-market evidence changed')
    tape = list(anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    ohlcv = study.signal_inputs(tape, four)
    cache = {n: {s: study.features(rows, n) for s, rows in ohlcv.items()} for n in WINDOWS}
    base = json.loads((study.SOURCE / 'targets.json').read_bytes())[study.integrated.JOINT]
    regimes = json.loads((study.SOURCE / 'states.json').read_bytes())[study.integrated.JOINT]
    center = study.Case(**archive['refinement_cases'][ORIGINAL_NAMES[LONG]])
    cases = {n: study.Case(**archive['refinement_cases'][key]) for n, key in ORIGINAL_NAMES.items()}
    candidate_settings = {f'high{n}_max{h}': center._replace(high_days=n, max_days=h)
                          for n, h in itertools.product(WINDOWS, (10, 15, 20))}
    cases.update(candidate_settings)
    prior_plans = json.loads((SOURCE / 'targets.json').read_bytes())
    plans, warnings = {BASE: base}, {}

    def prepare(name, p):
        flags, signals = study.warnings(ohlcv[BTC], cache, p)
        plans[name], events = study.protect(base, regimes, cache[p.high_days], flags, p)
        warnings[name] = {d: signals[d] for d in events}

    for n, p in cases.items():
        prepare(n, p)
    if any(plans[n] != prior_plans[key] for n, key in ORIGINAL_NAMES.items()):
        raise ValueError('Frozen target path did not reproduce')
    full = protocol['windows']['full']
    end = full[1]
    protocol['windows'].update({CORE: [CORE_START, end], 'since2025': ['2025-01-01 20:00', end]})
    protocol.update(core=CORE, selection='maximum minimum dual-cost Calmar improvement in the independently initialized core',
                    early_data='warmup only for the core; no pre-2022 PnL used for ranking',
                    reference_run=SOURCE.name, reference_results_sha256=SOURCE_SHA, first_stage={n: p._asdict() for n, p in cases.items()},
                    finalist_limit=6, secondary_windows_seen=True, maximum_secondary_families=2,
                    code_sha256={**archive['code_sha256'], Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    replay_args = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                       drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))

    def replay(window, dates, batch, save=False):
        start, stop = map(bollinger.to_stamp, dates)
        trading = {s: [r for r in rows if start <= r[0] < stop] for s, rows in markets.items()}
        results = {}
        for c, slip in protocol['slippage'].items():
            stats = results[c] = {}
            for n, target in batch.items():
                account, _ = hourly.book.replay(trading, target, slip, **replay_args)
                stats[n] = three.shared.account_stats(account, start, stop)
                if save:
                    encoded = canonical(account)
                    if window in ('full', 'since2024'):
                        if n == BASE:
                            reference = study.SOURCE / f'{window}_{c}_{study.integrated.JOINT}.json'
                        elif n in ORIGINAL_NAMES:
                            reference = SOURCE / f'{window}_{c}_{ORIGINAL_NAMES[n]}.json'
                        else:
                            reference = None
                        if reference and encoded != reference.read_bytes():
                            raise ValueError(f'Historical account did not reproduce: {window}/{c}/{n}')
                    atomic_write(folder / f'{window}_{c}_{n}.json', encoded)
        return results

    core_dates = protocol['windows'][CORE]
    scores = replay(CORE, core_dates, plans)
    first_rank = distinct_ranked(cases, plans, {n: score(scores, n) for n in cases})
    starters = first_rank[:2]
    refinements = {}
    visited = set(cases.values())
    for name in starters:
        p = cases[name]
        neighbors = {f'{name}_dd{drop}_v{vol:g}': p._replace(drop=drop / 100, volume=vol)
                     for drop, vol in itertools.product((7, 8, 9), (1.3, 1.5, 1.7))}
        neighbors.update({f'{name}_span{span}': p._replace(span=span) for span in (5, 10)})
        neighbors.update({f'{name}_max{days}': p._replace(max_days=days) for days in (5, 25)})
        neighbors[f'{name}_ma10'] = p._replace(recovery_ma=10)
        for n, candidate in neighbors.items():
            if candidate not in visited:
                prepare(n, candidate)
                refinements[n] = candidate
                visited.add(candidate)
    cases.update(refinements)
    expanded = replay(CORE, core_dates, {n: plans[n] for n in refinements})
    for c in COSTS:
        scores[c].update(expanded[c])
    rank_values = {n: score(scores, n) for n in cases}
    ranked = distinct_ranked(cases, plans, rank_values)
    selected = ranked[0]
    finalists = list(dict.fromkeys([BASE, SHORT, LONG, selected, *ranked[:6]]))
    rank_document = {n: v for n, v in rank_values.items() if all(math.isfinite(x) for x in v)}
    atomic_write(folder / 'selection.json', canonical(dict(selected=selected, starters=starters, finalists=finalists,
                                                           scores=rank_document, cases={n: p._asdict() for n, p in cases.items()})))
    final_plans = {n: plans[n] for n in finalists}
    atomic_write(folder / 'targets.json', canonical(final_plans))
    atomic_write(folder / 'events.json', canonical({n: warnings[n] for n in finalists if n != BASE}))
    evaluation = {w: replay(w, dates, final_plans, True) for w, dates in protocol['windows'].items()}
    if any(evaluation[CORE][c][n] != scores[c][n] for c in COSTS for n in finalists):
        raise ValueError('The final core accounts do not match the ranking')

    ledgers = {n: {c: json.loads((folder / f'{CORE}_{c}_{n}.json').read_bytes()) for c in COSTS}
               for n in (BASE, SHORT, LONG, selected)}
    annual = {n: {str(y): {c: prior.measure(book[c]['ledger'], f'{y}-01-01', f'{y}-12-31') for c in COSTS}
                  for y in range(2022, 2027)} for n, book in ledgers.items()}
    core_base = {d: row for d, row in base.items() if d >= CORE_START[:10]}
    core_target = {d: plans[selected][d] for d in core_base}
    spans = (jm5.strongest_spans(core_base, core_target, ledgers[BASE], ledgers[selected]).values()
             if core_base != core_target else ())
    restored = {f'restore_{i}': d for i, d in enumerate(dict.fromkeys(spans), 1)}
    audit = replay('audit', core_dates, {n: {**plans[selected], **{d: base[d] for d in ds}}
                                         for n, ds in restored.items()}, True)
    parameters = cases[selected]._asdict()
    candidate = dict(id='jm5-top-core-2022', status='RESEARCH_CANDIDATE', source_run=folder.name, profile=selected,
                     score_window=CORE, parameters=parameters, holdout='pending',
                     parameter_sha256=hashlib.sha256(canonical(parameters)).hexdigest(),
                     historical_full_gate=score(evaluation['full'], selected)[0] >= .10)
    atomic_write(folder / 'candidate.json', canonical(candidate))
    result = dict(selected=selected, finalists=finalists, screening=scores, evaluation=evaluation,
                  annual=annual, audit=audit, restored=restored, core_events={n: sum(d >= CORE_START[:10] for d in warnings[n])
                                                                            for n in finalists if n != BASE},
                  evidence_sha256={p.name: prior.sha(p) for p in folder.glob('*.json')})
    atomic_write(folder / 'results.json', canonical(result))
    lines = ['# 以 2022 年起为主的清仓调参', '',
             f'核心首选 {selected}。核心、全期和各后段全部属于已见历史。', '',
             '| 方案 | 2022 年起年化 主／压力 | 2022 年起 Calmar 主／压力 | 2022 年起回撤 主／压力 | 全期 Calmar 主／压力 | 2025 年起 Calmar 主／压力 |',
             '|---|---:|---:|---:|---:|---:|']
    for n in finalists:
        fields = [n]
        for window, k, fmt in ((CORE, 'cagr', '.2%'), (CORE, 'calmar', '.3f'), (CORE, 'drawdown', '.2%'),
                               ('full', 'calmar', '.3f'), ('since2025', 'calmar', '.3f')):
            rows = [evaluation[window][c][n].get('metrics', {}) for c in COSTS]
            fields.append('／'.join(format(r[k], fmt) if k in r else '触线' for r in rows))
        lines.append('| ' + ' | '.join(fields) + ' |')
    lines += ['', '## 核心窗口恢复最大贡献段', '']
    for n, ds in restored.items():
        value = '／'.join(f'{three.calmar(audit, n, c):.3f}' for c in COSTS)
        lines.append(f'- {ds[0]} 至 {ds[-1]} 恢复母本后，核心 Calmar 为 {value}。')
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
