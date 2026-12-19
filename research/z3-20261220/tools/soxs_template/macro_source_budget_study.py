"""Prespecified source budgets with fixed macro timing and cumulative inventory targets."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

from tools.data_center.storage import UTC,atomic_write,canonical
from . import research
from .alpha_account import simulate
from .alpha_controls import features,controller as price_controller
from .macro_attribution import attribute
from .macro_inputs import load_snapshot
from .macro_release import driver_signals
from .macro_signals import build_signals
from .macro_source_budget import controller
from .macro_rearm_study import replay as old_replay,source_coverage,event_stats,retention,choose_descriptive,DELAYS
from .macro_release_study import paired_pass,START,SNAPSHOT
from .macro_study import frozen_inputs,measure,alive_all,assert_prefix,ROOT,signal_coverage
from .strict_search import COSTS,MAIN

PRIOR=ROOT/'research/macro_rearm_20261028T104822_922254Z'


def configurations():
    controls=[dict(id='PURE_BASELINE',foundation='pure'),dict(id='CURRENT_REFERENCE',foundation='rebuilt'),
              dict(id='RELATIVE70_REFERENCE',foundation='relative70')]
    profiles=[(.5,.5),(.5,.25),(.5,.1),(.5,0.),(.25,.25),(.25,.1),(.25,0.)]
    return controls+[dict(id=f'credit{c*100:g}_rates{r*100:g}',foundation='relative70',source='both',
                         credit_cut=c,rates_cut=r,recovery='half',release='driver_fast',wait=0,rearm='reset')
                     for c,r in profiles]


def replay(config,bars,ends,price,macro,signals,cal,dividends,cost,margin=None):
    if 'credit_cut' not in config:
        return old_replay(config,bars,ends,price,macro,signals,cal,dividends,cost,margin)
    foundation=price_controller(dict(foundation='relative70'),price,cal,ends)
    overlay=controller(config,signals,price,ends)
    def apply(day,p,q,nav,pending,state):
        return overlay(day,p,q,nav,foundation(day,p,q,nav,pending,state),state)
    account=simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1,
        trade_start=START,borrow=cost[0],extra_slippage=cost[1],dividends=dividends,
        risk_control=apply,margin=margin)
    return account,overlay.events


def cells(run):
    m=run['metrics']
    return [f"{m['cagr']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}" if m.get('calmar') is not None else '—'] if 'cagr' in m else ['失效']*3


def escalation_stats(events,fills):
    planned=[e for e in events if e['event']=='MACRO_BUDGET_ESCALATE']
    executed=sum(e.get('cover_scheduled',False) and any(f['signal_date']==e['date'] and
        f['reason']=='MACRO_COVER' and f['quantity']<0 for f in fills) for e in planned)
    return dict(plans=len(planned),scheduled=sum(e.get('cover_scheduled',False) for e in planned),fills=executed)


def strategy_spec(result):
    candidate=result['retained_after_strict_cost'] or ([result['best_descriptive']] if result['best_descriptive'] else [])
    return '\n'.join(['# SOXS分来源宏观预算研究规格','',
        '**独立研究候选，不是生产策略、严格历史PIT或独立样本外验证。**','',
        '观察配置：'+json.dumps(candidate,ensure_ascii=False)+'。',
        '状态分为已武装、风险防守、等待恢复、等待压力重置；库存恢复许可与再次入险许可分别判断。',
        '信用20有效观测扩大50bp，或10年实际利率增加25bp且美元升2%，完整周末确认，次交易日开盘执行。',
        '每段入险冻结Q0股；目标累计回补=Q0×已加入来源的最大cut。原风控已实际回补计入目标，新来源且更高档才可升级，不因NAV/价格反复机械回补。',
        '若全部来源已满足fast解除，则先退出，本次不生成升级回补；信用fast为两个新观测连续收窄，利率美元fast为任一5观测变化不大于0。',
        '信用20观测变化归零，或实际利率/美元任一20观测变化归零，才分别重新武装。未归零不能重复进入，也不能加入其他风险段。',
        '恢复仅使用实际宏观新增回补库存，扣除普通补空；解除时冻结两半额度，最多两个不同完整周，原趋势、等待和相对弱势门禁优先。',
        '利率cut为0仍暂停新增；它不等于禁用利率来源。未知数据不确认退出、重置或新增。',
        '初始权益20,000美元、净值复利；原70%周度补空目标不是实际敞口上限；样本净值正不保证真实保证金存活。',
        '仅复用冻结2023-11-24至2026-10-14历史。当前版本宏观存在发布和修订时点局限；2025已反复观察，不能称新样本外。',
        '未接入真实账户、SaaS Step或自动交易；日报保持暂停。'])+'\n'


def markdown(result):
    lines=['# SOXS分来源减仓预算与阶段升级研究','',
        '**当前版本宏观加发布时间滞后代理；不代表历史PIT、独立样本外或实盘晋升。**',
        f'同窗{START}—{result["end"]}，20,000美元净值复利；主成本借券5%、额外单边10bp、费用3.6bp、恢复25bp，计分配款。',
        '预先固定7个信用/利率减仓预算，入险阈值、较快解除、重新武装及固定两半恢复保持。利率0%保留暂停新增。','',
        '|方案（信用/利率cut）|原发布模型年化|最大收盘回撤|Calmar|24格点存活|最差年化保留|',
        '|---|---:|---:|---:|---|---:|']
    for row in result['full']:
        c=row['config'];label=c['id'] if 'credit_cut' not in c else f"{c['credit_cut']:.0%}／{c['rates_cut']:.0%}"
        ratio=row['minimum_all_cost_retention']
        lines.append('|'+ '|'.join([label,*cells(row['delays']['0']['runs'][MAIN]),str(row['survives_all_stresses']),
            f'{ratio:.2%}' if ratio is not None else '—'])+'|')
    lines += ['','|方案|额外发布延迟交易日|年化|最大收盘回撤|Calmar|年化保留|回补/升级/额外恢复成交|',
        '|---|---:|---:|---:|---:|---:|---:|']
    for row in result['full'][3:]:
        for lag in DELAYS:
            x=row['delays'][str(lag)];run=x['runs'][MAIN];key=row['config']['id']+'_'+str(lag)
            attr=result['attributions'].get(key);restores=attr['total']['macro_restore_fills'] if attr else 0
            ratio=x['main_retention']
            lines.append('|'+ '|'.join([row['config']['id'],str(lag),*cells(run),f'{ratio:.2%}' if ratio is not None else '—',
                f"{run['events'].get('MACRO_COVER_FILLED',0)}/{x['escalation']['fills']}/{restores}"])+'|')
    lines += ['','## 固定筛选','',
        '至2024训练、2025已观察验证；四延迟乘六成本逐项正净值和90%参考年化，验证还须回撤更浅、Calmar更高。锁定后看2026，不补选。',
        '训练准入：'+json.dumps(result['training_admissible'],ensure_ascii=False)+'。',
        '2025验证后锁定：'+json.dumps(result['locked'],ensure_ascii=False)+'。',
        '后段存活且严成本存活的研究项：'+json.dumps(result['retained_after_strict_cost'],ensure_ascii=False)+'。',
        '全窗24格点均通过收益/回撤/Calmar门槛的探索项：'+json.dumps(result['best_descriptive'],ensure_ascii=False)+'。',
        '本轮未产生通过2025完整筛选的新策略，不替换原研究参照。' if not result['locked'] else '通过已观察历史诊断也不表示生产晋升。',
        f"2025参考年化{result['reference_validation_cagr']:.2%}；90%保留线为{.9*result['reference_validation_cagr']:.2%}。",
        '|方案|2025原发布年化|额外1日|额外3日|额外5日|通过全部24格点|',
        '|---|---:|---:|---:|---:|---|']
    for row in result['validation_summary']:
        values=[f"{row['main_cagr'][str(lag)]:.2%}" if row['main_cagr'][str(lag)] is not None else '失效' for lag in DELAYS]
        lines.append('|'+ '|'.join([row['id'],*values,str(row['qualified'])])+'|')
    lines += ['',
        '以上都是已观察历史诊断，不是独立未来验证；2025通过也不解除PIT、借券和真实保证金限制。','',
        '|观察项|借券10%＋额外单边30bp年化|严成本状态|30%/50%保证金代理|',
        '|---|---:|---|---|']
    for x in result['stress']:
        m=x['strict_cost']['metrics'];cagr=f"{m['cagr']:.2%}" if 'cagr' in m else '失效'
        lines.append(f"|{x['config']['id']}|{cagr}|{x['strict_cost']['account_status']}|"
            f"{x['margin30']['account_status']}/{x['margin50']['account_status']}|")
    lines += ['','## 库存、状态与归因','',
        '风险预算固定为入险库存乘已加入来源最大cut，原回补计入已削减，升级仅补差额。退出优先于同日升级。',
        '回补以实际模拟成交确认，恢复权仅为相对原基础回补的宏观增量；不把阶段升级、发出pending或原回补冒充可恢复库存。',
        '完整账户分段归因见attributions.json，逐段相对log增长加总复验。含费用和仓位反馈，不称纯因果alpha。',
        '若真实样本没有预算升级或仅一次恢复，不能用合成测试替代历史效果证据。','',
        '## 运行','',
        'H:/Quant/data/local/data_center/.venv/Scripts/python.exe -B -m tools.soxs_template.macro_source_budget_study',
        '策略状态和公式见strategy_spec.md。旧策略、源码、监控checkpoint、凭据及暂停中的日报均不改；不连接私有账户、不下单。',
        '信用历史仍仅2023年后，缺2020/2022，当前宏观版本及发布时间代理局限不变；保证金代理不能替代真实执行验证。']
    return '\n'.join(lines)+'\n'


def run():
    prior=json.loads((PRIOR/'protocol.json').read_text(encoding='utf-8'))
    protected={**prior['source_hashes'],**prior['protected_source_hashes']}
    for name,sha in protected.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=sha:raise ValueError('PRIOR_SOURCE_CHANGED:'+Path(name).name)
    snapshot=load_snapshot(SNAPSHOT)
    days,bars,ends,prices,dividends,audit,frozen=frozen_inputs()
    price=features(days,prices,ends);cal=frozen['calibration'];dividends=dividends['SOXS']
    macro={lag:build_signals(days,snapshot['series'],lag) for lag in DELAYS}
    signals={lag:driver_signals(days,snapshot['series'],lag) for lag in DELAYS}
    def one(c,frame,cost,lag=0,window=None,margin=None,keep=False):
        account,events=replay(c,frame,ends,price,macro[lag],signals[lag],cal,dividends,cost,margin)
        m=measure(account,ends,START,events)
        m['window_metrics']=research.metrics(account,ends,window or START) if m['alive'] else dict(status='INVALID_OR_INSOLVENT')
        return (m,account,events) if keep else m
    def runs(c,frame,lag=0,window=None):return [one(c,frame,cost,lag,window) for cost in COSTS]
    grid=configurations();now=dt.datetime.now(UTC)
    folder=ROOT/'research'/('macro_source_budget_'+now.strftime('%Y%m%dT%H%M%S_%fZ'))
    paths=[Path(__file__),Path(__file__).with_name('macro_source_budget.py')]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    protocol=dict(created_at=now.isoformat(),start=START,end=days[-1],grid=grid,delays=DELAYS,costs=COSTS,main_cost=COSTS[MAIN],
        strict_cost=[.10,.003],snapshot=str(SNAPSHOT),source_hashes=hashes,protected_source_hashes=protected,prior_result=str(PRIOR),
        target='entry_shares * max(cut of joined sources); actual total covers offset; incremental actual macro fills alone earn restoration rights; release before escalation',
        selection='Train<=2024 all24 alive and90% reference CAGR; validation2025 all24 retain90%, shallower DD/higher Calmar; lock2 by worst validation Calmar before2026; no replacement; reject postlock insolvency under10% borrow/30bp extra slip',
        evidence='CURRENT_VINTAGE_RELEASE_LAG_PROXY_NOT_PIT; all history previously observed; no production')
    atomic_write(folder/'protocol.json',canonical(protocol));atomic_write(folder/'input_audit.json',canonical(audit))
    for p in paths:atomic_write(folder/'source_snapshot'/p.name,p.read_bytes())
    coverage={str(lag):{period:signal_coverage(days,ends,source_coverage(signals[lag],'both'),left,right)
        for period,left,right in (('train',START,'2024-12-31'),('validation','2025-01-01','2025-12-31'),('full',START,days[-1]))} for lag in DELAYS}
    if any(x[p]['weeks']!=x[p]['known_weeks'] for x in coverage.values() for p in ('train','validation')):
        raise ValueError('MACRO_COVERAGE_INCOMPLETE')
    old_config=dict(id='prior',foundation='relative70',source='both',rearm='reset',cut=.5,release='driver_fast',recovery='half',wait=0)
    for lag in DELAYS:
        for cost in COSTS:
            _,account,_=one(grid[3],bars,cost,lag,keep=True)
            old,_=old_replay(old_config,bars,ends,price,macro[lag],signals[lag],cal,dividends,cost)
            if old!=account:raise ValueError('SOURCE_BUDGET_50_50_REFERENCE_CHANGED')
        _,account,_=one(grid[3],bars,COSTS[MAIN],lag,keep=True)
        old=json.loads((PRIOR/('both_reset_'+str(lag)+'_account.json')).read_text(encoding='utf-8'))
        if old!=account:raise ValueError('PREVIOUS_ACCOUNT_NOT_IDENTICAL')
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
            row['delays'][str(lag)]=dict(runs=rr,event_stats=event_stats(events,days),escalation=escalation_stats(events,account['fills']))
            atomic_write(folder/(key+'_account.json'),canonical(account));atomic_write(folder/(key+'_events.json'),canonical(events))
            for boundary in ('2024-12-31','2025-12-31'):
                _,prefix,pe=one(c,[b for b in bars if b['date']<=boundary],COSTS[MAIN],lag,keep=True)
                if main['alive']:assert_prefix(account,events,prefix,pe,boundary)
                elif (prefix['ledger']!=[r for r in account['ledger'] if r['date']<=boundary]
                      or pe!=[e for e in events if e['date']<=boundary]):raise ValueError('FAILED_ACCOUNT_PREFIX_CHANGED')
        row['survives_all_stresses']=all(alive_all(x['runs']) for x in row['delays'].values());full.append(row)
        print(json.dumps(dict(phase='full',config=c['id'],done=len(full),total=len(grid))),flush=True)
    reference=full[2]['delays']['0']['runs']
    for row in full:
        ratios=[]
        for lag in DELAYS:
            x=row['delays'][str(lag)];x['main_retention']=retention(x['runs'][MAIN],reference[MAIN])
            ratios.extend(retention(c,r) for c,r in zip(x['runs'],reference))
            key=row['config']['id']+'_'+str(lag)
            if 'credit_cut' in row['config'] and accounts[key]['status']=='PASS_PRICE_PROXY':
                attrs[key]=attribute(accounts['RELATIVE70_REFERENCE_'+str(lag)],accounts[key],event_rows[key],START)
        row['minimum_all_cost_retention']=min(ratios) if all(r is not None for r in ratios) else None
        row['robust_full_pass']=all(paired_pass(x['runs'],reference) for x in row['delays'].values())
        account=accounts[row['config']['id']+'_0']
        row['subperiods']={a:research.metrics(account,ends,a,b) for a,b in ((START,'2024-12-31'),('2025-01-01','2025-12-31'),('2026-01-01',days[-1]))} if account['status']=='PASS_PRICE_PROXY' else {}
    best=choose_descriptive(full)
    watched=[grid[2]]+grid[3:]
    stress=[]
    for c in watched:
        if any(r['config']==c for r in stress):continue
        stress.append(dict(config=c,strict_cost=one(c,bars,(.10,.003)),
            margin30=one(c,bars,COSTS[MAIN],margin=.3),margin50=one(c,bars,COSTS[MAIN],margin=.5)))
    retained=[r['config'] for r in locked if next(x for x in full if x['config']==r['config'])['survives_all_stresses']
              and next(x for x in stress if x['config']==r['config'])['strict_cost']['alive']]
    result=dict(start=START,end=days[-1],full=full,coverage=coverage,
        training_admissible=[r['config'] for r in training if r['admissible']],locked=[r['config'] for r in locked],
        retained_after_strict_cost=retained,best_descriptive=best,stress=stress,attributions=attrs,
        reference_validation_cagr=refval[MAIN]['window_metrics']['cagr'],
        validation_summary=[dict(id=r['config']['id'],qualified=r['qualified'],
            main_cagr={lag:rr[MAIN]['window_metrics'].get('cagr') for lag,rr in r['delays'].items()}) for r in checked],
        orders_enabled=False,historical_pit=False)
    for name,sha in {**protected,**hashes}.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=sha:raise ValueError('SOURCE_CHANGED_DURING_RESEARCH')
    atomic_write(folder/'results.json',canonical({k:v for k,v in result.items() if k!='attributions'}))
    atomic_write(folder/'attributions.json',canonical(attrs))
    atomic_write(folder/'verification.json',canonical(dict(previous_accounts_identical_all24=True,protected_sources_unchanged=True,
        solvent_ledger_pending_events_prefix=True,failed_ledger_events_prefix=True,
        maximum_attribution_log_identity_error=max(abs(a['log_identity_error']) for a in attrs.values()),
        orders_enabled=False,historical_pit=False)))
    atomic_write(folder/'strategy_spec.md',strategy_spec(result).encode('utf-8'))
    atomic_write(folder/'report.md',markdown(result).encode('utf-8'))
    atomic_write(folder/'research_bundle.json',canonical(dict(strategy_id='soxs-macro-source-budget-research-v1',
        status='EXPLORATORY_DIAGNOSTIC_ONLY',locked=result['locked'],retained_after_strict_cost=retained,
        best_descriptive=best,source_hashes=hashes,protected_source_hashes=protected,snapshot=str(SNAPSHOT),
        historical_pit=False,orders_enabled=False)))
    print(json.dumps(dict(report=str(folder/'report.md'),locked=result['locked'],retained=retained,best_descriptive=best)),flush=True)
    return folder


if __name__=='__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    run()
