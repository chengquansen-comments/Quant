"""Compare wider first quotes with the registered V5 on the same minute tape."""

from datetime import datetime
import inspect
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_independent_v5_limits as v5
from . import weather_v5_limit_session_plan as plan
from .backtest_catalog import read_json
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


STUDY = 'weather_v5_wider_limit_gap'
GAPS_BPS = (50, 100, 150, 200, 300)
RECENT_INPUTS = (
    ('2026-11-20', '2026-11-23', 'v5_limits_20261124_inputs'),
    ('2026-11-23', '2026-11-24', 'v5_limits_20261125_inputs'),
    ('2026-11-24', '2026-11-25', 'v5_limits_20261126_regular_close'),
)


def wider_replay(gap_bps):
    # Keep the frozen execution class and portfolio replay reusable without editing either module.
    code = inspect.getsource(v5.limit.Exchange)
    original = "offset = self.offset if role=='short' else .005"
    if code.count(original) != 1:
        raise ValueError('Could not identify the V5 first quote rule')
    namespace = {**vars(v5.limit), 'first_offset': gap_bps / 10_000}
    exec(compile(code.replace(original, 'offset = first_offset'), '<V5 wider first quote>', 'exec'), namespace)
    return local_variant(v5.replay, 'exchange = limit.Exchange(', 'exchange = WiderExchange(',
                         {'WiderExchange': namespace['Exchange']})


def execution_counts(orders):
    filled = [o for o in orders if o['fills']]
    return dict(orders=len(orders), filled=len(filled), fully_filled=sum(o['status'] == 'FILLED' for o in orders),
                first=sum(o['fills'][0]['phase'] == 'pre' for o in filled),
                second=sum(o['fills'][0]['phase'] == 'regular' for o in filled), missed=len(orders)-len(filled))


def orders_between(orders, window):
    left, right = window
    rows = [o for o in orders if left <= o['date'] <= right]
    return dict(overall=execution_counts(rows),
                short=execution_counts([o for o in rows if o['leg'] == 'short']),
                long=execution_counts([o for o in rows if o['leg'] == 'long']))


def run():
    record, _, record_path = load_active(v5.ACTIVE, version=v5.VERSION)
    baseline_folder = Path(record['ledger']).parent
    original_protocol = read_json(baseline_folder/'protocol.json')
    original_results = read_json(baseline_folder/'results.json')
    bound = read_json(v5.ROOT/'backtest_catalog'/baseline_folder.name/'backtest_record.json')
    verify_hashes({str(baseline_folder/name): digest for name, digest in bound['artifacts_sha256'].items()})
    if original_results['protocol_sha256'] != sha(baseline_folder/'protocol.json'):
        raise ValueError('Registered baseline protocol does not match its results')

    reports = v5.ROOT/'reports'
    latest = reports/'v5_limits_20261126_plan.json'
    latest_data = read_json(latest)
    verify_hashes(latest_data['source_sha256'])
    frozen = v5.load_bundle()
    windows = dict(original_protocol['windows'])
    native_days = [d for d in frozen['sample'] if windows['native'][0] <= d <= windows['native'][1]]
    if len(native_days) != 82:
        raise ValueError('Registered real-contract window does not contain 82 sessions')
    windows.update(etf_proxy=[frozen['sample'][0], frozen['previous'][native_days[0]]],
                   native_early=[native_days[0], native_days[54]], native_late=[native_days[55], native_days[-1]],
                   latest_three=['2026-11-23', '2026-11-25'])
    costs = original_protocol['costs']
    evidence = {**record['inputs'], **record['evidence'], **latest_data['source_sha256'], **frozen['v5_hashes'],
                str(latest): sha(latest), str(record_path): sha(record_path), str(Path(__file__).resolve()): sha(__file__),
                str(Path(plan.__file__).resolve()): sha(plan.__file__), str(Path(v5.limit.__file__).resolve()): sha(v5.limit.__file__),
                str(baseline_folder/'protocol.json'): sha(baseline_folder/'protocol.json'),
                str(baseline_folder/'results.json'): sha(baseline_folder/'results.json')}
    verify_hashes(evidence)
    stamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder = v5.ROOT/'research'/f'{STUDY}_{stamp}'
    save(folder, 'protocol.json', dict(strategy_id=STUDY, baseline=v5.VERSION, baseline_sha256=sha(record_path),
        parameters=dict(first_gap_bps=GAPS_BPS, second_gap_bps=0, applied_to=['short', 'long'],
                        frozen_strategy_parameters=v5.PARAMETERS), windows=windows, costs=costs,
        initial_equity=original_protocol['initial_equity'],
        data_visibility=dict(as_of='2026-11-25', registered_contract_sessions=82, hashes=evidence),
        execution='两腿前收盘定方向和数量，买单第一档低于前收盘，卖单高于前收盘。开盘第二档沿用 V5，常规收盘失效。'
                  '完整保留有成交分钟严格越价、价格档位、下单时点、资金费、四份归位、复利和开盘仓位上限。'
                  '早期 ETF 代理段沿用封存规则。沿用基础撮合，不附加排队或分钟成交量限制。',
        scoring='真实合约原 82 日主对照。报告收益、收盘最大回撤、Calmar、两档成交和开盘最大仓位。'
                '四成本中最小的 Calmar 改善用于排序。分看前55日、后27日的稳定性，并单列最近3日。'
                '所有区间均为历史检验，最近3日仅作补充。'))
    protocol_hash = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)

    try:
        for prior, day, directory in RECENT_INPUTS:
            plan.PRIOR, plan.DAY, plan.COLLECTED = prior, day, reports/directory
            bundle = plan.market_extension(frozen)
            frozen = plan.native_extension(frozen, bundle, read_json(plan.COLLECTED/'binance_completed_session.json'))
            print('DATA', day, flush=True)

        variants = {bps: wider_replay(bps) for bps in GAPS_BPS}
        scenario_results = {}
        for scenario in costs:
            results = {}
            inputs = v5.scenario_inputs(frozen, scenario)
            for bps, replay in variants.items():
                book, _, market, orders, *_ = replay(frozen, inputs)
                if book['status'] != 'ok':
                    raise ValueError(f'{scenario} {bps} replay failed: {book.get("failure")}')
                metrics = v5.limit.lab.metrics(book['ledger'], windows)
                frozen_history = [row for row in book['ledger'] if row['date'] < v5.FIRST]
                if bps == GAPS_BPS[0]:
                    expected = record['scenarios'][scenario]
                    if {key: metrics[key] for key in expected} != expected:
                        raise ValueError(f'{scenario} registered V5 baseline did not reproduce')
                    baseline_history = frozen_history
                elif frozen_history != baseline_history:
                    raise ValueError(f'{scenario} {bps} changed the ETF proxy prefix')
                native = [r for r in book['ledger'] if windows['native'][0] <= r['date'] <= windows['native'][1]]
                peak_open = max(max(r['gross_open'], r['gross_post_open'],
                                    r['units']*market[r['date']]['group_gross']/(r['units']*market[r['date']]['after_group']+r['cash']))
                                for r in native)
                results[str(bps)] = dict(metrics=metrics, peak_open_gross_native=peak_open,
                    execution={w:orders_between(orders, windows[w]) for w in ('native', 'native_early', 'native_late', 'latest_three')})
                print('DONE', scenario, bps, f'{metrics["native"]["return_in_window"]:.4%}', flush=True)
            scenario_results[scenario] = results

        robustness = {str(bps): min(rows[str(bps)]['metrics']['native']['calmar'] - rows['50']['metrics']['native']['calmar']
                                   for rows in scenario_results.values()) for bps in GAPS_BPS}
        result = dict(strategy_id=STUDY, protocol_sha256=protocol_hash, baseline_verified=True, windows=windows,
                      scenarios=scenario_results, worst_cost_calmar_delta=robustness)
        save(folder, 'results.json', result)
        lines = ['# 半导体 V5 扩大第一档价差', '',
                 '|第一档价差|真实合约收益|最大收盘回撤|Calmar|第一档成交|第二档成交|未成交|压力成本收益|',
                 '|---|---:|---:|---:|---:|---:|---:|---:|']
        for bps in GAPS_BPS:
            main = scenario_results['main'][str(bps)]
            row, fills = main['metrics']['native'], main['execution']['native']['overall']
            stress = scenario_results['stress'][str(bps)]['metrics']['native']['return_in_window']
            lines.append(f'|{bps/100:g}%|{row["return_in_window"]:.2%}|{row["drawdown"]:.2%}|{row["calmar"]:.3f}|'
                         f'{fills["first"]}/{fills["orders"]}|{fills["second"]}/{fills["orders"]}|{fills["missed"]}|{stress:.2%}|')
        atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))
    except Exception as exc:
        save(folder, 'failed_run.json', dict(protocol_sha256=protocol_hash, error=type(exc).__name__, detail=str(exc)))
        raise
    print('COMPLETE', folder, flush=True)


if __name__ == '__main__':
    run()
