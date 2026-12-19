"""Verify and register the selected V5 research champion."""
import hashlib
from datetime import datetime
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import weather_independent_v4 as v4, weather_independent_v5 as v5
from .backtest_catalog import catalog_lock, read_json
from .current_independent_monitor import load_active, load_record
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .register_weather_independent_v4 import load_run

ROOT = v5.ROOT
SOURCE = 'weather_v4_soxl_minute_portfolio_20261123T135844_073373Z'
SOURCE_HASH = '5b6a75d678e03b60441bb4bf7be3dd4d036eabecb7dfade9f3af3cb82da09d6e'
SELECTED = 'minute1'


def active_record():
    if not v5.ACTIVE.is_file():
        return None
    record, _, path = load_active(v5.ACTIVE,version=v5.VERSION)
    if record.get('source_runs')!=[SOURCE] or record.get('selected')!=SELECTED:
        raise ValueError('Existing V5 registration has a different research source')
    return path


def register():
    if existing := active_record():
        return existing
    parent, _, parent_path = load_active(v4.ACTIVE,version=v4.VERSION)
    source, comparison, artifacts = load_run(SOURCE,SOURCE_HASH)
    source_folder = ROOT/'research'/SOURCE
    artifacts.update({str(source_folder/f):v for f,v in comparison['ledger_hashes'].items()})
    inputs = {**source['data_visibility']['hashes'],**artifacts,str(parent_path):source['baseline_sha256'],
              v5.__file__:sha(v5.__file__),str(Path(__file__).resolve()):sha(__file__)}
    verify_hashes(inputs)
    if (parent['id']!=source['baseline'] or source['costs']!=v5.COSTS or
            source['parameters']['size']!=v5.SIZE or source['parameters']['stop']!=v5.STOP or
            v5.DELAY not in source['parameters']['latencies']):
        raise ValueError('V5 parameters differ from parent or study')

    stamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder = ROOT/'research'/f'weather_independent_v5_champion_{stamp}'
    windows = source['windows']
    save(folder,'protocol.json',dict(strategy_id=v5.VERSION,baseline=parent['id'],baseline_sha256=sha(parent_path),
         selected=SELECTED,source_runs=[SOURCE],parameters=v5.PARAMETERS,windows=windows,costs=v5.COSTS,
         initial_equity=source['initial_equity'],data_visibility=dict(as_of=windows['full'][1],hashes=inputs),
         execution=source['execution'],scoring='按用户确认的 V5 固定分钟止损配置，复现四成本组合指标、'
             '主成本和压力成本逐日账本、历史总敞口上下界及末日份额持仓。'))
    protocol_hash = sha(folder/'protocol.json')
    try:
        bundle = v5.load_bundle()
        assert [bundle['sample'][0],bundle['sample'][-1]]==windows['full']
        nights,_ = v5.minute.first.overnight.load(bundle)
        marks = {'SOXS':bundle['etf_soxs'],'SOXL':bundle['etf_soxl'],'SPY':bundle['market']['SPY']}
        results = {}
        for scenario in v5.COSTS:
            prepared = v5.scenario_inputs(bundle,scenario)
            if scenario=='main':
                book,state,market,fills,night_fills = v5.replay_with_snapshot(bundle,prepared)
            else:
                book,market,fills,night_fills = v5.replay(bundle,prepared)
            if book['status']!='ok':
                raise ValueError(f'Invalid V5 ledger in {scenario}')
            ledger = book['ledger']
            metrics = v5.minute.first.v3_study.metrics(ledger,windows)
            risk = v5.minute.first.exposure_check(ledger,market,marks)
            overnight = v5.minute.overnight_check(nights,market,book,night_fills)
            frozen = comparison['results'][scenario][SELECTED]
            if (metrics!=frozen['metrics'] or risk!=frozen['risk'] or overnight!=frozen['overnight']
                    or risk['unresolved'] or overnight['days_over']):
                raise ValueError(f'V5 metrics or exposure do not match the frozen study in {scenario}')
            daily = f'{scenario}_{SELECTED}_ledger.json'
            if daily in comparison['ledger_hashes']:
                assert dict(daily=ledger,fills=fills)==read_json(source_folder/daily)
            results[scenario] = dict(metrics=metrics,risk=risk,overnight=overnight)
            if scenario=='main':
                save(folder,'ledger.json',book)
                save(folder,'state.json',state)
            print('VERIFY',scenario,flush=True)
        atomic_write(folder/'report.md', ('# 半导体晴雨 V5 研究冠军\n\n'
            '每份长腿原计划回补 SOXS 至现金时允许在同一开盘用本长腿净值最多 25% 做空 SOXL，'
            '名义上限是原回补释放的 SOXS 名义。新开真实合约以 12% 标记价触发止损，'
            '首个允许成交分钟从触发后一分钟起计算。开盘总名义上限为 170%。\n').encode())
        save(folder,'results.json',dict(strategy_id=v5.VERSION,protocol_sha256=protocol_hash,
                                        selected=SELECTED,scenarios=results))
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=protocol_hash,error=type(exc).__name__,detail=str(exc)))
        raise
    evidence = {str(folder/n):sha(folder/n) for n in ('protocol.json','ledger.json','state.json','results.json')}
    record = dict(id=v5.VERSION,parent_id=parent['id'],source_runs=[SOURCE],selected=SELECTED,
        research_only=True,status='USER_SELECTED_RESEARCH_CHAMPION',parameters=v5.PARAMETERS,
        parameter_sha256=hashlib.sha256(canonical(v5.PARAMETERS)).hexdigest(),inputs=inputs,evidence=evidence,
        snapshot=str(folder/'state.json'),ledger=str(folder/'ledger.json'),from_date=windows['full'][0],
        through_date=windows['full'][1],scenarios={s:r['metrics'] for s,r in results.items()})
    registry = v5.ACTIVE.parent
    with catalog_lock(registry):
        if existing := active_record():
            return existing
        path = registry/f'{v5.VERSION}_{stamp}.json'
        save(registry,path.name,record)
        pointer = dict(id=v5.VERSION,record=path.name,sha256=sha(path),research_only=True)
        load_record(registry,pointer)
        save(registry,v5.ACTIVE.name,pointer)
    return path


if __name__=='__main__':
    print(register(),flush=True)
