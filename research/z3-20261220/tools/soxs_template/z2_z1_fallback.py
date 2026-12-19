"""Historical Z1 fallback for Z2 v1.1.0 before its HYPE sleeve is ready."""
from collections import Counter
from math import isclose
from pathlib import Path
from types import FunctionType

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z1_audit_engine as engine
from . import z1_low_frequency_champion as z1
from . import z2, z2_v11, z2_crypto_bottom_defense as bottom
from .backtest_catalog import read_json, catalog_lock
from .candidate_perp_study import schedule
from .outer_research_study import save

ID = 'z2-z1-fallback'
VERSION = '0.1.0'
RUN = z2.parent.ROOT / 'research' / 'z2-z1-fallback_20261205'
SWITCH = '2025-08-01'
HYPE_FIRST_HOUR = '2025-05-31T20:00:00Z'
LAST = z2.ARCHIVE_STOP
NATIVE = z2.NATIVE_START
Z1_LABEL, HYBRID, FULL_COST = 'z1-low-frequency@1.0.0', 'z2-z1-fallback@0.1.0', 'z2-z1-fallback-full-switch-cost@0.1.0'
WINDOWS = {
    'since2022': ('2022-01-03', LAST),
    'since2024': ('2024-01-02', LAST),
    'after_switch': (SWITCH, LAST),
    'native': (NATIVE, LAST),
}


def native_z2_marks(sealed):
    """Warm JM8 from native HYPE prices, then apply the active Z2 guard."""
    selected = jm8_v11.verify_selection()
    source = jm8_v11.source_tool()
    model, old = source.model, source.old
    hype, bars, _, _, groups = model.prior.fetch_all()
    env = groups[0][0]
    market, opts, begin, candidates = bottom.marks_for_outer(env, source, selected, hype, bars, groups)
    closes = {d: t for d, t in sealed['closes'].items() if begin < t <= sealed['closes'][LAST]}
    if min(closes) != SWITCH:
        raise ValueError('切换日与已通过预热的首个共同收盘不一致')
    cal = schedule(SWITCH, LAST)
    if any(cal[d][1] != t for d, t in closes.items()):
        raise ValueError('Z2 收盘时间和纽约日历不一致')
    mapping = {**bottom.overlay.__globals__, 'START': SWITCH}
    apply_guard = FunctionType(bottom.overlay.__code__, mapping)
    flags = bottom.signals(env, bars)
    end = closes[LAST]
    market = {s: [r for r in frames if r[0] < end] for s, frames in market.items()}
    replay = old.four_leg_engine()
    view = {}
    guards = {}
    for cfg, c, slip, _ in groups:
        targets, events = apply_guard(candidates[c], cfg['states'], flags, bottom.RULES[z2_v11.CASE])
        book, audit = replay(market, targets, slip, parent_targets=cfg['parent'],
                             audit_start=begin, audit_stop=end, **opts)
        if book['status'] != 'complete' or audit['alerts']:
            raise ValueError(f'Z2 的原生加密子仓回放失败 {c}')
        marks = {r['timestamp'] + old.HOUR: r['closing'] for r in audit['audit']}
        view[c] = {d: (marks[t]['nav'], marks[t]['gross_leverage']) for d, t in closes.items()}
        guards[c] = [r for r in events if SWITCH <= r['start'] <= LAST]
    return view, guards


def stitch(days, old, new, fee_rate):
    before = old[SWITCH]
    after = new[SWITCH]
    scale = before[0] / after[0]
    entry_fee = fee_rate * (before[1] + after[1])
    if not 0. <= entry_fee < 1.:
        raise ValueError('迁仓费用或子仓权益无效')
    mixed = {d: old[d] if d <= SWITCH else (new[d][0] * scale * (1. - entry_fee), new[d][1]) for d in days}
    assert mixed[SWITCH] == before
    return mixed, entry_fee


def evaluate(days, first, last, crypto, semiconductor, fee_rate):
    a, b = days.index(first), days.index(last) + 1
    if a - 1 < z1.RULE.lookback:
        raise ValueError('窗口缺少初始倒波动率预热')
    marks = np.array([[crypto[d], semiconductor[d]] for d in days])
    prices, gross = marks[:, :, 0], marks[:, :, 1]
    weights = z2.bounded_weights(prices, z1.RULE.lookback)
    sim = engine.outer(days, prices, gross, z1.RULE, start=a, stop=b, vol=weights,
                       seed=z1.SEED, fee_rate=fee_rate, delay=1, detail=True)
    assert np.allclose(sim['leg'].sum(axis=1), sim['nav'], rtol=1e-12)
    return sim, dict(engine.stats(sim, days[a:b]), initial_crypto_weight=float(weights[a-1]))


def compare():
    z2_v11.frozen_evidence()
    if z1.digest(z1.REGISTRATION) != z2.PARENT_SHA or z1.digest(z1.MARKS) != z2.MARK_SHA:
        raise ValueError('Z1 的正式母版或共同收盘输入摘要不符')
    record = read_json(z1.REGISTRATION)
    RUN.mkdir(parents=True, exist_ok=True)
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=Z1_LABEL,
        windows={key: list(value) for key,value in WINDOWS.items()},
        controls=[Z1_LABEL, HYBRID, FULL_COST],
        parameters=dict(outer=record['parameters']['allocation'], cutoff=SWITCH,
          prior='Z1 frozen JM8 v1.0.0 and V7', later='Z2 v1.1.0 plus the same continuous V7',
          stitching='Use Z1 through the cutover close. Scale Z2 NAV to the previous crypto NAV at that close. Carry both sleeves, holdings fractions and volatility history. Earn Z2 returns from then on.',
          switch_fee='Main sensitivity charges full close plus reopen crypto gross at 10/30 bp. Baseline bridge uses zero one-off transition fee.'),
        data_visibility=dict(hype_quote_coverage_from=HYPE_FIRST_HOUR,
           first_available_joint_z2=SWITCH,as_of=LAST, proxies='The same V7 ETF proxy supplies all dates before native overlap.',
           native_from=NATIVE,paired_market_sha256=z2.MARK_SHA,z1_sha256=z2.PARENT_SHA,
           z2_sha256=z1.digest(z2_v11.REGISTRATION),code_sha256=z1.digest(Path(__file__))),
        capital=z1.SEED,costs=dict(outer=z1.FEES,inner='Frozen Z1 and Z2 books'),
        execution='Same New York common-close rules and next common-close settlement on all comparisons.',
        scoring='Check Z1 reproduction, exact prefix equality, seam cash continuity and real-vs-proxy labels. Compare long diagnostic windows and native-date window separately.')
    with catalog_lock(RUN):
        if (RUN/'protocol.json').exists():
            jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        else:
            save(RUN,'protocol.json',protocol)
        source = read_json(z1.MARKS)
        days = sorted(source['closes'])
        if days[-1] != LAST:
            raise ValueError('冻结共同收盘的截止日已变更')
        new, guards = native_z2_marks(source)
        stats, ledgers, fees = {}, {}, {}
        for cost, fee in z1.FEES.items():
            old = source['jm8'][cost]
            semis = source['v7'][cost]
            zero, _ = stitch(days, old, new[cost], 0.)
            costed, penalty = stitch(days, old, new[cost], fee)
            fees[cost] = penalty
            stats[cost], ledgers[cost] = {}, {}
            for key,(a,b) in WINDOWS.items():
                dates=[d for d in days if a <= d <= b]
                base, origin = evaluate(days,a,b,old,semis,fee)
                if key in record['scenarios']:
                    frozen=record['scenarios'][key][cost]['1']
                    for name in ('cagr','drawdown','calmar','total','trades'):
                        assert isclose(origin[name],frozen[name],rel_tol=1e-10,abs_tol=1e-10)
                both={Z1_LABEL:origin}
                timelines={}
                for label, values in ((HYBRID,zero),(FULL_COST,costed)):
                    sim,out=evaluate(days,a,b,values,semis,fee)
                    prefix=sum(d<=SWITCH for d in dates)
                    assert np.allclose(sim['nav'][:prefix],base['nav'][:prefix],rtol=1e-12,atol=1e-10)
                    assert np.allclose(sim['leg'][:prefix],base['leg'][:prefix],rtol=1e-12,atol=1e-10)
                    both[label]=out
                    timelines[label]=sim
                pair={Z1_LABEL:base,**timelines}
                ledgers[cost][key]={mode:[
                       dict(date=d,equity=float(n),crypto_equity=float(a),semiconductor_equity=float(b),
                            crypto_source='JM8 v1.0.0' if mode==Z1_LABEL or d<=SWITCH else 'JM8 v1.1.0 + Z2 v1.1.0',
                            semiconductor_input='native' if d>=NATIVE else 'proxy')
                       for d,n,(a,b) in zip(dates,sim['nav'],sim['leg'],strict=True)]
                    for mode,sim in pair.items()}
                stats[cost][key]=both
        save(RUN,'ledger.json',ledgers)
        zones = Counter(('Z1 fallback' if d<=SWITCH else 'Z2 with HYPE', 'native V7' if d>=NATIVE else 'V7 proxy')
                        for d in days if d>=WINDOWS['since2022'][0])
        counts={k[0]+' / '+k[1]:n for k,n in zones.items()}
        lines=['# Z2 用 Z1 回补历史 v0.1.0','',
            f'以 {Z1_LABEL} 贯穿同窗作对照。{SWITCH} 纽约收盘前含当日收益使用 Z1，加密子仓从下一共同收盘收益起使用 Z2 v1.1.0。'
            '按净值份额与账户权益承接复利，晴雨账本连续。Z1 替代历史不计为四币信号样本。',
            '晴雨原生重叠期从 2026-07-29 开始。其前用冻结代理数据，单列原生日期窗口。'
            '本研究预热含 Z1 与代理段，Z2 原生独立预热仍按自身证据计数。','',
            '| 区间 | 成本 | 方案 | 年化 | 最大回撤 | Calmar | 累计收益 | 调拨次数 |',
            '|---|---|---|---:|---:|---:|---:|---:|']
        for c,windows in stats.items():
            for window,rows in windows.items():
                for name,v in rows.items():
                    lines.append(f"| {window} | {c} | {name} | {v['cagr']:.2%} | {v['drawdown']:.2%} | {v['calmar']:.3f} | {v['total']:.2%} | {v['trades']} |")
        lines.extend(['',f"全换仓压力按加密分账单次扣费 {fees['main']:.4%}／{fees['stress']:.4%}。"
            '连续账本代表模型承接和费用敏感性。逐笔迁仓成交证据待前瞻验证。'])
        atomic_write(RUN/'report.md', ('\n'.join(lines)+'\n').encode())
        result=dict(strategy_id=ID,strategy_version=VERSION,cutoff=SWITCH,metrics=stats,
            diagnostics=dict(scored_sessions_by_regime=counts,native_only_preheat_ready=False,guard_events=guards,
                             full_crypto_switch_charge=fees,latest_common_close=LAST,exact_prefix_verified=True),
            protocol_sha256=z1.digest(RUN/'protocol.json'),
            artifacts_sha256={n:z1.digest(RUN/n) for n in ('ledger.json','report.md')})
        save(RUN,'results.json',result)
    return RUN/'results.json'


if __name__ == '__main__':
    try:
        print(compare(),flush=True)
    except Exception as error:
        save(RUN,'failed_run.json',dict(error=repr(error)))
        raise

