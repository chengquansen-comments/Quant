"""Selected V3 two-sleeve holdings with the original three-gauge risk gates."""
import datetime as dt
import hashlib
from pathlib import Path

from tools.data_center.storage import UTC, canonical
from . import weather_soxs_long_champion as parent, weather_two_gauge_study as two
from .outer_research_study import save, sha


v2, full = parent.v2, parent.full
VERSION = parent.VERSION + '-two-gauge-holdings'
PARAMETERS = {**parent.PARAMETERS,'holding_gauges':list(two.GAUGES),'risk_gauges':list(v2.three.SYMBOLS),
              'sleeve_weights':[.5,.5]}
ACTIVE = v2.REGISTRY/'active_independent_v3_two_gauge.json'
REFERENCE = v2.three.ROOT/'research/weather_two_gauge_legs_20261116T014743_359016Z/results.json'
INDICES = [v2.three.SYMBOLS.index(s) for s in two.GAUGES]
load_bundle = parent.load_bundle
scenario_inputs = parent.scenario_inputs


def portfolio_inputs(days, inputs):
    parts = [inputs['short_series'][i] for i in INDICES] + [inputs['new_long'][g]['ledger'] for g in two.GAUGES]
    blocked = {d:[inputs['blocked'][d][i] for i in INDICES] for d in days}
    deploy = {d:[inputs['deploy'][d][i] for i in INDICES] for d in days}
    fees = [inputs['fees'][i] for i in (*INDICES,*(3+i for i in INDICES))]
    return parts,blocked,deploy,fees


def fixed_replay(bundle, inputs):
    days = bundle['sample']
    return two.portfolio()(days,*portfolio_inputs(days,inputs))


def snapshot(bundle, inputs, book):
    padding = dict(units=[0.]*6,reserves=[0.]*6,ledger=[{**book['ledger'][-1],'sleeve_nav':[0.]*6}])
    for i,j in enumerate((*INDICES,*(3+k for k in INDICES))):
        for name in ('units','reserves'):
            padding[name][j] = book[name][i]
        padding['ledger'][-1]['sleeve_nav'][j] = book['ledger'][-1]['sleeve_nav'][i]
    state = parent.snapshot(bundle,inputs,padding)
    return {**state,'strategy_id':VERSION,'parameters':PARAMETERS,
            'sleeves':[s for s in state['sleeves'] if s['gauge'] in two.GAUGES]}


def run():
    from .current_independent_monitor import load_active, load_record

    old,_,parent_path = load_active(parent.ACTIVE,version=parent.VERSION)
    bundle = load_bundle()
    reference = v2.three.read(REFERENCE)
    assert reference['windows']['full']==[bundle['start'],bundle['end']]
    results = {}
    main = None
    for scenario in v2.base.SCENARIOS:
        inputs = scenario_inputs(bundle,scenario)
        book = fixed_replay(bundle,inputs)
        results[scenario] = full.score(book['ledger'],reference['windows'])
        assert results[scenario]==reference['results'][scenario]['two_two']
        if scenario=='main':
            main = book,snapshot(bundle,inputs,book)
    stamp = dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder = v2.three.ROOT/'research'/('weather_two_gauge_champion_'+stamp)
    save(folder,'ledger.json',main[0])
    save(folder,'state.json',main[1])
    save(folder,'results.json',results)
    record_path = v2.REGISTRY/f'{VERSION}_{stamp}.json'
    record = dict(id=VERSION,parent_id=old['id'],research_only=True,status='USER_SELECTED_RESEARCH_CHAMPION',
        parameters=PARAMETERS,parameter_sha256=hashlib.sha256(canonical(PARAMETERS)).hexdigest(),
        inputs={**old['inputs'],**{str(p):sha(p) for p in (Path(__file__),Path(two.__file__),parent_path,REFERENCE)}},
        evidence={str(p):sha(p) for p in (folder/'ledger.json',folder/'state.json',folder/'results.json')},
        snapshot=str(folder/'state.json'),ledger=str(folder/'ledger.json'),from_date=bundle['start'],
        through_date=bundle['end'],scenarios=results)
    save(record_path.parent,record_path.name,record)
    pointer = dict(id=VERSION,record=record_path.name,sha256=sha(record_path),research_only=True)
    load_record(ACTIVE.parent,pointer)
    save(ACTIVE.parent,ACTIVE.name,pointer)
    print('COMPLETE',folder,flush=True)


if __name__ == '__main__':
    run()
