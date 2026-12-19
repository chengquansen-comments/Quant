"""Profile distinct underwater episodes in the frozen continuous Z2 ledger."""

from datetime import date
from hashlib import sha256
from math import fsum, isclose, sqrt
from pathlib import Path
from statistics import median

from tools.data_center.storage import atomic_write, canonical

from .backtest_catalog import ROOT, catalog_lock, read_json

ID, VERSION = 'z2-two-phase-drawdown', '0.1.0'
SOURCE = ROOT / 'z2-two-phase-defense_20261205'
RUN = ROOT / f'{ID}_20261205'
LEVELS = (.05, .10, .15, .20)
MATERIAL = .10


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def profile(rows, seam):
    days = [date.fromisoformat(r['date']) for r in rows]
    values = [r['equity'] for r in rows]
    assert all(a < b for a, b in zip(days, days[1:])) and min(values) > 0
    peak, trough = 0, None
    depths, episodes = [], []

    def record(end, recovered):
        episodes.append(dict(peak=days[peak].isoformat(), trough=days[trough].isoformat(),
                             recovered=days[end].isoformat() if recovered else None,
                             observed_until=days[end].isoformat(), depth=depths[trough],
                             peak_to_end_days=(days[end] - days[peak]).days,
                             trough_to_end_days=(days[end] - days[trough]).days,
                             underwater_closes=end - peak - int(recovered)))

    for i, value in enumerate(values):
        if value >= values[peak]:
            if trough is not None:
                record(i, True)
            peak, trough = i, None
            depths.append(0.)
        else:
            depth = 1 - value / values[peak]
            depths.append(depth)
            if trough is None or depth > depths[trough]:
                trough = i
    if trough is not None:
        record(len(values) - 1, False)
    material = [r for r in episodes if r['depth'] + 1e-12 >= MATERIAL]
    completed = [r for r in material if r['recovered']]
    years = (days[-1] - days[0]).days / 365.25
    return dict(max_drawdown=max(depths), episodes=episodes,
                counts={str(p): sum(r['depth'] + 1e-12 >= p for r in episodes) for p in LEVELS},
                material_per_year=len(material) / years,
                material_before_seam=sum(r['peak'] < seam for r in material),
                material_after_seam=sum(r['peak'] >= seam for r in material),
                underwater_share=sum(x > 0 for x in depths) / len(depths),
                closes_at_10=sum(x + 1e-12 >= MATERIAL for x in depths),
                ulcer_index=sqrt(fsum(x*x for x in depths) / len(depths)),
                median_full_recovery_10_days=median(r['peak_to_end_days'] for r in completed) if completed else None,
                median_trough_recovery_10_days=median(r['trough_to_end_days'] for r in completed) if completed else None,
                longest_underwater_days=max((r['peak_to_end_days'] for r in episodes), default=0),
                longest_material=max(material, key=lambda r: r['peak_to_end_days'], default=None),
                open_episode=episodes[-1] if episodes and not episodes[-1]['recovered'] else None)


def verify_profile():
    rows = [dict(date=f'2026-01-{i:02}', equity=x) for i, x in enumerate((100, 90, 95, 88, 100, 105, 99, 100), 1)]
    out = profile(rows, '2026-01-05')
    assert len(out['episodes']) == 2 and out['counts'] == {'0.05': 2, '0.1': 1, '0.15': 0, '0.2': 0}
    assert out['episodes'][0]['recovered'] == '2026-01-05' and out['open_episode']['recovered'] is None
    assert out['underwater_share'] == 5/8 and out['median_trough_recovery_10_days'] == 1


def report(stats, labels):
    lines = ['# Z2 连续组合的回撤次数和恢复时间', '', f'研究 `{ID}@{VERSION}`。'
             '使用已封存的 2022-01-03 至 2026-11-18 纽约共同收盘组合净值。回撤从最近前高开始，到净值收复该前高结束。'
             '同一回撤中反复跌破阈值只算一次，未恢复的回撤计入频次并单列。门槛逐级包含。', '',
             '| 版本 | ≥5% 次 | ≥10% 次 | ≥15% 次 | ≥20% 次 | ≥10% 年均次数 | 水下盘占比 | ≥10% 收盘数 | Ulcer Index | ≥10% 回本中位天数 | 最长水下天数 |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for label in labels:
        ms = [stats[c][label] for c in ('main', 'stress')]
        pair = lambda fn: '／'.join(fn(x) for x in ms)
        fmt_days = lambda x: f'{x:g}' if x is not None else '—'
        cells = [pair(lambda x: str(x['counts'][str(p)])) for p in LEVELS]
        cells += [pair(fn) for fn in (lambda x:f"{x['material_per_year']:.2f}", lambda x:f"{x['underwater_share']:.1%}",
                                      lambda x:str(x['closes_at_10']), lambda x:f"{x['ulcer_index']:.2%}",
                                      lambda x:fmt_days(x['median_full_recovery_10_days']),
                                      lambda x:fmt_days(x['longest_underwater_days']))]
        lines.append(f'| `{label}` | ' + ' | '.join(cells) + ' |')
    lines += ['', '各值为主成本／压力成本。回本时间从前高算至收复，以自然日计，未回本段只计入最长已观察时间。'
              'Ulcer Index 用整窗内逐收盘相对当时前高的回撤均方根。', '', '## 期末仍在水下的回撤', '',
              '| 成本 | 版本 | 前高日 | 最深回撤 | 已持续自然日 |', '|---|---|---|---:|---:|']
    for c, models in stats.items():
        for label, m in models.items():
            open_episode = m['open_episode']
            if open_episode:
                lines.append(f"| {c} | `{label}` | {open_episode['peak']} | {open_episode['depth']:.2%} | {open_episode['peak_to_end_days']} |")
    atomic_write(RUN / 'report.md', ('\n'.join(lines) + '\n').encode())


def run():
    verify_profile()
    base = read_json(SOURCE / 'results.json')
    methods = read_json(SOURCE / 'protocol.json')
    binding = SOURCE.parent.with_name('backtest_catalog') / SOURCE.name / 'backtest_record.json'
    origins = {'protocol.json': base['protocol_sha256'], **base['artifacts_sha256']}
    assert read_json(binding)['fingerprint_sources']['协议 · protocol.json'] == origins['protocol.json']
    assert all(digest(SOURCE / n) == h for n, h in origins.items())
    labels = methods['variants']
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=methods['baseline'], variants=labels,
                    windows=methods['windows']['outer'], costs=methods['costs'], capital=methods['capital'],
                    parameters=dict(thresholds=LEVELS, material=MATERIAL, cutover=methods['windows']['cutover']),
                    data_visibility=dict(source=SOURCE.name, evidence_sha256=origins,
                                         results_sha256=digest(SOURCE / 'results.json'), binding_sha256=digest(binding),
                                         code_sha256=digest(Path(__file__))),
                    execution='封存的连续组合纽约共同收盘净值。',
                    scoring='净值前高到收复前高为独立段。分档次数、年均、水下比例、超过阈值收盘数、Ulcer Index、恢复与未恢复段。')
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        atomic_write(RUN / 'protocol.json', canonical(protocol))
        l = read_json(SOURCE / 'ledger.json')
        stats = {c: {n: profile(v['common_closes'], protocol['parameters']['cutover']) for n,v in models.items()}
                 for c,models in l['costs'].items()}
        for c, models in stats.items():
            for n, m in models.items():
                assert isclose(m['max_drawdown'], base['metrics'][c][n]['whole']['drawdown'], abs_tol=1e-12)
        report(stats, labels)
        atomic_write(RUN / 'results.json', canonical(dict(strategy_id=ID, strategy_version=VERSION, metrics=stats,
                            protocol_sha256=digest(RUN / 'protocol.json'), artifacts_sha256={'report.md':digest(RUN / 'report.md')})))
    print(RUN / 'report.md')


if __name__ == '__main__':
    run()
