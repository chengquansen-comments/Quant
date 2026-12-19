"""SOXS size, ML cover, and early long-sleeve reduction checks on selected V3."""
import datetime as dt
import inspect
from pathlib import Path

from tools.data_center.storage import UTC
from . import weather_two_gauge_champion as champion
from .candidate_perp_study import schedule
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_soxs_long_sizes_study import replace, short_variant
from .weather_v2_long_search import local_variant


v2, full = champion.v2, champion.full
QUOTES = champion.parent.DATA/'two_gauge_close_20260729_20261113'


def quote_inputs(end):
    times = schedule(full.FIRST,end)
    manifest_path = QUOTES/'manifest.json'
    manifest = v2.three.read(manifest_path)
    data_path = QUOTES/'close1.json'
    assert manifest['start']==full.FIRST and manifest['end']==end and manifest['close_sha256']==sha(data_path)
    verify_hashes(manifest['inputs'])
    quotes = v2.three.read(data_path)
    for asset, rows in quotes.items():
        for day,row in rows.items():
            assert row['trades']>0 and row['price']>0 and row['time']==times[day][1]+60000
        path = champion.parent.MARKET/f'{asset}USDT_funding.json'
        funding = v2.three.read(path)
        assert not any(c<=x['funding_time']<=c+120000 and float(x['rate'])!=0.
                       for _,c in times.values() for x in funding)
    return quotes,{str(manifest_path):sha(manifest_path),str(data_path):sha(data_path)}


def close_replay(quotes, historical_proxy):
    source = inspect.getsource(full.inverse_proxy_replay)
    anchor = '        if not all(math.isfinite(v) and v > 0'
    reduce = """        if asset:
            routed = route[asset]
            close_quote = close_quotes[routed].get(day)
            if close_quote or close_proxy and day < first:
                price = close_quote['price'] if close_quote else market[asset][day]['close']
                reduction = quantity if asset != target else 0.
                if asset == target:
                    ratio = fraction if target == symbol else 1.
                    excess = quantity*price - nav*weight*ratio
                    if excess >= pending[4]*ratio*nav:
                        reduction = min(quantity,excess/price)
                if reduction > 0.:
                    proceeds = reduction*price
                    cash += direction(asset)*proceeds-proceeds*fee
                    fills.append(dict(date=day,signal_date=day,asset=asset,
                        amount=-direction(asset)*proceeds,state=state,clock='close',
                        quote_source='binance' if close_quote else 'etf_proxy'))
                    quantity = max(0.,quantity-reduction)
                    if not quantity:
                        asset = None
                    nav = cash + direction(asset)*quantity*market[asset][day]['close'] if asset else cash
                    low_nav = min(low_nav,nav)
"""
    assertion = "    assert all(f['signal_date'] < f['date'] for f in fills)"
    clock_assertion = ("    assert all(f['signal_date']==f['date'] if f.get('clock')=='close' "
                       "else f['signal_date']<f['date'] for f in fills)")
    injected = (
        "    assert updated.count(close_anchor)==1\n"
        "    updated=updated.replace(close_anchor,close_code+close_anchor)\n"
        f"    updated=updated.replace({assertion!r},{clock_assertion!r})\n"
    )
    marker = '    replay = local_variant(original,source,updated,dict(borrow=v2.base.FUNDING,'
    changed = replace(source,marker,injected+marker.replace('dict(borrow=','dict(close_quotes=close_quotes,close_proxy=close_proxy,borrow='))
    changed = replace(changed,"{'v2':v2}",
        "{'v2':v2,'close_quotes':close_quotes,'close_proxy':close_proxy,'close_anchor':close_anchor,'close_code':close_code}")
    return local_variant(full.inverse_proxy_replay,source,changed,dict(close_quotes=quotes,close_proxy=historical_proxy,
                         close_anchor=anchor,close_code=reduce))()


def run():
    record,_,path = load_active(champion.ACTIVE,version=champion.VERSION)
    bundle = champion.load_bundle()
    assert record['through_date']==bundle['end']
    quotes,evidence = quote_inputs(bundle['end'])
    close_native = close_replay(quotes,False)
    close_proxy = close_replay(quotes,True)
    ml_50 = short_variant('ml_cut',.5)
    days = bundle['sample']
    before_native = sum(d<full.FIRST for d in days)
    windows = dict(full=(bundle['start'],bundle['end']), since2024=('2024-01-01',bundle['end']),
                   native=(full.FIRST,bundle['end']), through2023=(bundle['start'],'2023-12-31'))
    results = {}
    for scenario,(neutral,slip,_) in v2.base.SCENARIOS.items():
        original = v2.scenario_inputs(bundle,scenario)
        inputs = champion.parent.short_inputs(bundle,original,neutral,slip)
        baseline_longs = champion.parent.long_inputs(bundle,inputs,scenario)
        base = champion.fixed_replay(bundle,{**inputs,'new_long':baseline_longs})
        specs = (
            ('baseline',inputs,baseline_longs),
            ('soxs_quarter',inputs,champion.parent.long_inputs(bundle,inputs,scenario,.25)),
            ('ml_cover50',champion.parent.short_inputs(bundle,original,neutral,slip,ml_50),baseline_longs),
            ('close_native',inputs,champion.parent.long_inputs(bundle,inputs,scenario,replay=close_native)),
            ('close_proxy',inputs,champion.parent.long_inputs(bundle,inputs,scenario,replay=close_proxy)),
        )
        results[scenario] = {}
        for name,source,longs in specs:
            book = base if name=='baseline' else champion.fixed_replay(bundle,{**source,'new_long':longs})
            scores = full.score(book['ledger'],windows)
            if name=='baseline':
                assert all(scores[k]==record['scenarios'][scenario][k] for k in ('full','since2024','native'))
                if scenario=='main':
                    assert book==v2.three.read(record['ledger'])
            if name=='close_native':
                assert book['ledger'][:before_native]==base['ledger'][:before_native]
            early = [dict(gauge=g,**f) for g in champion.two.GAUGES for f in longs[g]['fills']
                     if f.get('clock')=='close']
            assert all((f['asset']==f['gauge'])==(f['amount']>0.) for f in early)
            results[scenario][name] = dict(metrics=scores,early_reductions=early)
        print(scenario,'complete',flush=True)
    folder = v2.three.ROOT/'research'/dt.datetime.now(UTC).strftime('weather_two_gauge_followup_%Y%m%dT%H%M%S_%fZ')
    save(folder,'results.json',dict(windows=windows,quote_days={a:len(z) for a,z in quotes.items()},results=results,
         quote_inputs=evidence,baseline_sha256=sha(path),code_sha256=sha(__file__)))
    print('COMPLETE',folder,flush=True)


if __name__ == '__main__':
    run()
