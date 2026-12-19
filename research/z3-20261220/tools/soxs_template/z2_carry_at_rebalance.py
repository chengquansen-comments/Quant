"""Migrate after the first ordinary Z1 rebalance once Z2 has valid inputs."""

from pathlib import Path
from math import isclose

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_full_exposure as full
from .backtest_catalog import catalog_lock, read_json
from .outer_research_study import save

ID = 'z2-carry-after-rebalance'
VERSION = '0.1.0'
CARRY = f'{ID}@{VERSION}'
COSTED = f'{ID}-migration-cost@{VERSION}'
F = full.fallback
Z1 = full.Z1
RUN = full.RUN.parent / f'{ID}_20261205'


def run():
    F.z2_v11.frozen_evidence()
    z1 = F.z1
    evidence = full.RUN / 'results.json'
    published = read_json(evidence)
    z1.verify_hashes({z1.MARKS: F.z2.MARK_SHA, z1.REGISTRATION: F.z2.PARENT_SHA,
                      full.RUN / 'protocol.json': published['protocol_sha256'],
                      **{full.RUN / name: sha for name, sha in published['artifacts_sha256'].items()}})
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=Z1, alternatives=[CARRY, COSTED],
                    windows={key: F.WINDOWS[key] for key in ('since2022', 'since2024')},
                    parameters=dict(ready=F.SWITCH, crypto_version=full.FULL, crypto_scale=1.0,
                                    outer=read_json(z1.REGISTRATION)['parameters']['allocation']),
                    execution='Z2 加密行情预热完成后，等待 Z1 第一次按原规则实际调拨。再等一个纽约共同收盘，承接原两侧权益，从随后收益起切换加密。半导体账本连续。',
                    data_visibility=dict(native_v7_from=F.NATIVE, paired_sha256=F.z2.MARK_SHA,
                                         earlier_study_sha256=z1.digest(evidence), code_sha256=z1.digest(Path(__file__))),
                    capital=z1.SEED, costs=dict(outer=z1.FEES, one_off='另算一档旧名义全平加新名义全开，费率同外层，扣在加密账本。'),
                    scoring='记录触发、实际调拨、接管日期、接管时资本份额、前缀一致性及双成本组合绩效。历史接管，切换点按预设规则取。')
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        if (RUN / 'protocol.json').exists():
            jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        else:
            save(RUN, 'protocol.json', protocol)
        sealed = read_json(z1.MARKS)
        days = sorted(sealed['closes'])
        metrics, ledgers = {}, {}
        for cost, replayed, _ in full.replay_crypto(sealed['closes']):
            old, semiconductor = sealed['jm8'][cost], sealed['v7'][cost]
            new = replayed[full.FULL]
            fee = z1.FEES[cost]
            metrics[cost], ledgers[cost] = {}, {}
            for window, (start, end) in protocol['windows'].items():
                dates = [day for day in days if start <= day <= end]
                baseline, baseline_stats = F.evaluate(days, start, end, old, semiconductor, fee)
                actual, signal, *_ = next(trade for trade in baseline['trades'] if trade[0] >= F.SWITCH)
                split = dates.index(actual) + 1
                seam = dates[split]
                ratio = old[seam][0] / new[seam][0]
                penalty = fee * (old[seam][1] + new[seam][1])
                frozen = published['metrics'][cost][window][Z1]
                assert all(isclose(baseline_stats[k], frozen[k], rel_tol=1e-12) for k in full.METRICS)
                assert not any(trade[0] == seam for trade in baseline['trades'])
                results = {Z1: baseline_stats}
                paths = {Z1: baseline}
                for label, charge in ((CARRY, 0.0), (COSTED, penalty)):
                    crypto = {day: old[day] if day <= seam else (new[day][0] * ratio * (1 - charge), new[day][1])
                              for day in days}
                    sim, stats = F.evaluate(days, start, end, crypto, semiconductor, fee)
                    assert np.allclose(sim['leg'][:split + 1], baseline['leg'][:split + 1], rtol=1e-12, atol=1e-10)
                    paths[label], results[label] = sim, stats
                for label, sim in paths.items():
                    results[label]['post_switch'] = F.engine.nav_stats(sim['nav'][split:], dates[split:])
                metrics[cost][window] = dict(signal=signal, allocation_date=actual, cutover=seam,
                                             crypto_weight=float(baseline['leg'][split, 0] / baseline['nav'][split]),
                                             migration_charge_crypto=penalty, variants=results)
                ledgers[cost][window] = {label: [dict(date=d, equity=float(nav), crypto_equity=float(leg[0]),
                                                    semiconductor_equity=float(leg[1]))
                                               for d, nav, leg in zip(dates, sim['nav'], sim['leg'], strict=True)]
                                         for label, sim in paths.items()}
            print(f'{cost} 正常归位后接管账本已核对', flush=True)
        save(RUN, 'ledger.json', ledgers)
        report = ['# Z1 正常归位后接管 Z2 全额研究版', '',
                  f'基准 {Z1}，候选 {CARRY}，附一次额外换仓费用压力 {COSTED}。先等既有调拨，下一共同收盘只接管加密策略。',
                  f'从 2022 或 2024 连续复利，切换日的资本份额承接原账本。V7 在 {F.NATIVE} 以前使用冻结代理。', '',
                  '| 成本 | 起算 | 原出资归位日 | 接管日 | 加密份额 | 版本 | 接管后累计 | 全窗年化 | 全窗最大回撤 |',
                  '|---|---|---|---|---:|---|---:|---:|---:|']
        for cost, windows in metrics.items():
            for window, outcome in windows.items():
                for label, stats in outcome['variants'].items():
                    report.append(f"| {cost} | {window} | {outcome['allocation_date']} | {outcome['cutover']} | "
                                  f"{outcome['crypto_weight']:.2%} | {label} | {stats['post_switch']['total']:.2%} | "
                                  f"{stats['cagr']:.2%} | {stats['drawdown']:.2%} |")
        atomic_write(RUN / 'report.md', ('\n'.join(report) + '\n').encode())
        save(RUN, 'results.json', dict(strategy_id=ID, strategy_version=VERSION, metrics=metrics,
                                      protocol_sha256=z1.digest(RUN / 'protocol.json'),
                                      artifacts_sha256={n: z1.digest(RUN / n) for n in ('report.md', 'ledger.json')}))


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        save(RUN, 'failed_run.json', dict(error=repr(error)))
        raise
