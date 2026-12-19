"""Pair D1 indicator entries with causal five-minute indicator exits."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from inspect import getsource
from itertools import product
from pathlib import Path
from statistics import median
from types import FunctionType

from tools.data_center.storage import UTC, atomic_write
from . import d1_parameter_study as d1_params
from . import d1_intraday as d1, d1_inputs as sip
from . import dual_tactical_indicators as basis, dual_tactical_shorts as direct
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


STUDY = 'd1_indicator_exit_study'
SOURCE = 'd1_parameter_study_20261126T074609_838213Z'
PARENTS = {'d1': 'original', 'first90': 'combo_90_SL8%_TP6%-8%'}
MODES = {'two': '两项转强', 'three': '三项转强', 'positive': '三项转强且 MACD 柱非负', 'oversold': '超卖后反弹'}
LEVELS = dict(rsi=50, z=-.5, macd_rises=2, oversold_bars=6, oversold_rsi=30,
              oversold_z=-2., rebound_rsi=5., rebound_z=.50)
EXIT = 'indicator_exit'


def triggers(market, features):
    bars = market['minutes']
    start = bars[0]['time']
    stop = bars[-1]['time'] + direct.MIN - direct.CLOSE_LEAD*direct.MIN
    output = {name: [] for name in MODES}
    for t in range(start+basis.FIVE, stop, basis.FIVE):
        today, prior, older = (features[t-i*basis.FIVE] for i in range(3))
        rising_hist = today['hist'] > prior['hist'] > older['hist']
        rising_rsi = today['rsi'] >= LEVELS['rsi'] and today['rsi'] > prior['rsi']
        rising_z = today['z'] >= LEVELS['z'] and today['z'] > prior['z']
        votes = sum((rising_hist, rising_rsi, rising_z))
        lookback = [features[t-i*basis.FIVE] for i in range(1, LEVELS['oversold_bars']+1)]
        low_rsi = min(p['rsi'] for p in lookback)
        low_z = min(p['z'] for p in lookback)
        exhausted = (rising_hist and (low_rsi <= LEVELS['oversold_rsi'] or low_z <= LEVELS['oversold_z'])
                     and today['rsi']-low_rsi >= LEVELS['rebound_rsi'] and today['rsi'] > prior['rsi']
                     and today['z']-low_z >= LEVELS['rebound_z'] and today['z'] > prior['z'])
        flags = (votes >= 2, votes == 3, votes == 3 and today['hist'] >= 0., exhausted)
        for name, flag in zip(output, flags, strict=True):
            if flag:
                output[name].append((t-start)//direct.MIN)
    return output


def close_scanner(params, indicator, fixed_profit):
    if fixed_profit:
        base = d1_params.scanner(params)
    else:
        code = getsource(direct.scan_day)
        edits = (('target = .08 if gap>=GAP else .12', 'target = None'),
                 ("elif bars[a]['low']<=p['price']*(1-p['target']):",
                  "elif p['target'] is not None and bars[a]['low']<=p['price']*(1-p['target']):"))
        updated = code
        for before, after in edits:
            if updated.count(before) != 1:
                raise ValueError('Unexpected D1 price-exit code')
            updated = updated.replace(before, after)
        base = local_variant(direct.scan_day, code, updated, {'STOP': params['stop'],
                             'entry_order': lambda market, rule: market['entries'].get(rule)})

    def run(markets, rule, assets, nav, **costs):
        market = markets['SOXL']
        if market['entries'][rule] is None:
            return dict(close_equity=nav, intraday_low=nav, peak_gross=0.), []
        return d1.scan(market, 'SOXL', rule, EXIT if indicator else None, nav, costs, base)

    return run


def prepare(market, features, relative, params):
    standard = d1_params.decorate(market, features, relative, params)
    catalog = {day: triggers(m['SOXL'], features) for day, m in standard.items()
               if m['SOXL']['entries']['daily_sector'] is not None}
    return standard, catalog


def with_exits(prepared, catalog, mode):
    if mode is None:
        return prepared
    return {day: {'SOXL': {**m['SOXL'], 'exits': {EXIT: catalog.get(day, {}).get(mode, [])}}}
            for day, m in prepared.items()}


def inputs(evidence, early):
    root = direct.ROOT
    calendar = direct.mark_inputs.schedule(direct.mark_inputs.PREVIOUS, direct.LAST)
    with ThreadPoolExecutor(max_workers=4) as pool:
        trades_job = pool.submit(direct.load_asset, 'SOXL', calendar)
        marks_job = pool.submit(basis.historical_marks, 'SOXL', calendar)
        sip_job = pool.submit(sip.load)
        july_job = pool.submit(d1_params.early_input, early)
        trades, trades_hash = trades_job.result()
        closes, marks_hash = marks_job.result()
        sessions_sip, _, _, daily, sip_hash = sip_job.result()
        july, july_features, july_hash = july_job.result()
    if any(evidence.get(p) != digest for source in (trades_hash, marks_hash, sip_hash, july_hash) for p, digest in source.items()):
        raise ValueError('Unsealed D1 input')
    assemble = FunctionType(direct.assemble.__code__, {**direct.assemble.__globals__, 'ASSETS': ('SOXL',)})
    market, single = assemble({'SOXL': trades}, calendar, root/'research'/direct.CASE_SOURCE/'session_inputs.json')
    if tuple(sessions_sip) != (*market, direct.CASE):
        raise ValueError('Inconsistent D1 session coverage')
    weekend = read_json(root/'research'/d1.BASE/'case_weekend_marks.json')['SOXL']
    closes.update({r[0]+basis.FIVE: float(r[4]) for r in weekend})
    closes.update({r['time']+direct.MIN: r['close'] for r in single['SOXL']['minutes'] if (r['time']+direct.MIN)%basis.FIVE == 0})
    market[direct.CASE] = single
    relative = d1_params.close_returns(daily, (*july, *market), {20})
    return market, basis.technicals(closes), july, july_features, relative


def trade_summary(trades, daily, parent_daily):
    covers = [f for f in trades if f['side']=='cover']
    counts = Counter(f['reason'] for f in covers)
    indicator_days = [f['date'] for f in covers if f['reason']==EXIT]
    changes = [daily[d]-parent_daily[d] for d in indicator_days]
    return dict(counts=dict(counts), holding_minutes=median((f['timestamp']-f['entry_timestamp'])/direct.MIN for f in covers),
                indicator_days_improved=sum(x>1e-12 for x in changes),
                median_indicator_day_delta=median(changes) if changes else None)


def run():
    root = direct.ROOT
    _, protocol, previous, evidence = d1_params.bound(root, SOURCE)
    early, _, _, hashes = d1_params.bound(root, d1_params.EARLY)
    evidence.update(hashes)
    proof = Path(__file__).resolve()
    evidence[str(proof)] = sha(proof)
    verify_hashes(evidence)
    params = {name: protocol['parameters']['cases'][label] for name, label in PARENTS.items()}
    settings = [(None, True), (None, False), *product(MODES, (True, False))]
    cases = {f'{name}_{mode or "control"}_{"keep" if fixed else "no_tp"}': (name, mode, fixed)
             for name in PARENTS for mode, fixed in settings}
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder, 'protocol.json', dict(strategy_id=STUDY, source_run=SOURCE,
        baseline={name: label for name, label in PARENTS.items()}, initial_equity=1.,
        windows=protocol['windows'], costs=direct.COSTS, parameters=dict(entries=params, cases=cases, levels=LEVELS),
        data_visibility=dict(hashes=evidence, as_of=direct.LAST, signal='开仓和平仓均用已完结的 SOXLUSDT 5 分钟标记 K 线。'),
        execution='保持原三指标开仓和 SOXX 相对 QQQ 前收盘过滤。分别测试保留或取消机械止盈，'
                  '硬止损、日末回补、相同开仓成交和费用照旧。两项或三项转强使用 RSI 达 50 且上行、'
                  'Z-score 达 −0.5 且回升、MACD 柱连续两次上行。严格版另要求 MACD 柱非负。'
                  '超卖版要求过去六根 RSI ≤30 或 Z-score ≤−2，且三指标回升，RSI 和 Z-score 至少比各自低点高 5 和 0.50。'
                  '从已实际开仓之后首个满足指标回补的已完成 K 线开始，正常及压力分别按原一分钟或三分钟延迟，'
                  '使用第一个可成交分钟开价。已有价格退出先成交或同分钟成交时仍按价格退出。',
        scoring='用同入口的价格退出对照做同日比较。按 9 月底前两档成本最差的收益减 1.5 倍回撤排序，'
                '随后核对 10 月起与较早 7 月的历史窗。单列指标回补次数及剔除最佳日表现。'))
    digest = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)
    try:
        market, features, july, july_features, relative = inputs(evidence, early)
        prepared = {name: prepare(market, features, relative, p) for name, p in params.items()}
        earlier = {name: prepare(july, july_features, relative, p) for name, p in params.items()}
        outcomes = {cost: {} for cost in direct.COSTS}
        parents = {cost: {} for cost in direct.COSTS}
        for label, (name, mode, fixed) in cases.items():
            decorated = with_exits(*prepared[name], mode).copy()
            case = decorated.pop(direct.CASE)
            prior = with_exits(*earlier[name], mode)
            scan = close_scanner(params[name], mode, fixed)
            for cost, terms in direct.COSTS.items():
                row, ledger, changes = d1.evaluate(decorated, case, d1_params.CASE, terms, scan)
                row['july'] = d1_params.early_score(prior, scan, terms)
                entered = [(f['date'], f['timestamp']) for f in ledger['trades'] if f['side']=='short']
                if mode is None and fixed:
                    assert row == previous['scenarios'][cost][PARENTS[name]]
                    parents[cost][name] = (entered, changes)
                parent_entries, parent_changes = parents[cost][name]
                if entered != parent_entries:
                    raise ValueError(f'Entries diverged from same-entry baseline for {label}/{cost}')
                row['exits'] = trade_summary(ledger['trades'], changes, parent_changes)
                outcomes[cost][label] = row
        publication(folder, digest, cases, outcomes)
    except Exception as exc:
        save(folder, 'failed_run.json', dict(protocol_sha256=digest, error=type(exc).__name__, detail=str(exc)))
        raise
    print('COMPLETE', folder, flush=True)


def publication(folder, digest, cases, outcomes):
    screens, ranked = d1_params.select(outcomes, cases)
    save(folder, 'results.json', dict(strategy_id=STUDY, protocol_sha256=digest, baselines_verified=True,
        scenarios=outcomes, screening=screens, train_order=ranked))
    lines = ['# D1 三指标确认开仓与回补', '',
             '|开仓|回补指标|固定止盈|压力训练|压力 10 月起|压力全段|最大收盘回撤|指标回补次数|7 月前段压力收益|',
             '|---|---|---|---:|---:|---:|---:|---:|---:|']
    for key, (entry, mode, fixed) in cases.items():
        row = outcomes['stress'][key]
        m = row['metrics']
        label = '原 D1' if entry=='d1' else '首 90 分钟'
        lines.append(f'|{label}|{MODES.get(mode, "价格与时间")}|{"保留" if fixed else "取消"}|'
                     f'{m["train"]["return_in_window"]:.2%}|{m["holdout"]["return_in_window"]:.2%}|'
                     f'{m["full"]["return_in_window"]:.2%}|{m["full"]["drawdown"]:.2%}|'
                     f'{row["exits"]["counts"].get(EXIT, 0)}|{row["july"]["return_in_window"]:.2%}|')
    atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))


if __name__ == '__main__':
    run()
