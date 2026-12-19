"""Register the user-selected V4, after reproducing its sealed Calmar and exposure evidence."""
import hashlib
from datetime import datetime
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import weather_independent_v4 as v4, weather_leg_reset3_champion as v3
from . import weather_v3_timed_leverage as original
from .backtest_catalog import catalog_lock, read_json
from .current_independent_monitor import load_active, load_record
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


ROOT = v3.v2.three.ROOT
STUDY = 'weather_v3_capped_calmar_20261122T150819_299039Z'
AUDIT = 'weather_v3_capped_range_audit_20261122T151135_036539Z'
SELECTED = 'attack_125_cap170'


def load_run(name, result_hash):
    folder = ROOT/'research'/name
    binding = read_json(ROOT/'backtest_catalog'/name/'backtest_record.json')
    artifacts = {str(folder/file): digest for file,digest in binding['artifacts_sha256'].items()}
    if binding['artifacts_sha256']['results.json'] != result_hash:
        raise ValueError(f'Unexpected result for {name}')
    verify_hashes(artifacts)
    protocol, result = (read_json(folder/file) for file in ('protocol.json','results.json'))
    if result['protocol_sha256'] != artifacts[str(folder/'protocol.json')]:
        raise ValueError(f'Protocol binding mismatch for {name}')
    return protocol, result, artifacts


def register():
    if v4.ACTIVE.is_file():
        record, _, path = load_active(v4.ACTIVE, version=v4.VERSION)
        if record.get('source_runs') != [STUDY, AUDIT]:
            raise ValueError('Existing V4 has a different source')
        return path
    parent, _, parent_path = load_active(v3.ACTIVE, version=v3.VERSION)
    source, study, sources = load_run(STUDY, 'a863b0eb2168c62bc7ff5842602dbeac44db1e0a752e861644298089bde277a4')
    audited, audit, audit_sources = load_run(AUDIT, 'f71b0531a73bf12b3b75695e144d21d9e1572629ae182a41ccc0fb0a544245ef')
    path = ROOT/'research'/STUDY
    sources.update(audit_sources)
    sources.update({str(path/file): digest for file,digest in study['ledger_hashes'].items()})
    sources[str(path/'selection.json')] = study['selection_sha256']
    inputs = {**source['data_visibility']['hashes'], **audited['data_visibility']['hashes'],
              **sources, str(parent_path):source['baseline_sha256'],
              v4.__file__:sha(v4.__file__), str(Path(__file__).resolve()):sha(__file__)}
    verify_hashes(inputs)
    if (source['baseline'] != parent['id'] or audited['baseline_sha256'] != source['baseline_sha256']
            or audit['selected'] != SELECTED or study['selection']['robust_best'] != SELECTED
            or read_json(path/'selection.json')['selection']['robust_best'] != SELECTED):
        raise ValueError('Frozen V3 baseline or selected overlay mismatch')
    stamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder = ROOT/'research'/f'weather_independent_v4_champion_{stamp}'
    save(folder,'protocol.json',dict(strategy_id=v4.VERSION, baseline=parent['id'], baseline_sha256=sha(parent_path),
        parameters=v4.PARAMETERS, selected=SELECTED, source_runs=[STUDY,AUDIT], windows=source['windows'],
        initial_equity=source['initial_equity'], costs=source['costs'], execution=source['execution'],
        data_visibility=dict(as_of=source['windows']['full'][1], hashes=inputs),
        scoring='按用户选定的 1.25 倍择时加档和 170% 开盘总名义上限登记 V4。固定原参数和四种成本，'
                '复现逐段成绩及归档逐日净值，使用同一持仓价格核验的 200% 历史上界。'))
    protocol_hash = sha(folder/'protocol.json')
    try:
        bundle = v4.load_bundle()
        if [bundle['sample'][0],bundle['sample'][-1]] != source['windows']['full']:
            raise ValueError('V4 replay window mismatch')
        scenarios, upper_bounds = {}, {}
        for scenario in source['costs']:
            prepared = v4.scenario_inputs(bundle, scenario)
            if scenario == 'main':
                book, snapshot = v4.replay_with_snapshot(bundle,prepared)
            else:
                book = v4.fixed_replay(bundle,prepared)
            if book['status'] != 'ok':
                raise ValueError(f'V4 replay failed in {scenario}')
            metrics = original.metrics(book['ledger'],source['windows'])
            prior = study['results'][scenario][SELECTED]
            check = audit['results'][scenario]
            if (metrics != prior['metrics'] or metrics != check['metrics'] or
                    check['days_exceeding_or_unresolved'] or check['native_overnight']['days_over'] or
                    check['peak_upper'] > v4.PARAMETERS['gross_audit_limit']):
                raise ValueError(f'V4 metrics or exposure audit differs for {scenario}')
            scenarios[scenario] = metrics
            upper_bounds[scenario] = check['peak_upper']
            ledger_name = f'{scenario}_selected_ledger.json'
            if ledger_name in study['ledger_hashes'] and book['ledger'] != read_json(path/ledger_name):
                raise ValueError(f'V4 daily ledger differs in {scenario}')
            if scenario == 'main':
                if (snapshot['overlay']['next_open_multiple'] != prior['latest_target'] or
                        abs(snapshot['overlay']['gross_weight']-prior['last_actual_gross']) > 1e-10):
                    raise ValueError('V4 snapshot differs from frozen exposure')
                save(folder,'ledger.json',book)
                save(folder,'state.json',snapshot)
        atomic_write(folder/'report.md', ('# 半导体晴雨 V4 研究冠军\n\n'
            '原 V3 收盘总名义至少 90% 且允许加仓时，下一开盘将原组合按 1.25 倍配置。'
            '其他日期以原组合 1 倍为目标。开盘调仓后总名义封顶 170%，历史敞口审计线为 200%。\n').encode())
        save(folder,'results.json',dict(protocol_sha256=protocol_hash, strategy_id=v4.VERSION, scenarios=scenarios,
                                        session_exposure_upper=upper_bounds, source_runs=[STUDY,AUDIT]))
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=protocol_hash,error=type(exc).__name__,detail=str(exc)))
        raise
    evidence = {str(folder/name):sha(folder/name)
                for name in ('protocol.json','ledger.json','state.json','results.json')}
    record = dict(id=v4.VERSION,parent_id=parent['id'],source_runs=[STUDY,AUDIT],selected=SELECTED,
        research_only=True,status='USER_SELECTED_RESEARCH_CHAMPION',parameters=v4.PARAMETERS,
        parameter_sha256=hashlib.sha256(canonical(v4.PARAMETERS)).hexdigest(),
        inputs=inputs,evidence=evidence,snapshot=str(folder/'state.json'),ledger=str(folder/'ledger.json'),
        from_date=bundle['sample'][0],through_date=bundle['sample'][-1],scenarios=scenarios)
    registry = v4.ACTIVE.parent
    with catalog_lock(registry):
        if v4.ACTIVE.is_file():
            existing, _, existing_path = load_active(v4.ACTIVE, version=v4.VERSION)
            if existing.get('source_runs') != [STUDY,AUDIT]:
                raise ValueError('Concurrent V4 registration has different sources')
            return existing_path
        record_path = registry/f'{v4.VERSION}_{stamp}.json'
        save(registry,record_path.name,record)
        pointer = dict(id=v4.VERSION,record=record_path.name,sha256=sha(record_path),research_only=True)
        load_record(registry,pointer)
        save(registry,v4.ACTIVE.name,pointer)
    return record_path


if __name__ == '__main__':
    print(register(),flush=True)
