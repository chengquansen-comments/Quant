"""Compare daily and hourly portfolio caps against the frozen JM7 replay."""
import datetime as dt
import hashlib
import itertools
import json
import math
from pathlib import Path
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7
from . import jm7_hourly_risk as hourly_risk
from .jm7 import CORE, COSTS, hourly, jm6, prior, three


ROOT = jm7.ROOT / 'jm7_full_drawdown'
BASE = 'jm7'
REFERENCE_SHA = 'a6d0a214f306e283ac4dd79dbdc9dec9ef9b6a1d821812830f1eba6505f34a4e'


class Case(NamedTuple):
    daily_cap: float | None = None
    hourly: hourly_risk.Rule | None = None


def cases():
    runs = {BASE: Case(), **{f'daily_{cap:g}': Case(daily_cap=cap) for cap in (1.7, 2., 2.2, 2.5)}}
    for loss, cap in itertools.product((.035, .045, .055, .07), (1., 1.4, 1.8)):
        runs[f'account_{loss * 100:g}_{cap:g}'] = Case(hourly=hourly_risk.Rule('account', loss, cap))
    for loss in (.03, .04):
        runs[f'joint_{loss * 100:g}_1.4'] = Case(hourly=hourly_risk.Rule('joint', loss, 1.4))
    return runs


def parameters(p):
    return dict(daily_cap=p.daily_cap, hourly=p.hourly._asdict() if p.hourly else None)


def run(folder):
    if prior.sha(jm7.REGISTRATION) != REFERENCE_SHA:
        raise ValueError('Frozen JM7 registration changed')
    register = json.loads(jm7.REGISTRATION.read_bytes())
    for n, h in register['evidence'].items():
        if prior.sha(jm7.ROOT / n) != h:
            raise ValueError(f'Frozen JM7 evidence changed: {n}')
    if any(prior.sha(Path(__file__).with_name(n)) != h for n, h in register['code_sha256'].items()):
        raise ValueError('Archived strategy implementation changed')
    protocol = json.loads((jm7.SOURCE / 'protocol.json').read_bytes())
    base = json.loads((jm7.SOURCE / 'targets.json').read_bytes())[jm7.CASE]
    four, funding = prior.inputs.load_market()
    markets, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen hourly evidence changed')
    grid = cases()
    intervals = {c: register['metrics']['full'][c]['metrics']['peak_trough'] for c in COSTS}
    protocol.update(jm7_registration_sha256=REFERENCE_SHA, fixed_intervals=intervals,
                    daily_cap_and_hourly_cases={n: parameters(p) for n, p in grid.items()},
                    rank='dual cost drawdown reduction first within positive core and full Calmar >.10',
                    followup_hourly_holds=[6,24], delay_test_hours=1, all_windows_seen=True,
                    code_sha256={**register['code_sha256'], Path(__file__).name: prior.sha(__file__),
                                 Path(hourly_risk.__file__).name: prior.sha(hourly_risk.__file__),
                                 Path(hourly.book.__file__).name: prior.sha(hourly.book.__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    kwargs = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                  drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))
    no_extra = hourly_risk.make_replay(None)
    factories = {}
    alerts = {}

    def replay(window, dates, batch, omit=()):
        start, stop = map(jm6.bollinger.to_stamp, dates)
        rows = {s: [r for r in bars if start <= r[0] < stop] for s, bars in markets.items()}
        output = {}
        for c, slip in protocol['slippage'].items():
            stats = output[c] = {}
            trace = alerts.setdefault(window, {}).setdefault(c, {})
            for n, cfg in batch.items():
                target = base if cfg.daily_cap is None else {
                    d: hourly_risk.cap_weights(line, cfg.daily_cap) for d, line in base.items()}
                if cfg.hourly:
                    key = (cfg.hourly, tuple(omit))
                    if key not in factories:
                        factories[key] = hourly_risk.make_replay(*key)
                    engine = factories[key]
                else:
                    engine = no_extra
                account, diagnostic = engine(rows, target, slip, **kwargs)
                data = canonical(account)
                if n == BASE and data != (jm7.SOURCE / f'{window}_{c}_{jm7.CASE}.json').read_bytes():
                    raise ValueError(f'JM7 hourly replay changed: {window}/{c}')
                meta = stats[n] = three.shared.account_stats(account, start, stop)
                cuts = [x for x in diagnostic['alerts'] if 'research_hour_cut' in x['reasons']]
                trace[n] = cuts
                meta['executed_new_hours'] = sum(x['fills'] > 0 for x in cuts)
                left, right = intervals[c]
                if window in ('full', 'audit') and account['ledger'][-1]['date'] >= right:
                    meta['fixed_interval'] = jm6.jm5.jm4.drawdown.fixed_interval(account['ledger'], left, right)
                atomic_write(folder / f'{window}_{c}_{n}.json', data)
        return output

    evaluation = {w: replay(w, protocol['windows'][w], grid) for w in ('full', CORE)}

    def score(n):
        if not all('metrics' in evaluation[w][c][n] for w in ('full', CORE) for c in COSTS):
            return -math.inf, -math.inf, -math.inf
        full, core = evaluation['full'], evaluation[CORE]
        dd = min(full[c][BASE]['metrics']['drawdown'] - full[c][n]['metrics']['drawdown'] for c in COSTS)
        full_delta = min(three.calmar(full, n, c) - three.calmar(full, BASE, c) for c in COSTS)
        core_delta = min(three.calmar(core, n, c) - three.calmar(core, BASE, c) for c in COSTS)
        return dd, full_delta, core_delta

    def rank(values):
        qualified = [n for n in values if score(n)[0] > 1e-10 and score(n)[1] >= .1 and score(n)[2] >= 0]
        return max(qualified, key=score) if qualified else None, qualified

    candidates = [n for n, p in grid.items() if p.hourly and score(n)[0] > 1e-10]
    leaders = list(dict.fromkeys([max(candidates, key=score), max(candidates, key=lambda n: score(n)[1])])) if candidates else []
    extra = {}
    for n in leaders:
        p = grid[n].hourly
        for h in (6, 24):
            extra[f'{n}_hold{h}'] = Case(hourly=p._replace(hold=h))
    if leaders:
        extra['daily2.5_plus_hour'] = Case(2.5, grid[leaders[0]].hourly)
    for w, result in evaluation.items():
        for c, rows in replay(w, protocol['windows'][w], extra).items():
            result[c].update(rows)
    grid.update(extra)
    balanced, qualified = rank(grid)
    safer = max(grid, key=score)
    better_calmar = max(grid, key=lambda n: score(n)[1] if score(n)[0] > 1e-10 else -math.inf)
    lead = balanced or safer
    delayed = {}
    audit = {}
    if grid[lead].hourly:
        delay_case = grid[lead]._replace(hourly=grid[lead].hourly._replace(delay=1))
        for w, result in evaluation.items():
            for c, rows in replay(w, protocol['windows'][w], {'delay1': delay_case}).items():
                result[c].update(rows)
        delayed['delay1'] = delay_case
        start, end = (dt.date.fromisoformat(d) for d in intervals['main'])
        omit = [(start + dt.timedelta(days=i)).isoformat() for i in range((end - start).days)]
        audit = replay('audit', protocol['windows']['full'], {'omit_original_peak_trough': grid[lead]}, omit)
    grid.update(delayed)
    related = {n: grid[n] for n in dict.fromkeys([BASE, lead, safer, better_calmar, *delayed])}
    for w in ('since2024', 'since2025'):
        evaluation[w] = replay(w, protocol['windows'][w], related)
    results = dict(best=lead, best_drawdown=safer, best_calmar=better_calmar, qualified=qualified,
                   settings={n: parameters(p) for n, p in grid.items()}, evaluation=evaluation, audit=audit,
                   evidence_sha256={p.name: prior.sha(p) for p in folder.glob('*.json')})
    atomic_write(folder / 'hourly_alerts.json', canonical(alerts))
    results['evidence_sha256']['hourly_alerts.json'] = prior.sha(folder / 'hourly_alerts.json')
    atomic_write(folder / 'results.json', canonical(results))
    lines = ['# JM7 全期回撤与小时保护', '', f'首选 {lead}，最低回撤 {safer}，风险改善中 Calmar 最高 {better_calmar}。',
             '所有窗口均为已见历史。', '', '| 方案 | 全期 Calmar 主／压力 | 全期回撤 主／压力 | 2022 年起 Calmar 主／压力 | 原峰谷段回撤 主／压力 |',
             '|---|---:|---:|---:|---:|']
    for n in (BASE, *sorted((n for n in grid if n != BASE), key=score, reverse=True)):
        fields = [n]
        for w, section, metric, fmt in (('full','metrics','calmar','.3f'), ('full','metrics','drawdown','.2%'),
                                        (CORE,'metrics','calmar','.3f'), ('full','fixed_interval','drawdown','.2%')):
            rows = [evaluation[w][c][n].get(section, {}) for c in COSTS]
            fields.append('／'.join(format(row[metric], fmt) if metric in row else '触线' for row in rows))
        lines.append('| ' + ' | '.join(fields) + ' |')
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
