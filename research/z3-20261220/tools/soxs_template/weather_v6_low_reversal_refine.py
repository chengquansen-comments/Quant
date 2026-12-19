"""Refine the two-times low reversal on the already selected V6 combination."""

from dataclasses import asdict, dataclass
from datetime import datetime
from itertools import product
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_v6_candidate_combinations as selected
from . import weather_v6_bollinger_reversal as reversal
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_low_reversal_refine'
REFERENCE = 'weather_v6_candidate_combinations_20261126T222949_637279Z'
v6 = selected.v6
INDICATORS = reversal.indicator
ADX_LEVELS = (20,22,25)
RSI_LEVELS = (35,40)
CONFIRMATIONS = ('price','adx','recent_high','band_progress','twice')
MAX_HOLD_DAYS = (0,3,5)
ENTRY_PROGRESS = .25
FULL_GEAR = 2.
SEED_GEAR = 1.25
MIN_TRAIN_EPISODES = 5
MARCH = ('2026-03-13','2026-03-30')


@dataclass(frozen=True)
class Rule:
    adx: int = 25
    rsi: int = 40
    check: str = 'price'
    hold: int = 0
    stage: bool = False
    stop: bool = False


EXTRAS = {'staged':Rule(stage=True),'stop':Rule(stop=True),
          'staged_stop':Rule(stage=True,stop=True),'staged3':Rule(hold=3,stage=True),
          'stop3':Rule(hold=3,stop=True),'twice_staged':Rule(check='twice',stage=True)}


def universe():
    grid = {f'adx{a}_rsi{r}_{check}_{hold}':Rule(a,r,check,hold)
            for a,r,check,hold in product(ADX_LEVELS,RSI_LEVELS,CONFIRMATIONS,MAX_HOLD_DAYS)}
    return {**grid,**EXTRAS}


def indicator_features(bars,history):
    return INDICATORS.features((day,bars[day]['close'],bars[day]['high'],bars[day]['low'],bars[day]['volume'])
                               for day in history)


def accept(rule,today,setup):
    if rule.check=='adx':
        return today.adx<=setup['adx']
    if rule.check=='recent_high':
        return today.close>setup['high']
    if rule.check=='band_progress':
        return today.close-setup['close']>=ENTRY_PROGRESS*(today.middle-today.lower)
    return True


def low_states(history,readings,raw,confirmations,rule):
    targets = {}
    pending = None
    active = None
    setup_low = 0.
    entry_close = 0.
    gear = 0.
    previous = None
    for i,day in enumerate(history):
        today = readings.get(day)
        if raw.get(day)!='low':
            pending = active = None
            previous = today
            continue
        confirmation = confirmations.get(day)
        if confirmation is not None and confirmation['side']=='low':
            setup = confirmation['setup']
            setup_low = setup['low']
            pending = i if rule.check=='twice' else None
            if rule.check!='twice' and accept(rule,today,setup):
                active = i
                entry_close = today.close
                gear = SEED_GEAR if rule.stage else FULL_GEAR
        elif pending is not None and i==pending+1:
            pending = None
            if today.close>previous.close and today.adx<rule.adx:
                active = i
                entry_close = today.close
                gear = SEED_GEAR if rule.stage else FULL_GEAR
        if active is not None:
            if rule.hold and i-active>=rule.hold or rule.stop and today.close<setup_low:
                active = None
            else:
                if rule.stage and i>active and today.close>max(entry_close,previous.close):
                    gear = FULL_GEAR
                targets[day] = gear
        previous = today
    return targets


def run_targets(plans,baseline,loans,eligible):
    desired = baseline.copy()
    for day,multiple in loans.items():
        if day in plans and eligible[day] and baseline[day]>=plans[day] and multiple>plans[day]:
            desired[day] = multiple
    return desired


def added_days(books,windows):
    base,other = books
    details = {}
    for w,(start,end) in windows.items():
        observed = [(p,q) for p,q in zip(base,other,strict=True) if start<=p['date']<=end]
        actual,new,was_active = [],0,False
        for p,q in observed:
            assert p['date']==q['date']
            active = q['capital_multiple_open']>p['capital_multiple_open']+1e-10
            if active:
                actual.append(q['date'])
                if not was_active:
                    new += 1
            was_active = active
        details[w] = dict(active=actual,sessions=len(actual),episodes=new)
    return details


def compare(results,variants):
    rows = {}
    for name in ('A','AD',*variants):
        counts = [x[name]['activity']['train']['episodes'] for x in results.values()]
        deltas = {w:min(x[name]['metrics'][w]['calmar']-x['AD']['metrics'][w]['calmar'] for x in results.values())
                  for w in selected.SCORING_WINDOWS}
        rows[name] = dict(episodes=min(counts),train_gain=deltas['train'],
                          fold_min=min(deltas[w] for w in selected.TRAIN_FOLDS),deltas=deltas)
    order = sorted((k for k in variants if rows[k]['episodes']>=MIN_TRAIN_EPISODES),
                   key=lambda k:(-rows[k]['train_gain'],-rows[k]['fold_min'],k!='adx25_rsi40_price_0',k))
    return order,rows


def run():
    root = v6.V5.ROOT
    _,protocol,earlier,evidence = bound(root,REFERENCE)
    record,_,path = load_active(v6.ACTIVE,version=v6.VERSION)
    if protocol['baseline_sha256']!=sha(path) or earlier['selected']!='AD reversal_gear=2.0':
        raise ValueError('Frozen combination or V6 baseline changed')
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    windows,costs = protocol['windows'],protocol['costs']
    variants = universe()
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder,'protocol.json',dict(strategy_id=STUDY,baseline=earlier['selected'],source_run=REFERENCE,
        baseline_sha256=sha(path),windows=windows,costs=costs,initial_equity=protocol['initial_equity'],
        parameters=dict(cases={name:asdict(r) for name,r in variants.items()},breakout_cap=(.75,5),
            progress=ENTRY_PROGRESS,full=FULL_GEAR,seed=SEED_GEAR,minimum_train_episodes=MIN_TRAIN_EPISODES),
        data_visibility=dict(as_of=record['through_date'],contract_from=v6.V5.FIRST,hashes=evidence,
            signal='SOXX已完成日线的布林下轨、ADX和RSI。触轨后已收盘的价格及ADX可用于确认。'),
        execution='固定日线减仓、原V6杠杆许可和开盘170%名义上限。'
            '低位研究比较ADX和RSI、ADX回落、收盘突破信号日高点、回到带内半宽四分之一、以及再等一日收涨。'
            '比较最多持有3或5日、跌破触轨日低点取消、以及先1.25倍确认后再升到2倍。'
            '持有日从反弹确认起算，中轨或再次出轨依照原规则解除。',
        scoring='仅2017至2023年按较原低位2倍的四成本最差Calmar增量排序，至少五轮实际加仓，'
            '同分比较三个训练子窗的最差值。2024年起、实际合约窗和2026年3月作为已见历史复核。'))
    digest = sha(folder/'protocol.json')
    print('RUN',folder,flush=True)
    try:
        bundle = v6.load_bundle()
        dates,previous,history = bundle['sample'],bundle['previous'],bundle['days']
        bars = bundle['market']['SOXX']
        assert bundle['end']==record['through_date']
        flags = selected.local.bands.states(bars,history)
        cut = selected.cap_days(dates,previous,flags,'z10',.75,5)
        cut_signals = {previous[d] for d in cut}
        info = indicator_features(bars,history)
        truncated = history[:history.index(v6.V5.FIRST)]
        assert indicator_features(bars,truncated)=={d:r for d,r in info.items() if d<v6.V5.FIRST}
        ordinary = dict.fromkeys(history,{'cycle':'normal'})
        state_catalog = {(a,r):INDICATORS.reversals(ordinary,info,(a,r,60.))
                         for a,r in product(ADX_LEVELS,RSI_LEVELS)}
        candidates = {k:low_states(history,info,*state_catalog[r.adx,r.rsi],r) for k,r in variants.items()}
        frozen_low = {d:2. for d,s in state_catalog[25,40][0].items() if s=='low'}
        assert candidates['adx25_rsi40_price_0']==frozen_low
        results = {}
        active_windows = {**windows,'march':MARCH}
        for cost,terms in costs.items():
            inputs = v6.scenario_inputs(bundle,cost)
            _,_,market,_,plans,short,_ = v6.replay(bundle,inputs)
            allowed = selected.attack.protection(bundle,short,plans)
            whole = {day:min(plan,.75) if day in cut_signals else plan for day,plan in plans.items()}
            def replay(p):
                book = v6.V5.capped_replay(dates,market,p,gross_cap=selected.RISK_CAP,
                    trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
                if book['status']!='ok':
                    raise ValueError(f'Replay failed {cost} {book["failure"]}')
                return book['ledger']
            control = replay(whole)
            rows = {'A':dict(metrics=selected.metrics(control,active_windows),activity=added_days((control,control),active_windows))}
            selected.frozen_controls({w:rows['A']['metrics'][w] for w in windows},earlier['results']['A'][cost]['metrics'])
            for name,loans in {'AD':frozen_low,**candidates}.items():
                p = run_targets(plans,whole,loans,allowed)
                ledger = replay(p)
                measures = selected.metrics(ledger,active_windows)
                if name in ('AD','adx25_rsi40_price_0'):
                    selected.frozen_controls({w:measures[w] for w in windows},earlier['results'][earlier['selected']][cost]['metrics'])
                rows[name] = dict(metrics=measures,activity=added_days((control,ledger),active_windows))
            results[cost] = rows
            print('DONE',cost,flush=True)
        ordered,scores = compare(results,variants)
        publish(folder,digest,active_windows,results,ordered,scores,variants)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


def publish(folder,digest,windows,results,ordered,scores,variants):
    save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,baselines_verified=True,
        windows=windows,cases={k:asdict(v) for k,v in variants.items()},scenarios=results,
        selected=ordered[0] if ordered else None,ranking=ordered,selection_scores=scores))
    lines = ['# V6 组合低位反转两倍的优化','',
             '|方案|训练四成本最差 Calmar 增量|训练实际加仓轮数|全期 Calmar|压力全期 Calmar|2024 年起 Calmar|3 月区间收益／最大回撤|',
             '|---|---:|---:|---:|---:|---:|---:|']
    ordered_names = dict.fromkeys(['A','AD',*ordered,*variants])
    for name in ordered_names:
        main = results['main'][name]['metrics']
        stress = results['stress'][name]['metrics']
        s = scores[name]
        march = main['march']
        lines.append(f'|{name}|{s["train_gain"]:+.3f}|{s["episodes"]}|{main["full"]["calmar"]:.3f}|'
                     f'{stress["full"]["calmar"]:.3f}|{main["holdout"]["calmar"]:.3f}|'
                     f'{march["return_in_window"]:.2%}／{march["drawdown"]:.2%}|')
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
