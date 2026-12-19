"""Tune the SOXX Z-score filter on the frozen V6 price-and-volume trigger."""

from datetime import datetime
from itertools import product
import math
from pathlib import Path
from statistics import mean, median, pstdev

from tools.data_center.storage import UTC, atomic_write
from . import weather_v6_break_ablation as ablation
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_zscore_tune'
REFERENCE = 'weather_v6_break_ablation_20261126T160642_630639Z'
v6, prior, volume = ablation.v6, ablation.prior, ablation.source
LOOKBACKS = (10,15,20,30)
LEVELS = (-.25,-.50,-.75,-1.00)
DROPS = (.15,.25,.40)
BASE = (20,-.50,.25)
MIN_TRAIN_WARNINGS = 10
CONTROLS = {'v6':'原 V6', 'price_volume':'仅价格＋放量', 'break_volume':'原三指标', 'z':'原 Z-score'}


def zscores(closes, length):
    log_closes = [math.log(price) for price in closes]
    values = {}
    for i in range(length-1,len(closes)):
        window = log_closes[i-length+1:i+1]
        deviation = pstdev(window)
        values[i] = (window[-1]-mean(window))/deviation if deviation else 0.
    return values


def signals_for_grid(bars, history, grid):
    signals = ablation.builds(bars, history)
    close_prices = [bars[d]['close'] for d in history]
    scores = {n:zscores(close_prices,n) for n in LOOKBACKS}
    for i, day in enumerate(history):
        if day not in signals:
            continue
        flags = signals[day]
        for name,(length,level,fall) in grid.items():
            z = scores[length]
            flags[name] = flags['price_volume'] and z[i]<level and z[i-1]-z[i]>=fall
        assert flags[case_name(*BASE)]==flags['z']
    return signals


def case_name(length,level,fall):
    return f'z{length}_{-level:.2f}_{fall:.2f}'


def warning_dates(days, previous, signals, cases):
    dates = dict.fromkeys(cases)
    for name in cases:
        flags = [signals[previous[d]][name] for d in days]
        dates[name] = [day for day,active,old in zip(days,flags,[False]+flags[:-1],strict=True) if active and not old]
    return dates


def rank(grid, results, warnings, train):
    scores = {}
    for case in grid:
        n = sum(train[0]<=day<=train[1] for day in warnings[case])
        delta = min(row[case]['metrics']['train']['calmar']-row['z']['metrics']['train']['calmar']
                    for row in results.values())
        scores[case] = dict(train_min_delta=delta,train_warnings=n)
    eligible = [name for name,row in scores.items() if row['train_warnings']>=MIN_TRAIN_WARNINGS]
    ordered = sorted(eligible,key=lambda name:(-scores[name]['train_min_delta'],grid[name]!=BASE,name))
    return ordered,scores


def neighbors(grid, chosen):
    levels = (LOOKBACKS,LEVELS,DROPS)
    params = grid[chosen]
    center = [axis.index(x) for axis,x in zip(levels,params,strict=True)]
    return [name for name,other in grid.items() if sum(abs(axis.index(x)-c)
            for axis,x,c in zip(levels,other,center,strict=True))==1]


def run():
    root = v6.V5.ROOT
    _, protocol, reference, evidence = bound(root,REFERENCE)
    record,_,active = load_active(v6.ACTIVE,version=v6.VERSION)
    if protocol['baseline_sha256']!=sha(active):
        raise ValueError('Frozen Z-score control differs from registered V6')
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    windows,costs = protocol['windows'],protocol['costs']
    grid = {case_name(*points):points for points in product(LOOKBACKS,LEVELS,DROPS)}
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder,'protocol.json',dict(strategy_id=STUDY,baseline='z',source_run=REFERENCE,
        baseline_sha256=sha(active),windows=windows,costs=costs,initial_equity=protocol['initial_equity'],
        parameters=dict(grid=grid,z_baseline=BASE,controls=CONTROLS,minimum_train_warnings=MIN_TRAIN_WARNINGS,
                        volume_multiple=volume.SETTINGS['break_rvol'],capital_cap=ablation.CAP,hold=ablation.HOLD,
                        gross_cap=v6.V5.PARAMETERS['opening_gross_cap']),
        data_visibility=dict(as_of=record['through_date'],contract_from=v6.V5.FIRST,hashes=evidence,
            signal='SOXX 拆股调整收盘价取对数，按含当天的回看窗口用总体标准差计算 Z-score。'),
        execution='全部 Z-score 组固定原 5 日低位破位、10 日均线、前 20 日高点和成交额门槛。'
                  '只调回看天数、Z-score 上限和单日最小下降。原次开减仓和恢复规则适用于所有研究组。',
        scoring='2017 至 2023 年只用至少十次独立警报的参数，按四档成本相对原 Z-score 最差 Calmar 增量选参。'
                '全史、2024 年起和真实合约段复核，记录警报次数及邻近参数。'))
    digest = sha(folder/'protocol.json')
    print('RUN',folder,flush=True)
    try:
        bundle = v6.load_bundle()
        days,previous,history = bundle['sample'],bundle['previous'],bundle['days']
        assert bundle['end']==record['through_date']
        bars = bundle['market']['SOXX']
        flags = signals_for_grid(bars,history,grid)
        cutoff = history.index(v6.V5.FIRST)
        assert signals_for_grid(bars,history[:cutoff],grid)=={d:r for d,r in flags.items() if d<v6.V5.FIRST}
        all_cases = (*CONTROLS,*grid)
        dates = warning_dates(days,previous,flags,[case for case in all_cases if case!='v6'])
        results = {}
        for cost,terms in costs.items():
            baseline,_,market,_,plans,*_ = v6.replay(bundle,v6.scenario_inputs(bundle,cost))
            rows = {}
            for case in all_cases:
                book,changes = baseline,{}
                if case!='v6':
                    targets,changes = volume.sized_plans(days,previous,plans,flags,case,ablation.CAP,ablation.HOLD)
                    book = v6.V5.capped_replay(days,market,targets,gross_cap=v6.V5.PARAMETERS['opening_gross_cap'],
                        trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
                if book['status']!='ok':
                    raise ValueError(f'Replay failed {cost}/{case}')
                metrics = prior.score_replay(book['ledger'],windows)
                if case in CONTROLS:
                    old = reference['scenarios'][cost][case]
                    assert metrics==old['metrics'] and changes==old['changes']
                rows[case] = dict(metrics=metrics,changes=changes)
            results[cost] = rows
            print('DONE',cost,flush=True)
        ordered,scores = rank(grid,results,dates,windows['train'])
        publish(folder,digest,windows,grid,results,ordered,scores,dates)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


def publish(folder,digest,windows,grid,results,ordered,scores,dates):
    selected = ordered[0] if ordered else None
    nearby = neighbors(grid,selected) if selected else []
    save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,baselines_verified=True,windows=windows,
        grid=grid,scenarios=results,selected=selected,ranking=ordered,selection_scores=scores,warning_dates=dates,neighbors=nearby))
    lines = ['# V6 Z-score 超参数对照','',
             '|方案|训练最差 Calmar 增量|全期 Calmar|压力全期 Calmar|2024 年起 Calmar|合约收益／收盘回撤|合约警报|',
             '|---|---:|---:|---:|---:|---:|---:|']
    for case in (*CONTROLS,*ordered,*(k for k in grid if k not in ordered)):
        primary = results['main'][case]['metrics']
        adverse = results['stress'][case]['metrics']
        inside = primary['native']
        label = CONTROLS.get(case)
        if label is None:
            days,level,drop = grid[case]
            label = f'{days} 日，低于 {level:.2f}，下降 {drop:.2f}'
        lo,hi = windows['native']
        n = sum(lo<=d<=hi for d in dates.get(case,[]))
        dtrain = f'{scores[case]["train_min_delta"]:+.3f}' if case in scores else '—'
        lines.append(f'|{label}|{dtrain}|{primary["full"]["calmar"]:.3f}|{adverse["full"]["calmar"]:.3f}|'
                     f'{primary["holdout"]["calmar"]:.3f}|{inside["return_in_window"]:.2%}／{inside["drawdown"]:.2%}|{n}|')
    if selected:
        values = [scores[k]['train_min_delta'] for k in nearby]
        lines.extend(['',f'首选参数的轴向相邻组合共 {len(nearby)} 个，训练 Calmar 增量中位数为 {median(values):+.3f}。'])
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
