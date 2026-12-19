"""Daily Z-score layers for held V6 capital and its separately funded increment."""

from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
import math
from pathlib import Path
from statistics import mean, pstdev

from tools.data_center.storage import UTC, atomic_write
from . import weather_v6_bollinger_state as bands
from . import weather_v3_timed_leverage as leverage
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_zscore_holding'
REFERENCE = 'weather_v6_bollinger_state_20261126T164031_920863Z'
LOCAL = 'weather_v6_large_position_local_20261126T164501_730815Z'
v6, prior = bands.v6, bands.prior
SETTINGS = dict(base_window=10,borrow_window=20,weak=-1.,deep=-2.,deep_release=-.50,base_release=0.,
                deep_base=.75,weak_base=.90,inner=1.,outer=2.,borrow_release=0.,small_debt=.10,full_debt=.25,
                outer_volume=1.20,alternate_min_gross=.65,large_semis=1.)


@dataclass(frozen=True)
class Rule:
    label: str
    base_z: bool = False
    borrow: str = 'original'
    permitted: str = 'original'
    large_only: bool = False


CASES = {
    'v6': Rule('原 V6'),
    'one': Rule('固定 1 倍对照',borrow='none'),
    'base_only': Rule('基础仓分档，优先归还杠杆',base_z=True),
    'borrow_only': Rule('只给原许可的杠杆分档',borrow='z'),
    'both': Rule('基础仓与原许可杠杆均分档',base_z=True,borrow='z'),
    'both_volume': Rule('基础仓与原许可杠杆分档，满杠杆验量宽',base_z=True,borrow='volume'),
    'both_relaxed': Rule('基础仓与杠杆分档，强势最低名义门槛65%',base_z=True,borrow='z',permitted='gross65'),
    'both_relaxed_volume': Rule('强势名义门槛65%，满杠杆验量宽',base_z=True,borrow='volume',permitted='gross65'),
    'large_only': Rule('基础仓只在半导体大仓时分档，杠杆按原许可分档',base_z=True,borrow='z',large_only=True),
}


def base_tier(previous, z):
    s = SETTINGS
    if z<=s['deep'] or previous==s['deep_base'] and z<s['deep_release']:
        return s['deep_base']
    if z<=s['weak'] or previous<1. and z<s['base_release']:
        return s['weak_base']
    return 1.


def debt_tier(previous, z, premium=True):
    s = SETTINGS
    if z<=s['borrow_release']:
        return 0.
    if z>=s['outer'] and premium or previous==s['full_debt'] and z>=s['inner']:
        return s['full_debt']
    if z>=s['inner'] or previous>0.:
        return s['small_debt']
    return 0.


def compute_states(bars, history):
    p = SETTINGS
    prices = [bars[d]['close'] for d in history]
    log_close = [math.log(x) for x in prices]
    zbase = bands.tuned.zscores(prices,p['base_window'])
    zborrow = bands.tuned.zscores(prices,p['borrow_window'])
    dollars = [bar['volume']*bar['close'] for bar in (bars[d] for d in history)]
    base, debt, debt_with_volume = 1.,0.,0.
    width_before = 0.
    flags = {}
    for i in range(p['borrow_window'],len(history)):
        days = p['borrow_window']
        trailing = log_close[i-days+1:i+1]
        width = 2*math.sinh(2*pstdev(trailing))
        # A positive level with width backing can authorize the full increment.
        volume_ok = dollars[i]>=p['outer_volume']*mean(dollars[i-days:i])
        base = base_tier(base,zbase[i])
        debt = debt_tier(debt,zborrow[i])
        debt_with_volume = debt_tier(debt_with_volume,zborrow[i],width>width_before and volume_ok)
        width_before = width
        flags[history[i]] = dict(base=base,z=debt,volume=debt_with_volume,z10=zbase[i],z20=zborrow[i])
    return flags


def eligibility(bundle, market, inputs, short, long, plans):
    """Reproduce parent authorization, then vary only its minimum gross floor."""
    gauges = v6.V5.GAUGES
    statuses = {s:{d:{**r,'new_allowed':r['close_new_allowed']} for d,r in short['native_status'][s].items()}
                for s in gauges}
    flags = leverage.gate_flags(bundle,{**inputs,'native_status':statuses,'new_long':long['new_long']})
    enabled = {}
    standard = v6.V5.v4.PARAMETERS['min_attack_gross']
    for day,target in plans.items():
        risks = [statuses[s][day] for s in gauges]
        pending = any(r['pending'] and r['pending']['quantity']<0 for r in risks)
        permission = flags[day]['permission'] and not pending
        row = market[day]
        gross = row['gross_close']/row['nav']
        assert (target>1.) == (permission and gross>=standard and gross*1.25>1.)
        enabled[day] = permission and gross>=SETTINGS['alternate_min_gross']
    return enabled


def funded_targets(plans, actual_book, market, signals, eligible, rule):
    targets = {}
    actual = {row['date']:row for row in actual_book['ledger']}
    for day, old in plans.items():
        state = signals[day]
        row = market[day]
        live = actual[day]
        semi = sum(abs(row['close_signed_notional'][a]) for a in ('SOXS','SOXL'))*live['units']/live['nav']
        can_trim = rule.base_z and (not rule.large_only or semi>=SETTINGS['large_semis'])
        base = state['base'] if can_trim else 1.
        if base<1.:
            targets[day] = base
            continue
        if rule.borrow=='original':
            add = max(0.,old-1.)
        elif rule.borrow=='none':
            add = 0.
        else:
            allowed = old>1. or rule.permitted=='gross65' and eligible[day]
            add = state[rule.borrow] if allowed else 0.
        targets[day] = base+add
    return targets


def statistics(book,windows):
    details = {}
    for name,(start,end) in windows.items():
        rows = [r for r in book['ledger'] if start<=r['date']<=end]
        details[name] = dict(opening_bands=dict(Counter(str(round(row['target'],2)) for row in rows)),
            actual_borrowed=sum(r['capital_multiple_open']>1+1e-10 for r in rows),
            mean_actual_borrow=mean(max(0.,r['capital_multiple_open']-1.) for r in rows),
            max_open_nominal=max(max(r['gross_open'],r['gross_post_open']) for r in rows),
            fees_as_fraction=math.fsum((r['borrow_cost']+r['overlay_fee'])/r['before_open'] for r in rows),
            dates_borrowed=[r['date'] for r in rows if r['capital_multiple_open']>1+1e-10])
    return details


def run():
    root = v6.V5.ROOT
    _, protocol, reference, evidence = bound(root,REFERENCE)
    _, _, _, local_evidence = bound(root,LOCAL)
    active, _, path = load_active(v6.ACTIVE,version=v6.VERSION)
    if protocol['baseline_sha256']!=sha(path):
        raise ValueError('Registered V6 differs from the frozen Bollinger study')
    evidence.update(local_evidence)
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    windows,costs = protocol['windows'],protocol['costs']
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder,'protocol.json',dict(strategy_id=STUDY,baseline=v6.VERSION,source_run=REFERENCE,
        baseline_sha256=sha(path),windows=windows,costs=costs,initial_equity=protocol['initial_equity'],
        parameters=dict(cases={k:asdict(v) for k,v in CASES.items()},settings=SETTINGS,
                        gross_cap=v6.V5.PARAMETERS['opening_gross_cap']),
        data_visibility=dict(as_of=active['through_date'],contract_from=v6.V5.FIRST,hashes=evidence,
            signal='SOXX 完成收盘价取对数。10日管理基础资金，20日管理新增融资。用当日已见带宽与前20日成交额均量确认外轨。'),
        execution='外层资金按次常规开盘估值调整。基础仓0.75／0.90／1.00倍，低于一倍时先归还融资。'
                  '沿内轨和外轨分别试增加0.10／0.25倍。跌回内轨下方降档，回到中轨归还融资。'
                  '65%组只调整V6的最低有效总名义门槛。QQQ牛市、原长腿许可、空腿保护和待减仓门禁继续适用。'
                  '记录合同实际开盘名义和费用。标的成交、换腿和资金费由原V6账本处理。',
        scoring='同窗四档成本对比基础仓、杠杆和交互收益，报告实际借款天数与开盘总名义。'))
    digest = sha(folder/'protocol.json')
    print('RUN',folder,flush=True)
    try:
        bundle = v6.load_bundle()
        dates = bundle['sample']
        history = bundle['days']
        bars = bundle['market']['SOXX']
        flags = compute_states(bars,history)
        cutoff = history.index(v6.V5.FIRST)
        assert compute_states(bars,history[:cutoff])=={d:r for d,r in flags.items() if d<v6.V5.FIRST}
        assert bundle['end']==active['through_date']
        outcomes = {}
        for cost,terms in costs.items():
            inputs = v6.scenario_inputs(bundle,cost)
            baseline,_,market,_,plans,short,long = v6.replay(bundle,inputs)
            enabled = eligibility(bundle,market,inputs,short,long,plans)
            rows = {}
            for name,rule in CASES.items():
                targets = funded_targets(plans,baseline,market,flags,enabled,rule)
                book = v6.V5.capped_replay(dates,market,targets,gross_cap=v6.V5.PARAMETERS['opening_gross_cap'],
                    trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
                if book['status']!='ok':
                    raise ValueError(f'V6 replay failed {cost}/{name}')
                metrics = prior.score_replay(book['ledger'],windows)
                if name=='v6':
                    assert targets==plans and metrics==reference['scenarios'][cost]['v6']['metrics']
                rows[name] = dict(metrics=metrics,exposure=statistics(book,windows),costs=book['costs'])
            outcomes[cost] = rows
            print('DONE',cost,flush=True)
        publish(folder,digest,windows,outcomes)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


def publish(folder,digest,windows,rows):
    save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,baselines_verified=True,
                                   windows=windows,scenarios=rows))
    lines = ['# V6 持仓期间 Z-score 分档','',
             '|方案|全期年化|全期收盘回撤|全期 Calmar|压力全期 Calmar|2024 年起 Calmar|合约收益／回撤|实际加杠杆日全期／合约|',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for key,rule in CASES.items():
        row = rows['main'][key]
        full,recent,native = (row['metrics'][k] for k in ('full','holdout','native'))
        exposure = row['exposure']
        press = rows['stress'][key]['metrics']['full']['calmar']
        lines.append(f'|{rule.label}|{full["cagr"]:.2%}|{full["drawdown"]:.2%}|{full["calmar"]:.3f}|{press:.3f}|'
                     f'{recent["calmar"]:.3f}|{native["return_in_window"]:.2%}／{native["drawdown"]:.2%}|'
                     f'{exposure["full"]["actual_borrowed"]}／{exposure["native"]["actual_borrowed"]}|')
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
