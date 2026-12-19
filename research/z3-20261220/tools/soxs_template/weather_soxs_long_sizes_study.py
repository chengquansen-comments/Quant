"""One-at-a-time position sizing on the selected SOXS long-route V3 book."""
import argparse
import datetime as dt
import inspect
import math
from types import FunctionType, SimpleNamespace

from tools.data_center.storage import UTC
from . import breadth_controls, ml_policy, weather_long_audit
from . import weather_soxs_long_champion as champion
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


v2, full, common = champion.v2, champion.full, champion.common
SHORT_AXES = {
    'short_target': [.85,.90,.95],
    'weather25': [.15,.35],
    'weather75': [.60,.90],
    'weather100': [.90],
    'shock_cut': [.05,.15],
    'trend_cut_scale': [.5,1.5],
    'trend_restore': [.5],
    'ml_cut': [.10,.50],
    'ml_restore': [1.],
}
LONG_AXES = {
    'one_times_multiplier': [.25,.40],
    'bull_defense': [.70,.80,1.],
    'bear_defense': [.40,.60],
    'bear_normal': [.40,.60],
    'relative_one_times': [.80,.90],
    'bubble_one_times': [.40,.60],
    'spy_top': [.70,.80,.95,.99,1.],
    'normal_soxl': [.80,.90],
    'attack_soxl': [.80,.90],
    'deep_soxl': [.80,.90],
    'normal_tolerance': [.10,.15],
    'other_tolerance': [.025,.10],
}
CAPITAL_AXES = {
    'short_capital': [.50,.55,.65,.70],
    'short_soxx': [.25,.40],
    'short_xsd': [.25,.40],
    'short_smh': [.25,.40],
    'long_soxx': [.25,.40],
    'long_xsd': [.25,.40],
    'long_smh': [.25,.40],
    'capital_band': [.04,.075],
}


def replace(source, old, new):
    assert source.count(old)==1, old
    return source.replace(old,new)


def long_variant(axis, value):
    source = inspect.getsource(full.inverse_proxy_replay)
    decision = weather_long_audit.decision
    changes = {
        'bull_defense': ('defense = .90 if',f'defense = {value!r} if'),
        'bear_defense': ("if r['bull'] else .50\n    if r['flip']",f"if r['bull'] else {value!r}\n    if r['flip']"),
        'bear_normal': (".99 if r['bull'] else .50",f".99 if r['bull'] else {value!r}"),
        'relative_one_times': ("('RELATIVE',s,.99)",f"('RELATIVE',s,{value!r})"),
        'spy_top': None,
        'normal_soxl': (".99 if r['bull'] else .50",f"{value!r} if r['bull'] else .50"),
        'attack_soxl': None,
        'deep_soxl': ("'DEEP','SOXL',.99",f"'DEEP','SOXL',{value!r}"),
    }
    if axis in changes:
        rules = inspect.getsource(decision)
        if axis=='spy_top':
            assert rules.count("'SPY' if weather else s,.90")==2
            rules = rules.replace("'SPY' if weather else s,.90",f"'SPY' if weather else s,{value!r}")
        elif axis=='attack_soxl':
            assert rules.count("'ATTACK','SOXL',.99")==2
            rules = rules.replace("'ATTACK','SOXL',.99",f"'ATTACK','SOXL',{value!r}")
        else:
            rules = replace(rules,*changes[axis])
        decision_override = local_variant(decision,inspect.getsource(decision),rules)
        scope = SimpleNamespace(long_audit=SimpleNamespace(decision=decision_override))
        patched = replace(source,'dict(borrow=v2.base.FUNDING,',
                          'dict(long=decision_scope,borrow=v2.base.FUNDING,')
        patched = replace(patched,"{'v2':v2}","{'v2':v2,'decision_scope':decision_scope}")
        return local_variant(full.inverse_proxy_replay,source,patched,{'decision_scope':scope})()
    markers = {'bubble_one_times':("('BUBBLE', symbol, .5)",f"('BUBBLE', symbol, {value!r})"),
        'normal_tolerance':(".20 if state == previous == 'NORMAL'",f"{value!r} if state == previous == 'NORMAL'"),
        'other_tolerance':("else .05, False)",f"else {value!r}, False)")}
    if axis not in markers:
        return full.inverse_proxy_replay()
    old,new = markers[axis]
    injection = "    assert updated.count("+repr(old)+")==1\n    updated=updated.replace("+repr(old)+","+repr(new)+")\n"
    modified = replace(source,'    replay = local_variant(original,source,updated,dict(borrow=v2.base.FUNDING,',
                            injection+'    replay = local_variant(original,source,updated,dict(borrow=v2.base.FUNDING,')
    return local_variant(full.inverse_proxy_replay,source,modified)()


def short_variant(axis,value):
    engine = v2.engine
    model = common.execution
    policy = engine.weather_policy
    source = inspect.getsource(engine.short_replay)
    modified = source
    ml = policy.ml_controller
    if axis=='short_target':
        modified = replace(modified,"parameters={'base_target': 1.}",f"parameters={{'base_target': {value!r}}}")
    elif axis=='shock_cut':
        modified = replace(modified,'shock_cut=.1',f'shock_cut={value!r}')
    elif axis in ('ml_cut','ml_restore'):
        cut = value if axis=='ml_cut' else .25
        restore = 'full' if axis=='ml_restore' else 'half'
        inventory = local_variant(breadth_controls.controller, "'cut25_half':(.25,'half')",
                                  f"'cut25_half':({cut!r},{restore!r})")
        ml = FunctionType(ml_policy.controller.__code__,{**ml_policy.controller.__globals__,'inventory_controller':inventory})
        ml.__kwdefaults__ = ml_policy.controller.__kwdefaults__

    shadow = local_variant(engine.short_replay,source,modified)
    scope = SimpleNamespace(short_replay=shadow,
        weather_policy=SimpleNamespace(foundation_controller=policy.foundation_controller,ml_controller=ml))
    source_account = inspect.getsource(model.short_account)
    decision = model.research.decider
    if axis=='trend_cut_scale':
        def decision(parameters):
            scaled = {key:[x*value for x in model.original_short.RULES[key]] for key in ('early_cuts','late_cuts')}
            return model.research.decider({**parameters,**scaled})
    elif axis=='trend_restore':
        def decision(parameters):
            original = model.research.decider(parameters)
            raw = model.original_short.decide_week
            src = inspect.getsource(raw)
            return local_variant(raw,src,replace(src,'qty = max(0., state[\'entry_shares\'] - shares)',
                f"qty = {value!r} * max(0., state['entry_shares'] - shares)"),{'RULES':original.__globals__['RULES']})
    assert 'research.decider' in source_account

    def configure(original,body):
        body = replace(body,"{'funding': funding}","{'funding': funding, 'research': research_scope}")
        body = replace(body,"'short_account': account}","'short_account': account,'v2':short_scope}")
        body = replace(body,"(baseline[r['date']] if r['date'] < FIRST else\n            dict(", "(dict(")
        return local_variant(common.short_inputs,original,body,
                             dict(research_scope=SimpleNamespace(decider=decision),short_scope=scope))
    return configure


def capital_variant(axis,value):
    run = v2.engine.portfolio_replay
    goals = [value,1-value] if axis=='short_capital' else champion.PARAMETERS['leg_weights']
    band = value+1e-12 if axis=='capital_band' else v2.engine.BAND
    scope = dict(GOAL=goals,BAND=band)
    leg,gauge = axis.split('_',1)
    if gauge.upper() not in v2.three.SYMBOLS:
        return FunctionType(run.__code__,{**run.__globals__,**scope})
    share = (1-value)/2
    weights = tuple(value if s==gauge.upper() else share for s in v2.three.SYMBOLS)
    scope['sleeve_weights'] = (weights,v2.engine.EQUAL) if leg=='short' else (v2.engine.EQUAL,weights)
    source = inspect.getsource(run)
    body = replace(source,'[w / 3 for w in GOAL for _ in EQUAL]',
                    '[w * share for w, splits in zip(GOAL, sleeve_weights, strict=True) for share in splits]')
    body = replace(body,'max(abs(v / total - GOAL[i] / 3) for v in values[span])',
                    'max(abs(v / total - GOAL[i] * share) for v,share in zip(values[span],sleeve_weights[i],strict=True))')
    body = replace(body,'EQUAL, stops[span], fees[span]','sleeve_weights[i], stops[span], fees[span]')
    return local_variant(run,source,body,scope)


def run(select=False):
    bundle = champion.load_bundle()
    reference = v2.three.read(champion.REFERENCE)
    windows = {**reference['windows'],'through2023':(bundle['start'],'2023-12-31')}
    assert windows['full']==[bundle['start'],bundle['end']]
    short_axes = [(k,x,short_variant(k,x)) for k,values in SHORT_AXES.items() for x in values]
    long_axes = [(k,x,long_variant(k,x)) for k,values in LONG_AXES.items() for x in values]
    capital_axes = [(k,x,capital_variant(k,x)) for k,values in CAPITAL_AXES.items() for x in values]
    results, baseline, main = {},{},None
    for scenario,(neutral,slip,_) in v2.base.SCENARIOS.items():
        original = v2.scenario_inputs(bundle,scenario)
        base = champion.short_inputs(bundle,original,neutral,slip)
        longs = champion.long_inputs(bundle,base,scenario)
        inputs = {**base,'new_long':longs}
        book = champion.fixed_replay(bundle,inputs)
        scores = full.score(book['ledger'],windows)
        expected = reference['results'][scenario]['v3']['soxs_short_third']
        assert all(scores[k]==expected[k] for k in expected)
        baseline[scenario] = scores
        if scenario=='main':
            main = book,champion.snapshot(bundle,inputs,book)
        same = champion.short_inputs(bundle,original,neutral,slip,short_variant('base',None))
        assert all(math.isclose(r['nav'],q['nav'],rel_tol=1e-11,abs_tol=1e-12)
            for a,b in zip(same['short_series'],base['short_series'],strict=True)
            for r,q in zip(a.values(),b.values(),strict=True))
        results[scenario] = {}

        def score_variant(axis,value,compute):
            try:
                ledger = compute()['ledger']
            except (AssertionError, ValueError) as exc:
                if 'EQUITY' not in str(exc) and 'NONPOSITIVE' not in str(exc):
                    raise
                results[scenario][f'{axis}={value}'] = dict(failed=str(exc))
                return
            results[scenario][f'{axis}={value}'] = full.score(ledger,windows)

        for axis,value,config in short_axes:
            b = bundle
            if axis.startswith('weather'):
                old = float(axis.removeprefix('weather'))/100
                b = {**bundle,'schedules':{g:(rules,{d:value if x==old else x for d,x in levels.items()})
                                           for g,(rules,levels) in bundle['schedules'].items()}}
            def replay_short():
                changed = champion.short_inputs(b,original,neutral,slip,config)
                return champion.fixed_replay(bundle,{**changed,'new_long':longs})
            score_variant(axis,value,replay_short)
        for axis,value,replay in long_axes:
            def replay_long():
                frac = value if axis=='one_times_multiplier' else 1/3
                changed = champion.long_inputs(bundle,base,scenario,frac,replay)
                return champion.fixed_replay(bundle,{**base,'new_long':changed})
            score_variant(axis,value,replay_long)
        for axis,value,replay in capital_axes:
            sleeves = base['short_series']+[longs[s]['ledger'] for s in v2.three.SYMBOLS]
            score_variant(axis,value,lambda:replay(bundle['sample'],sleeves,base['blocked'],base['deploy'],base['fees']))
        print(scenario,'complete',len(results[scenario]),flush=True)
    out = v2.three.ROOT/'research'/dt.datetime.now(UTC).strftime('weather_soxs_long_sizes_%Y%m%dT%H%M%S_%fZ')
    save(out,'results.json',dict(windows=windows,baseline=baseline,results=results,short_axes=SHORT_AXES,long_axes=LONG_AXES,
        capital_axes=CAPITAL_AXES,code_sha256=sha(__file__),reference_sha256=sha(champion.REFERENCE)))
    if select:
        champion.select(bundle,*main,baseline,out)
    print('COMPLETE',out,flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--select',action='store_true')
    run(parser.parse_args().select)
