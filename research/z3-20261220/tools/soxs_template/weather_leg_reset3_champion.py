"""Selected V3 with a three-point leg trigger and a four-sleeve reset."""
import datetime as dt
import hashlib
from pathlib import Path
from types import FunctionType

from tools.data_center.storage import UTC, canonical
from . import weather_two_gauge_champion as parent, weather_two_gauge_leg_reset_study as reset
from .outer_research_study import save, sha


v2, full = parent.v2, parent.full
VERSION = parent.VERSION + '-leg-reset3'
PARAMETERS = {**parent.PARAMETERS,'rebalance_band':.03,'rebalance_trigger':'leg_weight_only',
              'rebalance_reset':'all_four_target_weights'}
ACTIVE = v2.REGISTRY/'active_independent_v3_leg_reset3.json'
REFERENCE = v2.three.ROOT/'research/weather_two_gauge_leg_reset_band_20261116T041027_640192Z/results.json'
load_bundle = parent.load_bundle
scenario_inputs = parent.scenario_inputs


def portfolio():
    base = reset.leg_reset_portfolio()
    return FunctionType(base.__code__,{**base.__globals__,'BAND':PARAMETERS['rebalance_band']+1e-12})


def fixed_replay(bundle, inputs):
    days = bundle['sample']
    return portfolio()(days,*parent.portfolio_inputs(days,inputs))


def run():
    from .current_independent_monitor import load_active, load_record

    old,_,old_path = load_active(parent.ACTIVE,version=parent.VERSION)
    reference = v2.three.read(REFERENCE)
    assert reference['baseline_sha256']==sha(old_path)
    bundle = load_bundle()
    windows = reference['windows']
    assert windows['full']==[bundle['start'],bundle['end']]
    scenarios = {}
    main = None
    for scenario in v2.base.SCENARIOS:
        inputs = scenario_inputs(bundle,scenario)
        book = fixed_replay(bundle,inputs)
        scenarios[scenario] = full.score(book['ledger'],windows)
        assert scenarios[scenario]==reference['results'][scenario]['3']['metrics']
        if scenario=='main':
            state = parent.snapshot(bundle,inputs,book)
            main = book,{**state,'strategy_id':VERSION,'parameters':PARAMETERS}
    stamp = dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder = v2.three.ROOT/'research'/('weather_leg_reset3_champion_'+stamp)
    save(folder,'ledger.json',main[0])
    save(folder,'state.json',main[1])
    save(folder,'results.json',scenarios)
    record_path = v2.REGISTRY/f'{VERSION}_{stamp}.json'
    record = dict(id=VERSION,parent_id=old['id'],research_only=True,status='USER_SELECTED_RESEARCH_CHAMPION',
        parameters=PARAMETERS,parameter_sha256=hashlib.sha256(canonical(PARAMETERS)).hexdigest(),
        inputs={**old['inputs'],**{str(p):sha(p) for p in
                (Path(__file__),Path(reset.__file__),Path(reset.simplify.__file__),old_path,REFERENCE)}},
        evidence={str(p):sha(p) for p in (folder/'ledger.json',folder/'state.json',folder/'results.json')},
        snapshot=str(folder/'state.json'),ledger=str(folder/'ledger.json'),from_date=bundle['start'],
        through_date=bundle['end'],scenarios=scenarios)
    save(record_path.parent,record_path.name,record)
    pointer = dict(id=VERSION,record=record_path.name,sha256=sha(record_path),research_only=True)
    load_record(ACTIVE.parent,pointer)
    save(ACTIVE.parent,ACTIVE.name,pointer)
    print('COMPLETE',folder,flush=True)


if __name__=='__main__':
    run()
