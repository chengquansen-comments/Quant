"""Remove XSD capital sleeves and compare two-gauge versus original shared weather gates."""
import datetime as dt
import inspect
from types import FunctionType, SimpleNamespace
from unittest.mock import patch

from tools.data_center.storage import UTC
from . import weather_soxs_long_champion as champion
from .current_independent_monitor import load_active
from .outer_research_study import save, sha
from .weather_soxs_long_sizes_study import replace, short_variant
from .weather_v2_execution_study import WINDOWS
from .weather_v2_long_search import local_variant


v2, full = champion.v2, champion.full
GAUGES = ('SOXX','SMH')


def portfolio():
    original = v2.engine.portfolio_replay
    source = inspect.getsource(original)
    body = source.replace('w / 3','w / 2').replace('range(3)','range(2)').replace('range(6)','range(4)')
    body = replace(body,'[0.] * 6','[0.] * 4')
    body = replace(body,'[False] * 3','[False] * 2')
    body = replace(body,'values[:3]), math.fsum(values[3:])','values[:2]), math.fsum(values[2:])')
    body = replace(body,'values[i] / leg_values[i // 3] * GOAL[i // 3]',
                        'values[i] / leg_values[i // 2] * GOAL[i // 2]')
    body = replace(body,'slice(0, 3), slice(3, 6)','slice(0, 2), slice(2, 4)')
    body = replace(body,'GOAL[i] / 3','GOAL[i] / 2')
    return local_variant(original,source,body,{'GOAL':champion.PARAMETERS['leg_weights'],'EQUAL':(.5,.5)})


def weather_gates(bundle):
    bridge = v2.mix.sizes.previous
    recent = v2.mix.recent
    manifest = next((champion.REFRESH/'recent_bounded').glob('*/manifest.json'))
    with patch.object(recent,'END',bundle['end']), patch.object(recent,'SNAPSHOT',manifest):
        _, probed = v2.observe(bridge.inputs,{bridge.inputs:lambda r:(r['sector'],r['base'],r['year'])})
    features,base,year = probed[bridge.inputs]
    flags = bridge.raw_flags
    two_flags = FunctionType(flags.__code__,{**flags.__globals__,'SCALES':('QQQ','XLK')})
    original_strict = recent.trace_candidate
    two_strict = FunctionType(original_strict.__code__,
        {**original_strict.__globals__,'three':SimpleNamespace(SYMBOLS=GAUGES)})
    days = bundle['days']
    guard = {d:{'cap':None} for d in bundle['ends']}
    prices = {key:[r['close'] for r in bundle['prices'][s]]
              for key,s in {'QQQ':'SOXX','QQQE':'XSD','XLK':'SMH'}.items()}
    schedules = {}
    diagnostics = {}
    for count,keys,rule,flag_fn in ((3,v2.three.SYMBOLS,original_strict,flags),(2,GAUGES,two_strict,two_flags)):
        used = prices if count==3 else {key:prices[key] for key in ('QQQ','XLK')}
        raw = {d:row['breadth'] for d,row in flag_fn(days,used,bundle['ends']).items()}
        active,starts = bridge.bridge(days,raw,guard)
        strict = rule(days,features,base,year,'total',count,False)
        levels = {}
        for s in keys:
            ordinary,old = bundle['schedules'][s]
            level = {d:max(1. if strict[s][d]['extra_active'] else 0.,.75 if active[d] else 0.,
                           .25 if ordinary[d]['active'] else 0.) for d in days}
            if count==3:
                assert level==old
            levels[s] = ordinary,level
        schedules[count] = levels
        diagnostics[count] = dict(intraweek_75_entries=sum(d>=bundle['start'] for d in starts),
            intraweek_75_sessions=sum(active[d] for d in bundle['sample']),
            full_cover_sessions={s:sum(strict[s][d]['extra_active'] for d in bundle['sample']) for s in GAUGES})
    return {**bundle['schedules'],**schedules[2]},diagnostics


def run():
    bundle = champion.load_bundle()
    record,_,path = load_active(champion.ACTIVE,version=champion.VERSION)
    schedules,diagnostics = weather_gates(bundle)
    paired = {**bundle,'schedules':schedules}
    replay = portfolio()
    days = bundle['sample']
    windows = {k:WINDOWS[k] for k in ('d2019','d2021','d2022')}
    windows.update(full=(bundle['start'],bundle['end']), since2024=('2024-01-01',bundle['end']),
                   native=(full.FIRST,bundle['end']), covid=('2020-02-19','2020-04-30'))
    indices = [v2.three.SYMBOLS.index(s) for s in GAUGES]
    config = short_variant('base',None)
    results = {}
    for scenario,(neutral,slip,_) in v2.base.SCENARIOS.items():
        original = v2.scenario_inputs(bundle,scenario)
        baseline = champion.short_inputs(bundle,original,neutral,slip)
        longs = champion.long_inputs(bundle,baseline,scenario)
        book = champion.fixed_replay(bundle,{**baseline,'new_long':longs})
        metrics = full.score(book['ledger'],windows)
        assert all(metrics[k]==record['scenarios'][scenario][k] for k in ('full','since2024','native'))
        if scenario=='main':
            assert book==v2.three.read(record['ledger'])
        results[scenario] = dict(base=metrics)
        for case,inputs in (
            ('remove_xsd_sleeves',baseline),
            ('remove_xsd_everywhere',champion.short_inputs(paired,original,neutral,slip,config)),
        ):
            parts = [inputs['short_series'][i] for i in indices]+[longs[s]['ledger'] for s in GAUGES]
            blocked = {d:[inputs['blocked'][d][i] for i in indices] for d in days}
            deploy = {d:[inputs['deploy'][d][i] for i in indices] for d in days}
            fees = [inputs['fees'][i] for i in (*indices,*(3+i for i in indices))]
            two = replay(days,parts,blocked,deploy,fees)
            assert len(two['units'])==4 and all(len(r['sleeve_nav'])==4 for r in two['ledger'])
            assert all(r==0. for t in two['transfers'] for r in t['reserves'][2:])
            results[scenario][case] = full.score(two['ledger'],windows)
        print(scenario,'complete',flush=True)
    folder = v2.three.ROOT/'research'/dt.datetime.now(UTC).strftime('weather_two_gauge_%Y%m%dT%H%M%S_%fZ')
    save(folder,'results.json',dict(windows=windows,results=results,gate=diagnostics,gauges=GAUGES,
         market_inputs=bundle['native_hashes'],signal_inputs=bundle['hashes'],baseline_sha256=sha(path),code_sha256=sha(__file__)))
    print('COMPLETE',folder,flush=True)


if __name__ == '__main__':
    run()
