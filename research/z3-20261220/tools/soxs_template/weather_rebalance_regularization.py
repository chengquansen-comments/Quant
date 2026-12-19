"""Rank the archived weather allocation candidates with a simple complexity penalty."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_v2_global_band_study as bands, weather_v2_global_calendar_study as calendars
from .current_independent_monitor import load_active, load_record, v3
from .outer_research_study import save, sha
from .weather_v2_cash_rebalance_study import V3


v2, study = bands.v2, bands.global_study
ROOT = v2.three.ROOT / 'research'
BAND = ROOT / 'weather_v2_global_band_20261108T073211_710011Z'
CALENDAR = ROOT / 'weather_v2_global_calendar_20261108T074147_507630Z'
LAMBDAS = (0., .02, .05)
DEFAULT = '0.02'
WINDOW = ('2017-01-03', '2026-11-05')
COSTS = tuple(v2.base.SCENARIOS)


def score(delta, complexity, base, strength):
    return delta - strength * (complexity - base)


def main():
    assert math.isclose(score(.03, 3., 2., .02), .01)
    assert math.isclose(score(.03, 1., 2., .02), .05)
    old, _, old_path = load_active(v3.PREVIOUS)
    new, _, new_path = load_record(v2.REGISTRY, V3)
    years = (dt.date.fromisoformat(WINDOW[1]) - dt.date.fromisoformat(WINDOW[0])).days / 365.25
    candidates = {}
    for key, name, record in (('v2', '原 V2 75/25', old), ('v3', 'V3 60/40', new)):
        assert (record['from_date'], record['through_date']) == WINDOW
        assert set(record['scenarios']) == set(COSTS)
        book = v2.three.read(record['ledger'])
        metrics = {s: record['scenarios'][s]['full'] for s in COSTS}
        candidates[key] = dict(label=name, stages=2, days=len(study.rebalance_dates(book)), metrics=metrics)

    sources = [old_path, new_path, Path(old['ledger']), Path(new['ledger'])]
    for folder, choices in ((BAND, {str(n): f'整体 {n} 点' for n in bands.BANDS}),
                            (CALENDAR, {k: calendars.LABELS[k] for k in ('daily', 'weekly', 'biweekly', 'monthly')})):
        protocol, results, entries = (folder / name for name in ('protocol.json', 'results.json', 'entry_dates.json'))
        sources.extend((protocol, results, entries))
        spec, rows, starts = map(v2.three.read, (protocol, results, entries))
        assert (spec['start'], spec['end']) == WINDOW and set(rows) == set(COSTS)
        assert all(rows[s]['v2']['metrics']['full'] == candidates['v2']['metrics'][s] for s in COSTS)
        assert rows['main']['v2']['days'] == candidates['v2']['days']
        candidates['v2']['disagreement'] = len(starts['v2']['different_dates'])
        for key, name in choices.items():
            metrics = {s: rows[s][key]['metrics']['full'] for s in COSTS}
            candidates[key] = dict(label=name, stages=1, days=rows['main'][key]['days'], metrics=metrics,
                                   disagreement=len(starts[key]['different_dates']))

    baseline = candidates['v2']
    base_complexity = baseline['stages'] + baseline['days'] / years / 10
    for row in candidates.values():
        assert all(math.isfinite(m['calmar']) and 0 < m['drawdown'] < 1 for m in row['metrics'].values())
        deltas = {s: m['calmar'] - baseline['metrics'][s]['calmar'] for s, m in row['metrics'].items()}
        worst = min(deltas, key=deltas.get)
        frequency = row['days'] / years
        complexity = row['stages'] + frequency / 10
        row.update(calmar_delta=deltas, worst_cost=worst, worst_delta=deltas[worst], frequency=frequency,
                   complexity=complexity, scores={f'{s:g}': score(deltas[worst], complexity, base_complexity, s) for s in LAMBDAS})
    assert all(s == 0 for s in baseline['scores'].values())
    ranks = {f'{strength:g}': sorted(candidates, key=lambda k: candidates[k]['scores'][f'{strength:g}'], reverse=True)
             for strength in LAMBDAS}

    folder = ROOT / ('weather_rebalance_regularization_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(window=WINDOW, costs=COSTS, strengths=LAMBDAS, default=float(DEFAULT),
        annual_days_per_stage=10, inputs={str(p): sha(p) for p in sources}, code=sha(__file__)))
    save(folder, 'results.json', dict(candidates=candidates, ranks=ranks))
    lines = ['# 半导体晴雨调资备选的研究正则评分', '',
             '基础分取候选相对原 V2 在四种成本下最差的 Calmar 差值。复杂度等于调资阶段数加年均调资日数除以 10。',
             '相对正则分等于基础分减去惩罚强度乘相对 V2 的复杂度差。默认强度 0.02，另列 0 与 0.05。', '',
             '|方案|最差 Calmar 差值|调资阶段|年均调资日|同日分歧|默认正则分|强正则分|',
             '|---|---:|---:|---:|---:|---:|---:|']
    for key in ranks[DEFAULT]:
        row = candidates[key]
        lines.append(f"|{row['label']}|{row['worst_delta']:+.4f}|{row['stages']}|{row['frequency']:.2f}|"
                     f"{row.get('disagreement', '—')}|{row['scores'][DEFAULT]:+.4f}|{row['scores']['0.05']:+.4f}|")
    lines += ['', '分数越高排序越靠前。原 V2 相对分恒为零。同日分歧取同一套四启用日的 965 个共同交易日。',
              '操作频率惩罚另于原账本已扣的交易摩擦计。排序基于已观察历史。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode())
    print('OUTPUT ' + str(folder), flush=True)


if __name__ == '__main__':
    main()
