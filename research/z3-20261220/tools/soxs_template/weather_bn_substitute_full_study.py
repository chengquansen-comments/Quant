"""Full-history ETF proxy and native-contract comparisons of one-times long routes."""
import argparse
import datetime as dt
import math
from pathlib import Path
import statistics

from tools.data_center.storage import UTC
from . import weather_bn_substitute_study as short_window
from .current_independent_monitor import load_record
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


v2 = short_window.v2
champion = short_window.champion
FIRST = short_window.FIRST
PRIOR = short_window.PREVIOUS
RF = math.expm1(math.log1p(.03)/252)
REFERENCE = v2.three.ROOT/'research/weather_bn_substitute_20261116T002938_799342Z/results.json'


def score(ledger, windows):
    results = {}
    for name, (left, right) in windows.items():
        stats = v2.mix.measure(ledger,left,right)
        selected = [r['nav'] for r in ledger if left<=r['date']<=right]
        seed = next((r['nav'] for r in reversed(ledger) if r['date']<left),1.)
        returns = [b/a-1 for a,b in zip([seed]+selected,selected)]
        stats['sharpe_3pct'] = math.sqrt(252)*(statistics.mean(returns)-RF)/statistics.stdev(returns)
        results[name] = stats
    return results


def inverse_proxy_replay():
    before = '    replay = local_variant(original,source,updated,dict('
    after = """    replacements = (
        ("    weak = False\\n    rows, fills", "    weak = False\\n"
         "    def direction(asset):\\n        return -1. if asset == symbol else 1.\\n"
         "    rows, fills"),
        ("            cash *= 1 + carry[day] * gap / 365",
         "            free = max(0.,cash-quantity*market[asset][days[i-1]]['close']) if asset == symbol else cash\\n"
         "            cash += free * carry[day] * gap / 365\\n"
         "            if asset == symbol and day < first:\\n"
         "                cash -= quantity * market[asset][days[i-1]]['close'] * borrow * gap / 365"),
        ("cash += quantity * distributions[asset].get(day, 0.)",
         "cash += direction(asset) * quantity * distributions[asset].get(day, 0.)"),
        ("fund_pre = quantity * funding", "fund_pre = direction(asset) * quantity * funding"),
        ("fund_during = quantity * funding", "fund_during = direction(asset) * quantity * funding"),
        ("pre_nav = cash + pre_notional", "pre_nav = cash + direction(asset) * pre_notional"),
        ("cash += proceeds * (1 - fee)", "cash += direction(asset) * proceeds - proceeds * fee"),
        ("asset=asset, amount=-proceeds", "asset=asset, amount=-direction(asset)*proceeds"),
        ("min(amount, max(0., cash) / (1 + fee))",
         "min(amount, max(0.,pre_nav-pre_notional if target == symbol else cash) / (1+fee))"),
        ("cash -= amount + abs(amount) * fee", "cash -= direction(target) * amount + abs(amount) * fee"),
        ("asset=asset, amount=amount", "asset=asset, amount=direction(target)*amount"),
        ("cash + quantity * market[asset][day]['close']", "cash + direction(asset) * quantity * market[asset][day]['close']"),
        ("+ quantity * market[asset][day]['low']",
         "+ direction(asset) * quantity * market[asset][day]['high' if asset == symbol else 'low']"),
    )
    for old,new in replacements:
        assert updated.count(old)==1,old
        updated=updated.replace(old,new)
    updated=updated.replace('ratio = fraction if target == symbol and day >= first else 1.',
                            'ratio = fraction if target == symbol else 1.')
    replay = local_variant(original,source,updated,dict(borrow=v2.base.FUNDING,"""
    return local_variant(short_window.native_long,before,after,{'v2':v2})


def run(inputs_folder, refresh):
    frozen = champion.load_bundle()
    # Capture split-adjusted ETF bars and dividends before the existing token-price overlay.
    refresh_bundle = short_window.refresh_bundle
    bundle, views = v2.observe(refresh_bundle,{refresh_bundle:lambda r:(r['market'],r['distributions'])},frozen,refresh)
    raw_market, raw_dividends = views[refresh_bundle]
    marks,trades,funding,evidence = short_window.load_market(inputs_folder,bundle['end'])
    windows = dict(full=(bundle['start'],bundle['end']), proxy=(bundle['start'],PRIOR),
        since2024=('2024-01-01',bundle['end']), year2020=('2020-01-01','2020-12-31'),
        year2022=('2022-01-01','2022-12-31'), native=(FIRST,bundle['end']))
    registry = v2.three.read(champion.ACTIVE)
    records = {name:load_record(champion.ACTIVE.parent,registry[name]) for name in champion.VERSIONS}
    reference = v2.three.read(REFERENCE)
    assert (reference['start'],reference['end'])==(FIRST,bundle['end'])
    history_replay = local_variant(short_window.native_long,
        'ratio = fraction if target == symbol and day >= first else 1.',
        'ratio = fraction if target == symbol else 1.')
    inverse = inverse_proxy_replay()
    soxs = {r['date']:r for r in bundle['bars']}
    results = {}
    symbols = v2.three.SYMBOLS
    for scenario,(neutral,slip,cash_yield) in v2.base.SCENARIOS.items():
        base = v2.scenario_inputs(bundle,scenario)
        native = short_window.short_inputs(bundle,base,marks['SOXS'],trades['SOXS'],funding['SOXS'],neutral,slip)
        carry = {d:bundle['carry'][d] if cash_yield and d<FIRST else 0. for d in bundle['sample']}
        results[scenario] = {name:{} for name in champion.VERSIONS}
        cases = {'current_smh':('SMH',1.),**short_window.CASES,'soxs_short_third':('SOXS',1/3)}
        for case,(proxy,fraction) in cases.items():
            longs = {}
            for gauge in symbols:
                if case == 'current_smh':
                    longs[gauge] = short_window.native_long(bundle,gauge,carry,native['fees'][3],
                                                            marks,trades,funding,proxy,fraction)
                else:
                    proxy_market = soxs if proxy=='SOXS' else raw_market[proxy]
                    proxy_dividends = raw_dividends[proxy] if proxy!='SOXS' or neutral else {}
                    data = {**bundle,'market':{**bundle['market'],gauge:proxy_market,
                                                'SOXL':raw_market['SOXL']},
                            'distributions':{**bundle['distributions'],gauge:proxy_dividends,
                                             'SOXL':raw_dividends['SOXL']}}
                    replay = inverse if proxy=='SOXS' else history_replay
                    longs[gauge] = replay(data,gauge,carry,native['fees'][3],marks,trades,funding,proxy,fraction)
                    if proxy=='SOXS':
                        inverse_fills = [f for f in longs[gauge]['fills'] if f['asset']==gauge]
                        assert any(f['amount']<0. for f in inverse_fills) and any(f['amount']>0. for f in inverse_fills)
                assert all(f['signal_date'] < f['date'] for f in longs[gauge]['fills'])
            for name,version in champion.VERSIONS.items():
                book = version.fixed_replay(bundle,{**native,'new_long':longs})
                if case=='current_smh':
                    comparable = short_window.score(bundle,book,longs)
                    assert comparable==reference['results'][scenario][name]['smh']
                results[scenario][name][case] = score(book['ledger'],windows)
        for name,version in champion.VERSIONS.items():
            archived = v2.three.read(records[name][0]['ledger'])['ledger']
            if scenario=='main':
                original = version.fixed_replay(frozen,v2.scenario_inputs(frozen,scenario))
                assert original['ledger']==archived
            results[scenario][name]['registered_through_nov5'] = records[name][0]['scenarios'][scenario]['full']
        print(scenario,'complete',flush=True)
    folder = v2.three.ROOT/'research'/dt.datetime.now(UTC).strftime('weather_bn_substitute_full_%Y%m%dT%H%M%S_%fZ')
    save(folder,'results.json',dict(windows=windows,results=results,market_inputs=evidence,signal_inputs=bundle['hashes'],
         native_reference_sha256=sha(REFERENCE),code_sha256=sha(__file__)))
    print('COMPLETE',folder,flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs',type=Path)
    parser.add_argument('refresh',type=Path)
    args = parser.parse_args()
    run(args.inputs,args.refresh)
