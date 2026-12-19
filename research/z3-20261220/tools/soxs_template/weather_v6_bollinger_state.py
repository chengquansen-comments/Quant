"""Compare Bollinger bandwidth, upper-band exits and midline restoration on V6."""

from datetime import datetime
import math
from pathlib import Path
from statistics import mean, median, pstdev
from types import FunctionType

from tools.data_center.storage import UTC, atomic_write
from . import weather_v6_zscore_tune as tuned
from . import weather_v6_independent_top as previous
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_bollinger_state'
REFERENCE = 'weather_v6_zscore_tune_20261126T161709_095520Z'
FOUR_HOUR = 'weather_v6_four_hour_top_20261126T150001_419302Z'
ARTICLE_FOLDER = Path('local-attachments')
v6, prior, volume = tuned.v6, tuned.prior, tuned.volume
Z = (10,-1.,.15)
Z_ID = tuned.case_name(*Z)
PARAMETERS = dict(band_days=20, band_sigma=2., percentile_days=120, percentile=.10,
                  squeeze_days=10, expansion=(1.25,1.50), upper_days=3, upper_z=1.5,
                  inner_upper_z=1., walk_memory=5, recovery_check_days=3)
# Caption, trigger, portfolio cap, maximum sessions, and recovery rule.
CASES = {
    'v6': ('原 V6',None,None,None,None),
    'price_volume': ('价格破位＋放量','price_volume',.75,5,'right'),
    'z': ('原 20 日 Z-score 版','z',.75,5,'right'),
    'z10': ('10 日 Z-score 基准','z10',.75,5,'right'),
    'pv_narrow': ('量价破位＋近期收窄','pv_narrow',.75,5,'right'),
    'z_narrow': ('10 日 Z＋近期收窄','z_narrow',.75,5,'right'),
    'pv_expand125': ('量价破位＋收窄后扩张 25%','pv_expand125',.75,5,'right'),
    'z_expand125': ('10 日 Z＋收窄后扩张 25%','z_expand125',.75,5,'right'),
    'pv_expand150': ('量价破位＋收窄后扩张 50%','pv_expand150',.75,5,'right'),
    'z_expand150': ('10 日 Z＋收窄后扩张 50%','z_expand150',.75,5,'right'),
    'soxx_div': ('四小时顶背离对照',None,.90,3,'right'),
    'walk_fade': ('沿上轨后跌回内轨','walk_fade',.90,3,'right'),
    'walk_contract': ('沿上轨后跌回内轨＋带宽收缩','walk_contract',.90,3,'right'),
    'fixed5': ('固定 5 日恢复','z10',.75,5,'off'),
    'middle1': ('首日收复中轨，最多 5 日','z10',.75,5,'middle1'),
    'middle2': ('连续两日收复中轨，最多 5 日','z10',.75,5,'middle2'),
    'middle1_10': ('首日收复中轨，最多 10 日','z10',.75,10,'middle1'),
    'middle2_10': ('连续两日收复中轨，最多 10 日','z10',.75,10,'middle2'),
}


def states(bars, history):
    signals = tuned.ablation.builds(bars,history)
    close = [bars[d]['close'] for d in history]
    log_close = [math.log(price) for price in close]
    p = PARAMETERS
    days = p['band_days']
    mid_z = tuned.zscores(close,days)
    z10 = tuned.zscores(close,Z[0])
    width = {i:2*math.sinh(p['band_sigma']*pstdev(log_close[i-days+1:i+1]))
             for i in range(days-1,len(close))}
    narrow = {}
    for i in range(days-1+p['percentile_days'],len(history)):
        sample = sorted(width[k] for k in range(i-p['percentile_days'],i))
        cutoff = sample[math.ceil(p['percentile']*len(sample))-1]
        narrow[i] = width[i]<=cutoff
    walked = {}
    for i in range(days+p['upper_days']-2,len(history)):
        old = i-p['upper_days']+1
        walked[i] = min(mid_z[k] for k in range(old,i+1))>=p['upper_z'] and width[i]>width[old]
    for i, date in enumerate(history):
        if date not in signals:
            continue
        flags = signals[date]
        pv = flags['price_volume']
        z = pv and z10[i]<Z[1] and z10[i-1]-z10[i]>=Z[2]
        earlier_squeezes = [width[k] for k in range(i-p['squeeze_days'],i) if narrow.get(k,False)]
        recent_squeeze = bool(earlier_squeezes)
        floor = min(earlier_squeezes,default=0.)
        expanding = recent_squeeze and floor>0 and width[i]>width[i-1]
        expanded25,expanded50 = [expanding and width[i]>=multiplier*floor for multiplier in p['expansion']]
        falling_from_rail = (any(walked.get(k,False) for k in range(i-p['walk_memory'],i))
                             and mid_z[i]<p['inner_upper_z']<=mid_z[i-1])
        flags.update(z10=z,pv_narrow=pv and recent_squeeze,z_narrow=z and recent_squeeze,
            pv_expand125=pv and expanded25,z_expand125=z and expanded25,
            pv_expand150=pv and expanded50,z_expand150=z and expanded50,
            walk_fade=falling_from_rail,walk_contract=falling_from_rail and width[i]<width[i-1],
            off=False,middle1=mid_z[i]>=0.,middle2=min(mid_z[i],mid_z[i-1])>=0.)
    return signals


def restored(prices, days, flags, changes, windows):
    horizon = PARAMETERS['recovery_check_days']
    results = {}
    for name,(lo,hi) in windows.items():
        tested, repeat, rebounds = [],[],[]
        for i, day in enumerate(days[:-horizon+1]):
            until = days[i+horizon-1]
            if day<lo or until>hi or changes.get(day)!='restore':
                continue
            tested.append(day)
            if any(flags.get(d,{}).get('price_volume',False) for d in days[i:i+horizon]):
                repeat.append(day)
            rebounds.append(prices[until]['close']/prices[day]['open']-1)
        results[name] = dict(recoveries=tested, repeat_break=repeat, median_forward_return=median(rebounds) if rebounds else None)
    return results


def run():
    root = v6.V5.ROOT
    _, protocol, reference, evidence = bound(root,REFERENCE)
    _, _, four, four_hashes = bound(root,FOUR_HOUR)
    _, _, episode_reference, episode_hashes = bound(root,previous.four.SOURCE)
    active, _, path = load_active(v6.ACTIVE,version=v6.VERSION)
    if protocol['baseline_sha256']!=sha(path) or reference['selected']!=Z_ID:
        raise ValueError('The frozen V6 or selected Z-score reference changed')
    article, = ARTICLE_FOLDER.glob('*.pdf')
    evidence.update(four_hashes)
    evidence.update(episode_hashes)
    evidence.update({str(article):sha(article),str(Path(__file__).resolve()):sha(__file__)})
    verify_hashes(evidence)
    windows,costs = protocol['windows'],protocol['costs']
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder,'protocol.json',dict(strategy_id=STUDY, baseline=v6.VERSION, source_run=REFERENCE,
        baseline_sha256=sha(path),windows=windows,costs=costs,initial_equity=protocol['initial_equity'],
        parameters=dict(cases=CASES,setup=PARAMETERS,z_reference=Z,article_source=str(article),
                        volume_multiple=volume.SETTINGS['break_rvol'],gross_cap=v6.V5.PARAMETERS['opening_gross_cap']),
        data_visibility=dict(as_of=active['through_date'],contract_from=v6.V5.FIRST,hashes=evidence,
            signal='SOXX 已完成的拆股调整日线。收窄分位用前120日。考察前10日已见收窄。'
                   '带宽使用对数价格正负2倍标准差的指数化相对带宽。'),
        execution='带宽确认保留原量价破位条件。扩张要求带宽继续增加并比近期收窄最低值达到所列增幅。'
                  '沿轨采用连续3日Z≥1.5且带宽扩大，前5日内有该状态后首次跌回+1内轨。'
                  '恢复组固定10日Z预警，原合约成交沿用V6。右侧以外的恢复用首次或连续两日站回20日中轨。'
                  '外层调整按次开盘估值。原资金、成本与170%约束适用。',
        scoring='比较四档成本在历史训练段、2024年起和真实合约窗。报告5%回撤日覆盖、下一开盘警报和恢复后3日再破位。'))
    digest = sha(folder/'protocol.json')
    print('RUN',folder,flush=True)
    try:
        bundle = v6.load_bundle()
        dates,previous_day,history = bundle['sample'],bundle['previous'],bundle['days']
        assert bundle['end']==active['through_date']
        bars = bundle['market']['SOXX']
        signals = states(bars,history)
        assert tuned.warning_dates(dates,previous_day,signals,['z10'])['z10']==reference['warning_dates'][Z_ID]
        cut = history.index(v6.V5.FIRST)
        assert states(bars,history[:cut])=={d:r for d,r in signals.items() if d<v6.V5.FIRST}
        variants = {mode:{d:{**flags,'right':flags[mode]} for d,flags in signals.items()}
                    for mode in ('off','middle1','middle2')}
        signal_fields = {trigger:(label,trigger,cap,hold) for label,trigger,cap,hold,_ in CASES.values() if trigger}
        event_replay = FunctionType(volume.event_study.__code__,{**volume.event_study.__globals__,'CASES':signal_fields})
        observed = event_replay(dates,previous_day,bars,signals,windows)
        warnings = tuned.warning_dates(dates,previous_day,signals,signal_fields)
        outcomes = {}
        for cost,terms in costs.items():
            baseline,_,market,_,plans,*_ = v6.replay(bundle,v6.scenario_inputs(bundle,cost))
            rows = {}
            for name,(_,trigger,cap,hold,mode) in CASES.items():
                book,changes = baseline,{}
                if name=='soxx_div':
                    changes = four['scenarios'][cost][name]['changes']
                    params = previous.caps_at_open(dates,changes,cap)
                    targets,_ = previous.four.previous.overlay(dates,previous_day,plans,params,{})
                elif trigger:
                    targets,changes = volume.sized_plans(dates,previous_day,plans,variants.get(mode,signals),trigger,cap,hold)
                if name!='v6':
                    book = v6.V5.capped_replay(dates,market,targets,gross_cap=v6.V5.PARAMETERS['opening_gross_cap'],
                        trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
                if book['status']!='ok':
                    raise ValueError(f'Portfolio replay failed {cost}/{name}')
                metrics = prior.score_replay(book['ledger'],windows)
                if name in ('v6','z','z10','price_volume','soxx_div'):
                    original = four['scenarios'][cost][name] if name=='soxx_div' else reference['scenarios'][cost][Z_ID if name=='z10' else name]
                    assert metrics==original['metrics'] and changes==original['changes']
                rows[name] = dict(metrics=metrics,changes=changes,coverage=previous.four.previous.coverage(
                    book['ledger'],baseline['ledger'],episode_reference['drawdown_dates'],windows))
            outcomes[cost] = rows
            print('DONE',cost,flush=True)
        recovery = {name:restored(bars,dates,signals,outcomes['main'][name]['changes'],windows)
                    for name,(label,trigger,cap,hold,mode) in CASES.items() if trigger=='z10'}
        publish(folder,digest,windows,outcomes,observed,warnings,recovery)
    except Exception as exc:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(exc).__name__,detail=str(exc)))
        raise
    print('COMPLETE',folder,flush=True)


def publish(folder,digest,windows,results,events,warnings,recovery):
    save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,baselines_verified=True,
        windows=windows,scenarios=results,event_study=events,warning_dates=warnings,recovery=recovery))
    lines = ['# V6 布林带状态研究','',
             '|方案|全期 Calmar|压力全期 Calmar|2024 年起 Calmar|真实合约收益／回撤|5 日下探命中／警报|10 月 9 日覆盖|',
             '|---|---:|---:|---:|---:|---:|---:|']
    for name,(label,trigger,*_) in CASES.items():
        row = results['main'][name]
        stats,stress = row['metrics'],results['stress'][name]['metrics']
        event = events['full'].get(trigger,{}).get('5')
        n = event['count'] if event else 0
        hits = f'{round(event["hit_rate"]*n)}/{n}' if n else '—'
        covered = row['coverage']['native']['covered_drawdowns'].get('2026-10-09')
        native = stats['native']
        lines.append(f'|{label}|{stats["full"]["calmar"]:.3f}|{stress["full"]["calmar"]:.3f}|'
            f'{stats["holdout"]["calmar"]:.3f}|{native["return_in_window"]:.2%}／{native["drawdown"]:.2%}|{hits}|'
            f'{f"{covered:.2f}" if covered else "—"}|')
    lines.extend(['','|恢复方案|全期恢复次数|随后三日量价再破位|随后三日 SOXX 收益中位数|','|---|---:|---:|---:|'])
    for key,windows_ in recovery.items():
        row = windows_['full']
        ret = row['median_forward_return']
        shown = '—' if ret is None else f'{ret:.2%}'
        lines.append(f'|{CASES[key][0]}|{len(row["recoveries"])}|{len(row["repeat_break"])}|{shown}|')
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode('utf-8'))


if __name__=='__main__':
    run()
