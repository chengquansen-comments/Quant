"""Twelve frozen-entry macro release/recovery variants and complete-account attribution."""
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
from .macro_signals import build_signals
from .macro_release import driver_signals,controller
from .macro_study import frozen_inputs,replay as prior_replay,measure,alive_all,retain,assert_prefix,ROOT,SEED,signal_coverage
from .strict_search import COSTS,MAIN

PRIOR=ROOT/'research/macro_20261028T100732_142742Z'
SNAPSHOT=ROOT/'macro_inputs/snapshots/6390f0313b90f8733cd913177ccba7bd725f96a65e44c7f6867ccd614c2e9409.json'
START='2023-11-24'


def configurations():
    controls=[dict(id='PURE_BASELINE',foundation='pure'),dict(id='CURRENT_REFERENCE',foundation='rebuilt'),
              dict(id='RELATIVE70_REFERENCE',foundation='relative70'),
              dict(id='PRIOR_MACRO_REFERENCE',foundation='relative70',model='credit_or_rates',cut=.5,recovery='none',wait=1)]
    variants=[dict(id=f'{release}_{recovery}_wait{wait}',foundation='relative70',release=release,
                   recovery=recovery,wait=wait,cut=.5)
              for release,recovery,wait in itertools.product(('driver_zero','driver_fast'),('none','full','half'),(0,1))]
    assert len(variants)==12
    return controls+variants


def replay(config,bars,ends,price,macro,drivers,cal,dividends,cost,margin=None):
    if 'release' not in config:
        return prior_replay(config,bars,ends,price,macro,cal,START,dividends,cost,margin)
    foundation=price_controller(dict(foundation='relative70'),price,cal,ends)
    overlay=controller(config,drivers,price,ends)
    def apply(day,p,q,nav,pending,state):
        return overlay(day,p,q,nav,foundation(day,p,q,nav,pending,state),state)
    account=simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1,
        trade_start=START,borrow=cost[0],extra_slippage=cost[1],dividends=dividends,
        risk_control=apply,margin=margin)
    return account,overlay.events


def paired_pass(runs,reference,window='metrics',strict=True):
    if not alive_all(runs) or not alive_all(reference):return False
    for c,r in zip(runs,reference):
        if not retain(c,r,window,strict):return False
        if strict and c[window]['max_drawdown']<=r[window]['max_drawdown']+1e-8:return False
    return True


def compact(result):
    return {k:result['metrics'].get(k) for k in ('cagr','max_drawdown','calmar','max_exposure')}


def markdown(result):
    names={'driver_zero':'按来源20观测归零','driver_fast':'按来源较快解除',
           'none':'无额外恢复','full':'一次恢复','half':'固定两半恢复'}
    lines=['# SOXS宏观解除与恢复专项','',
        '**当前版本宏观＋发布时间滞后代理；已观察历史探索，不是历史PIT或独立样本外。**',
        f'统一窗口{START}—2026-10-14，20,000美元独立初始权益、净值复利。',
        '入险阈值与50%一次回补不变；12组仅比较实际触发来源的解除规则、等待周和恢复方式。',
        '计分配款；主成本借券年费5%、额外单边10bp、费用3.6bp、恢复25bp，六成本及正净值门禁不变。','',
        '|方案|年化|最大收盘回撤|Calmar|宏观回补/恢复成交|六成本存活|',
        '|---|---:|---:|---:|---:|---|']
    for row in result['full']:
        main=row['runs'][MAIN];m=main['metrics'];c=row['config']
        label=c['id'] if 'release' not in c else f"{names[c['release']]}／{names[c['recovery']]}／等{c['wait']}周"
        values=[f"{m['cagr']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}" if m['calmar'] is not None else '—'] if 'cagr' in m else ['失效']*3
        cover=main['events'].get('MACRO_COVER_FILLED',0);restores=0
        if c['id'] in result['attributions']:
            restores=result['attributions'][c['id']]['total']['macro_restore_fills']
        lines.append('|'+ '|'.join([label,*values,f'{cover}/{restores}',str(row['survives_all_costs'])])+'|')
    lines += ['','## 先锁定再看后段','',
        '训练至2024；2025验证及额外5交易日发布延迟均须六成本逐项保留参考90%收益、回撤更浅、Calmar更高。',
        '训练提名：'+json.dumps(result['training_nominees'],ensure_ascii=False)+'。',
        '验证后锁定：'+json.dumps(result['locked'],ensure_ascii=False)+'。失败不补选。',
        '本轮没有通过预定筛选的可用新候选。' if not result['locked'] else '锁定仍仅为已观察历史研究候选，不代表可实盘晋升。',
        '全窗探索性候选：'+json.dumps(result['best_descriptive'],ensure_ascii=False)+'；不替代预先锁定结果。','',
        '|观察项|额外一周延迟年化|延迟回撤|延迟Calmar|30%/50%保证金代理|',
        '|---|---:|---:|---:|---|']
    for row in result['stress']:
        m=row['delay_runs'][MAIN]['metrics']
        if 'cagr' in m:
            lines.append(f"|{row['config']['id']}|{m['cagr']:.2%}|{m['max_drawdown']:.2%}|{m['calmar']:.3f}|"
                         f"{row['margin30']['account_status']}/{row['margin50']['account_status']}|")
    lines += ['','## 前轮信用候选逐段归因','',
        '以下为完整账户路径比较，区间从入险信号收盘之后开始。参考亏损日减损和盈利日收益差仅为诊断，不能解释为纯因果alpha。',
        '|风险信号区间|参考区间收益|旧宏观区间收益|相对对数贡献|',
        '|---|---:|---:|---:|']
    for row in result['attributions']['PRIOR_MACRO_REFERENCE']['segments']:
        if row['kind']=='risk':
            lines.append(f"|{row['signal_start']}—{row['signal_end']}{'（未解除）' if row['open_end'] else ''}|"
                         f"{row['reference']['compound_return']:.2%}|{row['candidate']['compound_return']:.2%}|{row['relative_log_contribution']:.6f}|")
    lines += ['','风险、恢复和段外的相对log贡献逐项加总复验，恒等式误差见attributions.json；开放风险段不补造期末清算。','',
        '|相同解除条件／等待|无额外恢复：年化／成交|一次恢复：年化／成交|两半恢复：年化／成交|',
        '|---|---:|---:|---:|']
    for pair in result['recovery_pairs']:
        cells=[f"{r['metrics']['cagr']:.2%}／{r['macro_restore_fills']}笔" if r['metrics']['cagr'] is not None else '失效'
               for r in pair['main_runs']]
        lines.append('|'+ '|'.join([f"{names[pair['release']]}／等{pair['wait']}周",*cells])+'|')
    lines += ['',
        '两账户的仓位反馈、原风控、费用和分配款均保留，不能把cut数量乘未来价差当完整贡献。','',
        '## 数据与运行','',
        '官方HY旧版本和当前版本补史均未取得2020/2022数据；本轮仍只覆盖2023年后。官方探针证据见protocol.json。',
        '利率、美元及信用可见时间沿用前轮保守日历代理，实际发布/修订时点未完整验证。',
        '一次恢复与分批恢复若没有实际额外恢复成交，则不能从相同成绩推断哪种方式更好。',
        '所有入险均为完整周末确认、次开盘执行；较快解除后仍满足原水平阈值可新段重入，反复次数及成本如实保留。',
        '运行：H:/Quant/data/local/data_center/.venv/Scripts/python.exe -B -m tools.soxs_template.macro_release_study',
        '新工具不修改前轮文件、冻结引擎、监控checkpoint、凭据或暂停中的日报；不连接私有账户、不下单、不晋升。']
    return '\n'.join(lines)+'\n'


def run():
    previous=json.loads((PRIOR/'protocol.json').read_text(encoding='utf-8'))
    protected={**previous['source_hashes'],**previous['protected_source_hashes']}
    for name,sha in protected.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=sha:raise ValueError('PRIOR_SOURCE_CHANGED:'+Path(name).name)
    snapshot=load_snapshot(SNAPSHOT)
    days,bars,ends,prices,dividends,audit,frozen=frozen_inputs()
    price=features(days,prices,ends);cal=frozen['calibration'];dividends=dividends['SOXS']
    macros={lag:build_signals(days,snapshot['series'],lag) for lag in (0,5)}
    drivers={lag:driver_signals(days,snapshot['series'],lag) for lag in (0,5)}
    def one(c,frame,cost,lag=0,window=None,margin=None,keep=False):
        account,events=replay(c,frame,ends,price,macros[lag],drivers[lag],cal,dividends,cost,margin)
        measured=measure(account,ends,START,events)
        measured['window_metrics']=research.metrics(account,ends,window or START) if measured['alive'] else dict(status='INVALID_OR_INSOLVENT')
        return (measured,account,events) if keep else measured
    def runs(c,frame,lag=0,window=None):return [one(c,frame,cost,lag,window) for cost in COSTS]
    grid=configurations();now=dt.datetime.now(UTC)
    folder=ROOT/'research'/('macro_release_'+now.strftime('%Y%m%dT%H%M%S_%fZ'))
    paths=[Path(__file__),Path(__file__).with_name('macro_release.py'),Path(__file__).with_name('macro_attribution.py')]
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    protocol=dict(created_at=now.isoformat(),start=START,end=days[-1],grid=grid,snapshot=str(SNAPSHOT),
        source_hashes=hashes,protected_source_hashes=protected,costs=COSTS,main_cost=COSTS[MAIN],
        prior_result=str(PRIOR),credit_probe=str(ROOT/'macro_credit_probe/reports/2b3156f99bcd2927e68081572b194cdc1042c227b639fe256f0ca9e6090e1ac4.json'),
        entry='Same credit +50bp / real rate +25bp AND dollar +2% thresholds; once50% cover per new risk episode; levels can reenter after early exit',
        release='Only actual trigger sources; zero20 or credit2new_declines/rate_dollar5obs_turn; all triggered sources must clear',
        selection='Train<=2024 all6 retain90% reference; top3 Calmar; validation2025 all6 and delayed5sessions all6 retain90%, shallower DD, higher Calmar; lock2 before2026; no replacement',
        evidence='CURRENT_VINTAGE_RELEASE_LAG_PROXY_NOT_PIT; all history previously observed; no production')
    atomic_write(folder/'protocol.json',canonical(protocol));atomic_write(folder/'input_audit.json',canonical(audit))
    for path in paths:atomic_write(folder/'source_snapshot'/path.name,path.read_bytes())
    coverage={str(lag):{period:signal_coverage(days,ends,drivers[lag],left,right)
        for period,left,right in (('train',START,'2024-12-31'),('validation','2025-01-01','2025-12-31'),('full',START,days[-1]))} for lag in (0,5)}
    if any(p[period]['weeks']!=p[period]['known_weeks'] for p in coverage.values() for period in ('train','validation')):
        raise ValueError('MACRO_COVERAGE_INCOMPLETE')
    # Reproduce the previous result before considering any new variant.
    for c,name in ((grid[2],'RELATIVE70_REFERENCE'),(grid[3],'credit_or_rates_cut0.5_none_wait1')):
        _,account,_=one(c,bars,COSTS[MAIN],keep=True)
        old=json.loads((PRIOR/('short_'+name+'_account.json')).read_text(encoding='utf-8'))
        if old!=account:raise ValueError('PRIOR_ACCOUNT_NOT_IDENTICAL:'+name)
    train=[b for b in bars if b['date']<='2024-12-31'];validation=[b for b in bars if b['date']<='2025-12-31']
    reference_train=runs(grid[2],train);reference_val=runs(grid[2],validation,window='2025-01-01')
    training=[dict(config=c,runs=runs(c,train)) for c in grid[4:]]
    nominees=sorted([r for r in training if paired_pass(r['runs'],reference_train,strict=False)],
        key=lambda r:(r['runs'][MAIN]['metrics']['calmar'],r['runs'][MAIN]['metrics']['cagr']),reverse=True)[:3]
    checked=[]
    for row in nominees:
        normal=runs(row['config'],validation,window='2025-01-01')
        delayed=runs(row['config'],validation,lag=5,window='2025-01-01')
        checked.append(dict(config=row['config'],normal=normal,delayed=delayed,
            qualified=paired_pass(normal,reference_val,'window_metrics') and paired_pass(delayed,reference_val,'window_metrics')))
    locked=sorted([r for r in checked if r['qualified']],key=lambda r:r['normal'][MAIN]['window_metrics']['calmar'],reverse=True)[:2]
    atomic_write(folder/'locked_before_2026.json',canonical(dict(training=training,validation=checked,locked=[r['config'] for r in locked])))
    full=[];accounts={};events={}
    for i,c in enumerate(grid):
        rr=runs(c,bars);full.append(dict(config=c,runs=rr,survives_all_costs=alive_all(rr)))
        main,account,ee=one(c,bars,COSTS[MAIN],keep=True);accounts[c['id']]=account;events[c['id']]=ee
        atomic_write(folder/(c['id']+'_account.json'),canonical(account));atomic_write(folder/(c['id']+'_events.json'),canonical(ee))
        for boundary in ('2024-12-31','2025-12-31'):
            _,prefix,pe=one(c,[b for b in bars if b['date']<=boundary],COSTS[MAIN],keep=True)
            if main['alive']:
                assert_prefix(account,ee,prefix,pe,boundary)
            elif (prefix['ledger']!=[r for r in account['ledger'] if r['date']<=boundary]
                  or pe!=[e for e in ee if e['date']<=boundary]):
                raise ValueError('FAILED_ACCOUNT_PREFIX_CHANGED')
        print(json.dumps(dict(phase='full',done=i+1,total=len(grid))),flush=True)
    attrs={}
    for c in grid[3:]:
        if accounts[c['id']]['status']=='PASS_PRICE_PROXY':
            attrs[c['id']]=attribute(accounts['RELATIVE70_REFERENCE'],accounts[c['id']],events[c['id']],START)
    reference=full[2]['runs']
    descriptive=sorted([r for r in full[4:] if alive_all(r['runs']) and retain(r['runs'][MAIN],reference[MAIN])],
        key=lambda r:(r['runs'][MAIN]['metrics']['calmar'],r['runs'][MAIN]['metrics']['cagr']),reverse=True)
    best=descriptive[0]['config'] if descriptive else None
    watched=[grid[2],grid[3]]+[r['config'] for r in locked]
    if best and best not in watched:watched.append(best)
    stress=[]
    for c in watched:
        stress.append(dict(config=c,delay_runs=runs(c,bars,lag=5),
            margin30=one(c,bars,COSTS[MAIN],margin=.3),margin50=one(c,bars,COSTS[MAIN],margin=.5),
            subperiods={a:research.metrics(accounts[c['id']],ends,a,b) for a,b in (
                (START,'2024-12-31'),('2025-01-01','2025-12-31'),('2026-01-01',days[-1]))}))
    pairs=[]
    for release,wait in itertools.product(('driver_zero','driver_fast'),(0,1)):
        members=[next(r for r in full if r['config']['id']==f'{release}_{recovery}_wait{wait}') for recovery in ('none','full','half')]
        pairs.append(dict(release=release,wait=wait,main_runs=[dict(recovery=r['config']['recovery'],metrics=compact(r['runs'][MAIN]),
            macro_restore_fills=attrs.get(r['config']['id'],{}).get('total',{}).get('macro_restore_fills')) for r in members]))
    result=dict(start=START,end=days[-1],coverage=coverage,training_nominees=[r['config'] for r in nominees],
        locked=[r['config'] for r in locked],full=full,stress=stress,best_descriptive=best,
        recovery_pairs=pairs,attributions=attrs,orders_enabled=False,historical_pit=False)
    for name,sha in {**protected,**hashes}.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=sha:raise ValueError('SOURCE_CHANGED_DURING_RESEARCH')
    atomic_write(folder/'results.json',canonical({k:v for k,v in result.items() if k!='attributions'}))
    atomic_write(folder/'attributions.json',canonical(attrs))
    atomic_write(folder/'verification.json',canonical(dict(prior_accounts_identical=True,protected_sources_unchanged=True,
        solvent_ledger_pending_events_prefix=True,failed_path_ledger_events_prefix=True,
        attribution_log_identity=True,coverage=coverage,orders_enabled=False,historical_pit=False)))
    atomic_write(folder/'report.md',markdown(result).encode('utf-8'))
    print(json.dumps(dict(report=str(folder/'report.md'),locked=result['locked'],best_descriptive=best)),flush=True)
    return folder


if __name__=='__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    run()
