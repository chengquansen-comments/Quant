"""Compare BTC as a core holding, a relative tilt, or an extra use of cash."""

from math import fsum, isclose, log1p
from pathlib import Path
from statistics import mean, median, stdev
from types import FunctionType

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_btc_outlier as replay
from .backtest_catalog import catalog_lock, read_json
from .outer_research_study import save

ID, VERSION = 'z2-btc-alt-structure', '0.1.0'
F, CORE, CONTROL = replay.F, replay.CORE, replay.CONTROL
RUN = replay.RUN.parent / f'{ID}_20261205'
CASES = {f'z2-structure-{label}@{VERSION}': spec for label, spec in {
    'floor-core10': ('bottom', 'core', .10),
    'floor-core20': ('bottom', 'core', .20),
    'floor-core33': ('bottom', 'core', 1 / 3),
    'all-alt-core20': ('all', 'core', .20),
    'floor-lead30': ('bottom', 'lead', .30),
    'all-alt-lead30': ('all', 'lead', .30),
    'floor-volatility': ('bottom', 'volatility', .50),
    'floor-cash20': ('bottom', 'cash', .20),
}.items()}


def features(moves, flags, sigma):
    signal = replay.features(moves, flags, sigma)
    dates = sorted(moves)
    symbols = (CORE.BTC, *CORE.ALTS)
    alt_basket = [mean(moves[d][s] for s in CORE.ALTS) for d in dates]
    for i, day in enumerate(dates[63:], start=63):
        r21 = {s: fsum(log1p(moves[dates[j]][s]) for j in range(i, i - 21, -3)) for s in symbols}
        relative = r21[CORE.BTC] - median(r21[s] for s in CORE.ALTS)
        positive_lead = replay.RAMP.ramp(relative, 0., log1p(.08)) if r21[CORE.BTC] > 0. else 0.
        risk_btc = sigma[day][CORE.BTC]
        risk_alt = max(1e-6, stdev(alt_basket[i - 63:i - 3]))
        signal[day] = {**signal[day], 'lead': positive_lead, 'inv_vol_btc': risk_alt / (risk_alt + risk_btc)}
    return signal


def overlay(raw, guard, regimes, signal, seam, spec):
    underlying, _ = replay.overlay(raw, guard, regimes, signal, seam, (0., 0, 0.))
    control = spec == (0., 0, 0.)
    scope, method, cap = spec
    targets, actions = {}, {}
    for day, row in underlying.items():
        if day > F.LAST:
            break
        targets[day] = row
        if day <= seam:
            continue
        btc = row[CORE.BTC]
        other = fsum(row[s] for s in CORE.ALTS)
        total = fsum(row.values())
        regime = regimes[day]
        if control:
            actions[day] = dict(regime=regime, btc=2. * btc, alt=2. * other, gross=2. * total)
            continue
        if btc > 0. or other <= 0. or (scope == 'bottom' and regime not in CORE.BOTTOM):
            continue
        factor = {'lead': signal[day]['lead'], 'volatility': signal[day]['inv_vol_btc']}.get(method, 1.)
        budget = cap * factor * other
        if method == 'cash':
            budget = min(budget, max(0., .5 - total))
        if budget <= 0.:
            continue
        alt_scale = 1. if method == 'cash' else 1. - budget / other
        target = {**{s: row[s] * alt_scale for s in CORE.ALTS}, CORE.BTC: budget}
        new_total = fsum(target.values())
        assert isclose(new_total, total + (budget if method == 'cash' else 0.), rel_tol=1e-12)
        assert method != 'cash' or new_total <= .5 + 1e-12
        targets[day] = target
        actions[day] = dict(regime=regime, btc=2. * budget, alt=2. * other * alt_scale, gross=2. * new_total,
                            btc_share=budget / new_total, gross_change=2. * (new_total - total))
    return targets, actions


def run():
    F.z2_v11.frozen_evidence()
    z1 = F.z1
    prior_file = replay.RUN / 'results.json'
    archived = read_json(prior_file)
    earlier = read_json(replay.prior.RUN / 'results.json')
    carry_result = read_json(replay.prior.carry.RUN / 'results.json')
    z1.verify_hashes({replay.RUN / 'protocol.json': archived['protocol_sha256'],
                      **{replay.RUN / n: h for n, h in archived['artifacts_sha256'].items()}, z1.MARKS: F.z2.MARK_SHA})
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=CONTROL, variants=CASES,
                    windows=dict(full=F.WINDOWS['since2022'], segments=replay.prior.SEGMENTS),
                    parameters=dict(preserve_native_btc=True, preserve_zero_exposure=True, cash_gross_cap=1.,
                                    momentum_days=21, relative_full_at=.08, risk_days=60, exclude_overlap_days=3),
                    data_visibility=dict(prior_sha256=z1.digest(prior_file), source_sha256=z1.digest(Path(__file__)),
                                         outer_end=F.LAST, native_semis=F.NATIVE),
                    capital=z1.SEED, costs=dict(outer=z1.FEES, inner='已冻结 JM8 双成本、小时成交、实际资金费及迁仓费'),
                    execution='Z1 接管后连续复利。保留 3 日渐进减仓与原生 BTC 轮换。BTC 原目标为零且三币有敞口时才增加第四腿。'
                              '等名义模式从三腿按其原权重同比换出。现金模式用闲置额度加仓，组合内加密目标名义最高 1 倍净值。',
                    scoring='统一比较接管后风险、原生短窗、前后段相对净值和去最大相对贡献日；列出 BTC 实际目标日和平均名义份额。')
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        namespace = {**replay.compare.__globals__, 'CASES': CASES, 'features': features, 'overlay': overlay}
        compare = FunctionType(replay.compare.__code__, namespace)
        result, ledgers, _ = compare(earlier, carry_result)
        save(RUN, 'ledger.json', ledgers)
        write_report(result)
        save(RUN, 'results.json', dict(strategy_id=ID, strategy_version=VERSION, metrics=result,
                                      protocol_sha256=z1.digest(RUN / 'protocol.json'),
                                      artifacts_sha256={n: z1.digest(RUN / n) for n in ('report.md', 'ledger.json')}))


def write_report(result):
    lines = ['# Z2 的 BTC 与 ETH／SOL／HYPE 结构研究', '',
             f'{ID}@{VERSION}。同一 Z1 接管、加密 100% 和 3 日渐进防守。BTC 原生目标优先；总目标为零时保持空仓。',
             '等名义替换保留三腿相对权重。相对强势版在 BTC 21 日收益为正时按其领先三币中位数的幅度逐步转配，最高 30%。'
             '波动版按 BTC 与三币组的倒波动初分，再只拿该份额的一半。现金版额外使用闲置额度。',
             '全部为已见历史。组合截至 2026-11-18，2026-07-29 前费率与 V7 冻结代理沿用此前口径。', '',
             '| 成本 | 版本 | 接管后加密年化 | 加密回撤 | 接管后组合 Calmar | 原生组合累计 | 相对终值 | 去最大贡献日后 | 改仓日 | BTC 平均名义份额 |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for cost, variants in result.items():
        for label, r in variants.items():
            crypto, outer = r['crypto']['post'], r['outer']
            shares = [v['btc_share'] for v in r['proposed_actions'].values() if 'btc_share' in v]
            share = f'{mean(shares):.2%}' if shares else '—'
            lines.append(f"| {cost} | {label} | {crypto['cagr']:.2%} | {crypto['drawdown']:.2%} | {outer['post']['calmar']:.3f} | "
                         f"{outer['native']['total']:.2%} | {r['relative']:+.3%} | {r['relative_without_top_day']:+.3%} | "
                         f"{len(r['changed_target_days'])} | {share} |")
    nominal = result['main'][CONTROL]['proposed_actions'].values()
    lines.extend(['', f'主成本原生 BTC 持仓目标为正 {sum(r["btc"] > 0 for r in nominal)} 日；'
                  f'三腿有仓、BTC 为零 {sum(r["alt"] > 0 and r["btc"] == 0 for r in nominal)} 日；'
                  f'全部空仓 {sum(r["gross"] == 0 for r in nominal)} 日。按加密 UTC 日线统计。'])
    atomic_write(RUN / 'report.md', ('\n'.join(lines) + '\n').encode())


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        save(RUN, 'failed_run.json', dict(error=repr(error)))
        raise
