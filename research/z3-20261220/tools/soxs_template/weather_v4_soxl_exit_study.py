"""Improve exits after a V4 long sleeve switches from SOXS into a SOXL short."""
from datetime import datetime
import inspect
from itertools import product
from pathlib import Path
from types import FunctionType

from tools.data_center.storage import UTC
from . import weather_v4_soxs_switch_window as switch
from .backtest_catalog import read_json
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


first, v4 = switch.first, switch.V4
SOURCE = 'weather_v4_soxs_switch_window_20261122T154323_206169Z'
BASELINE = 'immediate_25_fixed12'


def settings():
    # Sessions, closing profit target, closing loss stop, maximum downward opening gap.
    return {BASELINE:(0,0.,.12,0.), 'stop8':(0,0.,.08,0.), 'stop16':(0,0.,.16,0.),
            **{f'hold{n}':(n,0.,.12,0.) for n in (1,2,3,5)},
            **{f'profit{int(p*100)}':(0,p,.12,0.) for p in (.08,.12)},
            **{f'hold{n}_profit{int(p*100)}':(n,p,.12,0.) for n,p in product((2,3),(.08,.12))},
            **{f'skip_down{int(gap*100)}':(0,0.,.12,gap) for gap in (.04,.08)}}


def variant(policy):
    original = first.sleeve_replay
    source = inspect.getsource(original)
    modified = source
    for a,b in (
        ('    blocked = pending_stop = False',
         '    blocked = False\n    pending_stop = None\n    held = 0'),
        ("reason='stop' if pending_stop else",
         "reason=pending_stop if pending_stop else"),
        ('            if budget > 1e-12:',
         '            if budget > 1e-12 and (not gap_limit or day == native_start\n'
         '                                   or opening/prices[prior]["close"] >= 1-gap_limit):'),
        ('                anchor = fill_price', '                anchor = fill_price\n                held = 0'),
        ("            if stop == 'trail15':\n                anchor = min(anchor, close)\n"
         "            pending_stop = stop != 'none' and close/anchor >= (1.15 if stop == 'trail15' else 1.12)",
         "            held += 1\n"
         "            pending_stop = ('stop' if close/anchor >= 1+loss_stop else\n"
         "                            'profit' if profit_target and close/anchor <= 1-profit_target else\n"
         "                            'time' if max_sessions and held >= max_sessions else None)"),
    ):
        assert modified.count(a)==1, a
        modified = modified.replace(a,b)
    sleeve = local_variant(original,source,modified,dict(native_start=first.V3.full.FIRST, **dict(zip(
        ('max_sessions','profit_target','loss_stop','gap_limit'),policy,strict=True))))
    fn = first.replay
    return FunctionType(fn.__code__,{**fn.__globals__,'sleeve_replay':sleeve})


def exits(fills, start, end):
    episodes = [(g, a, b) for g, rows in fills.items() for a,b in zip(rows,rows[1:])
                if b['side']=='cover' and start<=b['date']<=end]
    assert all(a['side']=='short' for _,a,_ in episodes)
    deepest = min(episodes,key=lambda entry:entry[2]['pnl_on_entry'],default=None)
    return dict(closed=len(episodes), jumps_below_20=sum(b['pnl_on_entry']<-.20 for _,_,b in episodes),
                reason_counts={key:sum(b['reason']==key for _,_,b in episodes)
                               for key in ('stop','profit','time','v4_position','signal_cleared')},
                worst=dict(gauge=deepest[0],entry=deepest[1],exit=deepest[2]) if deepest else None)


def run():
    root = first.ROOT
    parent = root/'research'/SOURCE
    binding = read_json(root/'backtest_catalog'/SOURCE/'backtest_record.json')['artifacts_sha256']
    hashes = {str(parent/file):digest for file,digest in binding.items()}
    verify_hashes(hashes)
    old, prior = (read_json(parent/name) for name in ('protocol.json','results.json'))
    assert prior['protocol_sha256']==hashes[str(parent/'protocol.json')] and prior['selection']['immediate']==BASELINE
    hashes.update(old['data_visibility']['hashes'])
    hashes[str(parent/'selection.json')] = prior['selection_sha256']
    verify_hashes(hashes)
    record,_,path = load_active(v4.ACTIVE,version=v4.VERSION)
    assert sha(path)==old['baseline_sha256']
    bundle = v4.load_bundle()
    days = bundle['sample']
    cut = {**bundle,'sample':[d for d in days if d<=first.v3_study.CUTOFF]}
    flags, windows, costs = first.market_signals(bundle), old['windows'], old['costs']
    night, night_hashes = first.overnight.load(bundle)
    grid = settings()
    folder = root/'research'/datetime.now(UTC).strftime('weather_v4_soxl_exit_%Y%m%dT%H%M%S_%fZ')
    save(folder,'protocol.json',dict(strategy_id=record['id']+'-soxl-short-exits',baseline=record['id'],
        baseline_sha256=sha(path),parent_run=SOURCE,reference=BASELINE,initial_equity=1.,windows=windows,costs=costs,
        parameters=dict(order='持有交易日数、收盘止盈幅度、固定收盘止损幅度、放弃开空的低开幅度',grid=grid,
                        per_long_sleeve=.25),
        data_visibility=dict(as_of=days[-1],hashes={**hashes,**night_hashes,str(Path(__file__).resolve()):sha(__file__)}),
        execution='原长份回补SOXS时以最多25%闲置份额净值切换到SOXL空头，新开名义不超过原回补。'
        '固定止损、止盈和超时以已完成收盘判定，次开盘回补，止损优先。持有时长包含入场当日。'
        '低开过滤以实际开盘标记对上一个收盘标记计算，ETF转合约首日跳过该过滤。两段沿用原成本和170%开盘限额。'
        '盘中与闭市估值用作敞口核验，没有模拟盘中成交。',
        scoring='只用2017–2023四成本训练，剔除少于十个独立入场日及无法核实200%上限的组合。'
        '按四成本相对上一轮25%固定12%止损的最小Calmar增量排序。训练期主成本三个子段至少两个胜出另列。'
        '冻结总体及单纯时限、单纯止盈、改变止损或低开过滤各组首选，再评估2024年起和真实合约82日。'))
    print('RUN',folder,flush=True)
    try:
        marks = {'SOXS':bundle['etf_soxs'],'SOXL':bundle['etf_soxl'],'SPY':bundle['market']['SPY']}
        soxl = {**marks['SOXL'],**bundle['native_marks']['SOXL']}
        candidates = {n:variant(params) for n,params in grid.items()}
        reference = ('main_cover','any',.25,'fixed12')
        training, datasets, eligible = {}, {}, set(grid)
        for s,terms in costs.items():
            inputs = v4.scenario_inputs(bundle,s)
            base = first.exposure.market_rows(bundle,inputs)
            targets = v4.rules.targets(days,base,bundle,inputs)[v4.PARAMETERS['rule']]
            opportunities = switch.opportunities(days,bundle['previous'],inputs['new_long'],flags,'any',0)
            feed = soxl,bundle['native_trades']['SOXL'],bundle['native_funding']['SOXL'],(
                      bundle['etf_dividends']['SOXL'] if terms['proxy_dividends'] else {})
            args = inputs,targets,flags,reference,opportunities,feed,terms
            datasets[s] = args
            training[s] = {}
            for n,replay in candidates.items():
                book,market,fills,_ = replay(cut,*args)
                if book['status']!='ok':
                    eligible.discard(n)
                    continue
                training[s][n] = first.scoring.training_metrics(book['ledger'])
                if (len(first.activity(fills,*windows['train'])['entry_days'])<10 or
                        first.exposure_check(book['ledger'],market,marks)['unresolved']):
                    eligible.discard(n)
            assert training[s][BASELINE]['train']['calmar']==prior['results'][s][BASELINE]['metrics']['train']['calmar']
            print('TRAIN',s,flush=True)
        scores = {}
        for n in eligible:
            dp = {s:rows[n]['train']['calmar']-rows[BASELINE]['train']['calmar'] for s,rows in training.items()}
            wins = sum(training['main'][n][w]['calmar']>training['main'][BASELINE][w]['calmar'] for w in first.scoring.FOLDS)
            scores[n] = dict(costs=dp, floor=min(dp.values()), folds_won=wins)
        ranked = sorted((n for n in scores if n!=BASELINE),key=lambda n:(-scores[n]['floor'],-scores[n]['costs']['main'],n))
        groups = dict(best=ranked[0] if ranked else None)
        for key in ('hold','profit','stop','skip_down'):
            groups[key] = next((n for n in ranked if n.startswith(key) and (key!='hold' or '_profit' not in n)),None)
        verify_names = list(dict.fromkeys(n for n in (BASELINE,*groups.values()) if n))
        save(folder,'selection.json',dict(groups=groups,scores=scores))
        result, hash_files = {}, {}
        for s,args in datasets.items():
            profiles = result[s] = {}
            for n in verify_names:
                book,market,fills,latest = candidates[n](bundle,*args)
                if book['status']!='ok':
                    profiles[n] = dict(failure=book['failure'])
                    continue
                if n in (BASELINE,groups['best']):
                    prefix = candidates[n](cut,*args)[0]['ledger']
                    assert prefix==book['ledger'][:len(prefix)]
                metrics = first.v3_study.metrics(book['ledger'],windows)
                if n==BASELINE:
                    assert metrics==prior['results'][s][BASELINE]['metrics']
                profiles[n] = dict(metrics=metrics,risk=first.exposure_check(book['ledger'],market,marks),
                    closed_market=first.overnight.audit(night,market,book),latest=latest,
                    exits={w:exits(fills,*windows[w]) for w in ('full','holdout','native')},
                    activity={w:first.activity(fills,*windows[w]) for w in ('full','holdout','native')})
                if s=='main':
                    filename = f'{n}_fills.json'
                    save(folder,filename,fills)
                    hash_files[filename] = sha(folder/filename)
            print('VERIFY',s,flush=True)
        robust = [n for n in verify_names if scores[n]['floor']>0 and scores[n]['folds_won']>=2]
        first.write_report(folder,result,dict(best=groups,robust=robust))
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'),source=SOURCE,groups=groups,
            selection_sha256=sha(folder/'selection.json'),eligible=len(eligible),scores=scores,robust=robust,
            results=result,baseline_v4=record['scenarios'],training=training,fills_hashes=hash_files))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),
                                             error=type(exc).__name__,detail=str(exc)))
        raise


if __name__=='__main__':
    run()
