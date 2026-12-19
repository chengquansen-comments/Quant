"""Freeze and verify the user-selected Z1 low-frequency research champion."""

import csv
import io
from datetime import datetime, timezone
from hashlib import sha256
from math import isclose
from pathlib import Path

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from . import z1_audit_engine as engine
from . import z1_volatility_schedule_grid as grid
from .backtest_catalog import catalog_lock, read_json


ID = 'z1-low-frequency'
VERSION = '1.0.0'
TITLE = 'Z1 低频研究冠军'
REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / 'data/local/soxs_template'
REGISTRY = ROOT / 'research_champions'
REGISTRATION = REGISTRY / 'Z1-low-frequency.json'
ACTIVE = REGISTRY / 'active_z1_low_frequency.json'
GRID_RUN = 'z1-volatility-schedule-grid_20261129T153536_219534Z'
CAPACITY_RUN = 'z1-inverse252-delay-cap-isolation_20261129T212229_865098Z'
SENSITIVITY_RUN = 'z1-inverse252-bimonth25-sensitivity_20261129T154020_525903Z'
MARKS = ROOT / 'research/jm8-v7-allocation_20261129T124718_500908Z/paired_marks.json'
CASE = ('inverse', 252, '2month', 25)
RULE = engine.Rule(.55, .25, '2month', 252, .35, 1.)
FEES = {'main': .001, 'stress': .003}
SEED = 100_000
STATUS = 'USER_SELECTED_RESEARCH_CHAMPION'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify_hashes(hashes):
    for path, expected in hashes.items():
        if digest(Path(path)) != expected:
            raise ValueError(f'冻结证据摘要不匹配 {path}')


def save(path, value):
    atomic_write(path, canonical(value))


def sources():
    hashes = {
        str(REGISTRY / 'Z1.json'): 'e5cfd57e848d31bf6b3f9f8b1bb60dc824a4e51e6e39ecefdfa5a8d0e69023ed',
        str(REGISTRY / 'Z1-validation.json'): '2aafb66055110b6f15f8bf836d22e800a25ecf71d7913f7b697e90f49921858b',
        str(MARKS): '138b839ccc40e63412b2c84a207ea6c5ee1e6ec2d8716963bf1b8a16e418864e',
    }
    studies = (
        (GRID_RUN, '625a8020a1c3992b8c18d8121cb4a47b56c93b93fb8d7ca1fc59b8763ffebb3c',
         '86ee371c30874bb7c3626e8479df2d8692185a0aad5549086b49882216e60fb3'),
        (CAPACITY_RUN, 'ab0d0600c8e8a636f886875de9c7c36463ec4767e80776edd85e458ae4d58263',
         '332ddb4d31505afed186fcee46d01b32ef85a59e44e4711984c1c5c5ffd74a1f'),
        (SENSITIVITY_RUN, '8bae673e1cbe3c3f44bf8ea78ca858325e42c12e95bc01e641a3e1c1ad4ba520',
         'c9637d4e1974d0538be5fe7ed57d5f0bf6a07a85b32ca6b498e059a4989e854e'),
    )
    for run, protocol_sha, result_sha in studies:
        folder = ROOT / 'research' / run
        result = read_json(folder / 'results.json')
        binding = read_json(ROOT / 'backtest_catalog' / run / 'backtest_record.json')['artifacts_sha256']
        if (result['protocol_sha256'] != protocol_sha or binding['protocol.json'] != protocol_sha
                or binding['results.json'] != result_sha):
            raise ValueError(f'冻结科研档案绑定不匹配 {run}')
        hashes.update({str(folder / name): value for name, value in result['artifacts_sha256'].items()})
        hashes[str(folder / 'protocol.json')] = protocol_sha
        hashes[str(folder / 'results.json')] = result_sha
    grid_protocol = read_json(ROOT / 'research' / GRID_RUN / 'protocol.json')
    for module in (grid, engine):
        path = str(Path(module.__file__).resolve())
        hashes[path] = grid_protocol['data_visibility']['hashes'][path]
    hashes[str(Path(__file__).resolve())] = digest(Path(__file__))
    verify_hashes(hashes)
    return grid_protocol['windows'], hashes


def parameters():
    parent = read_json(REGISTRY / 'Z1.json')['parameters']
    return dict(crypto=parent['crypto'], semiconductor=parent['semiconductor'], allocation={
        'method': 'inverse', 'lookback': RULE.lookback, 'return_type': 'simple_sleeve_nav',
        'ddof': 1, 'volatility_floor': .000001, 'target_weight_bounds': [RULE.floor, 1 - RULE.floor],
        'review_months': [1, 3, 5, 7, 9, 11], 'cycle': RULE.clock, 'drift_pp': CASE[3],
        'comparison': 'STRICT_GREATER_THAN', 'comparison_tolerance': 1e-12,
        'initial_target': 'LAST_COMMON_CLOSE_BEFORE_START', 'review_on_initial_close': False,
        'holdings_clock': parent['holdings_clock'], 'execution_delay_common_closes': 1,
        'initial_equity': SEED, 'outer_per_side_gross_fees': FEES, 'external_leverage': 0,
    })


def replay(windows):
    marks = read_json(MARKS)
    days = sorted(marks['closes'])
    reviews = engine.clocks(days)
    scenarios = {window: {} for window in windows}
    ledger = []
    with (ROOT / 'research' / GRID_RUN / 'grid.csv').open(newline='', encoding='utf-8') as file:
        expected = {(r['window'], r['cost'], int(r['delay'])): r for r in csv.DictReader(file)
                    if (r['method'], int(r['lookback']), r['cycle'], float(r['band_pp'])) == CASE}
    if len(expected) != len(windows) * len(FEES) * 2:
        raise ValueError('冻结网格缺少低频候选情景')
    for cost, fee in FEES.items():
        data = np.array([[marks[sleeve][cost][day] for sleeve in ('jm8', 'v7')] for day in days])
        prices, gross = data[:, :, 0], data[:, :, 1]
        target = grid.weights(prices)[grid.METHODS.index(CASE[:2]), :, 0]
        for window, (first, last) in windows.items():
            start, stop = days.index(first), days.index(last) + 1
            if start <= RULE.lookback:
                raise ValueError(f'{window} 的初始目标缺少 252 个完整日收益率')
            sessions = days[start:stop]
            scenarios[window][cost] = {}
            for delay in (1, 2):
                result = engine.outer(days, prices, gross, RULE, start=start, stop=stop, vol=target,
                                      reviews=reviews, seed=SEED, fee_rate=fee, delay=delay, detail=True)
                stat = engine.stats(result, sessions)
                ref = expected[window, cost, delay]
                for key in ('cagr', 'drawdown', 'calmar', 'annual_turnover', 'max_gross', 'total'):
                    if not isclose(stat[key], float(ref[key]), rel_tol=1e-10, abs_tol=1e-10):
                        raise ValueError(f'低频候选未复现冻结网格 {window}/{cost}/{delay}/{key}')
                if (stat['trades'] != int(ref['events'])
                        or not np.allclose(result['leg'].sum(axis=1), result['nav'], rtol=1e-12)
                        or any(RULE.clock not in reviews[days.index(day)] for day, _ in result['signals'])):
                    raise ValueError(f'资金、交易次数或检查日校验失败 {window}/{cost}/{delay}')
                trades = {day: (signal, fee_paid) for day, signal, _, fee_paid in result['trades']}
                signals = dict(result['signals'])
                for day, nav, (jm8, v7), candidate in zip(sessions, result['nav'], result['leg'], target[start:stop]):
                    signal, fees = trades.get(day, ('', 0.))
                    ledger.append(dict(window=window, cost=cost, delay=delay, date=day, nav=nav,
                                       jm8_equity=jm8, v7_equity=v7, jm8_weight=jm8 / nav,
                                       jm8_estimated_target=candidate, frozen_signal_target=signals.get(day, ''),
                                       executed_signal=signal, transfer_fee=fees))
                scenarios[window][cost][str(delay)] = dict(stat, initial_jm8_weight=float(target[start - 1]))
    return scenarios, ledger


def report(windows, scenarios):
    lines = [f'# {TITLE} v{VERSION}', '',
             '按截至共同收盘的 252 个日收益率计算标准倒波动目标，权重约束 35%–65%。'
             '奇数月首个共同收盘检查，严格偏离 25 个百分点才锁定目标，下一共同收盘模拟归位。', '',
             '| 区间 | 成本 | 年化 | 最大收盘回撤 | Calmar | 外层调拨次数 |',
             '|---|---|---:|---:|---:|---:|']
    for window, (first, last) in windows.items():
        for cost, label in (('main', '基准'), ('stress', '压力')):
            row = scenarios[window][cost]['1']
            lines.append(f'| {first} 至 {last} | {label} | {row["cagr"]:.2%} | {row["drawdown"]:.2%} | '
                         f'{row["calmar"]:.3f} | {row["trades"]} |')
    lines.extend(['', '真实合约重叠期累计收益为 17.48%／16.22%，两成本均未触发外层调拨。', '',
                  '全窗从第三个共同收盘起限调净值 1%，最多五期时，Calmar 为 8.511／7.349。'
                  '两成本的 7 笔请求均部分调拨后到期。2022–2023 年候选落后原 Z1。', '',
                  '参数来自已见历史。此登记为用户选定的低频研究冠军，独立前瞻验证及整笔调拨成交待核实。'])
    return '\n'.join(lines) + '\n'


def freeze():
    windows, hashes = sources()
    config = parameters()
    config_sha = sha256(canonical(config)).hexdigest()
    with catalog_lock(REGISTRY):
        if REGISTRATION.exists():
            record = read_json(REGISTRATION)
            if (record['status'] != STATUS or record['id'] != ID or record['version'] != VERSION
                    or record['parameter_sha256'] != config_sha or record['source_sha256'] != hashes
                    or record['parameters'] != config):
                raise ValueError('已有低频冠军登记与冻结规则不一致')
            verify_hashes(record['evidence'])
        else:
            if ACTIVE.exists():
                raise ValueError('已有低频冠军指针缺少登记记录')
            folder = ROOT / 'research' / f'{ID}_{datetime.now(timezone.utc):%Y%m%dT%H%M%S_%fZ}'
            folder.mkdir(parents=True, exist_ok=False)
            protocol = dict(strategy_id=ID, version=VERSION, baseline='z1', source_run=GRID_RUN,
                            source_case=list(CASE), parameters=config, parameter_sha256=config_sha,
                            windows=windows, capital=SEED, costs=FEES,
                            data_visibility=dict(as_of=windows['full'][1], vintage='已见历史', hashes=hashes),
                            execution='共同收盘的两侧净值份额归位，下一共同收盘为主，再延迟一个收盘作敏感性。',
                            scoring='核对冻结网格的年化、最大收盘回撤、Calmar、换手、最大敞口、累计收益与调拨次数。')
            save(folder / 'protocol.json', protocol)
            protocol_sha = digest(folder / 'protocol.json')
            try:
                scenarios, ledger = replay(windows)
                atomic_write(folder / 'report.md', report(windows, scenarios).encode())
                buffer = io.StringIO(newline='')
                writer = csv.DictWriter(buffer, fieldnames=list(ledger[0]))
                writer.writeheader()
                writer.writerows(ledger)
                atomic_write(folder / 'ledger.csv', buffer.getvalue().encode())
                artifacts = {n: digest(folder / n) for n in ('report.md', 'ledger.csv')}
                save(folder / 'results.json', dict(strategy_id=ID, version=VERSION, protocol_sha256=protocol_sha,
                     scenarios=scenarios, verification=dict(reproduced_scenarios=len(windows) * len(FEES) * 2),
                     artifacts_sha256=artifacts))
            except Exception as error:
                save(folder / 'failed_run.json', dict(protocol_sha256=protocol_sha, error=type(error).__name__,
                                                     detail=str(error)))
                raise
            evidence = {str(folder / n): digest(folder / n) for n in ('protocol.json', 'results.json', *artifacts)}
            save(REGISTRATION, dict(id=ID, version=VERSION, name=TITLE, parent_id='z1', parent_version='1.0.0',
                 status=STATUS, research_only=True, independent_forward_validation='PENDING',
                 source_case=list(CASE), source_run=GRID_RUN, capacity_study=CAPACITY_RUN,
                 single_trade_sensitivity=SENSITIVITY_RUN, entry_point='tools.soxs_template.z1_low_frequency_champion',
                 parameters=config, parameter_sha256=config_sha, run=str(folder),
                 from_date=windows['full'][0], through_date=windows['full'][1], scenarios=scenarios,
                 evidence=evidence, source_sha256=hashes))
        pointer = dict(id=ID, record=REGISTRATION.name, research_only=True, sha256=digest(REGISTRATION))
        if ACTIVE.exists() and read_json(ACTIVE) != pointer:
            raise ValueError('低频冠军活动指针与登记不一致')
        if not ACTIVE.exists():
            save(ACTIVE, pointer)
    return REGISTRATION


if __name__ == '__main__':
    print(freeze(), flush=True)
