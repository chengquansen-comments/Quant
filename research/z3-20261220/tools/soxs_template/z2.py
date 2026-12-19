"""Register Z2 and run its provenance-labeled common-close verification."""
from hashlib import sha256
from pathlib import Path
from statistics import stdev

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z1_audit_engine as engine
from . import z1_low_frequency_champion as parent
from .backtest_catalog import catalog_lock, read_json
from .candidate_perp_study import schedule

ID = 'z2'
VERSION = '1.0.0'
TITLE = 'Z2 加密与半导体低频组合'
REGISTRATION = parent.REGISTRY / 'Z2.json'
ACTIVE = parent.REGISTRY / 'Z2-v1.0.0-pointer.json'
SERIES_ACTIVE = parent.REGISTRY / 'active_z2.json'
V7_POINTER = parent.REGISTRY / 'active_independent_v7_low_frequency.json'
V7_SHA = '4188ba2e9b4bfecca9e7ed01e1b0cd8b9e54cd58463e7da6e7a70b934ac27be7'
PARENT_SHA = '0461d4ddcfc8b9aca9946bcc17ea091b2ceb04b351febadba8966f16ec3f30db'
MARK_SHA = '138b839ccc40e63412b2c84a207ea6c5ee1e6ec2d8716963bf1b8a16e418864e'
NATIVE_START = '2026-07-29'
ARCHIVE_STOP = '2026-11-18'
RUN = parent.ROOT / 'research' / 'z2-v1_0_0-native-window-diagnostic_20261204'


def frozen_inputs():
    jm8_v11.register()
    if parent.digest(parent.REGISTRATION) != PARENT_SHA or parent.digest(parent.MARKS) != MARK_SHA:
        raise ValueError('Z2 的 Z1 低频规则或配对行情冻结摘要不一致')
    point = read_json(V7_POINTER)
    v7 = V7_POINTER.parent / point['record']
    if point['sha256'] != V7_SHA or parent.digest(v7) != V7_SHA:
        raise ValueError('Z2 的晴雨降频版活动指针与冻结版本不一致')
    outer = read_json(parent.REGISTRATION)['parameters']
    if point['id'] != outer['semiconductor']['id']:
        raise ValueError('Z2 半导体子组合与 Z1 低频母版不同')
    return outer, v7


def register():
    outer, v7 = frozen_inputs()
    crypto = read_json(jm8_v11.REGISTRATION)
    settings = dict(crypto=dict(id=jm8_v11.ID, version=jm8_v11.VERSION,
                                parameter_sha256=crypto['parameter_sha256'], additional_exposure_scale=1.),
                    semiconductor=outer['semiconductor'], allocation=outer['allocation'])
    evidence = {str(p.relative_to(parent.REPO)): parent.digest(p)
                for p in (jm8_v11.REGISTRATION, parent.REGISTRATION, v7, parent.MARKS)}
    with catalog_lock(parent.REGISTRY):
        jm8_v11.write_frozen(REGISTRATION, dict(id=ID, version=VERSION, name=TITLE,
            status='USER_NAMED_RESEARCH_COMBINATION', research_only=True,
            parameters=settings, parameter_sha256=sha256(canonical(settings)).hexdigest(),
            compositional_baseline=dict(id=parent.ID, version=parent.VERSION),
            warmup='WAIT_FOR_252_NATIVE_PAIRED_RETURNS',
            forward_validation='PENDING', entry_point='tools.soxs_template.z2', evidence=evidence))
        pointer = dict(id=ID, version=VERSION, record=REGISTRATION.name,
                       research_only=True, sha256=parent.digest(REGISTRATION))
        jm8_v11.write_frozen(ACTIVE, pointer)
        if not SERIES_ACTIVE.exists():
            jm8_v11.write_frozen(SERIES_ACTIVE, pointer)
    return REGISTRATION


def bounded_weights(prices, periods):
    changes = prices[1:] / prices[:-1] - 1
    result = np.full(len(prices), np.nan)
    for end in range(periods, len(prices)):
        a, b = (max(1e-6, stdev(xs)) for xs in changes[end-periods:end].T)
        result[end] = min(.65, max(.35, b/(a+b)))
    return result


def paired_diagnostic():
    register()
    tree = read_json(parent.MARKS)
    closes = {d: utc for d, utc in tree['closes'].items() if d <= ARCHIVE_STOP}
    calendar = schedule(min(closes), max(closes))
    if any(calendar[d][1] != t for d, t in closes.items()):
        raise ValueError('配对收盘不符合纽约真实日历')
    RUN.mkdir(parents=True, exist_ok=True)
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline='z1-low-frequency@1.0.0',
        parameters=read_json(REGISTRATION)['parameters'],
        windows={'native_scoring_window_earliest': [NATIVE_START, ARCHIVE_STOP]},
        data_visibility={'scoring': '原生合约重叠区间', 'warmup': '晴雨在原生重叠区间以前使用已封存的代理净值，仅用于历史诊断',
                         'as_of': ARCHIVE_STOP, 'paired_sha256': MARK_SHA},
        capital=parent.SEED, costs=parent.FEES,
        execution='同一真实共同收盘对齐，双月检查，严格超过二十五个百分点，下一共同收盘依冻结规则归位。',
        scoring='两版使用相同的观测日和预热长度，原生专用预热与代理预热诊断分别披露。')
    jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
    try:
        new = jm8_v11.evaluate(closes)
        days = sorted(new['main'])
        if days != sorted(new['stress']) or days != [d for d in closes if days[0] <= d]:
            raise ValueError('JM8 v1.1.0 配对日期或双成本覆盖不足')
        native = days.index(NATIVE_START)
        warmup_count = len(days) - native
        start = max(native, parent.RULE.lookback + 1)
        if start >= len(days) - 1:
            raise ValueError('样本不足以完成历史诊断')
        sessions = days[start:]
        stats = {}
        ledgers = {}
        for c,fee in parent.FEES.items():
            stats[c] = {}
            ledgers[c] = {}
            for label, crypto in ((ID, new[c]), ('z1-low-frequency', tree['jm8'][c])):
                arr = np.array([[crypto[d], tree['v7'][c][d]] for d in days],dtype=float)
                prices, gross = arr[:, :, 0], arr[:, :, 1]
                targets = bounded_weights(prices, parent.RULE.lookback)
                initial = float(targets[start-1])
                sim = engine.outer(days, prices, gross, parent.RULE, start=start, vol=targets,
                                   seed=parent.SEED, fee_rate=fee, delay=1, detail=True)
                if (not np.allclose(sim['leg'].sum(axis=1), sim['nav'], rtol=1e-12)
                        or any('2month' not in engine.clocks(days)[days.index(d)] for d,_ in sim['signals'])):
                    raise ValueError('组合历史诊断自融资或检查日不一致')
                stats[c][label] = dict(engine.stats(sim, sessions), initial_crypto_weight=initial)
                ledgers[c][label] = [
                    dict(date=d, equity=float(n), crypto_equity=float(a), semiconductor_equity=float(b),
                         crypto_target_weight=float(t))
                    for d, n, (a,b), t in zip(sessions, sim['nav'], sim['leg'], targets[start:], strict=True)
                ]
        history = dict(first_joint_close=days[0], proxy_warmup_end='2026-07-28',
            actual_scored_from=sessions[0], actual_scored_to=sessions[-1],
            paired_returns_before_start=start-1, native_paired_closes=warmup_count,
            native_warmup_ready=warmup_count>=parent.RULE.lookback+1)
        lines = [f'# {TITLE} v{VERSION}', '',
            f"区间 {sessions[0]} 至 {sessions[-1]} 使用原生合约评分。此前的晴雨代理数据只用于预热诊断，原生合约独立预热单列。",
            f"原生配对收盘 {warmup_count} 个，单独预热需要至少 {parent.RULE.lookback + 1} 个。", '',
            '| 成本 | 组合 | 累计收益 | 最大收盘回撤 | 外层调拨数 | 初始加密份额 |',
            '|---|---|---:|---:|---:|---:|']
        for c, rows in stats.items():
            for k,r in rows.items():
                lines.append(f"| {c} | {k} | {r['total']:.2%} | {r['drawdown']:.2%} | {r['trades']} | {r['initial_crypto_weight']:.2%} |")
        atomic_write(RUN/'report.md', ('\n'.join(lines)+'\n').encode())
        atomic_write(RUN/'ledger.json', canonical(ledgers))
        result = dict(strategy_id=ID, strategy_version=VERSION, evaluation='FROZEN_PROXY_WARMUP_DIAGNOSTIC',
                      history=history, metrics=stats, protocol_sha256=parent.digest(RUN/'protocol.json'),
                      artifacts_sha256={n:parent.digest(RUN/n) for n in ('report.md','ledger.json')})
        atomic_write(RUN/'results.json', canonical(result))
    except Exception as exc:
        atomic_write(RUN/'failed_run.json', canonical(dict(error=type(exc).__name__,detail=str(exc))))
        raise
    return RUN / 'results.json'


if __name__ == '__main__':
    print(register(), flush=True)
    print(paired_diagnostic(), flush=True)

