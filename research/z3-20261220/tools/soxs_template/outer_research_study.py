"""Research-direction inventory and an auditable first coverage/feedback episode."""
import copy
import datetime as dt
import hashlib
import time
from pathlib import Path

from tools.data_center.storage import UTC,atomic_write,canonical
from .breadth_study import inputs,ETF,PANEL
from .decade_study import START,END,relative_features,period_metrics
from .decade_credit_study import verify_hashes
from .macro_study import ROOT
from .tail_state_study import read,controls,CURRENT,PRIOR,cells,digest
from .strict_search import COSTS,MAIN
from .outer_probes import PROBES,features,replay,assert_prefix
from .outer_research import FAMILIES,PROBE_FAMILY,LABELS,initial_state,actions,select_action,metric_view,update

DEV=(START,'2020-12-31');VALIDATION=('2021-01-01','2022-12-31');LATER=('2023-01-01',END)
STATE_PATH=ROOT/'outer_research/state_v1.json'
EVIDENCE={
 'alpha':('alpha_20261015T072304_865288Z','收益归因、风险覆盖与恢复；旧窗口，不能直接混排绩效'),
 'ma':('qqq_ma_direct_20261015T054643_565684Z','多均线直接降仓及恢复；多个参数仍是一簇研究'),
 'attack':('market_recovery_attack_20261015T033620_264218Z','市场/账户站稳反击；不是独立均值回归系统'),
 'decade':('decade_credit_20261029T023010_497345Z','十年基准、相对弱势参考与信用研究'),
 'breadth':('breadth_20261029T051405_112061Z','宏观分来源覆盖与成本/时效检查'),
 'latency':('entry_latency_20261031T014817_189621Z','冻结宏观入险对可用时点的敏感性'),
 'inner_rl':('policy_iteration_20261031T033953_376115Z','内层Ridge贪婪策略迭代退步；不代表整个方向无效'),
 'tail':('tail_defense_20261030T042100_974212Z','防守期限及敞口过滤；不是完整波动策略空间')}
MAPPING={'trend':['ma','alpha'],'mean_reversion':['attack'],'carry':['alpha','decade'],
 'macro':['breadth','latency','inner_rl'],'relative_value':['alpha','decade'],
 'volatility':['alpha','tail'],'fundamental':[],'events':[]}


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(folder,name,value):atomic_write(folder/name,canonical(value))


def registry(input_audit,frozen):
    evidence={};hashes={}
    for key,(name,note) in EVIDENCE.items():
        folder=ROOT/'research'/name
        required=[folder/'protocol.json',folder/'results.json']
        if not all(p.is_file() for p in required):raise ValueError('MISSING_OUTER_PRIOR_EVIDENCE:'+key)
        protocol=read(required[0]);artifacts={str(p):sha(p) for p in required}
        for filename in ('report.md','verification.json','decision_record.json'):
            p=folder/filename
            if p.is_file():artifacts[str(p)]=sha(p)
        hashes.update(artifacts)
        evidence[key]=dict(note=note,folder=str(folder),artifacts=artifacts,
            declared_window={k:protocol.get(k) for k in ('start','end','trade_start','train_end','validation_end')},
            status='IMPORTED_HISTORICAL_CLUSTER_NOT_A_NEW_TRIAL',reward_imported=False)
    directions=[]
    for family,(name,note) in FAMILIES.items():
        probes=[k for k,v in PROBE_FAMILY.items() if v==family]
        directions.append(dict(id=family,name=name,coverage_note=note,evidence_clusters=MAPPING[family],
            pilot_probes=probes,readiness='READY_FOR_REGISTERED_DAILY_PROBE' if probes else
                'HISTORICAL_EVIDENCE_REUSED' if MAPPING[family] else 'NEEDS_REGISTERED_PIT_INPUT',
            data_gaps=(['公司级盈利/估值与历史首次可见时间'] if family=='fundamental' else
                ['期权隐波曲面及可交易合约历史'] if family=='volatility' else
                ['公告发布时间、逐笔及盘口历史'] if family=='events' else
                ['配对对冲的完整单位/执行/融资证据'] if family=='relative_value' else [])))
    data=dict(scope='ONLY_THE_REGISTERED_FROZEN_SOXS_RESEARCH_BUNDLE; NOT_A_CLAIM_ABOUT_ALL_LOCAL_DISKS',
        active_symbols=['SOXS','QQQ','SPY'],start='2016-01-04',end=END,core_gate=input_audit['status'],
        soxx_role='UNUSED_DIAGNOSTIC_UNIT_EXCEPTIONS_NOT_PROMOTED_TO_ACTIVE_INPUT',
        available=['已完成日线OHLCV','宏观观测及发布时点代理','公司行动账务记录'],
        not_registered=['公司级盈利/估值历史PIT','期权隐波曲面','公告首次可见时间','逐笔盘口'],
        historical_pit=False,source_hashes=frozen)
    return dict(directions=directions,evidence=evidence,data=data,registered_actions=actions()),hashes


def window_metrics(account,ends,left,right):return period_metrics(account,ends,left,right)


def probe_run(probe,delay,data,folder):
    bars,ends,signals,dividends=data;cases=[];checks=0;started=time.perf_counter()
    for ci,cost in enumerate(COSTS):
        actual=replay(bars,ends,signals,dividends,cost,probe,delay);a,e,t=actual
        record=dict(status=a['status'],failure_date=a['ledger'][-1]['date'] if a['status']!='PASS_PRICE_PROXY' else None,
            development=window_metrics(a,ends,*DEV),validation=window_metrics(a,ends,*VALIDATION),
            later=window_metrics(a,ends,*LATER),full=window_metrics(a,ends,START,END),
            active=window_metrics(a,ends,'2020-01-01',END),fills=len(a['fills']),
            exposed_sessions=sum(r['short_shares']>0 for r in a['ledger'] if r['date']>=START),
            completed_sessions=sum(r['date']>=START for r in a['ledger']),
            queued_at_end=t.get(a['ledger'][-1]['date'],{}).get('queue'))
        cases.append(record)
        if ci==MAIN:
            name=f'{probe}_delay{delay}'
            save(folder,'accounts/'+name+'.json',a);save(folder,'accounts/'+name+'_events.json',e)
            save(folder,'accounts/'+name+'_trace.json',t)
            for boundary in ('2020-12-31','2022-12-30','2025-04-04','2026-09-30'):
                prefix=replay([b for b in bars if b['date']<=boundary],ends,signals,dividends,cost,probe,delay)
                assert_prefix(actual,prefix,boundary);checks+=1
    result=dict(probe=probe,label=LABELS[probe],family=PROBE_FAMILY[probe],execution_extra_sessions=delay,
        macro_latency='NOT_APPLICABLE_PRICE_ONLY',runs=cases,prefix_checks=checks,
        measured_seconds=time.perf_counter()-started)
    save(folder,f'probe_results/{probe}_delay{delay}.json',result)
    return result


def observation(action,trial,reference,stress=None):
    window='development' if action['stage']=='pilot' else 'validation'
    result=dict(valid=True,stage=action['stage'],window=DEV if window=='development' else VALIDATION,
        candidate=[metric_view(r[window]) for r in trial['runs']],
        reference=[metric_view(r[window]) for r in reference],quality='RETROSPECTIVE_PRICE_PROXY',
        macro_pit=False,broker_margin_certified=False)
    if stress is not None:result['execution_stress_survived']=all(metric_view(r['validation'])['survived'] for r in stress['runs'])
    return result


def markdown(result):
    lines=['# 宏观研究智能体：方向覆盖与反馈调度首轮','',
        '外层动作是选择研究方向及实验；不是交易日内选加减仓。本轮建立八方向目录、导入旧证据，并对五个新假设做覆盖试验，再由开发窗口反馈自动选择至多一个方向验证。',
        '调度器为加权UCB形式的冷启动预算原型，方向价值已按真实结果更新；不是已训练好的长期宏观RL网络，不保证最优研究顺序。','',
        '|方向|已有研究簇|本轮可执行子方向|数据/覆盖状态|','|---|---:|---|---|']
    for d in result['registry']['directions']:
        lines.append('|'+ '|'.join([d['name'],str(len(d['evidence_clusters'])),
            '、'.join(LABELS[x] for x in d['pilot_probes']) or '沿用已有证据或先补数据',d['readiness']])+'|')
    lines+=['','## 本次外层动作与反馈','',
        '|顺序|方向|实验阶段|经济奖励|资源项|更新后方向价值|','|---|---|---|---:|---:|---:|']
    for i,x in enumerate(result['transitions'],1):
        a=x['action'];rw=x['reward'];q=x['state_after']['families'][a['family']]['value']
        val=f"{rw['economic']:+.5f}" if rw['economic'] is not None else '未知'
        lines.append(f"|{i}|{FAMILIES[a['family']][0]}|{a['stage']}|{val}|{rw['resource']:+.3f}|{q:+.5f}|")
    lines+=['','经济奖励仅来自阶段白名单：pilot看2016—2020，validation看2021—2022；全期与2023后成绩不送入调度器。历史已被既往研究接触，这仍不是独立未来验证。',
        '', '## 同窗全十年主成本结果','',
        '2016-10-14至2026-10-14，20,000美元复利。主成本借券5%+额外单边10bp、3.6bp费，退出至空仓后的再次入场整笔额外25bp；常规目标再平衡按REFILL。新探针为独立策略，未叠加原风险保护；不能把策略间全部差异归因于单一信号。',
        '', '|路径|十年年化|最大收盘回撤|Calmar|失败日|','|---|---:|---:|---:|---|']
    for c in result['controls']:
        run=c['delays']['0']['runs'][MAIN]
        lines.append('|'+ '|'.join([c['id'],*cells(run['metrics']),str(run.get('failure_date') or '—')])+'|')
    for probe,r in result['pilots'].items():
        m=r['runs'][MAIN];lines.append('|'+ '|'.join([LABELS[probe],*cells(m['full']),str(m['failure_date'] or '—')])+'|')
    lines+=['','## 验证动作','']
    if result['validations']:
        for probe,v in result['validations'].items():
            base=result['pilots'][probe]['runs'][MAIN]['validation'];delayed=v['runs'][MAIN]['validation']
            lines.append(f"自动选择：{LABELS[probe]}。2021—2022零额外执行延迟：{' / '.join(cells(base))}；额外一交易日执行延迟：{' / '.join(cells(delayed))}（年化/回撤/Calmar）。")
    else:lines.append('没有可执行的新增验证动作，未强行选择一个失败候选。')
    lines+=['','## 限制与复现','',
        'research_state记录方向价值、阶段观察和去重动作；transitions保存实际选择输入、选择分数、奖励与更新。信息价值不混入经济绩效，缓存旧证据不计新奖励。',
        '相同协议再次运行会接续未完成验证，不重复pilot；每次至多新增一个验证动作。协议或输入改变时显式要求新版本，不悄悄重置已学习状态。',
        '股票净值非正立即停止，后续窗口不可用；数据/代码错误不是经济机制失败。新方向单个初探不能代表整个家族，无效或负结果同样归档。',
        '所有价格型探针不使用宏观输入，宏观延迟标不适用；执行延迟只与该候选自身比较，不伪称对旧策略做了相同延迟回放。排队意图和已提交pending分开保存。',
        '基本面PIT、隐波、公告及逐笔缺口仅针对当前注册冻结输入，不声称本机其它位置没有数据；SOXX单位诊断异常不升级为活动输入。',
        '尚未实现或验证跨轮长期最优研究策略，未检验完整策略组合；真实借券/保证金/合约基差及历史PIT仍有限制。不交易、不晋升，不修改历史策略，日报继续暂停。']
    return '\n'.join(lines)+'\n'


def run():
    folder=ROOT/'research'/('outer_research_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'));folder.mkdir(parents=True)
    old=read(PRIOR/'protocol.json');protected={**old['source_hashes'],**old['protected_source_hashes'],**old['frozen_input_hashes']};verify_hashes(protected)
    names=('outer_probes','outer_research','outer_research_study','test_outer_research')
    sources={str(Path(__file__).with_name(n+'.py')):sha(Path(__file__).with_name(n+'.py')) for n in names}
    for p in Path(__file__).parent.glob('*.py'):
        if p.stem not in names:protected.setdefault(str(p),sha(p))
    days,bars,ends,prices,dividends,input_audit,_,frozen=inputs(ETF,PANEL)
    catalog,evidence_hashes=registry(input_audit,frozen);protected.update(evidence_hashes)
    sig=features(days,prices);data=(bars,ends,sig,dividends['SOXS'])
    implementation={k:v for k,v in sources.items() if not Path(k).stem.startswith('test_')}
    identity=dict(version='outer-v1',implementation_hashes=implementation,input_hashes=frozen,actions=actions(),
        windows=dict(development=DEV,validation=VALIDATION,later=LATER,full=(START,END)),
        costs=COSTS,reward='0.7*tanh(log-growth ratio)+0.3*tanh(normalized Calmar delta); median six costs; -.02 credit',
        target=.7,z_entry=-1.5,vol_target=.5,gap_sigma=2.,gap_hold_sessions=5,mean_reversion_timeout_sessions=20)
    protocol_id=digest(identity)
    if STATE_PATH.exists():
        persisted=read(STATE_PATH)
        if persisted['protocol_id']!=protocol_id:raise ValueError('OUTER_STATE_PROTOCOL_CHANGED_REQUIRES_EXPLICIT_NEW_VERSION')
        state=persisted['state'];receipts=persisted['receipts']
    else:
        state=initial_state({k:len(v) for k,v in MAPPING.items()});receipts={}
    save(folder,'protocol.json',dict(**identity,protocol_id=protocol_id,source_hashes=sources,protected_hashes=protected,
        max_new_pilots=5,max_new_validations=1,automation='PAUSED',orders_enabled=False,historical_pit=False))
    for p in sources:atomic_write(folder/'source_snapshot'/Path(p).name,Path(p).read_bytes())
    save(folder,'direction_registry.json',catalog);save(folder,'data_readiness.json',catalog['data'])
    save(folder,'initial_research_state.json',state);print('protocol_saved '+str(folder),flush=True)
    price=relative_features(days,prices,ends);forecasts=read(PRIOR/'predictions.json')[CURRENT]
    control_results,control_checks=controls(forecasts,bars,ends,price,dividends['SOXS'],folder)
    reference=[]
    from .decade_study import replay as reference_replay
    for cost in COSTS:
        a,_=reference_replay(dict(foundation='relative70'),bars,ends,price,{},None,dividends['SOXS'],cost)
        reference.append(dict(development=window_metrics(a,ends,*DEV),validation=window_metrics(a,ends,*VALIDATION)))
    pilots={};validations={};transitions=[];validations_this_run=0;prefix_checks=0
    for probe in PROBES:
        receipt=receipts.get('pilot:'+probe)
        if receipt:
            if sha(receipt['result_path'])!=receipt['sha256']:raise ValueError('OUTER_CACHED_EXPERIMENT_HASH_MISMATCH')
            pilots[probe]=read(receipt['result_path'])
    while True:
        action,selection=select_action(state,actions())
        if action is None or action['stage']=='validation' and validations_this_run>=1:break
        before=copy.deepcopy(state)
        if action['stage']=='pilot':
            trial=probe_run(action['probe'],0,data,folder);pilots[action['probe']]=trial;stress=None
            path=folder/f"probe_results/{action['probe']}_delay0.json"
        else:
            trial=pilots[action['probe']];stress=probe_run(action['probe'],1,data,folder)
            validations[action['probe']]=stress;validations_this_run+=1
            path=folder/f"probe_results/{action['probe']}_delay1.json"
        prefix_checks+=(trial if stress is None else stress)['prefix_checks']
        observed=observation(action,trial,reference,stress)
        state,rw=update(state,action,observed)
        transition=dict(action=action,selection=selection,state_before=before,observation=observed,reward=rw,state_after=copy.deepcopy(state))
        transitions.append(transition);save(folder,f'transitions/{len(transitions):02d}.json',transition)
        receipts[action['id']]=dict(result_path=str(path),sha256=sha(path),observation_path=str(folder/f'transitions/{len(transitions):02d}.json'))
        atomic_write(STATE_PATH,canonical(dict(protocol_id=protocol_id,state=state,receipts=receipts,last_report=str(folder/'report.md'))))
        print(f"outer action={action['id']} reward={rw['total']}",flush=True)
    next_action,next_selection=select_action(state,actions())
    verify_hashes({**protected,**sources,**frozen})
    result=dict(folder=str(folder),registry=catalog,controls=control_results,pilots=pilots,validations=validations,
        transitions=transitions,research_state=state,next_action=next_action,next_selection=next_selection,
        implementation='COLD_START_RESEARCH_DIRECTION_BANDIT_PROTOTYPE; NOT_TRAINED_LONG_HORIZON_RL')
    save(folder,'results.json',result);save(folder,'research_state.json',state)
    save(folder,'verification.json',dict(control_account_checks=control_checks,price_queue_prefix_checks=prefix_checks,
        source_hashes_verified=True,protected_hash_entries=len(protected),new_direction_updates=len(transitions),
        duplicate_action_rewards_prevented=True,outer_observation_uses_stage_whitelist=True,
        new_validations=validations_this_run,no_new_actions=len(transitions)==0))
    atomic_write(folder/'report.md',markdown(result).encode('utf-8'));print('COMPLETE '+str(folder),flush=True)
    return folder


if __name__=='__main__':run()
