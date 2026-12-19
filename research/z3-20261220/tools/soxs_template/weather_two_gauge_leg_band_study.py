"""Test rebalancing the two capital legs without within-leg equalization."""
import datetime as dt
import inspect
from pathlib import Path

from tools.data_center.storage import UTC
from . import weather_two_gauge_simplify_study as simplify
from .current_independent_monitor import load_active
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


champion, two, v2, full = simplify.champion, simplify.two, simplify.v2, simplify.full
REFERENCE = v2.three.ROOT/'research/weather_two_gauge_simplify_20261116T032345_975098Z/results.json'


def leg_only_portfolio():
    source = inspect.getsource(two.portfolio)
    anchor = '    return local_variant(original,source,body,'
    injection = """    first = body.index('        values = [u * p + c',body.index("costs['outer']"))
    last = body.index('        assert all(not stops',first)
    body = body[:first]+body[last:]
"""
    return local_variant(two.portfolio,source,simplify.replace(source,anchor,injection+anchor))()


def drift(ledger):
    most = {}
    row = ledger[-1]
    terminal = [n/row['nav'] for n in row['sleeve_nav']]
    for i,g in enumerate(two.GAUGES*2):
        target = simplify.TARGETS[i]
        extreme = max(ledger,key=lambda r:abs(r['sleeve_nav'][i]/r['nav']-target))
        weight = extreme['sleeve_nav'][i]/extreme['nav']
        most[('short_' if i<2 else 'long_')+g] = dict(date=extreme['date'],weight=weight,
            deviation=weight-target,end_weight=terminal[i])
    return most


def run():
    record,_,path = load_active(champion.ACTIVE,version=champion.VERSION)
    reference = v2.three.read(REFERENCE)
    assert reference['baseline_sha256']==sha(path)
    bundle = champion.load_bundle()
    windows = reference['windows']
    days = bundle['sample']
    assert windows['full']==[days[0],days[-1]]
    prefix = [d for d in days if d<='2023-12-31']
    runs = dict(base=two.portfolio(),whole5=simplify.unified_portfolio(),legs5=leg_only_portfolio())
    results, starts = {},{}
    for scenario in v2.base.SCENARIOS:
        inputs = champion.scenario_inputs(bundle,scenario)
        args = champion.portfolio_inputs(days,inputs)
        results[scenario] = {}
        for case,replay in runs.items():
            book = replay(days,*args)
            assert replay(prefix,*args)['ledger']==book['ledger'][:len(prefix)]
            metrics = full.score(book['ledger'],windows)
            if case in ('base','whole5'):
                assert metrics==reference['cases'][scenario][case]['metrics']
            if case=='base' and scenario=='main':
                assert book==v2.three.read(Path(record['ledger']))
            if case=='legs5':
                assert all(k=='outer' or k.startswith('deploy_') for row in book['transfers'] for k in row['costs'])
            results[scenario][case] = dict(metrics=metrics,activity=simplify.activity(book,inputs['new_long']),
                drift=drift(book['ledger']),year_checks=simplify.leave_year_out(book['ledger']))
            if scenario=='main':
                starts[case] = simplify.start_check(replay,days,*args)
                if case in ('base','whole5'):
                    assert starts[case]==reference['starts'][case]
        print(scenario,'complete',flush=True)
    years = (dt.date.fromisoformat(days[-1])-dt.date.fromisoformat(days[0])).days/365.25
    base_complexity = 2+results['main']['base']['activity']['rebalance_days']/years/10
    regularized = {}
    for name,stages in (('base',2),('whole5',1),('legs5',1)):
        worst = min(r[name]['metrics']['full']['calmar']-r['base']['metrics']['full']['calmar'] for r in results.values())
        complexity = stages+results['main'][name]['activity']['rebalance_days']/years/10
        regularized[name] = dict(worst_cost_delta=worst,complexity=complexity,
            scores={f'{w:g}':simplify.regularized_score(worst,complexity,base_complexity,w) for w in simplify.LAMBDAS})
    folder = v2.three.ROOT/'research'/dt.datetime.now(UTC).strftime('weather_two_gauge_leg_band_%Y%m%dT%H%M%S_%fZ')
    save(folder,'results.json',dict(results=results,windows=windows,starts=starts,regularized=regularized,
         reference_sha256=sha(REFERENCE),baseline_sha256=sha(path),code_sha256=sha(__file__)))
    print('COMPLETE',folder,flush=True)


if __name__=='__main__':
    run()
