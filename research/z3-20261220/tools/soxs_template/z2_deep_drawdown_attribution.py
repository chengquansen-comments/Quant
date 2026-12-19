"""Attribute deep-water days to the shape of each frozen Z2 drawdown."""

from math import fsum, isclose
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical

from . import z2_two_phase_defense as phase, z2_two_phase_drawdown as dd
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-deep-drawdown-attribution', '0.1.0'
RUN = phase.RUN.parent / f'{ID}_20261205'
BASE = phase.BASE


def episodes(rows, crypto, semi, risk):
    dates = [row['date'] for row in rows]
    index = {day: i for i, day in enumerate(dates)}
    result = []
    for e in risk['episodes']:
        if e['depth'] + 1e-12 < .10:
            continue
        start, trough, end = (index[e[n]] for n in ('peak', 'trough', 'observed_until'))
        peak_equity = rows[start]['equity']
        deep = [i for i in range(start+1,end+1) if 1.-rows[i]['equity']/peak_equity + 1e-12 >= .10]

        def contributions(first, last):
            c = fsum(rows[i-1]['crypto_equity'] * (crypto[dates[i]] / crypto[dates[i-1]]-1.)
                     for i in range(first+1,last+1)) / peak_equity
            v = fsum(rows[i-1]['v7_equity'] * (semi[dates[i]][0] / semi[dates[i-1]][0]-1.)
                     for i in range(first+1,last+1)) / peak_equity
            net = (rows[last]['equity'] - rows[first]['equity']) / peak_equity
            return dict(crypto=c, v7=v, outer_cost=net-c-v, total=net)

        down = contributions(start,trough)
        up = contributions(trough,end)
        assert isclose(down['total'], -e['depth'], abs_tol=1e-12)
        assert down['outer_cost'] < 1e-10 and up['outer_cost'] < 1e-10
        result.append(dict(**e, deep_days=len(deep), deep_days_after_trough=sum(i > trough for i in deep),
                           peak_to_trough=down, trough_to_end=up, deep_dates=[dates[i] for i in deep]))
    assert sum(e['deep_days'] for e in result) == risk['closes_at_10']
    return sorted(result, key=lambda r:r['deep_days'], reverse=True)


def run():
    _, hashes = phase.evidence()
    for folder in (phase.RUN, dd.RUN):
        r = read_json(folder/'results.json')
        hashes.update({folder/'protocol.json':r['protocol_sha256'],folder/'results.json':dd.digest(folder/'results.json'),
                       **{folder/n:h for n,h in r['artifacts_sha256'].items()}})
    phase.Z1.verify_hashes(hashes)
    ledger = read_json(phase.RUN/'ledger.json')
    risk = read_json(dd.RUN/'results.json')['metrics']
    sealed = read_json(phase.Z1.MARKS)
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=BASE, windows=(phase.OUTER_START,phase.OUTER_END),
                    costs=phase.Z1.FEES, execution='冻结逐日组合市值，按前一共同收盘资本和当日子仓收益率归因。',
                    scoring='按完整前高和收复阶段计算 10% 深回撤收盘。分列最深日前后与子仓对高点权益的损益贡献。',
                    data_visibility=dict(evidence_class='已见历史', evidence_sha256={p.relative_to(phase.Z1.REPO).as_posix():h for p,h in hashes.items()},
                                         code_sha256=dd.digest(Path(__file__))))
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        atomic_write(RUN/'protocol.json', canonical(protocol))
        data = {}
        for cost, models in ledger['costs'].items():
            book = models[BASE]
            times = sealed['closes']
            valuation = {r['date']:book['nav'][(times[r['date']]-ledger['first_hour'])//ledger['hour']]
                         for r in book['common_closes']}
            data[cost] = episodes(book['common_closes'],valuation,sealed['v7'][cost],risk[cost][BASE])
        lines = ['# Z2 深回撤天数归因', '', '对同一连续组合净值，从前高至恢复或期末计量。两子仓贡献均以当段前高的总权益为分母。', '',
                 '| 成本 | 前高 | 谷底 | 恢复或截止 | 深回撤收盘 | 谷底后深回撤收盘 | 到谷底加密贡献 | 到谷底 V7 贡献 | 谷底后加密贡献 | 谷底后 V7 贡献 |',
                 '|---|---|---|---|---:|---:|---:|---:|---:|---:|']
        for c, rows in data.items():
            for row in rows:
                dn, up = row['peak_to_trough'],row['trough_to_end']
                lines.append(f"| {c} | {row['peak']} | {row['trough']} | {row['observed_until']} | {row['deep_days']} | "
                             f"{row['deep_days_after_trough']} | {dn['crypto']:+.2%} | {dn['v7']:+.2%} | {up['crypto']:+.2%} | {up['v7']:+.2%} |")
        atomic_write(RUN/'report.md', ('\n'.join(lines)+'\n').encode())
        atomic_write(RUN/'results.json', canonical(dict(strategy_id=ID, strategy_version=VERSION, episodes=data,
                    protocol_sha256=dd.digest(RUN/'protocol.json'),artifacts_sha256={'report.md':dd.digest(RUN/'report.md')})))
    print(RUN/'report.md',flush=True)


if __name__ == '__main__':
    run()
