"""Compare simpler rebalancing and long top-up rules on the selected V3."""
import datetime as dt
import inspect
import math
from pathlib import Path

from tools.data_center.storage import UTC
from . import weather_two_gauge_champion as champion
from .current_independent_monitor import load_active
from .outer_research_study import save, sha
from .weather_rebalance_regularization import score as regularized_score
from .weather_v2_global_rebalance_study import rebalance_dates
from .weather_soxs_long_sizes_study import replace
from .weather_v2_long_search import local_variant


v2, full, two = champion.v2, champion.full, champion.two
TARGETS = tuple(w/2 for w in champion.PARAMETERS['leg_weights'] for _ in range(2))
START_YEARS = ('2017','2019','2021','2023')
LAMBDAS = (0.,.02,.05)


def unified_portfolio():
    source = inspect.getsource(two.portfolio)
    anchor = "    return local_variant(original,source,body,{'GOAL':champion.PARAMETERS['leg_weights'],'EQUAL':(.5,.5)})"
    rule = """        stops = list(blocked[day]) + [False] * 2
        total = math.fsum(values)
        weights = [v / total for v in values]
        leg_breach = abs(math.fsum(weights[:2])-GOAL[0]) > BAND
        sleeve_breach = any(abs(w-t)>BAND for w,t in zip(weights,targets,strict=True))
        if leg_breach or sleeve_breach:
            units, reserves, costs['global'] = allocate(units,reserves,opening,notional,targets,stops,fees)
            post = [u*p+c for u,p,c in zip(units,opening,reserves,strict=True)]
            post_equity = math.fsum(post)
            assert all(math.isclose(p/post_equity,t,abs_tol=1e-12) for p,t in zip(post,targets,strict=True))
"""
    body = ("    first = body.index('        leg_values = ')\n"
            "    last = body.index('        assert all(not stops',first)\n"
            "    body = body[:first]+unified_rule+body[last:]\n"
            "    return local_variant(original,source,body,dict(GOAL=champion.PARAMETERS['leg_weights'],"
            "EQUAL=(.5,.5),targets=target_weights))")
    return local_variant(two.portfolio,source,replace(source,anchor,body),
                         dict(unified_rule=rule,target_weights=TARGETS))()


def topup_only():
    source = inspect.getsource(full.inverse_proxy_replay)
    switch = ("    adjust = '                tolerance *= ratio'\n"
              "    assert updated.count(adjust)==1\n"
              "    updated=updated.replace(adjust,"
              "'                tolerance = .10 * ratio if asset == target else tolerance * ratio')\n")
    where = '    replay = local_variant(original,source,updated,dict(borrow=v2.base.FUNDING,'
    return local_variant(full.inverse_proxy_replay,source,replace(source,where,switch+where))()


def start_check(replay, days, parts, blocked, deploy, fees):
    starts = [next(d for d in days if d.startswith(year)) for year in START_YEARS]
    common = [d for d in days if d>=starts[-1]]
    paths, terminal = [], {}
    for start in starts:
        window = [d for d in days if d>=start]
        rebased = [{d:{key:s[d][key]/s[start]['before_open']
                       for key in ('nav','before_open','low_nav','pre_notional')} for d in window}
                   for s in parts]
        book = replay(window,rebased,blocked,deploy,fees)
        paths.append(rebalance_dates(book))
        row = book['ledger'][-1]
        terminal[start] = [n/row['nav'] for n in row['sleeve_nav']]
    differences = [d for d in common if len({d in p for p in paths})>1]
    dispersion = [max(values)-min(values) for values in zip(*terminal.values(),strict=True)]
    return dict(common_sessions=len(common),different_dates=differences,terminal_weight_range=dispersion,
                starts=starts,terminal_weights=terminal)


def leave_year_out(ledger):
    yearly = {}
    previous = 1.
    for row in ledger:
        yearly.setdefault(row['date'][:4],[]).append(math.log(row['nav']/previous))
        previous = row['nav']
    calmar = {}
    for omit in yearly:
        log_nav = log_peak = drawdown = 0.
        sessions = 0
        for year,returns in yearly.items():
            if year==omit:
                continue
            for change in returns:
                log_nav += change
                log_peak = max(log_peak,log_nav)
                drawdown = max(drawdown,-math.expm1(log_nav-log_peak))
                sessions += 1
        calmar[omit] = math.expm1(log_nav*252/sessions)/drawdown
    return dict(yearly_log_return={y:math.fsum(r) for y,r in yearly.items()},omit_calmar=calmar)


def activity(book, longs):
    rows = {r['date']:r for r in book['ledger']}
    previous = dict(zip(rows,[1.]+[r['nav'] for r in book['ledger'][:-1]],strict=True))
    transfers = []
    for event in book['transfers']:
        costs = [x for k,x in event['costs'].items() if k in ('outer','global') or k.startswith('inner_')]
        if costs:
            transfers.append((event['date'],len(costs),math.fsum(costs)))
    fills, direction = 0, []
    for i,s in enumerate(two.GAUGES,2):
        ledger = longs[s]['ledger']
        for order in longs[s]['fills']:
            day = order['date']
            fills += 1
            units = rows[day]['sleeve_nav'][i]/ledger[day]['nav']
            direction.append(units*abs(order['amount'])/previous[day])
    return dict(rebalance_days=len(transfers),rebalance_batches=sum(n for _,n,_ in transfers),
                rebalance_fee_bp=10000*math.fsum(c/previous[d] for d,_,c in transfers),
                long_fills=fills,long_turnover_annual=252*math.fsum(direction)/len(rows))


def run():
    record,_,path = load_active(champion.ACTIVE,version=champion.VERSION)
    bundle = champion.load_bundle()
    days = bundle['sample']
    assert record['through_date']==bundle['end']
    assert all(math.isclose(a,b) for a,b in zip(TARGETS,(.3,.3,.2,.2),strict=True))
    baseline, whole = two.portfolio(),unified_portfolio()
    topup = topup_only()
    windows = dict(full=(days[0],days[-1]),since2024=('2024-01-01',days[-1]),
                   native=(full.FIRST,days[-1]), through2023=(days[0],'2023-12-31'))
    results, starts = {}, {}
    prefix = [d for d in days if d<='2023-12-31']
    for scenario in v2.base.SCENARIOS:
        inputs = champion.scenario_inputs(bundle,scenario)
        long_base = inputs['new_long']
        long_variant = champion.parent.long_inputs(bundle,inputs,scenario,replay=topup)
        assert all(all(r['state']==long_base[s]['ledger'][d]['state'] for d,r in long_variant[s]['ledger'].items())
                   for s in two.GAUGES)
        results[scenario]={}
        for case,replay,longs in (('base',baseline,long_base),('whole5',whole,long_base),('topup10',baseline,long_variant)):
            portfolio = champion.portfolio_inputs(days,{**inputs,'new_long':longs})
            book = replay(days,*portfolio)
            assert replay(prefix,*portfolio)['ledger']==book['ledger'][:len(prefix)]
            metrics = full.score(book['ledger'],windows)
            if case=='base':
                assert all(metrics[k]==record['scenarios'][scenario][k] for k in ('full','since2024','native'))
                if scenario=='main':
                    assert book==v2.three.read(Path(record['ledger']))
            results[scenario][case] = dict(metrics=metrics,activity=activity(book,longs),
                                           year_checks=leave_year_out(book['ledger']))
            if scenario=='main':
                starts[case] = start_check(replay,days,*portfolio)
        print(scenario,'complete',flush=True)
    n_years = (dt.date.fromisoformat(days[-1])-dt.date.fromisoformat(days[0])).days/365.25
    baseline_complexity = 2+results['main']['base']['activity']['rebalance_days']/n_years/10
    regularized = {}
    for case,stages in (('base',2),('whole5',1),('topup10',2)):
        worst = min(x[case]['metrics']['full']['calmar']-x['base']['metrics']['full']['calmar'] for x in results.values())
        complexity = stages+results['main'][case]['activity']['rebalance_days']/n_years/10
        regularized[case] = dict(worst_cost_calmar_delta=worst,rebalance_complexity=complexity,
            scores={f'{p:g}':regularized_score(worst,complexity,baseline_complexity,p) for p in LAMBDAS})
    folder = v2.three.ROOT/'research'/dt.datetime.now(UTC).strftime('weather_two_gauge_simplify_%Y%m%dT%H%M%S_%fZ')
    save(folder,'results.json',dict(windows=windows,cases=results,starts=starts,regularized=regularized,
         baseline_sha256=sha(path),signal_inputs=bundle['hashes'],market_inputs=bundle['native_hashes'],
         code_sha256=sha(__file__)))
    print('COMPLETE',folder,flush=True)


if __name__ == '__main__':
    run()
