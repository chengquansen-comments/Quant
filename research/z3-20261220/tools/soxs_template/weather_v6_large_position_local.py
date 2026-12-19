"""Test local SOXL/SOXS trims on the frozen V6 book when inventory is large."""

from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime
import math
from pathlib import Path
from statistics import mean, median

from tools.data_center.storage import UTC, atomic_write
from . import weather_v6_bollinger_state as bands
from .weather_mix_study import measure
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_large_position_local'
REFERENCE = 'weather_v6_bollinger_state_20261126T164031_920863Z'
v6, prior, volume = bands.v6, bands.prior, bands.volume
SEMI = ('SOXL','SOXS')
ATR_DAYS, ATR_HISTORY = 14,60
LOW_ATR, HIGH_ATR = .90,1.30


@dataclass(frozen=True)
class Rule:
    title: str
    minimum: float
    fraction: float
    dynamic: bool = False
    band_walk: bool = False


CASES = {
    'large05': Rule('半导体仓位≥100%，局部减5%',1.,.05),
    'large10': Rule('半导体仓位≥100%，局部减10%',1.,.10),
    'large20': Rule('半导体仓位≥100%，局部减20%',1.,.20),
    'large_dynamic': Rule('半导体仓位≥100%，按带宽和ATR减5%／10%／20%',1.,.10,True),
    'large_bands': Rule('半导体仓位≥100%，沿轨失速轻减，收复中轨分档恢复',1.,.10,True,True),
    'sensitivity10': Rule('半导体仓位≥85%，局部减10%',.85,.10),
    'sensitivity_dynamic': Rule('半导体仓位≥85%，按带宽和ATR减5%／10%／20%',.85,.10,True),
    'sensitivity_bands': Rule('半导体仓位≥85%，沿轨失速轻减，收复中轨分档恢复',.85,.10,True,True),
}


def atr_ratios(bars, dates):
    spreads = []
    ratios = {}
    before = bars[dates[0]]['close']
    atr = None
    for day in dates:
        bar = bars[day]
        tr = max(bar['high'],before)-min(bar['low'],before)
        before = bar['close']
        if atr is None:
            spreads.append(tr)
            if len(spreads)==ATR_DAYS:
                atr = mean(spreads)
                spreads = [atr/before]
            continue
        atr += (tr-atr)/ATR_DAYS
        p = atr/before
        if len(spreads)>=ATR_HISTORY:
            center = median(spreads[-ATR_HISTORY:])
            if center>0:
                ratios[day] = p/center
        spreads.append(p)
    return ratios


def phases(days, previous, flags):
    seed = dict.fromkeys(previous.values(),1.)
    ordinary,_ = volume.sized_plans(days,previous,seed,flags,'z10',.75,5)
    middle = {d:{**x,'right':x['middle2']} for d,x in flags.items()}
    staged,_ = volume.sized_plans(days,previous,seed,middle,'z10',.75,5)
    mild,_ = volume.sized_plans(days,previous,seed,flags,'walk_contract',.90,3)
    return ordinary,staged,mild


def requested(rule, before, flags, ratios, caps):
    ordinary, staged, mild = caps
    active = (staged if rule.band_walk else ordinary).get(before,1.)<1.
    if not active:
        return .05 if rule.band_walk and mild.get(before,1.)<1. else 0.
    if not rule.dynamic:
        return rule.fraction
    row = flags[before]
    if rule.band_walk and row['middle1']:
        return .05
    relative = ratios.get(before,1.)
    if relative>=HIGH_ATR or row['z_expand125']:
        return .20
    return .05 if relative<LOW_ATR else .10


def matched_intraday(bundle, market, orders, short):
    """Reconcile per-unit semi P&L from post-open inventory and later underlying fills."""
    minutes,_,marks = bundle['v5_limits']
    fills = defaultdict(list)
    for order in orders:
        if order['asset'] not in SEMI:
            continue
        row = market[order['date']]
        sleeve = v6.V5.LAYOUT.index((order['leg'],order['gauge']))
        seed = short['seeds'][order['gauge']] if order['leg']=='short' else 1.
        scale = row['units'][sleeve]/seed
        for fill in order['fills']:
            if fill['phase']=='pre' or fill['at_open']:
                continue
            qty = fill['signed_quantity']*scale
            fills[order['date'],order['asset']].append((fill['minute'],qty,qty*fill['price']+scale*fill['fee']))
    out = {}
    for day,row in market.items():
        for asset in SEMI:
            bar = marks[asset][day]
            start_qty = row['post_open_signed_quantity'].get(asset,0.)
            end_qty = row['close_signed_quantity'].get(asset,0.)
            changes = fills[day,asset]
            verified = start_qty+math.fsum(q for _,q,_ in changes)
            if not math.isclose(verified,end_qty,rel_tol=1e-9,abs_tol=1e-11):
                raise ValueError(f'Intraday inventory mismatch {day}/{asset}')
            funding = 0.
            if day>=v6.V5.FIRST:
                opening,closing = bundle['v6_calendar'][day]
                for stamp,pay in minutes[asset][day]['funding']:
                    if opening<stamp<closing:
                        qty = start_qty+math.fsum(q for t,q,_ in changes if t<stamp)
                        funding += qty*pay
            pnl = end_qty*bar['close']-start_qty*bar['open']-math.fsum(c for _,_,c in changes)-funding
            out[day,asset] = (abs(start_qty)*bar['open'],abs(end_qty)*bar['close'],pnl)
    return out


def local_replay(bundle, baseline, market, matched, previous, caps, flags, ratios, rule, fee):
    nav = anchor = 1.
    last_exposure = 0.
    rows, actions = [],[]
    for core in baseline:
        day = core['date']
        before = previous[day]
        share = nav/anchor
        units = core['units']*share
        fraction = requested(rule,before,flags,ratios,caps) if last_exposure>=rule.minimum else 0.
        identified = [matched[day,a] for a in SEMI if matched[day,a][0]>0.]
        open_notional,close_notional,semiconductor_pnl = (math.fsum(v[i] for v in identified) for i in range(3))
        anchor = core['nav']
        adjusted = share*anchor
        if fraction and open_notional:
            entry_fee = fraction*units*open_notional*fee
            exit_fee = fraction*units*close_notional*fee
            # The underlying opening fees and SPY path already reside in the parent book.
            adjusted -= fraction*units*semiconductor_pnl+entry_fee+exit_fee
            actions.append(dict(day=day,previous_exposure=last_exposure,fraction=fraction,
                                cut_pct_of_nav=fraction*units*open_notional/(share*core['after_v3_open']),
                                net_delta=(adjusted-share*anchor)/nav))
        if adjusted<=0 or not math.isfinite(adjusted):
            raise ValueError(f'Local semiconductor equity invalid {day}')
        # The isolated trim is fully cashed at close, so all parent inventory is restored here.
        nav = adjusted
        last_exposure = units*math.fsum(abs(market[day]['close_signed_notional'].get(a,0.)) for a in SEMI)/nav
        rows.append(dict(date=day,nav=nav))
    return rows,actions


def run():
    root = v6.V5.ROOT
    _, reference, original, evidence = bound(root,REFERENCE)
    active, _, path = load_active(v6.ACTIVE,version=v6.VERSION)
    if reference['baseline_sha256']!=sha(path):
        raise ValueError('V6 changed since the Bollinger research freeze')
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    windows,costs = reference['windows'],reference['costs']
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder,'protocol.json',dict(strategy_id=STUDY,baseline=v6.VERSION,source_run=REFERENCE,
        baseline_sha256=sha(path),windows=windows,costs=costs,initial_equity=reference['initial_equity'],
        parameters=dict(cases={k:asdict(rule) for k,rule in CASES.items()},atr_days=ATR_DAYS,
                        atr_ratio_reference=ATR_HISTORY,atr_low=LOW_ATR,atr_high=HIGH_ATR),
        data_visibility=dict(as_of=active['through_date'],contract_from=v6.V5.FIRST,hashes=evidence,
            signal='前收盘完成 SOXX 日线后取布林状态与 ATR。ATR 除以收盘价再比较前60日中位数。'
                   '大仓用前收盘 SOXL、SOXS 的绝对名义合计除以账户权益。'),
        execution='只调节开盘后已有的半导体仓。按其逐笔原有日内变动等比例减量，SPY 取原 V6 路径。'
                  '局部层每个常规盘开盘后做减量，常规盘收盘按标记价恢复，原日内合约资金费按持仓缩放。'
                  '两边按该成本档额外计费，ETF 代理原隔夜费用仍在底账内。组合账户复利。'
                  '带宽扩张或高 ATR 减两成，正常减一成，低 ATR 减半成。沿轨失速为半成，首次收复中轨缩为半成，两日收复恢复。',
        scoring='四档成本以前收大仓触发门槛、减仓次日收益和最大收盘回撤为主。'
                '外层日内开收盘调整是有价差与费用的研究对照，报告有效减仓日和减仓占净值。'))
    digest = sha(folder/'protocol.json')
    print('RUN',folder,flush=True)
    try:
        bundle = v6.load_bundle()
        dates,previous,history = bundle['sample'],bundle['previous'],bundle['days']
        bars = bundle['market']['SOXX']
        flags = bands.states(bars,history)
        ratios = atr_ratios(bars,history)
        cutoff = history.index(v6.V5.FIRST)
        assert atr_ratios(bars,history[:cutoff])=={d:x for d,x in ratios.items() if d<v6.V5.FIRST}
        caps = phases(dates,previous,flags)
        results = {}
        for cost,terms in costs.items():
            base,_,market,orders,_,short,_ = v6.replay(bundle,v6.scenario_inputs(bundle,cost))
            original_v6 = original['scenarios'][cost]['v6']['metrics']
            assert prior.score_replay(base['ledger'],windows)==original_v6
            matched = matched_intraday(bundle,market,orders,short)
            results[cost] = {'v6':dict(metrics=original_v6, actions=[])}
            for name,rule in CASES.items():
                rows,actions = local_replay(bundle,base['ledger'],market,matched,previous,caps,flags,ratios,rule,
                                            terms['external_trade_fee'])
                metrics = {w:measure(rows,start,end) for w,(start,end) in windows.items()}
                for w,(start,end) in windows.items():
                    if not any(start<=a['day']<=end for a in actions):
                        assert math.isclose(metrics[w]['return_in_window'],original_v6[w]['return_in_window'],
                                            rel_tol=1e-8,abs_tol=1e-8)
                results[cost][name] = dict(metrics=metrics,actions=actions)
            print('DONE',cost,flush=True)
        publish(folder,digest,windows,results)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


def publish(folder,digest,windows,results):
    save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,baselines_verified=True,
                                   windows=windows,scenarios=results))
    lines = ['# V6 大持仓的局部调仓对照','',
             '|方案|全期年化|全期收盘回撤|全期 Calmar|压力全期 Calmar|2024 年起 Calmar|真实合约收益／回撤|减仓全期／合约日|',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for key,row in results['main'].items():
        label = CASES[key].title if key in CASES else '原 V6'
        main = row['metrics']
        lo,hi = windows['native']
        actions = row['actions']
        native = sum(lo<=d['day']<=hi for d in actions)
        stress = results['stress'][key]['metrics']['full']['calmar']
        lines.append(f'|{label}|{main["full"]["cagr"]:.2%}|{main["full"]["drawdown"]:.2%}|{main["full"]["calmar"]:.3f}|{stress:.3f}|'
                     f'{main["holdout"]["calmar"]:.3f}|{main["native"]["return_in_window"]:.2%}／{main["native"]["drawdown"]:.2%}|{len(actions)}／{native}|')
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
