"""Compare Binance routes for the one-times long sleeve of the selected V2/V3 books."""
import argparse
from bisect import bisect_left
import datetime as dt
import inspect
import math
from pathlib import Path
from types import FunctionType
from unittest.mock import patch

from tools.data_center.storage import UTC
from . import weather_qqq_confirm05 as champion, weather_smh_perp_inputs as smh_input, weather_v2_execution as execution
from .candidate_perp_study import schedule
from .current_independent_monitor import load_record
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


v2 = champion.v2
FIRST = '2026-07-29'
PREVIOUS = '2026-07-28'
CASES = {'smh': ('SMH', 1.), 'soxl_third': ('SOXL', 1/3), 'qqq': ('QQQ', 1.)}
ASSETS = ('SMH', 'SOXL', 'QQQ', 'SPY', 'SOXS')


def load_market(folder, end):
    calendar = schedule(PREVIOUS, end)
    start = calendar.pop(PREVIOUS)[1]
    marks, trades, funding, evidence = {}, {}, {}, {}
    for asset in ASSETS:
        payloads = {}
        for kind in ('markPriceKlines', 'klines', 'funding'):
            path = folder / f'{asset}USDT_{kind}.json'
            payloads[kind] = v2.three.read(path)
            evidence[str(path)] = sha(path)
        marks[asset] = {d: payloads['markPriceKlines'][d] for d in calendar}
        trades[asset] = {d: payloads['klines'][d]['open'] for d in calendar}
        close = calendar[end][1]
        events = [r for r in payloads['funding'] if start <= r['funding_time'] < close]
        stamps = [r['funding_time'] for r in events]
        # Binance also reports a zero SMH settlement before its launch.
        start_funding = smh_input.LAUNCH//28800000*28800000-1 if asset == 'SMH' else start
        expected = list(range((start_funding//28800000+1)*28800000, close, 28800000))
        assert stamps == sorted(set(stamps))
        assert all(any(abs(t-s) <= 60_000 for s in stamps) for t in expected)
        assert all(r['symbol'] == asset+'USDT' for r in events)
        amounts = [float(r['rate'])*float(r['settlement_mark']) for r in events]
        funding[asset] = {}
        prior = start
        for d, (opening, closing) in calendar.items():
            a,b,c = (bisect_left(stamps, t) for t in (prior,opening,closing))
            funding[asset][d] = (math.fsum(amounts[a:b]), math.fsum(amounts[b:c]))
            prior = closing
    return marks, trades, funding, evidence


def short_inputs(bundle, inputs, marks, trades, funding, neutral, slip):
    original = execution.short_account
    source = inspect.getsource(original)
    updated = source
    for before, after in (
        ("cash += -shares * prior['close'] * borrow * gap / 365.25 - shares * dividends.get(day, 0.)",
         "cash += (shares * funding[day][0] if day in funding else "
         "-shares * prior['close'] * borrow * gap / 365.25 - shares * dividends.get(day, 0.))"),
        ('cash - shares * execution', 'cash - shares * opening'),
        ('shares * execution', 'shares * opening'),
        ('        before_close = cash - shares * close',
         '        pre_funding_cash = cash\n        cash += shares * funding.get(day,(0.,0.))[1]\n'
         '        before_close = cash - shares * close'),
        ("low_nav = cash - shares * bar['high']", "low_nav = min(cash, pre_funding_cash) - shares * bar['high']"),
    ):
        assert before in updated
        updated = updated.replace(before, after)
    account = local_variant(original, source, updated, {'funding': funding})
    replay = FunctionType(execution.short_replay.__code__,
                         {**execution.short_replay.__globals__, 'short_account': account})
    bars = [dict(r, **marks[r['date']]) if r['date'] in marks else r for r in bundle['bars']]
    dividends = {d: x for d,x in bundle['dividends']['SOXS'].items() if neutral and d < FIRST}
    series, statuses = [], {}
    for gauge, baseline in zip(v2.three.SYMBOLS, inputs['short_series'], strict=True):
        result, status = replay({**bundle,'bars':bars},gauge,dividends,slip,{d:(p,) for d,p in trades.items()},'open')
        seed = next(row['nav'] for row in reversed(result['ledger']) if row['date'] < bundle['start'])
        series.append({r['date']: (baseline[r['date']] if r['date'] < FIRST else
            dict(nav=r['nav']/seed, before_open=r['pre_trade']/seed, low_nav=r['low_nav']/seed,
                 pre_notional=r['pre_notional']/seed)) for r in result['ledger'] if r['date'] in baseline})
        statuses[gauge] = status
    blocked = {d: [not statuses[s][bundle['previous'][d]]['new_allowed'] for s in v2.three.SYMBOLS] for d in bundle['sample']}
    deploy = {d: [statuses[s][bundle['previous'][d]]['deploy'] for s in v2.three.SYMBOLS] for d in bundle['sample']}
    return {**inputs, 'short_series': series, 'blocked': blocked, 'deploy': deploy}


def native_long(bundle, gauge, carry, fee, marks, trades, funding, proxy, fraction):
    route = {gauge:proxy, 'SOXL':'SOXL', 'SPY':'SPY'}
    market = {**bundle['market'], **{target:{**bundle['market'][target],**marks[symbol]}
                                     for target,symbol in route.items()}}
    cashflows = {**bundle['distributions'], **{target:{d:x for d,x in bundle['distributions'][target].items() if d<FIRST}
                                               for target in route}}
    original = v2.engine.long_replay
    source = inspect.getsource(original)
    updated = source
    for before, after in (
        ("        pre_notional = quantity * market[asset][day]['open'] if asset else 0.",
         "        fund_pre = quantity * funding[route[asset]].get(day,(0.,0.))[0] if asset else 0.\n"
         "        cash -= fund_pre\n"
         "        pre_notional = quantity * market[asset][day]['open'] if asset else 0."),
        ("                fills.append(dict(date=day, signal_date=signal_day, asset=asset, amount=-pre_notional, state=name))\n"
         "                cash += pre_notional * (1 - fee)",
         "                proceeds = quantity * trades[route[asset]].get(day,market[asset][day]['open'])\n"
         "                fills.append(dict(date=day, signal_date=signal_day, asset=asset, amount=-proceeds, state=name))\n"
         "                cash += proceeds * (1 - fee)"),
        ("price = market[target][day]['open']", "price = trades[route[target]].get(day,market[target][day]['open'])"),
        ("                amount = pre_nav * weight - quantity * price",
         "                ratio = fraction if target == symbol and day >= first else 1.\n"
         "                tolerance *= ratio\n"
         "                amount = pre_nav * weight * ratio - quantity * price"),
        ("        nav = cash + quantity * market[asset][day]['close'] if asset else cash",
         "        fund_during = quantity * funding[route[asset]].get(day,(0.,0.))[1] if asset else 0.\n"
         "        cash -= fund_during\n"
         "        nav = cash + quantity * market[asset][day]['close'] if asset else cash"),
        ("        low_nav = cash + quantity * market[asset][day]['low'] if asset else cash",
         "        low_nav = min(cash,cash+fund_during) + quantity * market[asset][day]['low'] if asset else cash"),
        ("asset=asset, state=state, quantity=quantity)", "asset=asset, state=state, quantity=quantity, "
         "fund_pre=fund_pre, fund_during=fund_during)"),
    ):
        assert updated.count(before) == 1, (before, updated.count(before))
        updated = updated.replace(before,after)
    replay = local_variant(original,source,updated,dict(route=route,trades=trades,funding=funding,fraction=fraction,first=FIRST))
    return replay(gauge,bundle['signals'],market,cashflows,carry,fee)


def score(bundle, book, longs):
    ledger = book['ledger']
    seed = next(r['nav'] for r in reversed(ledger) if r['date'] < FIRST)
    units = {}
    funding_cost, gross, net, fills = 0., 0., {}, 0
    for index, gauge in enumerate(v2.three.SYMBOLS, 3):
        shadow = longs[gauge]['ledger']
        units[gauge] = {r['date']: r['sleeve_nav'][index]/shadow[r['date']]['nav'] for r in ledger}
        u = units[gauge]
        funding_cost += math.fsum(u[bundle['previous'][d]]*shadow[d]['fund_pre']+u[d]*shadow[d]['fund_during']
                                 for d in bundle['sample'] if d>=FIRST)
        for fill in longs[gauge]['fills']:
            d = fill['date']
            if d < FIRST or fill['asset'] != gauge:
                continue
            flow = fill['amount']*u[d]
            net[d] = net.get(d,0.)+flow
            gross += abs(flow)
            fills += 1
    return dict(metrics=v2.mix.measure(ledger,FIRST,bundle['end']),
        long_funding_paid_per_100k=100000*funding_cost/seed, route_fills=fills,
        route_gross_turnover=gross/seed, route_net_daily_turnover=math.fsum(map(abs,net.values()))/seed,
        daily_nav={r['date']:r['nav']/seed for r in ledger if r['date']>=FIRST})


def refresh_bundle(bundle, folder):
    recent = v2.mix.recent
    bridge = v2.mix.sizes.previous
    month = next((folder/'recent_bounded').glob('*/manifest.json'))
    mix = next((folder/'mix_bounded').glob('*/manifest.json'))
    end = v2.three.read(month)['end']
    with patch.object(recent,'END',end), patch.object(recent,'SNAPSHOT',month), patch.object(v2.mix.long,'SOURCE',mix):
        src, captured = v2.observe(bridge.inputs, {bridge.inputs:lambda row:(row['raw_risk'],row['tr'])})
        raw, returns = captured[bridge.inputs]
        days,bars,ends,prices,dividends,forecasts,_,strict,_,_ = src
        data,captured = v2.observe(v2.mix.long.long_inputs, {v2.mix.long.long_inputs:lambda row:row['bubble']},
                                   days,prices,dividends)
        market,distributions,signals,carry,checked,_ = data
        trace = captured[v2.mix.long.long_inputs]
    soxx,qqq = ({d:market[s][d]['close'] for d in days} for s in ('SOXX','QQQ'))
    bubble,_ = v2.old_engine.low_release_path(trace,soxx,{d:market['SOXX'][d]['low'] for d in days},
        v2.early.qqq_volatility(days,qqq),{d:rows['SOXX']['sahm'] for d,rows in signals.items()})
    signals = {d:{s:{**row,'bubble':bubble[d]['active']} for s,row in rows.items()} for d,rows in signals.items()}
    breadth_prices = {key:[r['close'] for r in prices[s]] for key,s in {'QQQ':'SOXX','QQQE':'XSD','XLK':'SMH'}.items()}
    breadth,_ = bridge.bridge(days,{d:r['breadth'] for d,r in bridge.raw_flags(days,breadth_prices,ends).items()},
                              {d:{'cap':None} for d in ends})
    gate = {d:bubble[d]['active'] if d in bubble else trace[d]['bubble_active'] for d in days}
    schedules = {s:v2.ratio.shared.bubble_levels(days,rows,strict[s],breadth,gate,False)
                 for s,rows in v2.ratio.grid.release_features(days,returns,raw).items()}
    relative = v2.three.relative_features(days,prices,ends)
    signals = champion.confirmation_signals(dict(days=days,market=market,signals=signals),2)
    assert all(signals[d]==r for d,r in bundle['signals'].items())
    assert all(forecasts[d]==r for d,r in bundle['forecasts'].items())
    assert all(relative[d]==r for d,r in bundle['relative'].items())
    assert all(schedules[s][1][d]==r for s in schedules for d,r in bundle['schedules'][s][1].items())
    return {**bundle,'days':days,'sample':list(signals),'end':end,'bars':bars,'ends':ends,
            'prices':prices,'dividends':dividends,'forecasts':forecasts,'relative':relative,'schedules':schedules,
            'signals':signals,'carry':{**carry,**bundle['carry']},'previous':dict(zip(days[1:],days)),
            'market':{**market,'SOXL':{**market['SOXL'],**bundle['market']['SOXL']}},
            'distributions':{**distributions,'SOXL':bundle['distributions']['SOXL']},
            'hashes':{**bundle['hashes'],**src[8],**checked}}


def run(folder, refresh=None):
    bundle = champion.load_bundle()
    if refresh is not None:
        bundle = refresh_bundle(bundle,refresh)
    marks,trades,funding,evidence = load_market(folder,bundle['end'])
    pointers = v2.three.read(champion.ACTIVE)
    records = {name:load_record(champion.ACTIVE.parent,pointers[name]) for name in champion.VERSIONS}
    results = {}
    for scenario,(neutral,slip,cash_yield) in v2.base.SCENARIOS.items():
        baseline = v2.scenario_inputs(bundle,scenario)
        assert all(x['ledger'][PREVIOUS]['asset'] != s for s,x in baseline['new_long'].items())
        inputs = short_inputs(bundle,baseline,marks['SOXS'],trades['SOXS'],funding['SOXS'],neutral,slip)
        carry = {d:bundle['carry'][d] if cash_yield and d<FIRST else 0. for d in bundle['sample']}
        results[scenario] = {name:{} for name in champion.VERSIONS}
        for case,(proxy,fraction) in CASES.items():
            longs = {s:native_long(bundle,s,carry,inputs['fees'][3],marks,trades,funding,proxy,fraction)
                     for s in v2.three.SYMBOLS}
            for name,version in champion.VERSIONS.items():
                book = version.fixed_replay(bundle,{**inputs,'new_long':longs})
                if scenario == 'main':
                    historical = v2.three.read(records[name][0]['ledger'])['ledger']
                    assert [a for a in book['ledger'] if a['date']<FIRST] == [b for b in historical if b['date']<FIRST]
                assert all(r==0. for t in book['transfers'] for r in t['reserves'][3:])
                results[scenario][name][case] = score(bundle,book,longs)
        print(scenario,'complete',flush=True)
    out = v2.three.ROOT/'research'/dt.datetime.now(UTC).strftime('weather_bn_substitute_%Y%m%dT%H%M%S_%fZ')
    save(out,'results.json',dict(start=FIRST,end=bundle['end'],sessions=len(marks['SMH']),cases=CASES,
        results=results,market_inputs=evidence,signal_inputs=bundle['hashes'],
        champions={s:sha(p) for s,(_,_,p) in records.items()},code_sha256=sha(__file__)))
    print('COMPLETE',out,flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs',type=Path)
    parser.add_argument('--refresh',type=Path)
    args = parser.parse_args()
    run(args.inputs,args.refresh)
