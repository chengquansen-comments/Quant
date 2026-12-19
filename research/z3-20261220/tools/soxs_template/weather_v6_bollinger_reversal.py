"""Transfer the document's band reversal to the sealed V6 capital account."""

from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from tools.market import eth_sol_bollinger_reversal as indicator
from . import weather_v6_bollinger_one_three as earlier
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_bollinger_reversal'
REFERENCE = 'weather_v6_bollinger_one_three_20261126T171800_494007Z'
v6, prior = earlier.v6, earlier.prior
GROSS_CAP = v6.V5.PARAMETERS['opening_gross_cap']
THRESHOLDS = {'price_confirm': (101.,101.,-1.), **indicator.THRESHOLDS}


@dataclass(frozen=True)
class Case:
    label: str
    method: str
    low: float = 3.
    high: float = .90
    fallback: str = 'one'
    protect: bool = True
    sides: tuple = ('low','high')


CASES = {
    'touch3': Case('触轨直接换档 3／0.90 倍','touch'),
    'touch15': Case('触轨直接换档 1.50／0.90 倍','touch',1.5),
    'confirm3': Case('次日收盘反转确认 3／0.90 倍','price_confirm'),
    'confirm15': Case('次日收盘反转确认 1.50／0.90 倍','price_confirm',1.5),
    'strict3': Case('严格 ADX、RSI 反转 3／0.90 倍','strict'),
    'relaxed3': Case('宽松 ADX、RSI 反转 3／0.90 倍','relaxed'),
    'relaxed15': Case('宽松 ADX、RSI 反转 1.50／0.90 倍','relaxed',1.5),
    'touch_unfiltered': Case('触轨 3／0.90 倍，独立压力对照','touch',protect=False),
    'confirm_unfiltered': Case('反转确认 3／0.90 倍，独立压力对照','price_confirm',protect=False),
    'relaxed_v6': Case('原 V6＋宽松反转 3／0.90 倍','relaxed',fallback='v6'),
    'relaxed_v6_low': Case('原 V6＋宽松低位 3 倍','relaxed',fallback='v6',sides=('low',)),
    'relaxed_v6_high': Case('原 V6＋宽松高位 0.90 倍','relaxed',fallback='v6',sides=('high',)),
    'price_v6': Case('原 V6＋价格确认 3／0.90 倍','price_confirm',fallback='v6'),
    'price_v6_low': Case('原 V6＋价格确认低位 3 倍','price_confirm',fallback='v6',sides=('low',)),
    'price_v6_high': Case('原 V6＋价格确认高位 0.90 倍','price_confirm',fallback='v6',sides=('high',)),
}


def touch_states(readings):
    positions = {}
    active = previous_touch = None
    for day, bar in readings.items():
        if active=='low' and not bar.lower<bar.close<bar.middle:
            active = None
        elif active=='high' and not bar.middle<bar.close<bar.upper:
            active = None
        touch = None
        if bar.low<=bar.lower and bar.close<bar.middle:
            touch = 'low'
        elif bar.high>=bar.upper and bar.close>bar.middle:
            touch = 'high'
        if active is None and touch is not None and touch!=previous_touch:
            active = touch
        if active:
            positions[day] = active
        previous_touch = touch
    return positions


def features(bars,history):
    readings = indicator.features((d,bars[d]['close'],bars[d]['high'],bars[d]['low'],bars[d]['volume']) for d in history)
    states = dict(touch=touch_states(readings))
    active = {d:{'cycle':'normal'} for d in history}
    for name,params in THRESHOLDS.items():
        states[name],_ = indicator.reversals(active,readings,params)
    return states


def targets(plans, projected, allowed, case):
    values, applied = {},{}
    for close, old in plans.items():
        side = projected.get(close)
        default = old if case.fallback=='v6' else 1.
        if side=='low' and side in case.sides and (not case.protect or allowed[close]):
            values[close] = case.low
            applied[close] = side
        elif side=='high' and side in case.sides:
            values[close] = min(default,case.high)
            applied[close] = side
        else:
            values[close] = default
    return values,applied


def activity(book,windows,applied,previous):
    counts = {}
    for name,(start,end) in windows.items():
        rows = [r for r in book['ledger'] if start<=r['date']<=end]
        lows = [r for r in rows if applied.get(previous[r['date']])=='low']
        highs = [r for r in rows if applied.get(previous[r['date']])=='high']
        counts[name] = dict(low=[r['date'] for r in lows],high=[r['date'] for r in highs],
                            actual_low_gear=max((r['capital_multiple_open'] for r in lows),default=None),
                            loan_days=sum(r['capital_multiple_open']>1+1e-10 for r in lows),
                            max_open_nominal=max((max(r['gross_open'],r['gross_post_open']) for r in rows),default=None))
    return counts


def run():
    root = v6.V5.ROOT
    _,protocol,frozen,evidence = bound(root,REFERENCE)
    active,_,path = load_active(v6.ACTIVE,version=v6.VERSION)
    if protocol['baseline_sha256']!=sha(path):
        raise ValueError('V6 differs from the original one-versus-three capital study')
    for item in (Path(__file__).resolve(),Path(indicator.__file__).resolve()):
        evidence[str(item)] = sha(item)
    verify_hashes(evidence)
    windows,costs = protocol['windows'],protocol['costs']
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder,'protocol.json',dict(strategy_id=STUDY,baseline=v6.VERSION,source_run=REFERENCE,
        baseline_sha256=sha(path),windows=windows,costs=costs,initial_equity=protocol['initial_equity'],
        parameters=dict(variants={k:asdict(v) for k,v in CASES.items()},thresholds=THRESHOLDS,gross_cap=GROSS_CAP,
                        band_days=indicator.BAND_DAYS,k=indicator.STDDEVS,adx_rsi_days=indicator.INDICATOR_DAYS),
        data_visibility=dict(as_of=active['through_date'],contract_from=v6.V5.FIRST,hashes=evidence,
            inputs='SOXX 同一拆股口径日高、低、收盘。使用附件所述原价均线布林带与 Wilder 指标。'),
        execution='低位触轨时加到1.5或3倍，高位触轨时降到0.90倍。按整套原V6组合的资金倍数处理。'
                  '直接组收盘触轨，确认组等下一日收盘确认向中轨反转。中轨或再次出轨结束。'
                  '弱趋势过滤以ADX与RSI表示。常规组低位加档须通过牛市、空腿保护及待减仓判断。'
                  '所有方案适用170%开盘总名义上限，扩大倍数的数量以实际账本为准。',
        scoring='比较同窗四档成本、单独低位和高位的差异、合约段与2024年起的净收益和最大收盘回撤。'))
    digest = sha(folder/'protocol.json')
    print('RUN',folder,flush=True)
    try:
        bundle = v6.load_bundle()
        days,history = bundle['sample'],bundle['days']
        bars = bundle['market']['SOXX']
        states = features(bars,history)
        horizon = history.index(v6.V5.FIRST)
        truncated = features(bars,history[:horizon])
        assert all(truncated[k]=={d:s for d,s in rows.items() if d<v6.V5.FIRST} for k,rows in states.items())
        assert bundle['end']==active['through_date']
        results = {}
        for cost,terms in costs.items():
            inputs = v6.scenario_inputs(bundle,cost)
            baseline,_,market,_,plans,short,_ = v6.replay(bundle,inputs)
            allowed = earlier.protection(bundle,short,plans)
            variants = {'v6':(plans,{}),'one':(dict.fromkeys(plans,1.),{})}
            variants.update({name:targets(plans,states[c.method],allowed,c) for name,c in CASES.items()})
            rows = {}
            for name,(multiples,applied) in variants.items():
                book = v6.V5.capped_replay(days,market,multiples,gross_cap=GROSS_CAP,
                    trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
                valid = {w:interval for w,interval in windows.items()
                         if book['ledger'] and interval[1]<=book['ledger'][-1]['date']}
                metrics = prior.score_replay(book['ledger'],valid) if valid else {}
                if name in ('v6','one'):
                    assert metrics==frozen['scenarios'][cost][name]['metrics']
                    if name=='v6':
                        assert book['ledger']==baseline['ledger']
                rows[name] = dict(metrics=metrics,exposure=activity(book,windows,applied,bundle['previous']),
                                  failure=book['failure'],costs=book['costs'])
            results[cost] = rows
            print('DONE',cost,flush=True)
        publish(folder,digest,windows,results)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


def publish(folder,digest,windows,results):
    save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,baselines_verified=True,
                                   windows=windows,scenarios=results))
    lines = ['# V6 布林带低位加仓与高位减仓','',
             '|方案|全期年化|全期回撤|全期 Calmar|压力全期 Calmar|2024 年起 Calmar|合约收益／回撤|合约低位／高位日|',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for name,row in results['main'].items():
        label = CASES[name].label if name in CASES else {'v6':'原 V6','one':'固定 1 倍'}[name]
        m = row['metrics']
        full,native,recent = (m.get(w) for w in ('full','native','holdout'))
        stress = results['stress'][name]['metrics'].get('full')
        whole = f'{full["cagr"]:.2%}|{full["drawdown"]:.2%}|{full["calmar"]:.3f}' if full else '触线|—|—'
        s = f'{stress["calmar"]:.3f}' if stress else '—'
        tail = f'{recent["calmar"]:.3f}' if recent else '—'
        n = f'{native["return_in_window"]:.2%}／{native["drawdown"]:.2%}' if native else '—'
        a = row['exposure']['native']
        lines.append(f'|{label}|{whole}|{s}|{tail}|{n}|{len(a["low"])}／{len(a["high"])}|')
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
