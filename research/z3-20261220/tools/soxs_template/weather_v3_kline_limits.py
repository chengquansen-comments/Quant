"""Test causal high/low forecasts for V3 long-sleeve limit prices."""
import datetime as dt
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import math
from pathlib import Path
from unittest.mock import patch

from tools.data_center.storage import UTC, atomic_write
from . import weather_v3_kline_forecast as model
from . import weather_v3_limit as limit
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


CHAMPION = limit.champion
ROOT = CHAMPION.v2.three.ROOT
BASELINE = 'weather_v3_limit_20261122T022626_408663Z'
CAP = .03
TICK = Decimal('0.01')
CASES = {
    'close': ('fixed', 0, 0),
    'fixed_100': ('fixed', 100, 100),
    'fixed_100_300': ('fixed', 100, 300),
    'fixed_300': ('fixed', 300, 300),
    'k65_90': ('kline', 65, 90),
    'k80_95': ('kline', 80, 95),
    'k90_95': ('kline', 90, 95),
    'u65_90': ('unconditional', 65, 90),
    'u80_95': ('unconditional', 80, 95),
    'u90_95': ('unconditional', 90, 95),
}


def reducing(asset, quantity):
    return quantity > 0 if asset == 'SOXS' else quantity < 0


class Adaptive(limit.Execution):
    def __init__(self, fixed, predictions, settings, switch=None):
        super().__init__(fixed.bars, fixed.prior_native, 0)
        self.fixed, self.predictions = fixed, predictions
        self.kind, self.entry, self.exit = settings
        self.switch = switch

    def limit_price(self, asset, quantity, signal_day, day=None):
        anchor = self.fixed.limit_price(asset, quantity, signal_day, day)
        if day == CHAMPION.full.FIRST or self.switch and (day or signal_day) < self.switch:
            return anchor
        setting = self.exit if reducing(asset, quantity) else self.entry
        if self.kind == 'fixed':
            move = math.copysign(setting / 10_000, quantity)
        else:
            lookup = self.predictions[asset].get(signal_day)
            if lookup is None:
                return anchor
            side = 'buy' if quantity > 0 else 'sell'
            move = math.expm1(lookup[side][str(setting)])
        price = anchor * (1 + min(CAP, max(-CAP, move)))
        if (day or signal_day) >= CHAMPION.full.FIRST:
            center = Decimal(str(anchor))
            cap = Decimal(str(CAP))
            lower = (center*(1-cap)).quantize(TICK,rounding=ROUND_CEILING)
            upper = (center*(1+cap)).quantize(TICK,rounding=ROUND_FLOOR)
            marked = Decimal(str(price)).quantize(TICK,rounding=ROUND_FLOOR if quantity>0 else ROUND_CEILING)
            price = float(min(upper,max(lower,marked)))
        assert math.isfinite(price) and price > 0
        return price


def marks(bundle):
    return {s:{**historical,**bundle['native_marks'][s]} for s,historical in
            {'SOXS':bundle['etf_soxs'], 'SOXL':bundle['etf_soxl'], 'SPY':bundle['market']['SPY']}.items()}


def compare(bundle, scenario, fixed, mark, short, long_quote):
    long = limit.long_leg.long_replay
    with patch.object(limit.short_leg, 'short_replay', return_value=short), patch.object(
            limit.long_leg, 'long_replay', lambda b,s,_:long(b,s,long_quote)):
        return limit.replay(bundle,scenario,fixed,'joint',mark)


def orders_score(orders, window, trade):
    lo, hi = window
    sides = {}
    for name, exit_order in [('increase',False),('reduce',True)]:
        rows = [r for r in orders if r['leg']=='long' and lo<=r['date']<=hi
                and reducing(r['asset'],r['signed_quantity'])==exit_order]
        filled = [r for r in rows if r['price'] is not None]
        saved = [math.copysign(1.,r['signed_quantity'])*math.log(trade[r['asset']][r['date']]['open']/r['price'])
                 for r in filled]
        sides[name] = dict(attempts=len(rows), fills=len(filled), misses=len(rows)-len(filled),
                           fill_rate=len(filled)/len(rows) if rows else None,
                           fill_only_vs_open_log_bps=10_000*math.fsum(saved)/len(saved) if saved else None)
    return sides


def check():
    model.check()
    days = ('2026-07-29','2026-07-30')
    bars = {'SOXS':{days[0]:dict(close=100.),days[1]:dict(open=104.,low=104.,high=106.,close=105.)}}
    q = limit.Execution(bars,{'SOXS':100.},0)
    fast = Adaptive(q,{},('fixed',100,300))
    assert fast.limit_price('SOXS',-1.,*days)==99.
    assert fast.limit_price('SOXS',1.,*days)==103.
    assert fast('SOXS',1.,*days)==(103.,None,False)
    p = {'SOXS':{days[0]:{'buy':{'95':math.log(1.02687)},'sell':{'80':math.log(.99235)}}}}
    forecast = Adaptive(q,p,('kline',80,95))
    assert forecast.limit_price('SOXS',1.,*days)==102.68
    assert forecast.limit_price('SOXS',-1.,*days)==99.24


def archive():
    p = ROOT/'research'/BASELINE
    record = CHAMPION.v2.three.read(ROOT/'backtest_catalog'/BASELINE/'backtest_record.json')
    hashes = {str(p/k):record['artifacts_sha256'][k] for k in ('protocol.json','results.json')}
    verify_hashes(hashes)
    protocol,result = (CHAMPION.v2.three.read(p/k) for k in ('protocol.json','results.json'))
    assert result['protocol_sha256']==hashes[str(p/'protocol.json')]
    verify_hashes(protocol['data_visibility']['hashes'])
    return protocol,result,hashes


def run():
    from . import weather_v3_kline_extension as extension

    v2, full = CHAMPION.v2, CHAMPION.full
    record,_,record_path = load_active(CHAMPION.ACTIVE,version=CHAMPION.VERSION)
    previous,raw,previous_hashes = archive()
    bundle = CHAMPION.load_bundle()
    bars,trade_hashes,prior_native = limit.price_source.load_trade_bars(bundle)
    current,latest_bars,latest_hashes = extension.extend(bundle,bars)
    end = bundle['end']
    windows = dict(full=(bundle['start'],end), train=(bundle['start'],'2023-12-29'),
                   holdout=('2024-01-01','2025-12-31'), since2024=('2024-01-01',end),
                   native=(full.FIRST,end), recent=('2026-10-05',end))
    extended = {'native_latest':(full.FIRST,current['end']), 'new_sessions':('2026-11-16',current['end'])}
    folder = ROOT/'research'/dt.datetime.now(UTC).strftime('weather_v3_kline_limits_%Y%m%dT%H%M%S_%fZ')
    scoring = '2017–2023 年四成本中，较前收盘固定限价的最小 Calmar 增量。K 线、仅历史分布和固定报价分别排名，平手按预置顺序。'
    save(folder,'protocol.json',dict(baseline=record['id'], baseline_sha256=sha(record_path),
        strategy_id=previous['strategy_id']+'-kline-quantiles',windows={**windows,**extended},
        initial_equity=1.,costs=previous['costs'],
        parameters=dict(cases=CASES, maximum_price_deviation=CAP, native_tick='0.01',
                        kline=dict(history=model.HISTORY, neighbors=model.NEIGHBORS,
                                   minimum=model.MIN_HISTORY, feature_window=model.FEATURE_WINDOW,
                                   features=model.FEATURES)),
        data_visibility=dict(full_end=end, extended_end=current['end'], contract_from=full.FIRST,
            retained_earlier_macro_forecasts=current.get('extension_forecast_vintage_differences', []),
            hashes={**previous_hashes,**previous['data_visibility']['hashes'],**trade_hashes,**latest_hashes,
                    **{m.__file__:sha(m.__file__) for m in (model,extension)},str(Path(__file__)):sha(__file__)}),
        execution='空腿和四份归位保持前收盘固定限价。只改变长腿标的订单报价，'
                  '增仓和实际减仓分别报价。买价取次日低点预估成交概率对应分位，卖价取高点对应反分位。'
                  '价格距上个成交收盘最多3%，合约买价向下、卖价向上取0.01价位。首个合约会话及预测未就绪沿用前收盘。'
                  '维持下一常规盘有效、严格越价才模拟成交、未成交后收盘更新，不用市价补单。'
                  '匹配固定前收盘偏差及不读取K线状态的滚动分布。阴影资金单位连续，不模拟数量网格、队列或市价保护撤单。',
        scoring=scoring))
    print('RUN',folder,flush=True)
    try:
        check()
        fixed = limit.Execution(bars,prior_native,0)
        forecast,diagnostic = model.forecast(bars,bundle['sample'],full.FIRST)
        control = diagnostic.pop('unconditional_predictions')
        estimates = {'kline':forecast,'unconditional':control,'fixed':{}}
        mark = marks(bundle)
        results = {}
        for scenario in v2.base.SCENARIOS:
            base = CHAMPION.fixed_replay(bundle,CHAMPION.scenario_inputs(bundle,scenario))
            scores = {'v3':dict(metrics=limit.metrics(base['ledger'],windows))}
            short = limit.short_leg.short_replay(bundle,scenario,fixed)
            for key,params in CASES.items():
                quote = fixed if key=='close' else Adaptive(fixed,estimates[params[0]],params)
                book,orders = compare(bundle,scenario,fixed,mark,short,quote)
                m = limit.metrics(book['ledger'],windows)
                if key=='close':
                    for k in windows.keys() & raw['results'][scenario]['close_limit']['metrics'].keys():
                        assert m[k]==raw['results'][scenario]['close_limit']['metrics'][k]
                scores[key] = dict(metrics=m,execution={k:orders_score(orders,windows[k],bars)
                                for k in ('train','holdout','native','recent')})
            results[scenario] = scores
            print(scenario,'verified',flush=True)
        scores = {k:min(s[k]['metrics']['train']['calmar']-s['close']['metrics']['train']['calmar']
                        for s in results.values()) for k in CASES}
        winners = {group:max((k for k,v in CASES.items() if v[0]==group),key=scores.__getitem__)
                   for group in ('kline','unconditional','fixed')}
        # Also compare identical forecast probabilities with and without K-line conditioning.
        matched = 'u'+winners['kline'][1:]
        selected = tuple(dict.fromkeys(('close',*winners.values(),matched)))
        short = limit.short_leg.short_replay(bundle,'main',fixed)
        stop = windows['train'][1]
        prefix = [d for d in bundle['sample'] if d<=stop]
        small = {**bundle,'sample':prefix,'bars':[r for r in bundle['bars'] if r['date']<=stop],
                 'ends':{d for d in bundle['ends'] if d<=stop}}
        prefix_predictions,prefix_diag = model.forecast(bars,prefix,full.FIRST)
        prefix_diag.pop('unconditional_predictions')
        for key in selected:
            params = CASES[key]
            quote = fixed if key=='close' else Adaptive(fixed,estimates[params[0]],params)
            book,orders = compare(bundle,'main',fixed,mark,short,quote)
            if key==winners['kline']:
                a = Adaptive(fixed,prefix_predictions,params)
                s = limit.short_leg.short_replay(small,'main',fixed)
                b,p = compare(small,'main',fixed,mark,s,a)
                assert b['ledger']==book['ledger'][:len(prefix)]
                assert p==[r for r in orders if r['date']<=stop]
            save(folder,f'{key}_ledger.json',dict(book=book,orders=orders))
        latest = latest_replay(current,latest_bars,prior_native,extended,selected,winners,full.FIRST,
                               (forecast,control),end,record,results['main'])
        report(folder,results,scores,winners,matched,latest,end,current['end'])
        save(folder,'results.json',dict(protocol_sha256=sha(folder/'protocol.json'), results=results,
            selection=dict(training_scores=scores,winners=winners,matched=matched), calibration=diagnostic,
            latest=latest))
        print('COMPLETE',folder,flush=True)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=sha(folder/'protocol.json'),
                                          error=type(exc).__name__,detail=str(exc)))
        raise


def latest_replay(bundle,bars,prior_native,windows,selected,winners,first,frozen_predictions,end,record,frozen):
    fixed,mark = limit.Execution(bars,prior_native,0), marks(bundle)
    forecast,diag = model.forecast(bars,bundle['sample'],first)
    control = diag.pop('unconditional_predictions')
    for earlier,latest in zip(frozen_predictions,(forecast,control),strict=True):
        for asset,old in earlier.items():
            assert all(latest[asset][d]==row for d,row in old.items() if d<end)
    estimates = {'fixed':{},'kline':forecast,'unconditional':control}
    short = limit.short_leg.short_replay(bundle,'main',fixed)
    base = CHAMPION.fixed_replay(bundle,CHAMPION.scenario_inputs(bundle,'main'))
    original = CHAMPION.v2.three.read(record['ledger'])
    assert [r for r in base['ledger'] if r['date']<=end]==original['ledger']
    out = {'v3':dict(metrics=limit.metrics(base['ledger'],windows))}
    old_ledger = None
    for key in (*selected,'kline_same_start'):
        params = CASES[winners['kline'] if key=='kline_same_start' else key]
        q = fixed if key=='close' else Adaptive(fixed,estimates[params[0]],params,
                                              switch=first if key=='kline_same_start' else None)
        book,orders = compare(bundle,'main',fixed,mark,short,q)
        if key=='close':
            old_ledger = [r for r in book['ledger'] if r['date']<first]
        if key=='kline_same_start':
            assert old_ledger==[r for r in book['ledger'] if r['date']<first]
        else:
            assert limit.metrics(book['ledger'],{'native':(first,end)})['native']==frozen[key]['metrics']['native']
        out[key] = dict(metrics=limit.metrics(book['ledger'],windows),
                        execution={k:orders_score(orders,w,bars) for k,w in windows.items()})
    return out


def report(folder,results,scores,winners,matched,latest,end,extended_end):
    lines = ['# 半导体晴雨 V3 K 线预测限价', '',
        f'主回测至 {end}，已冻结候选补验至 {extended_end}。相比固定限价，空腿和四份归位沿用相同定价。',
        f"K 线首选 {winners['kline']}，训练四成本最小 Calmar 增量 {scores[winners['kline']]:+.4f}。"
        '合约模型按 0.01 价格单位报价。盘口能否排队成交留待验证。',
        '', '| 成本 | 方案 | 训练 Calmar | 2024–2025 年化 | 2024–2025 回撤 | 原合约段收益 |',
        '|---|---|---:|---:|---:|---:|']
    for scenario,cases in results.items():
        for key in dict.fromkeys(('v3','close',*winners.values(),matched)):
            m = cases[key]['metrics']
            lines.append(f"| {scenario} | {key} | {m['train']['calmar']:.3f} | {m['holdout']['cagr']:.2%} | "
                         f"{m['holdout']['drawdown']:.2%} | {m['native']['return_in_window']:.2%} |")
    lines += ['', '| 方案 | 真实合约段收益至补验日 | 收盘回撤 | 新增五日收益 |', '|---|---:|---:|---:|']
    for key,row in latest.items():
        m = row['metrics']
        lines.append(f"| {key} | {m['native_latest']['return_in_window']:.2%} | "
                     f"{m['native_latest']['drawdown']:.2%} | {m['new_sessions']['return_in_window']:.2%} |")
    atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode())


if __name__=='__main__':
    run()
