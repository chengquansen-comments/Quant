"""Selected V3 book with one-times long targets routed to one-third SOXS shorts."""
import hashlib
import inspect
from pathlib import Path

from tools.data_center.storage import canonical
from . import weather_bn_substitute_full_study as full
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


v2, common = full.v2, full.short_window
PARENT = full.champion.VERSIONS['v3']
VERSION = PARENT.VERSION + '-long-soxs-third'
PARAMETERS = {**PARENT.PARAMETERS,'long_one_times_symbol':'SOXSUSDT',
              'long_one_times_side':'short','long_one_times_nominal_multiplier':1/3}
ACTIVE = v2.REGISTRY/'active_independent_v3_long_soxs.json'
DATA = v2.three.ROOT/'smh_perp_inputs'
MARKET = DATA/'substitute_bn_20260729_20261113'
REFRESH = DATA/'cohort_bn_refresh_20261114T091722_841998Z'
REFERENCE = v2.three.ROOT/'research/weather_bn_substitute_full_20261116T003710_918217Z/results.json'


def load_bundle():
    refreshed, views = v2.observe(common.refresh_bundle,
        {common.refresh_bundle:lambda r:(r['market'],r['distributions'])},
        full.champion.load_bundle(),REFRESH)
    market,trades,funding,evidence = common.load_market(MARKET,refreshed['end'])
    etf,dividends = views[common.refresh_bundle]
    return {**refreshed,'native_marks':market,'native_trades':trades,'native_funding':funding,
            'native_hashes':evidence,'etf_soxs':{r['date']:r for r in refreshed['bars']},
            'etf_soxl':etf['SOXL'],'etf_dividends':dividends}


def short_inputs(bundle, base, neutral, slip, short_config=None):
    source = inspect.getsource(common.short_inputs)
    modified = source.replace('series, statuses = [], {}','series, statuses, accounts = [], {}, {}')
    modified = modified.replace('statuses[gauge] = status','statuses[gauge] = status\n        accounts[gauge] = result')
    modified = modified.replace("'deploy': deploy}","'deploy': deploy, 'accounts': accounts, 'native_status': statuses}")
    run = local_variant(common.short_inputs,source,modified) if short_config is None else short_config(source,modified)
    return run(bundle,base,bundle['native_marks']['SOXS'],bundle['native_trades']['SOXS'],
               bundle['native_funding']['SOXS'],neutral,slip)


def long_inputs(bundle, inputs, scenario, fraction=1/3, replay=None):
    neutral,_,cash_yield = v2.base.SCENARIOS[scenario]
    carry = {d:bundle['carry'][d] if cash_yield and d<full.FIRST else 0. for d in bundle['sample']}
    dividends = bundle['etf_dividends']
    if replay is None:
        replay = full.inverse_proxy_replay()
    return {s:replay({**bundle,'market':{**bundle['market'],s:bundle['etf_soxs'],'SOXL':bundle['etf_soxl']},
        'distributions':{**bundle['distributions'],s:dividends['SOXS'] if neutral else {},'SOXL':dividends['SOXL']}},
        s,carry,inputs['fees'][3],bundle['native_marks'],bundle['native_trades'],bundle['native_funding'],
        'SOXS',fraction) for s in v2.three.SYMBOLS}


def scenario_inputs(bundle, scenario):
    neutral, slip, _ = v2.base.SCENARIOS[scenario]
    inputs = short_inputs(bundle,v2.scenario_inputs(bundle,scenario),neutral,slip)
    return {**inputs,'new_long':long_inputs(bundle,inputs,scenario)}


fixed_replay = PARENT.fixed_replay


def snapshot(bundle, inputs, book):
    day = bundle['end']
    row = book['ledger'][-1]
    nav = row['nav']
    sleeves = []
    marks = bundle['native_marks']
    for i, gauge in enumerate(v2.three.SYMBOLS):
        history = inputs['accounts'][gauge]['ledger']
        seed = next(r['nav'] for r in reversed(history) if r['date']<bundle['start'])
        quantity = history[-1]['post_notional']/marks['SOXS'][day]['open']
        weight = book['units'][i]*quantity*marks['SOXS'][day]['close']/seed/nav
        pending = inputs['native_status'][gauge][day]['pending']
        sleeves.append(dict(leg='short',gauge=gauge,asset='SOXSUSDT',notional_weight=-weight,
            capital_weight=row['sleeve_nav'][i]/nav,reserve_weight=book['reserves'][i]/nav,
            next_open=dict(action='无' if pending is None else '补空' if pending['quantity']>0 else '回补')))
    for i,gauge in enumerate(v2.three.SYMBOLS,3):
        ledger = inputs['new_long'][gauge]
        last = ledger['ledger'][day]
        logical = last['asset']
        actual = 'SOXS' if logical==gauge else logical
        side = -1 if actual=='SOXS' else 1
        notional = side*last['quantity']*marks[actual][day]['close']*book['units'][i] if actual else 0.
        _,target,weight,_,tolerance,_ = ledger['pending']
        scaled = weight/3 if target==gauge else weight
        actual_target = 'SOXS' if target==gauge else target
        action = '无'
        if logical and logical!=target:
            action = ('回补' if side<0 else '卖出')+actual+'USDT'
        elif actual_target:
            action = ('做空' if actual_target=='SOXS' else '做多')+actual_target+'USDT，开盘检验补差'
        sleeves.append(dict(leg='long',gauge=gauge,asset=actual+'USDT' if actual else '现金',
            notional_weight=notional/nav,capital_weight=row['sleeve_nav'][i]/nav,reserve_weight=0.,
            next_open=dict(action=action,target=actual_target+'USDT' if actual_target else None,
                           target_weight=-scaled if actual_target=='SOXS' else scaled,
                           tolerance=tolerance/3 if target==gauge else tolerance)))
    return dict(strategy_id=VERSION,parameters=PARAMETERS,as_of=day,sleeves=sleeves,paper_budget_usdt=100000.,
        short_capital_weight=sum(s['capital_weight'] for s in sleeves if s['leg']=='short'),
        short_notional_weight=-sum(min(s['notional_weight'],0.) for s in sleeves),
        long_notional_weight=sum(max(s['notional_weight'],0.) for s in sleeves))


def select(bundle, book, state, scenarios, folder):
    from .current_independent_monitor import load_record

    registry = v2.three.read(full.champion.ACTIVE)
    parent,_,parent_path = load_record(full.champion.ACTIVE.parent,registry['v3'])
    assert parent['id']==PARENT.VERSION
    save(folder,'ledger.json',book)
    save(folder,'state.json',state)
    record_path = v2.REGISTRY/f'{VERSION}_{folder.name.removeprefix("weather_soxs_long_sizes_")}.json'
    inputs = {**bundle['hashes'],**bundle['native_hashes'],
              **{str(p):sha(p) for p in (Path(__file__),Path(common.__file__),Path(full.__file__),parent_path,REFERENCE)}}
    record = dict(id=VERSION,parent_id=parent['id'],research_only=True,status='USER_SELECTED_RESEARCH_CHAMPION',
        parameters=PARAMETERS,parameter_sha256=hashlib.sha256(canonical(PARAMETERS)).hexdigest(),inputs=inputs,
        evidence={str(p):sha(p) for p in (folder/'ledger.json',folder/'state.json',folder/'results.json')},
        snapshot=str(folder/'state.json'),ledger=str(folder/'ledger.json'),from_date=bundle['start'],
        through_date=bundle['end'],scenarios=scenarios)
    save(record_path.parent,record_path.name,record)
    pointer = dict(id=VERSION,record=record_path.name,sha256=sha(record_path),research_only=True)
    load_record(ACTIVE.parent,pointer)
    save(ACTIVE.parent,ACTIVE.name,pointer)
