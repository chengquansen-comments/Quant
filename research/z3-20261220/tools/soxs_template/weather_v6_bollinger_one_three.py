"""Replay a Bollinger-controlled one-versus-three capital multiple on frozen V6."""

from dataclasses import asdict, dataclass
from datetime import datetime
from itertools import product
import math
from pathlib import Path
from statistics import mean, pstdev

from tools.data_center.storage import UTC, atomic_write
from . import weather_v6_zscore_holding as holding
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_bollinger_one_three'
REFERENCE = 'weather_v6_zscore_holding_20261126T170134_292207Z'
v6, prior = holding.v6, holding.prior
PERIOD = 20
VOLUME = 1.20
LEVERAGED = 3.
SIZES = (v6.V5.PARAMETERS['opening_gross_cap'],3.)
FILTERS = {'original':'原进攻许可','protection':'牛市且空腿无保护或待减仓','bands':'布林独立压力对照'}
ENTRIES = {'inner':(1.,False,'1σ 内轨'), 'outer':(2.,False,'2σ 外轨'),
           'confirmed':(2.,True,'2σ 外轨＋放量、扩宽、正 MACD 线')}


@dataclass(frozen=True)
class Case:
    entry: str
    permission: str
    gross_cap: float


CASES = {f'{entry}_{permission}_{int(cap*100)}':Case(entry,permission,cap)
         for entry,permission,cap in product(ENTRIES,FILTERS,SIZES)}


def bollinger(bars,history):
    prices = [bars[d]['close'] for d in history]
    z = holding.bands.tuned.zscores(prices,PERIOD)
    logs = [math.log(x) for x in prices]
    metrics = prior.daily_features(bars,history)
    dollars = [bars[d]['volume']*bars[d]['close'] for d in history]
    points = {}
    for i,day in enumerate(history):
        if day not in metrics or i<PERIOD:
            continue
        width = pstdev(logs[i-PERIOD+1:i+1])
        old_width = pstdev(logs[i-PERIOD:i])
        confirmed = width>old_width and dollars[i]>=VOLUME*mean(dollars[i-PERIOD:i]) and metrics[day]['macd']>0.
        points[day] = dict(z=z[i],confirmed=confirmed)
    return points


def protection(bundle, short, dates):
    """A separate bullish permission with V6's explicit SOXS protection switches."""
    gauges = v6.V5.GAUGES
    raw = short['native_status']
    eligible = {}
    for day in dates:
        risks = [raw[symbol][day] for symbol in gauges]
        guarded = any(s['weather'] or s['trend'] or s['ml'] or
            (s['pending'] and s['pending']['quantity']<0) for s in risks)
        eligible[day] = bool(bundle['signals'][day]['SOXX']['bull'] and not guarded)
    return eligible


def switch(plans, points, cleared, case):
    threshold, needs_confirmation, _ = ENTRIES[case.entry]
    borrowing = False
    targets = {}
    for day, old in plans.items():
        close = points[day]
        allowed = (old>1. if case.permission=='original' else
                   cleared[day] if case.permission=='protection' else True)
        if not allowed or close['z']<=0.:
            borrowing = False
        elif close['z']>threshold and (not needs_confirmation or close['confirmed']):
            borrowing = True
        targets[day] = LEVERAGED if borrowing else 1.
    return targets


def diagnose(book,windows):
    result = {}
    for name,(start,end) in windows.items():
        rows = [row for row in book['ledger'] if start<=row['date']<=end]
        actual = [row for row in rows if row['capital_multiple_open']>1+1e-10]
        days = [row['date'] for row in actual]
        result[name] = dict(request3=sum(row['target']==LEVERAGED for row in rows),
                            actual3=sum(row['capital_multiple_open']>=LEVERAGED-1e-10 for row in rows),
                            borrowed=len(days),borrowed_dates=days,
                            max_gross_open=max((max(row['gross_open'],row['gross_post_open']) for row in rows),default=None),
                            peak_funded=max((row['capital_multiple_open'] for row in rows),default=None),
                            max_intraday_gross_bound=max((row['gross_intraday_upper'] for row in rows),default=None))
    return result


def run():
    root = v6.V5.ROOT
    _,protocol,reference,evidence = bound(root,REFERENCE)
    active,_,path = load_active(v6.ACTIVE,version=v6.VERSION)
    if protocol['baseline_sha256']!=sha(path):
        raise ValueError('Active V6 differs from the frozen research book')
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    windows,costs = protocol['windows'],protocol['costs']
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder,'protocol.json',dict(strategy_id=STUDY,baseline=v6.VERSION,source_run=REFERENCE,
        baseline_sha256=sha(path),windows=windows,costs=costs,initial_equity=protocol['initial_equity'],
        parameters=dict(cases={k:asdict(v) for k,v in CASES.items()},entries=ENTRIES,permission=FILTERS,
                        period=PERIOD,volume_multiple=VOLUME,base=1.,funded_multiple=LEVERAGED,open_caps=SIZES),
        data_visibility=dict(as_of=active['through_date'],contract_from=v6.V5.FIRST,hashes=evidence,
            signal='SOXX完成收盘。20日对数价和总体标准差划内外轨。确认组要求带宽扩张、成交额达前20日均量1.2倍和MACD线为正。'),
        execution='原V6是1／1.25倍基准，另用固定1倍对照。突破后请求3倍资金，回到中轨或失去借款许可后回1倍。'
                  '原进攻组使用V6原杠杆许可，保护组检验牛市、空腿天气趋势和ML保护、是否有待减仓。'
                  '按原次开盘复利账本回放。300%开盘名义上限用于压力对照。投资组合可能在非开盘时段漂移。'
                  '原账本的日内净值下界触及非正时记录失败。',
        scoring='比较四档成本、真实合约及2024年起窗口。分别记录请求3倍、实际融资、实际3倍及开盘名义。'
                '净值触线时只保留失败前已完整结束的统计窗口。'))
    digest = sha(folder/'protocol.json')
    print('RUN',folder,flush=True)
    try:
        bundle = v6.load_bundle()
        days,history = bundle['sample'],bundle['days']
        prices = bundle['market']['SOXX']
        signal = bollinger(prices,history)
        cut = history.index(v6.V5.FIRST)
        assert bollinger(prices,history[:cut])=={d:r for d,r in signal.items() if d<v6.V5.FIRST}
        assert bundle['end']==active['through_date']
        out = {}
        for cost,terms in costs.items():
            inputs = v6.scenario_inputs(bundle,cost)
            baseline,_,market,_,plans,short,_ = v6.replay(bundle,inputs)
            observed = protection(bundle,short,plans)
            targets = {'v6':(plans,SIZES[0]), 'one':(dict.fromkeys(plans,1.),SIZES[0])}
            for key,case in CASES.items():
                targets[key] = switch(plans,signal,observed,case),case.gross_cap
            result = {}
            for case,(desired,cap) in targets.items():
                book = v6.V5.capped_replay(days,market,desired,gross_cap=cap,
                    trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
                exposure = diagnose(book,windows)
                last = book['ledger'][-1]['date'] if book['ledger'] else ''
                valid = {k:v for k,v in windows.items() if v[1]<=last}
                metrics = prior.score_replay(book['ledger'],valid) if valid else {}
                if case in ('v6','one'):
                    old = reference['scenarios'][cost][case]
                    assert metrics==old['metrics'] and exposure['full']['borrowed']==old['exposure']['full']['actual_borrowed']
                    if case=='v6':
                        assert book['ledger']==baseline['ledger']
                assert all(row['max_gross_open'] is None or row['max_gross_open']<=cap+1e-10 for row in exposure.values())
                result[case] = dict(metrics=metrics,exposure=exposure,costs=book['costs'],failure=book['failure'])
            out[cost] = result
            print('DONE',cost,flush=True)
        publish(folder,digest,windows,out)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


def publish(folder,digest,windows,result):
    save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,baselines_verified=True,
                                   windows=windows,scenarios=result))
    lines = ['# V6 布林带一倍与三倍资金档','',
             '|设定|开盘名义上限|全期年化|全期回撤|全期 Calmar|压力 Calmar|真实合约收益／回撤|实际 3 倍全期／合约|',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for key,row in result['main'].items():
        case = CASES.get(key)
        label = ENTRIES[case.entry][2]+'，'+FILTERS[case.permission] if case else ('原 V6' if key=='v6' else '固定 1 倍')
        cap = case.gross_cap if case else SIZES[0]
        full,native = (row['metrics'].get(w) for w in ('full','native'))
        stress = result['stress'][key]['metrics'].get('full')
        result_full = f'{full["cagr"]:.2%}|{full["drawdown"]:.2%}|{full["calmar"]:.3f}' if full else f'触线 {row["failure"]["date"]}|—|—'
        result_native = f'{native["return_in_window"]:.2%}／{native["drawdown"]:.2%}' if native else '—'
        result_stress = f'{stress["calmar"]:.3f}' if stress else '触线'
        a,b = (row['exposure'][w]['actual3'] for w in ('full','native'))
        lines.append(f'|{label}|{cap:.0%}|{result_full}|{result_stress}|{result_native}|{a}／{b}|')
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
