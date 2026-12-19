"""Separate the supplemental hourly reduction from the daily rebalance."""
import datetime as dt
import hashlib
import json
from pathlib import Path
from types import FunctionType

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7_full_drawdown as study
from .jm7_full_drawdown import BASE, CORE, COSTS, hourly, hourly_risk, jm6, jm7, prior, three


SOURCE = study.ROOT / 'tail_20261127T112821_836078Z'
FOCUS = 'intraday_1.2'


class IntradayRisk(hourly_risk.Risk):
    def step(self, stamp, daily, previous_returns):
        if daily:
            if self.pending is not None and self.pending <= stamp:
                self.pending = None
            previous_returns = None
        return super().step(stamp, daily, previous_returns)


def make_replay(rule, omit=()):
    base = hourly_risk.make_replay
    builder = FunctionType(base.__code__, {**base.__globals__, 'Risk': IntradayRisk})
    return builder(rule, omit)


def run(folder):
    old = json.loads((SOURCE / 'results.json').read_bytes())
    if prior.sha(SOURCE / 'protocol.json') != old['evidence_sha256']['protocol.json']:
        raise ValueError('Archived tail specification changed')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    if prior.sha(jm7.REGISTRATION) != protocol['jm7_registration_sha256']:
        raise ValueError('Frozen JM7 changed')
    if any(prior.sha(Path(__file__).with_name(n)) != h for n, h in protocol['code_sha256'].items()):
        raise ValueError('Archived research implementation changed')
    parent = json.loads(jm7.REGISTRATION.read_bytes())
    target_file = jm7.SOURCE / 'targets.json'
    if prior.sha(target_file) != parent['evidence'][target_file.relative_to(jm7.ROOT).as_posix()]:
        raise ValueError('Archived JM7 targets changed')
    base = json.loads(target_file.read_bytes())[jm7.CASE]
    four, funding = prior.inputs.load_market()
    markets, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen hourly data changed')
    first = hourly_risk.Rule('joint', .055, 1.2, 6, 2.5)
    rules = {BASE: None, FOCUS: first, 'intraday_1.4': first._replace(cap=1.4),
             'intraday_delay1': first._replace(delay=1)}
    protocol.update(intraday_conditions={n: p._asdict() if p else None for n, p in rules.items()},
                    intraday_scope='no new supplemental order at the regular daily rebalance',
                    intraday_source=SOURCE.name, intraday_source_sha256=prior.sha(SOURCE / 'results.json'),
                    code_sha256={**protocol['code_sha256'], Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    kwargs = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                  drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))
    events = {}

    def replay(w, dates, batch, omitted=()):
        start, end = map(jm6.bollinger.to_stamp, dates)
        rows = {s: [r for r in points if start <= r[0] < end] for s, points in markets.items()}
        compiled = {n: make_replay(rule, omitted) for n, rule in batch.items()}
        result = {}
        for c, slip in protocol['slippage'].items():
            stats = result[c] = {}
            observed = events.setdefault(w, {}).setdefault(c,{})
            for n, fn in compiled.items():
                account, trace = fn(rows, base, slip, **kwargs)
                payload = canonical(account)
                filename = f'{w}_{c}_{n}.json'
                if n == BASE and hashlib.sha256(payload).hexdigest() != old['evidence_sha256'][filename]:
                    raise ValueError(f'Archived JM7 account differs: {filename}')
                stat = stats[n] = three.shared.account_stats(account, start, end)
                triggers = [x for x in trace['alerts'] if 'research_hour_cut' in x['reasons'] and x['fills'] > 0]
                observed[n] = [dict(at=dt.datetime.fromtimestamp(x['execution_timestamp']/1000, UTC).isoformat(),
                                    gross_before=x['before']['gross_leverage'], gross_after=x['after']['gross_leverage'],
                                    returns=x['returns']) for x in triggers]
                stat['executed_new_hours'] = len(triggers)
                atomic_write(folder / filename, payload)
        return result

    evaluation = {w: replay(w, dates, rules) for w, dates in protocol['windows'].items()}
    begin, end = (dt.date.fromisoformat(v) for v in protocol['fixed_intervals']['main'])
    omitted = [(begin + dt.timedelta(days=i)).isoformat() for i in range((end-begin).days)]
    audit = replay('audit', protocol['windows']['full'], {'omit_early': first}, omitted)
    gains = {w: {n: {c: three.calmar(rows, n, c) - three.calmar(rows, BASE, c) for c in COSTS} for n in rules}
             for w, rows in evaluation.items()}
    recovered = all(abs(three.calmar(audit, 'omit_early', c) - three.calmar(evaluation['full'], BASE, c)) < 1e-10 for c in COSTS)
    candidate = dict(id='jm7-intraday-tail-guard', status='RESEARCH_CANDIDATE', source_run=folder.name, profile=FOCUS,
                     parameters=first._asdict(), independent_validation='pending', new_order_at_daily_rebalance=False,
                     history_gain_after_original_episode_removed=not recovered)
    atomic_write(folder / 'candidate.json', canonical(candidate))
    atomic_write(folder / 'events.json', canonical(events))
    result = dict(evaluation=evaluation, gains=gains, audit=audit, omitted_dates=omitted,
                  evidence_sha256={p.name: prior.sha(p) for p in folder.glob('*.json')})
    atomic_write(folder / 'results.json', canonical(result))
    lines = ['# JM7 仅盘中新增小时保护', '', '所有回放属于已见历史。', '',
             '| 方案 | 全期回撤 主／压力 | 全期 Calmar 主／压力 | 2022 年起 Calmar 主／压力 | 新减仓小时 主／压力 |',
             '|---|---:|---:|---:|---:|']
    for n in rules:
        columns = [n]
        for w, k, fmt in (('full', 'drawdown', '.2%'), ('full', 'calmar', '.3f'), (CORE, 'calmar', '.3f')):
            columns.append('／'.join(format(evaluation[w][c][n]['metrics'][k], fmt) for c in COSTS))
        columns.append('／'.join(str(evaluation['full'][c][n]['executed_new_hours']) for c in COSTS))
        lines.append('| ' + ' | '.join(columns) + ' |')
    lines += ['', '移除原峰谷段的新小时保护后，组合全期 Calmar 为 ' +
              '／'.join(f'{three.calmar(audit, "omit_early", c):.3f}' for c in COSTS) + '。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(study.ROOT / ('intraday_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')))
