"""Measure which technical entry gates add value to the V6 volume-break signal."""

from datetime import datetime
from pathlib import Path
from types import FunctionType

from tools.data_center.storage import UTC, atomic_write
from . import weather_v6_volume_top as source
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_break_ablation'
REFERENCE = 'weather_v6_volume_top_20261126T113952_749259Z'
v6, prior = source.v6, source.prior
CAP, HOLD = .75, 5
CASES = {
    'v6': ('原 V6', ()),
    'price_volume': ('仅价格＋放量', ()),
    'macd': ('加 MACD', ('macd',)),
    'rsi': ('加 RSI', ('rsi',)),
    'z': ('加 Z-score', ('z',)),
    'macd_rsi': ('加 MACD＋RSI', ('macd', 'rsi')),
    'macd_z': ('加 MACD＋Z-score', ('macd', 'z')),
    'rsi_z': ('加 RSI／Z-score', ('rsi', 'z')),
    'break_volume': ('现行放量破位三指标', ('macd', 'rsi', 'z')),
}


def accepts(indicators, current, previous):
    params = source.SETTINGS
    if 'macd' in indicators and current['hist']>=previous['hist']:
        return False
    declines, weak = [], []
    if 'rsi' in indicators:
        declines.append(previous['rsi']-current['rsi']>=params['rsi_delta'])
        weak.append(current['rsi']<params['break_rsi'])
    if 'z' in indicators:
        declines.append(previous['z']-current['z']>=params['z_delta'])
        weak.append(current['z']<params['break_z'])
    return any(declines) and any(weak) if declines else True


def builds(bars, history):
    signals = source.build_signals(bars, history)
    technical = prior.daily_features(bars, history)
    for previous, day in zip(history, history[1:]):
        if day not in signals:
            continue
        flags = signals[day]
        full_rule = flags['break_volume']
        price_and_volume = flags['break_price'] and flags['rvol']>=source.SETTINGS['break_rvol']
        for case, (_, indicators) in CASES.items():
            if case!='v6':
                flags[case] = price_and_volume and accepts(indicators,technical[day],technical[previous])
        assert flags['break_volume']==full_rule
    return signals


def run():
    root = v6.V5.ROOT
    _, source_protocol, earlier, evidence = bound(root,REFERENCE)
    current, _, path = load_active(v6.ACTIVE,version=v6.VERSION)
    if source_protocol['baseline_sha256']!=sha(path):
        raise ValueError('Registered V6 differs from the frozen volume-break study')
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    windows,costs = source_protocol['windows'],source_protocol['costs']
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder,'protocol.json',dict(strategy_id=STUDY,baseline=v6.VERSION,source_run=REFERENCE,
        baseline_sha256=sha(path),windows=windows,costs=costs,initial_equity=source_protocol['initial_equity'],
        parameters=dict(cases=CASES,thresholds=source.SETTINGS,cap=CAP,hold=HOLD,
                        gross_cap=v6.V5.PARAMETERS['opening_gross_cap']),
        data_visibility=dict(as_of=current['through_date'],contract_from=v6.V5.FIRST,hashes=evidence,
                             signal='只用已完成 SOXX 日线和拆股调整后一致的成交额。'),
        execution='各组固定破位、成交量、次开盘减至0.75倍、最多5日以及原右侧恢复条件。'
                  '只替换入场指标门槛。保留 RSI 和 Z-score 时，衰减和弱势门槛均在保留指标中分别取或。',
        scoring='同截止比较四档成本的全期、2017至2023年、2024年起及真实合约区间。'
                '另计次开盘后5日内最大下探至少5%的命中比例和事件数。'))
    digest = sha(folder/'protocol.json')
    print('RUN',folder,flush=True)
    try:
        bundle = v6.load_bundle()
        days,previous,history = bundle['sample'],bundle['previous'],bundle['days']
        assert bundle['end']==current['through_date']
        bars = bundle['market']['SOXX']
        signals = builds(bars,history)
        cutoff = history.index(v6.V5.FIRST)
        assert builds(bars,history[:cutoff])=={d:r for d,r in signals.items() if d<v6.V5.FIRST}
        outcomes = {}
        for cost,terms in costs.items():
            baseline,_,market,_,plans,*_ = v6.replay(bundle,v6.scenario_inputs(bundle,cost))
            result = {}
            for case in CASES:
                book,changes = baseline,{}
                if case!='v6':
                    targets,changes = source.sized_plans(days,previous,plans,signals,case,CAP,HOLD)
                    book = v6.V5.capped_replay(days,market,targets,gross_cap=v6.V5.PARAMETERS['opening_gross_cap'],
                        trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
                if book['status']!='ok':
                    raise ValueError(f'Replay failed {cost}/{case}')
                metrics = prior.score_replay(book['ledger'],windows)
                if case in ('v6','break_volume'):
                    control = earlier['scenarios'][cost][case]
                    assert metrics==control['metrics'] and changes==control['next_open_changes']
                result[case] = dict(metrics=metrics,changes=changes,costs=book['costs'])
            outcomes[cost] = result
            print('DONE',cost,flush=True)
        study_cases = {k:(title,k,CAP,HOLD) for k,(title,_) in CASES.items() if k!='v6'}
        audit = FunctionType(source.event_study.__code__,{**source.event_study.__globals__,'CASES':study_cases})
        events = audit(days,previous,bars,signals,windows)
        for window,d in events.items():
            assert d['break_volume']==earlier['event_study'][window]['break_volume']
        publish(folder,digest,windows,outcomes,events)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


def publish(folder,digest,windows,outcomes,events):
    save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,baselines_verified=True,
                                   windows=windows,scenarios=outcomes,event_study=events))
    lines = ['# V6 放量破位指标消融', '',
             '|方案|全期年化|全期最大收盘回撤|全期 Calmar|压力全期 Calmar|2024 年起 Calmar|合约收益|全期5日下探命中／事件|',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for case,(label,_) in CASES.items():
        main = outcomes['main'][case]['metrics']
        stress = outcomes['stress'][case]['metrics']['full']
        full = main['full']
        event = events['full'].get(case,{}).get('5')
        count = event['count'] if event else 0
        hit = f'{round(count*event["hit_rate"])}/{count}' if count else '—'
        lines.append(f'|{label}|{full["cagr"]:.2%}|{full["drawdown"]:.2%}|{full["calmar"]:.3f}|'
                     f'{stress["calmar"]:.3f}|{main["holdout"]["calmar"]:.3f}|{main["native"]["return_in_window"]:.2%}|{hit}|')
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
