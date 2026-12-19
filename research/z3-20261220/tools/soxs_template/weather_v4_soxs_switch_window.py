"""Retest the long-sleeve SOXS cover switch with an optional three-session entry window."""
from datetime import datetime
from itertools import product
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_v4_long_soxl_short as first
from .backtest_catalog import read_json
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


SOURCE = 'weather_v4_long_soxl_short_20261122T153917_980046Z'
V4 = first.v4
REFERENCE = 'immediate_25_trail15'


def rules():
    cases = {f'immediate_{int(size*100)}_{stop}': ('any', 0, size, stop)
             for size,stop in product(first.SIZES,first.STOPS)}
    cases.update({f'{gate}_{wait}_{int(size*100)}_{stop}':(gate,wait,size,stop)
                  for gate,wait,size,stop in product(('trend20','bounce_fail','break20'),(0,3),(.10,.25),
                                                    ('fixed12','trail15'))})
    return cases


def signals(bundle):
    result = first.market_signals(bundle)
    closes = {a:[bundle['market'][a][d]['close'] for d in bundle['days']] for a in first.GAUGES}
    for i,day in enumerate(bundle['days']):
        if day not in result:
            continue
        weak = {a for a,prices in closes.items() if prices[i]<prices[i-5]
                and prices[i]<math.fsum(prices[i-19:i+1])/20}
        weakness = len(weak)>=2 and 'SOXX' in weak
        path = closes['SOXX']
        bounce = path[i-1]/path[i-2] >= 1.01 and path[i]/path[i-1] <= .99
        result[day].update(trend20=(weakness,weakness),bounce_fail=(weakness and bounce,weakness))
    return result


def opportunities(days, previous, longs, flags, gate, wait):
    plan = {}
    for g in first.SLEEVES:
        rows = longs[g]['ledger']
        release, cover_index = 0., -1
        scheduled = {}
        for i,day in enumerate(days):
            prior = previous[day]
            scheduled[day] = 0.
            if rows[day]['asset'] is not None:
                release = 0.
                continue
            if rows.get(prior,{}).get('asset') == g:
                release, cover_index = rows[day]['pre_notional'], i
            if release and i-cover_index<=wait and flags[prior][gate][0] and all(
                    longs[other]['ledger'][day]['asset'] != 'SOXL' for other in first.SLEEVES):
                scheduled[day], release = release, 0.
        plan[g] = scheduled
    return plan


def run():
    root = first.ROOT
    parent = root/'research'/SOURCE
    binding = read_json(root/'backtest_catalog'/SOURCE/'backtest_record.json')['artifacts_sha256']
    hashes = {str(parent/file):digest for file,digest in binding.items()}
    verify_hashes(hashes)
    old, previous_run = (read_json(parent/file) for file in ('protocol.json','results.json'))
    assert previous_run['protocol_sha256']==hashes[str(parent/'protocol.json')]
    hashes.update(old['data_visibility']['hashes'])
    verify_hashes(hashes)
    record, _, path = load_active(V4.ACTIVE,version=V4.VERSION)
    assert sha(path)==old['baseline_sha256']
    bundle = V4.load_bundle()
    days = bundle['sample']
    cut = {**bundle, 'sample':[d for d in days if d<=first.v3_study.CUTOFF]}
    flags = signals(bundle)
    windows, costs, grid = old['windows'], old['costs'], rules()
    night, night_hashes = first.overnight.load(bundle)
    folder = root/'research'/datetime.now(UTC).strftime('weather_v4_soxs_switch_window_%Y%m%dT%H%M%S_%fZ')
    save(folder,'protocol.json',dict(strategy_id=record['id']+'-long-soxl-switch-window', baseline=record['id'],
        baseline_sha256=sha(path), initial_equity=old['initial_equity'], windows=windows, costs=costs, parameters=grid,
        parent_run=SOURCE, data_visibility=dict(as_of=days[-1],
        hashes={**hashes, **night_hashes, str(Path(__file__).resolve()):sha(__file__)}),
        execution='首轮完成后的定向补测。只用本长份SOXS在开盘真实回补至现金释放的名义。'
        '保留当日切换与包括当日和之后三场的窗口比较；必须继续空仓，首次合格日消费该回补机会。'
        '复用原来的日内和隔夜估值、资金费、手续费、止损、170%同时段开盘上限。'
        '择时比较次开盘前已知：两尺含SOXX低于20日均线且5日下跌，'
        '该条件加前一日SOXX反弹至少1%而当日回落至少1%，以及首轮的20日破位。',
        scoring='沿用四成本和2017–2023训练。至少10个独立入场日且历史开盘和时段上界≤200%。'
        '分别冻结即时切换、择时切换中四成本最低Calmar增量最高者。'
        '逐成本比较原V4和首轮固定即时对照，冻结后复核2024年起及实际合约段。'))
    print('RUN',folder,flush=True)
    try:
        marks = {'SOXS':bundle['etf_soxs'],'SOXL':bundle['etf_soxl'],'SPY':bundle['market']['SPY']}
        soxl = {**marks['SOXL'],**bundle['native_marks']['SOXL']}
        training, material, eligible = {}, {}, set(grid)
        for s,terms in costs.items():
            inputs = V4.scenario_inputs(bundle,s)
            market = first.exposure.market_rows(bundle,inputs)
            targets = V4.rules.targets(days,market,bundle,inputs)[V4.PARAMETERS['rule']]
            feed = soxl,bundle['native_trades']['SOXL'],bundle['native_funding']['SOXL'],(
                bundle['etf_dividends']['SOXL'] if terms['proxy_dividends'] else {})
            budgets = {(signal,wait):opportunities(days,bundle['previous'],inputs['new_long'],flags,signal,wait)
                       for signal,wait,_,_ in grid.values()}
            material[s] = inputs, targets, feed, terms, budgets
            training[s] = {}
            for name,(signal,wait,size,stop) in grid.items():
                book, market, fills, _ = first.replay(cut,inputs,targets,flags,
                    ('main_cover',signal,size,stop),budgets[signal,wait],feed,terms)
                if book['status']!='ok':
                    eligible.discard(name)
                    continue
                risk = first.exposure_check(book['ledger'],market,marks)
                action = first.activity(fills,*windows['train'])
                if risk['unresolved'] or len(action['entry_days'])<10:
                    eligible.discard(name)
                training[s][name] = dict(metrics=first.scoring.training_metrics(book['ledger']),activity=action,risk=risk)
            print('TRAIN',s,flush=True)
        scores = {name:{s:values[name]['metrics']['train']['calmar']-record['scenarios'][s]['train']['calmar']
                        for s,values in training.items()} for name in eligible}
        ranked = sorted(scores,key=lambda n:(-min(scores[n].values()),-scores[n]['main'],grid[n][2],n))
        leaders = {k:next((n for n in ranked if (grid[n][0]=='any')==(k=='immediate')),None)
                   for k in ('immediate','timed')}
        names = list(dict.fromkeys(n for n in (REFERENCE,*leaders.values()) if n))
        save(folder,'selection.json',dict(leaders=leaders,scores=scores))
        result = {}
        for s,(inputs,targets,feed,terms,budgets) in material.items():
            result[s] = {}
            for name in names:
                signal,wait,size,stop = grid[name]
                plan = budgets[signal,wait]
                prefix = opportunities(cut['sample'],bundle['previous'],inputs['new_long'],flags,signal,wait)
                assert all({d:plan[g][d] for d in cut['sample']}==prefix[g] for g in first.SLEEVES)
                book, market, fills, latest = first.replay(bundle,inputs,targets,flags,('main_cover',signal,size,stop),
                                                           plan,feed,terms)
                if book['status']!='ok':
                    result[s][name] = dict(failure=book['failure'])
                    continue
                metrics = first.v3_study.metrics(book['ledger'],windows)
                assert metrics['train']['calmar']==training[s][name]['metrics']['train']['calmar']
                if name==REFERENCE:
                    assert metrics==previous_run['results'][s]['own_cover_untimed']['metrics']
                result[s][name] = dict(metrics=metrics,risk=first.exposure_check(book['ledger'],market,marks),
                    closed_market=first.overnight.audit(night,market,book),latest=latest,
                    last_signal=dict(zip(('entry','hold'),flags[days[-1]][signal])),
                    activity={w:first.activity(fills,*windows[w]) for w in ('full','train','holdout','native','recent')})
        robust = [n for n in names if n in scores and min(scores[n].values())>0 and sum(
            training['main'][n]['metrics'][w]['calmar']>record['scenarios']['main'][w]['calmar']
            for w in first.scoring.FOLDS)>=2]
        first.write_report(folder,result,dict(best=leaders,robust=robust))
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'), selection=leaders,
            robust=robust, scores=scores, selection_sha256=sha(folder/'selection.json'),results=result,training=training))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),
                                             error=type(exc).__name__,detail=str(exc)))
        raise


if __name__ == '__main__':
    run()
