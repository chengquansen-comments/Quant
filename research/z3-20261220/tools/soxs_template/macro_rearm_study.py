"""Six source/rearm pairs, evaluated across all fixed release-delay stresses."""
import argparse
import datetime as dt
import hashlib
import itertools
import json
from pathlib import Path

from tools.data_center.storage import UTC,atomic_write,canonical
from . import research
from .alpha_account import simulate
from .alpha_controls import features,controller as price_controller
from .macro_attribution import attribute
from .macro_inputs import load_snapshot
from .macro_release import driver_signals
from .macro_rearm import controller
from .macro_release_study import replay as old_replay,paired_pass,START,SNAPSHOT
from .macro_study import frozen_inputs,measure,alive_all,retain,assert_prefix,ROOT,signal_coverage
from .macro_signals import build_signals
from .strict_search import COSTS,MAIN

PRIOR=ROOT/'research/macro_release_20261028T103216_508104Z'
DELAYS=(0,1,3,5)


def configurations():
    controls=[dict(id='PURE_BASELINE',foundation='pure'),dict(id='CURRENT_REFERENCE',foundation='rebuilt'),
              dict(id='RELATIVE70_REFERENCE',foundation='relative70')]
    variants=[dict(id=f'{source}_{rearm}',foundation='relative70',source=source,rearm=rearm,
                   cut=.5,release='driver_fast',recovery='half',wait=0)
              for source,rearm in itertools.product(('credit','rates','both'),('level','reset'))]
    return controls+variants


def source_coverage(signals,source):
    required={'credit':('BAMLH0A0HYM2',),'rates':('DFII10','DTWEXBGS'),
              'both':('BAMLH0A0HYM2','DFII10','DTWEXBGS')}[source]
    return {day:dict(known=all(row['inputs'].get(n) and row['inputs'][n]['known'] for n in required))
            for day,row in signals.items()}


def replay(config,bars,ends,price,macro,signals,cal,dividends,cost,margin=None):
    if 'source' not in config:
        return old_replay(config,bars,ends,price,macro,signals,cal,dividends,cost,margin)
    foundation=price_controller(dict(foundation='relative70'),price,cal,ends)
    overlay=controller(config,signals,price,ends)
    def apply(day,p,q,nav,pending,state):
        return overlay(day,p,q,nav,foundation(day,p,q,nav,pending,state),state)
    account=simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1,
        trade_start=START,borrow=cost[0],extra_slippage=cost[1],dividends=dividends,
        risk_control=apply,margin=margin)
    return account,overlay.events


def event_stats(events,days):
    active=False;active_days=0;by_day={};sources={name:dict(entries=0,joins=0,rearmed=0,suppressed=0) for name in ('credit','rates')}
    for event in events:by_day.setdefault(event['date'],[]).append(event)
    for day in days:
        if day<START:continue
        for e in by_day.get(day,[]):
            kind=e['event'];source=e.get('source')
            if kind=='MACRO_ENTER':
                active=True
                for n in e.get('drivers',[]):sources[n]['entries']+=1
            elif kind=='MACRO_EXIT':active=False
            elif source in sources:
                key={'MACRO_SOURCE_JOINED':'joins','MACRO_REARMED':'rearmed','MACRO_REENTRY_SUPPRESSED':'suppressed'}.get(kind)
                if kind=='MACRO_SOURCE_JOINED' and e.get('cause')!='RISK_ACTIVE':key=None
                if key:sources[source][key]+=1
        active_days+=active
    return dict(defensive_state_days_after_close=active_days,open_risk_at_end=active,sources=sources)


def retention(candidate,reference):
    c,r=candidate['metrics'],reference['metrics']
    return c['cagr']/r['cagr'] if c.get('cagr') is not None and r.get('cagr',0)>0 else None


def metric_cells(run):
    m=run['metrics']
    return [f"{m['cagr']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}" if m.get('calmar') is not None else '—'] if 'cagr' in m else ['失效']*3


def choose_descriptive(rows):
    eligible=[r for r in rows if 'source' in r['config'] and r['robust_full_pass']]
    eligible.sort(key=lambda r:(r['minimum_all_cost_retention'],r['delays']['0']['runs'][MAIN]['metrics']['calmar']),reverse=True)
    return eligible[0]['config'] if eligible else None


def markdown(result):
    names={'credit':'仅信用','rates':'仅利率美元','both':'信用＋利率美元','level':'水平重复触发','reset':'归零后重新武装'}
    lines=['# SOXS来源拆分与重新武装专项','',
        '**已观察历史＋当前版本发布时间滞后代理；不是独立样本外或历史PIT。**',
        f'同窗{START}—{result["end"]}；20,000美元独立初始权益，净值复利，计分配款。',
        '固定50%入险回补、按来源较快解除、不额外等待、计划固定两半恢复。三来源乘两重入纪律，共6组；额外0/1/3/5交易日发布延迟均为压力层。',
        '主成本借券5%、额外单边10bp、费用3.6bp、恢复25bp；六成本逐项检查正净值。','',
        '|方案|原发布模型年化|最大收盘回撤|Calmar|四延迟六成本存活|最差收益保留|',
        '|---|---:|---:|---:|---|---:|']
    for row in result['full']:
        c=row['config'];label=c['id'] if 'source' not in c else f"{names[c['source']]}／{names[c['rearm']]}"
        worst=row.get('minimum_all_cost_retention')
        lines.append('|'+ '|'.join([label,*metric_cells(row['delays']['0']['runs'][MAIN]),str(row['survives_all_stresses']),
            f'{worst:.2%}' if worst is not None else '—'])+'|')
    lines += ['','## 全部发布延迟','',
        '|方案|额外延迟交易日|年化|最大收盘回撤|Calmar|相对参考年化|入险/宏观回补/宏观恢复笔数|收盘防守天数|',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for row in result['full'][3:]:
        for lag in DELAYS:
            x=row['delays'][str(lag)];run=x['runs'][MAIN];attr=result['attributions'].get(row['config']['id']+'_'+str(lag))
            restore=attr['total']['macro_restore_fills'] if attr else 0
            rate=x['main_retention']
            lines.append('|'+ '|'.join([row['config']['id'],str(lag),*metric_cells(run),f'{rate:.2%}' if rate is not None else '—',
                f"{run['events'].get('MACRO_ENTER',0)}/{run['events'].get('MACRO_COVER_FILLED',0)}/{restore}",
                str(x['event_stats']['defensive_state_days_after_close'])])+'|')
    lines += ['','## 成对解释与选择','',
        '|来源|额外延迟|入险次数：原纪律→重新武装|年化变化（百分点）|',
        '|---|---:|---:|---:|']
    for pair in result['pairs']:
        for lag,row in pair['by_delay'].items():
            change=(row['reset_cagr']-row['level_cagr'])*100 if row['reset_cagr'] is not None and row['level_cagr'] is not None else None
            lines.append(f"|{names[pair['source']]}|{lag}|{row['level_enter']}→{row['reset_enter']}|{change:+.2f}|" if change is not None else f"|{names[pair['source']]}|{lag}|—|失效|")
    lines += ['',
        '训练至2024的准入：'+json.dumps(result['training_admissible'],ensure_ascii=False)+'。',
        '2025已观察验证及四延迟六成本锁定：'+json.dumps(result['locked'],ensure_ascii=False)+'。',
        '全窗四延迟六成本均达收益/回撤/Calmar门槛的探索性候选：'+json.dumps(result['best_descriptive'],ensure_ascii=False)+'；不能替代锁定结果。',
        '本轮未选出通过预定筛选的新候选。' if not result['locked'] else '通过本轮历史诊断筛选仍不代表生产晋升或独立样本外验证。',
        '全窗稳健性改善不等于2025分段验证通过，不能用跨年收益抵消验证段未达标。各分段指标见results.json，逐档验证详见locked_before_2026.json。','',
        '|方案（原发布模型）|信用：入险/风险内新增/重置/抑制|利率：入险/风险内新增/重置/抑制|',
        '|---|---:|---:|']
    for row in result['full'][3:]:
        counts=row['delays']['0']['event_stats']['sources']
        cells=['/'.join(str(counts[n][k]) for k in ('entries','joins','rearmed','suppressed')) for n in ('credit','rates')]
        lines.append('|'+ '|'.join([row['config']['id'],*cells])+'|')
    lines += ['',
        '## 风险、恢复及段外归因','',
        'attributions.json保存6组乘4延迟的完整账户分段贡献。相对log净值增长逐段加总复验，保留原风控、费用及仓位反馈，不称纯因果alpha。',
        '归零只恢复再次触发权限；快速解除只退出本风险段；库存恢复仍服从原趋势/相对弱势门禁。未知不能重新武装。',
        '被抑制次数为满足水平阈值但未获重新武装的完整周末来源数，不是被取消的真实订单。收盘防守状态天数不等于实际减仓后持有天数。','',
        '|观察项|保证金30%代理|保证金50%代理|',
        '|---|---|---|']
    for row in result['margin_stress']:
        lines.append(f"|{row['config']['id']}|{row['margin30']['account_status']}|{row['margin50']['account_status']}|")
    lines += ['','## 运行与限制','',
        '运行：H:/Quant/data/local/data_center/.venv/Scripts/python.exe -B -m tools.soxs_template.macro_rearm_study',
        '只读冻结ETF及宏观快照，截止2026-10-14不是当前行情；HY仍缺2020/2022历史，不补造或跨窗混排。',
        '真实资金费、借券、保证金和ETF/合约基差未完整验证。未改历史工具、默认策略、监控checkpoint、凭据或暂停中的日报，不下单、不晋升。']
    return '\n'.join(lines)+'\n'


def run():
    prior=json.loads((PRIOR/'protocol.json').read_text(encoding='utf-8'))
    protected={**prior['source_hashes'],**prior['protected_source_hashes']}
    for name,sha in protected.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=sha:raise ValueError('PRIOR_SOURCE_CHANGED:'+Path(name).name)
    snapshot=load_snapshot(SNAPSHOT)
    days,bars,ends,prices,dividends,audit,frozen=frozen_inputs()
    price=features(days,prices,ends);dividends=dividends['SOXS'];cal=frozen['calibration']
    macro={lag:build_signals(days,snapshot['series'],lag) for lag in DELAYS}
    signals={lag:driver_signals(days,snapshot['series'],lag) for lag in DELAYS}
    def one(c,frame,cost,lag=0,window=None,margin=None,keep=False):
        account,events=replay(c,frame,ends,price,macro[lag],signals[lag],cal,dividends,cost,margin)
        measured=measure(account,ends,START,events)
        measured['window_metrics']=research.metrics(account,ends,window or START) if measured['alive'] else dict(status='INVALID_OR_INSOLVENT')
        return (measured,account,events) if keep else measured
    def runs(c,frame,lag=0,window=None):return [one(c,frame,cost,lag,window) for cost in COSTS]
    now=dt.datetime.now(UTC);folder=ROOT/'research'/('macro_rearm_'+now.strftime('%Y%m%dT%H%M%S_%fZ'))
    grid=configurations();paths=[Path(__file__),Path(__file__).with_name('macro_rearm.py')]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    protocol=dict(created_at=now.isoformat(),start=START,end=days[-1],grid=grid,delays=DELAYS,costs=COSTS,main_cost=COSTS[MAIN],
        snapshot=str(SNAPSHOT),source_hashes=hashes,protected_source_hashes=protected,prior_result=str(PRIOR),
        selection='All6 prespecified candidates; train<=2024 all24 stresses alive +90% reference CAGR; validation2025 all24 retain90%, shallower DD/higher Calmar; lock2 by worst validation Calmar before2026; no replacement',
        rearm='Per-source20-observation zero restores armed only; fast release and original inventory restore gates remain distinct',
        evidence='CURRENT_VINTAGE_RELEASE_LAG_PROXY_NOT_PIT; all historical periods previously observed; no production')
    atomic_write(folder/'protocol.json',canonical(protocol));atomic_write(folder/'input_audit.json',canonical(audit))
    for p in paths:atomic_write(folder/'source_snapshot'/p.name,p.read_bytes())
    coverage={source:{str(lag):{period:signal_coverage(days,ends,source_coverage(signals[lag],source),left,right)
        for period,left,right in (('train',START,'2024-12-31'),('validation','2025-01-01','2025-12-31'),('full',START,days[-1]))}
        for lag in DELAYS} for source in ('credit','rates','both')}
    if any(v[period]['weeks']!=v[period]['known_weeks'] for source in coverage.values()
           for v in source.values() for period in ('train','validation')):
        raise ValueError('TRAIN_OR_VALIDATION_MACRO_COVERAGE_INCOMPLETE')
    # Every delay's both/level route must reproduce the prior pure controller before new state is evaluated.
    both_level=next(c for c in grid if c['id']=='both_level')
    for lag in DELAYS:
        _,account,_=one(both_level,bars,COSTS[MAIN],lag,keep=True)
        old,_=old_replay(dict(id='prior',foundation='relative70',release='driver_fast',recovery='half',wait=0,cut=.5),
            bars,ends,price,macro[lag],signals[lag],cal,dividends,COSTS[MAIN])
        if old!=account:raise ValueError('PREVIOUS_LEVEL_CONTROLLER_NOT_IDENTICAL')
        if lag==0 and account!=json.loads((PRIOR/'driver_fast_half_wait0_account.json').read_text(encoding='utf-8')):
            raise ValueError('PREVIOUS_FULL_ACCOUNT_NOT_IDENTICAL')
    train=[b for b in bars if b['date']<='2024-12-31'];validation=[b for b in bars if b['date']<='2025-12-31']
    reftrain=runs(grid[2],train);refval=runs(grid[2],validation,window='2025-01-01')
    training=[];checked=[]
    for c in grid[3:]:
        rr={str(lag):runs(c,train,lag) for lag in DELAYS}
        training.append(dict(config=c,delays=rr,admissible=all(paired_pass(x,reftrain,strict=False) for x in rr.values())))
        vv={str(lag):runs(c,validation,lag,'2025-01-01') for lag in DELAYS}
        checked.append(dict(config=c,delays=vv,qualified=training[-1]['admissible'] and all(paired_pass(x,refval,'window_metrics') for x in vv.values())))
    locked=sorted([r for r in checked if r['qualified']],key=lambda r:min(x[MAIN]['window_metrics']['calmar'] for x in r['delays'].values()),reverse=True)[:2]
    atomic_write(folder/'locked_before_2026.json',canonical(dict(training=training,validation=checked,locked=[r['config'] for r in locked])))
    full=[];accounts={};event_rows={};attrs={}
    for c in grid:
        row=dict(config=c,delays={})
        for lag in DELAYS:
            rr=runs(c,bars,lag);main,account,events=one(c,bars,COSTS[MAIN],lag,keep=True)
            key=c['id']+'_'+str(lag);accounts[key]=account;event_rows[key]=events
            row['delays'][str(lag)]=dict(runs=rr,event_stats=event_stats(events,days))
            atomic_write(folder/(key+'_account.json'),canonical(account));atomic_write(folder/(key+'_events.json'),canonical(events))
            for boundary in ('2024-12-31','2025-12-31'):
                _,prefix,pe=one(c,[b for b in bars if b['date']<=boundary],COSTS[MAIN],lag,keep=True)
                if main['alive']:assert_prefix(account,events,prefix,pe,boundary)
                elif (prefix['ledger']!=[r for r in account['ledger'] if r['date']<=boundary]
                      or pe!=[e for e in events if e['date']<=boundary]):raise ValueError('FAILED_ACCOUNT_PREFIX_CHANGED')
        row['survives_all_stresses']=all(alive_all(x['runs']) for x in row['delays'].values())
        full.append(row);print(json.dumps(dict(phase='full',config=c['id'],done=len(full),total=len(grid))),flush=True)
    reference=full[2]['delays']['0']['runs']
    for row in full:
        ratios=[]
        for lag in DELAYS:
            x=row['delays'][str(lag)];x['main_retention']=retention(x['runs'][MAIN],reference[MAIN])
            ratios.extend(retention(c,r) for c,r in zip(x['runs'],reference))
            key=row['config']['id']+'_'+str(lag)
            if 'source' in row['config'] and accounts[key]['status']=='PASS_PRICE_PROXY':
                attrs[key]=attribute(accounts['RELATIVE70_REFERENCE_'+str(lag)],accounts[key],event_rows[key],START)
        row['minimum_all_cost_retention']=min(ratios) if all(v is not None for v in ratios) else None
        row['robust_full_pass']=all(paired_pass(x['runs'],reference) for x in row['delays'].values())
    best=choose_descriptive(full)
    watched=[grid[2]]+[r['config'] for r in locked]
    if best and best not in watched:watched.append(best)
    margins=[]
    for c in watched:
        margins.append(dict(config=c,margin30=one(c,bars,COSTS[MAIN],margin=.3),margin50=one(c,bars,COSTS[MAIN],margin=.5)))
    pairs=[]
    for source in ('credit','rates','both'):
        a,b=(next(r for r in full if r['config']['id']==source+'_'+mode) for mode in ('level','reset'))
        pairs.append(dict(source=source,by_delay={str(lag):dict(
            level_enter=a['delays'][str(lag)]['runs'][MAIN]['events'].get('MACRO_ENTER',0),
            reset_enter=b['delays'][str(lag)]['runs'][MAIN]['events'].get('MACRO_ENTER',0),
            level_cagr=a['delays'][str(lag)]['runs'][MAIN]['metrics'].get('cagr'),
            reset_cagr=b['delays'][str(lag)]['runs'][MAIN]['metrics'].get('cagr')) for lag in DELAYS}))
    result=dict(start=START,end=days[-1],coverage=coverage,full=full,pairs=pairs,
        training_admissible=[r['config'] for r in training if r['admissible']],locked=[r['config'] for r in locked],
        best_descriptive=best,margin_stress=margins,attributions=attrs,orders_enabled=False,historical_pit=False)
    for row in full:
        key=row['config']['id']+'_0'
        row['subperiods']={a:research.metrics(accounts[key],ends,a,b) for a,b in ((START,'2024-12-31'),('2025-01-01','2025-12-31'),('2026-01-01',days[-1]))} if accounts[key]['status']=='PASS_PRICE_PROXY' else {}
    for name,sha in {**protected,**hashes}.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=sha:raise ValueError('SOURCE_CHANGED_DURING_RESEARCH')
    atomic_write(folder/'results.json',canonical({k:v for k,v in result.items() if k!='attributions'}))
    atomic_write(folder/'attributions.json',canonical(attrs))
    atomic_write(folder/'verification.json',canonical(dict(previous_account_identical=True,all_delay_level_controls_identical=True,
        protected_sources_unchanged=True,solvent_ledger_pending_events_prefix=True,failed_ledger_events_prefix=True,
        maximum_attribution_log_identity_error=max(abs(x['log_identity_error']) for x in attrs.values()),
        coverage=coverage,orders_enabled=False,historical_pit=False)))
    atomic_write(folder/'report.md',markdown(result).encode('utf-8'))
    print(json.dumps(dict(report=str(folder/'report.md'),locked=result['locked'],best_descriptive=best)),flush=True)
    return folder


if __name__=='__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    run()
