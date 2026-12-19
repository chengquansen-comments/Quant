"""Check the exposure-preserving BTC strength allocation against neighboring rules."""

from math import fsum, isclose, log1p
from pathlib import Path
from statistics import median
from types import FunctionType

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_btc_alt_structure as structure
from .backtest_catalog import catalog_lock, read_json
from .outer_research_study import save

ID, VERSION = 'z2-btc-alt-structure-check', '0.1.0'
REPLAY, F, CORE = structure.replay, structure.F, structure.CORE
RUN = structure.RUN.parent / f'{ID}_20261205'
REFERENCE = 'z2-structure-all-alt-lead30@0.1.0'
CASES = {REFERENCE: ('lead21', .30), **{f'z2-structure-{label}@{VERSION}': spec for label, spec in {
    'lead15': ('lead15', .30), 'lead30d': ('lead30d', .30), 'lead21cap20': ('lead21', .20),
    'absolute21': ('absolute21', .30), 'relative21': ('relative21', .30),
}.items()}}


def features(moves, flags, sigma):
    signal = structure.features(moves, flags, sigma)
    dates = sorted(moves)
    symbols = (CORE.BTC, *CORE.ALTS)
    span = log1p(.08)
    for i, day in enumerate(dates[63:], start=63):
        values = {}
        for window, label in ((15, 'lead15'), (21, 'lead21'), (30, 'lead30d')):
            returns = {s: fsum(log1p(moves[dates[j]][s]) for j in range(i, i - window, -3)) for s in symbols}
            btc = returns[CORE.BTC]
            relative = returns[CORE.BTC] - median(returns[s] for s in CORE.ALTS)
            weight = REPLAY.RAMP.ramp(relative, 0., span)
            values[label] = weight if btc > 0. else 0.
            if window == 21:
                values['absolute21'] = REPLAY.RAMP.ramp(btc, 0., span)
                values['relative21'] = weight
        signal[day] = {**signal[day], **values}
        assert isclose(signal[day]['lead'], values['lead21'], abs_tol=1e-12)
    return signal


def overlay(raw, guard, regimes, signal, seam, spec):
    if spec == (0., 0, 0.):
        return structure.overlay(raw, guard, regimes, signal, seam, spec)
    key, cap = spec
    selected = {day: {**row, 'lead': row[key]} for day, row in signal.items()}
    return structure.overlay(raw, guard, regimes, selected, seam, ('all', 'lead', cap))


def run():
    F.z2_v11.frozen_evidence()
    z1 = F.z1
    parent_file = structure.RUN / 'results.json'
    parent = read_json(parent_file)
    earlier = read_json(REPLAY.prior.RUN / 'results.json')
    carry = read_json(REPLAY.prior.carry.RUN / 'results.json')
    z1.verify_hashes({structure.RUN / 'protocol.json': parent['protocol_sha256'],
                      **{structure.RUN / n: h for n, h in parent['artifacts_sha256'].items()}, z1.MARKS: F.z2.MARK_SHA})
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=structure.CONTROL, variants=CASES,
                    windows=dict(full=F.WINDOWS['since2022'], segments=REPLAY.prior.SEGMENTS),
                    parameters=dict(relative_threshold_full=.08, max_relative_share=.30, preserve_original_btc=True),
                    data_visibility=dict(parent_sha256=z1.digest(parent_file), code_sha256=z1.digest(Path(__file__)),
                                         outer_end=F.LAST, native_semis=F.NATIVE),
                    capital=z1.SEED, costs=dict(outer=z1.FEES, inner='全额版原持仓、真实资金费及双成本成交'),
                    execution='原接管规则，且保持每日日线目标名义总额。BTC 原目标为零才从 ETH、SOL、HYPE 原目标同比转配。',
                    scoring='时间相邻、额度邻域和绝对／相对强势消融。报告前后段和最大归因日删除诊断。已见历史。')
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        namespace = {**REPLAY.compare.__globals__, 'CASES': CASES, 'features': features, 'overlay': overlay}
        compare = FunctionType(REPLAY.compare.__code__, namespace)
        result, ledgers, _ = compare(earlier, carry)
        for c, variants in result.items():
            assert isclose(variants[REFERENCE]['relative'], parent['metrics'][c][REFERENCE]['relative'], abs_tol=1e-12)
        save(RUN, 'ledger.json', ledgers)
        write_report(result)
        save(RUN, 'results.json', dict(strategy_id=ID, strategy_version=VERSION, metrics=result,
                                      protocol_sha256=z1.digest(RUN / 'protocol.json'),
                                      artifacts_sha256={n: z1.digest(RUN / n) for n in ('report.md', 'ledger.json')}))


def write_report(result):
    lines = ['# Z2 四腿配置 BTC 强势规则邻域', '', f'版本 {ID}@{VERSION}，原账户权益连续。'
             '分别测试只看 BTC 绝对上行、只看相对强度、二者兼备和相邻期限。', '',
             '| 成本 | 版本 | 目标变化日 | 加密年化 | 加密回撤 | 前段组合相对净值 | 后段组合相对净值 | 组合相对终值 | 去最大贡献后相对终值 |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for c, variants in result.items():
        for label, row in variants.items():
            crypto, outer = row['crypto']['post'], row['outer']
            base = variants[structure.CONTROL]['outer']
            early, late = ((1. + outer[w]['total']) / (1. + base[w]['total']) - 1. for w in ('early', 'late'))
            lines.append(f"| {c} | {label} | {len(row['changed_target_days'])} | {crypto['cagr']:.2%} | {crypto['drawdown']:.2%} | "
                         f"{early:+.3%} | {late:+.3%} | {row['relative']:+.3%} | {row['relative_without_top_day']:+.3%} |")
    atomic_write(RUN / 'report.md', ('\n'.join(lines) + '\n').encode())


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        save(RUN, 'failed_run.json', dict(error=repr(error)))
        raise
