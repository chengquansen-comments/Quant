"""Prespecified single-source macro risk comparisons; retrospective research only."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

from tools.data_center.storage import UTC,atomic_write,canonical
from .alpha_account import simulate
from .alpha_controls import controller as price_controller
from .breadth_controls import controller
from .decade_credit_inputs import load_credit
from .decade_credit_study import replay as old_credit_replay,verify_hashes
from .decade_inputs import load_inputs,macro_rows
from .decade_study import START,END,DELAYS,audit_inputs,relative_features,adapter_parity,period_metrics,source_hashes as prior_hashes
from .macro_attribution import attribute
from .macro_breadth_inputs import load as load_panel
from .macro_release import driver_signals
from .macro_source_budget_study import configurations as old_configs
from .macro_study import ROOT,measure,assert_prefix
from .strict_search import COSTS,MAIN

ETF=ROOT/'decade_inputs/20261029T022049_846745Z/manifest.json'
PANEL=ROOT/'macro_breadth/inputs/20261029T024104_164734Z/manifest.json'
OLD=ROOT/'research/decade_credit_20261029T023010_497345Z'
MODE='CURRENT_AND_ARCHIVE_VINTAGE_RELEASE_LAG_PROXY_NOT_PIT'
SOURCES=('nominal','curve','real','credit','dollar','reserves','stress','growth')
ACTIONS=('gate','cut25_none','cut25_half')
NAMES=dict(nominal='10年名义利率',curve='紧缩型曲线趋平',real='10年实际利率',credit='HY信用利差',
           dollar='美元走强',reserves='准备金收缩',stress='金融压力',growth='初请恶化')


def configurations():
    controls=old_configs()[:4]
    return controls+[dict(id=s+'_'+a,foundation='relative70',source=s,action=a) for s in SOURCES for a in ACTIONS]


def inputs(etf,panel):
    etf,panel=Path(etf).resolve(),Path(panel).resolve()
    manifest,raw=load_inputs(etf);broad=load_panel(panel)
    if broad['start']!='2015-01-01' or broad['end']!=END:raise ValueError('BREADTH_STUDY_INPUT_WINDOW')
    series={};frozen={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (etf,panel)}
    for request in manifest['requests']:
        p=etf.parent/request['path'];frozen[str(p)]=request['sha256']
    for request in broad['requests']:
        p=panel.parent/request['path'];frozen[str(p)]=request['sha256']
    for name,item in broad['series'].items():
        if item['status']!='AVAILABLE':continue
        if name=='BAMLH0A0HYM2':
            credit,audit=load_credit(etf,item['archive_audit']['source_folder'])
            if credit!=item['data']:raise ValueError('BREADTH_ARCHIVE_VALUES_CHANGED')
            frozen.update(audit['frozen_input_hashes'])
        else:
            requests=[r for r in broad['requests'] if r['series']==name and r['endpoint']=='observations']
            if not requests:raise ValueError('BREADTH_OBSERVATIONS_MISSING:'+name)
            rebuilt=macro_rows(json.loads((panel.parent/requests[-1]['path']).read_bytes()))
            if rebuilt!=item['data']:raise ValueError('BREADTH_COMPILED_VALUES_CHANGED:'+name)
        series[name]=item['data']
    days,bars,ends,prices,dividends,audit=audit_inputs(raw)
    return days,bars,ends,prices,dividends,audit,series,frozen


def replay(config,bars,ends,price,signals,drivers,dividends,cost,margin=None):
    if 'action' not in config:
        return old_credit_replay(config,bars,ends,price,drivers,dividends,cost,margin)
    foundation=price_controller(dict(foundation='relative70'),price,{},ends)
    overlay=controller(config,signals[config['source']],price,ends)
    def apply(day,p,q,nav,pending,state):
        return overlay(day,p,q,nav,foundation(day,p,q,nav,pending,state),state)
    account=simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1,
        trade_start=START,borrow=cost[0],extra_slippage=cost[1],dividends=dividends,
        risk_control=apply,margin=margin)
    return account,overlay.events


def dominance(left,right):
    """Descriptive return/drawdown frontier, with tolerance for identical cash paths."""
    if not all(k in x for k in ('cagr','max_drawdown') for x in (left,right)):return False
    return (left['cagr']>=right['cagr']-1e-8 and left['max_drawdown']>=right['max_drawdown']-1e-8
        and (left['cagr']>right['cagr']+1e-8 or left['max_drawdown']>right['max_drawdown']+1e-8))


def macro_stats(account,events):
    intervals=[];entered=None
    for event in events:
        if event['event']=='MACRO_ENTER':entered=event['date']
        elif event['event']=='MACRO_EXIT':
            if entered is None:raise ValueError('BREADTH_EXIT_WITHOUT_ENTRY')
            intervals.append((entered,event['date']));entered=None
    if entered is not None:intervals.append((entered,account['ledger'][-1]['date']))
    return dict(risk_days=sum(left<r['date']<=right for left,right in intervals for r in account['ledger']),
        open_risk_episode=entered is not None,
        macro_restore_fills=sum(f.get('restore_origin')=='MACRO' for f in account['fills']),
        macro_cover_fills=sum(f['reason']=='MACRO_COVER' and f['quantity']<0 for f in account['fills']))


def summary(full):
    reference=next(r for r in full if r['config']['id']=='RELATIVE70_REFERENCE')
    pool=[]
    for row in full:
        alive=True;ratios=[];robust=True
        for lag in DELAYS:
            runs=row['delays'][str(lag)]['runs'];refs=reference['delays'][str(lag)]['runs']
            if len(runs)!=len(COSTS):alive=False;robust=False;continue
            for run,ref in zip(runs,refs):
                c,r=run['metrics'],ref['metrics']
                if not run['alive'] or not ref['alive']:alive=False;robust=False;continue
                ratios.append(c['cagr']/r['cagr'] if r['cagr']>0 else None)
                robust=(robust and c.get('calmar') is not None and r.get('calmar') is not None
                    and c['cagr']>=r['cagr']-1e-8 and c['max_drawdown']>r['max_drawdown']+1e-8 and c['calmar']>r['calmar']+1e-8)
        row['survives_all_24']=alive;row['dominates_reference_all_24']=robust
        row['worst_cagr_retention']=min((v for v in ratios if v is not None),default=None)
        if alive:pool.append(row)
    main=lambda r:r['delays']['0']['runs'][MAIN]['metrics']
    frontier=[r['config']['id'] for r in pool if not any(dominance(main(other),main(r)) for other in pool)]
    candidates=[r for r in pool if 'action' in r['config']]
    best=max(candidates,key=lambda r:main(r).get('calmar') or -1e9)['config']['id'] if candidates else None
    return dict(pareto_main_descriptive=frontier,best_main_calmar_descriptive=best,
        improved_in_all_24=[r['config']['id'] for r in candidates if r['dominates_reference_all_24']],
        selection='Descriptive only; no promotion, 90% filter, best-delay selection or independent OOS claim')


def cells(m,annual=False):
    key='total_return' if annual else 'cagr'
    return ([f"{m[key]:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}" if m.get('calmar') is not None else '—']
            if key in m else ['N/A']*3)


def markdown(result):
    lines=['# SOXS宏观广度分来源回放','',
        '**2016-10-14至2026-10-14完整十周年，当前及归档版本加发布滞后代理；不是严格PIT、独立样本外或实盘晋升。**',
        '八个来源各比较暂停新增、一次回补25%无额外恢复、同回补后固定两半恢复；原价格风控保持，未调参。',
        '每次新有效分数只与此前252个日分数或52个周分数比较，正压力且百分位≥80%才允许入险；解除和归零重新武装分开。',
        '20,000美元净值复利，计分配款；主成本借券5%、额外单边10bp、费用3.6bp、恢复另25bp；六成本和0/1/3/5NYSE交易日额外延迟全报。','',
        '|路径|主成本年化|最大收盘回撤|Calmar|24格存活|最差年化保留|风险日|入险／宏观回补／恢复成交|',
        '|---|---:|---:|---:|---|---:|---:|---:|']
    for row in result['full']:
        c=row['config'];runs=row['delays']['0']['runs'];run=runs[MAIN] if runs else {};m=run.get('metrics',{})
        restores=run.get('macro_restore_fills',0)
        ratio=row['worst_cagr_retention'];label=NAMES.get(c.get('source'),c['id'])+('／'+c['action'] if 'action' in c else '')
        lines.append('|'+ '|'.join([label,*cells(m),str(row['survives_all_24']),f'{ratio:.2%}' if ratio is not None else '—',str(run.get('risk_days',0)),
            f"{run.get('events',{}).get('MACRO_ENTER',0)}/{run.get('macro_cover_fills',0)}/{restores}"])+'|')
    lines+=['','全窗原发布模型的收益/回撤Pareto：'+json.dumps(result['summary']['pareto_main_descriptive'],ensure_ascii=False)+'。',
        '主成本Calmar最高的探索项：'+str(result['summary']['best_main_calmar_descriptive'])+'。',
        '全部24成本/延迟格同时收益不低、回撤更浅、Calmar更高的探索项：'+json.dumps(result['summary']['improved_in_all_24'])+'。',
        '这些是全史探索描述，不是锁定或晋升；不以90%年化保留线淘汰，不选最佳延迟冒充默认成绩。','',
        '## 2020及2022，主成本原发布模型','',
        '|路径|年份|实际收益|年内最大收盘回撤|Calmar|','|---|---:|---:|---:|---:|']
    for row in result['full']:
        runs=row['delays']['0']['runs']
        for year in ('2020','2022'):
            m=runs[MAIN]['annual'][year] if runs else {}
            lines.append('|'+ '|'.join([row['config']['id'],year,*cells(m,True)])+'|')
    lines+=['','## 实际减仓与恢复配对','',
        '|来源|仅暂停：年化／Calmar|25%减仓：年化／Calmar|25%减仓＋两半恢复：年化／Calmar|',
        '|---|---:|---:|---:|']
    lookup={r['config']['id']:r for r in result['full']}
    for source in SOURCES:
        values=[]
        for action in ACTIONS:
            runs=lookup[source+'_'+action]['delays']['0']['runs'];m=runs[MAIN]['metrics'] if runs else {}
            values.append(f"{m['cagr']:.2%}／{m['calmar']:.3f}" if 'cagr' in m and m.get('calmar') is not None else 'N/A')
        lines.append('|'+ '|'.join([NAMES[source],*values])+'|')
    lines+=['','## 原发布模型全部逐年实际收益','',
        '|路径|年份|实际收益|年内最大收盘回撤|Calmar|','|---|---:|---:|---:|---:|']
    for row in result['full']:
        runs=row['delays']['0']['runs']
        for year in range(2016,2027):
            m=runs[MAIN]['annual'][str(year)] if runs else {}
            lines.append('|'+ '|'.join([row['config']['id'],str(year),*cells(m,True)])+'|')
    lines+=['','## 数据与核验','',
        '四个原对照主成本完整账本、成交和末日pending复现旧十年结果。2020/2022重新截断原始系列、重建特征和账户，并核对事件/账本/末日意图前缀。',
        '完整六成本、四延迟及逐年见results.json；主成本各情景完整账户和事件在accounts/，信号在signals/。',
        '风险/恢复/段外按完整账户归因见attributions.json，相对log贡献必须加总相符；亏损日减损和盈利日收益差是诊断，不是纯因果alpha。',
        '额外严成本（借券10%、额外单边30bp）与30%/50%保证金代理见stress.json；价格代理存活不代表券商可交易。',
        '月度经济、SOFR短史、STLFSI4回算及能源尚未成为本轮触发；ICSA当前版本仍有修订偏差，延迟压力不等于PIT。',
        '仅研究，不改历史策略/预算/旧产物，不连接私有账户，不下单、不晋升、不恢复日报。']
    return '\n'.join(lines)+'\n'


def run(etf=ETF,panel=PANEL):
    from .breadth_signals import build_signals
    paths=['breadth_study','breadth_signals','breadth_controls','macro_breadth_inputs','decade_credit_inputs',
           'decade_credit_study','macro_source_budget_study','macro_source_budget','macro_attribution']
    hashes={**prior_hashes(),**{str(Path(__file__).with_name(n+'.py')):hashlib.sha256(Path(__file__).with_name(n+'.py').read_bytes()).hexdigest() for n in paths}}
    prior=json.loads((OLD/'protocol.json').read_bytes());protected=prior['source_hashes']
    verify_hashes(protected)
    days,bars,ends,prices,dividends,audit,series,frozen=inputs(etf,panel)
    verify_hashes(frozen);grid=configurations()
    folder=ROOT/'research'/('breadth_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    protocol=dict(start=START,end=END,mode=MODE,initial_equity=20000.,grid=grid,costs=COSTS,main_cost=COSTS[MAIN],
        delays=DELAYS,source_hashes=hashes,protected_source_hashes=protected,frozen_input_hashes=frozen,
        etf_manifest=str(etf),macro_panel=str(panel),score_history_daily=252,score_history_weekly=52,entry_percentile=.8,
        entry_positive_score=True,rearm='Score <= 0 independently of fast exit',actions=ACTIONS,
        selection='All paths reported; no90% filter, no best-delay selection, Pareto descriptive only',historical_pit=False,orders_enabled=False)
    atomic_write(folder/'protocol.json',canonical(protocol))
    for name,sha in hashes.items():atomic_write(folder/'source_snapshot'/Path(name).name,Path(name).read_bytes())
    parity=adapter_parity();price=relative_features(days,prices,ends);dividends=dividends['SOXS']
    signals={lag:build_signals(days,series,lag) for lag in DELAYS}
    drivers={lag:driver_signals(days,series,lag) for lag in DELAYS}
    coverage={str(lag):{s:dict(days=sum(d>=START for d in days),unknown_dates=[d for d in days if d>=START and not signals[lag][s][d]['known']]) for s in SOURCES} for lag in DELAYS}
    for lag in DELAYS:atomic_write(folder/'signals'/(str(lag)+'.json'),canonical(signals[lag]))
    prefixes={}
    for boundary in ('2020-12-31','2022-12-31'):
        dd=[d for d in days if d<=boundary];pp={s:[r for r in rows if r['session']<=boundary] for s,rows in prices.items()}
        ps=relative_features(dd,pp,ends);ss={s:{**v,'rows':[r for r in v['rows'] if r['date']<=boundary]} for s,v in series.items()}
        for lag in DELAYS:
            sig=build_signals(dd,ss,lag);drv=driver_signals(dd,ss,lag)
            if ps!={d:price[d] for d in ps} or drv!={d:drivers[lag][d] for d in dd} or any(sig[s]!={d:signals[lag][s][d] for d in dd} for s in SOURCES):
                raise ValueError('BREADTH_SIGNAL_PREFIX_CHANGED')
            prefixes[(boundary,lag)]=(ps,sig,drv)
    full=[];accounts={};events_by_key={};cache={};prefix_count=0;old_count=0
    for config in grid:
        delays={}
        for lag in DELAYS:
            cov=coverage[str(lag)].get(config.get('source'))
            if 'action' in config and cov['unknown_dates']:
                delays[str(lag)]=dict(status='N/A_UNKNOWN_REQUIRED_MACRO',coverage=cov,runs=[]);continue
            runs=[]
            for index,cost in enumerate(COSTS):
                cache_key=(config['id'],cost)
                if 'action' not in config and config['id']!='credit50_rates50' and cache_key in cache:
                    measured,account,events=cache[cache_key]
                else:
                    account,events=replay(config,bars,ends,price,signals[lag],drivers[lag],dividends,cost)
                    measured={**measure(account,ends,START,events),**macro_stats(account,events)}
                    measured['annual']={str(y):period_metrics(account,ends,max(START,f'{y}-01-01'),min(END,f'{y}-12-31')) for y in range(2016,2027)}
                    if 'action' not in config:cache[cache_key]=(measured,account,events)
                runs.append(measured)
                if index==MAIN:
                    key=config['id']+'_'+str(lag);accounts[key]=account;events_by_key[key]=events
                    if lag==0 or 'action' in config or config['id']=='credit50_rates50':
                        atomic_write(folder/'accounts'/(key+'.json'),canonical(account));atomic_write(folder/'accounts'/(key+'_events.json'),canonical(events))
                    if 'action' not in config and lag==0:
                        old=json.loads((OLD/'accounts'/(config['id']+'_0.json')).read_bytes())
                        old_events=json.loads((OLD/'accounts'/(config['id']+'_0_events.json')).read_bytes())
                        if account!=old or events!=old_events:raise ValueError('BREADTH_OLD_CONTROL_CHANGED:'+config['id'])
                        old_count+=1
                    for boundary in ('2020-12-31','2022-12-31'):
                        ps,ss,drv=prefixes[(boundary,lag)]
                        prefix,pe=replay(config,[b for b in bars if b['date']<=boundary],ends,ps,ss,drv,dividends,cost)
                        assert_prefix(account,events,prefix,pe,boundary);prefix_count+=1
            delays[str(lag)]=dict(status='EVALUATED',coverage=cov,runs=runs)
            print(json.dumps(dict(path=config['id'],delay=lag,status='EVALUATED')),flush=True)
        full.append(dict(config=config,delays=delays))
    attrs={};stress=[]
    for config in grid:
        if 'action' in config or config['id']=='credit50_rates50':
            for lag in DELAYS:
                key=config['id']+'_'+str(lag);reference=accounts['RELATIVE70_REFERENCE_'+str(lag)]
                if key in accounts and accounts[key]['status']=='PASS_PRICE_PROXY':
                    attrs[key]=attribute(reference,accounts[key],events_by_key[key],START)
        if config['id'] in ('PURE_BASELINE','CURRENT_REFERENCE'):continue
        row=dict(config=config)
        for label,cost,margin in (('strict_cost',(.1,.003),None),('margin30',COSTS[MAIN],.3),('margin50',COSTS[MAIN],.5)):
            a,e=replay(config,bars,ends,price,signals[0],drivers[0],dividends,cost,margin)
            row[label]=measure(a,ends,START,e)
        stress.append(row)
    descriptive=summary(full);verify_hashes({**hashes,**protected,**frozen})
    verification=dict(old_full_account_parity=old_count,relative_adapter_parity=parity,signal_prefix=True,
        ledger_events_pending_prefix_checks=prefix_count,source_input_hashes_unchanged=True,
        max_attribution_log_error=max((abs(a['log_identity_error']) for a in attrs.values()),default=None),orders_enabled=False)
    result=dict(start=START,end=END,mode=MODE,full=full,coverage=coverage,summary=descriptive,
        attributions=attrs,stress=stress,input_audit=audit,verification=verification,historical_pit=False,orders_enabled=False)
    for name,value in (('results',result),('summary',descriptive),('coverage',coverage),('attributions',attrs),('stress',stress),('input_audit',audit),('verification',verification)):
        atomic_write(folder/(name+'.json'),canonical(value))
    atomic_write(folder/'report.md',markdown(result).encode('utf-8'))
    print(json.dumps(dict(report=str(folder/'report.md'),summary=descriptive,verification=verification)),flush=True)
    return folder


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--inputs',type=Path,default=ETF);parser.add_argument('--panel',type=Path,default=PANEL)
    args=parser.parse_args();run(args.inputs,args.panel)
