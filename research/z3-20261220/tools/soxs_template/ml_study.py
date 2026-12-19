"""Joint daily-bar/macro ML study with settled labels and continuous account replay."""
import argparse
import datetime as dt
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path

from tools.data_center.storage import UTC,atomic_write,canonical
from . import research
from .alpha_account import simulate
from .alpha_controls import controller as price_controller
from .breadth_study import inputs as audited_inputs,ETF,PANEL,macro_stats,configurations as rule_configs
from .breadth_controls import controller as rule_controller
from .breadth_signals import build_signals as rule_signals
from .decade_credit_study import verify_hashes
from .decade_inputs import load_inputs
from .decade_study import START,END,DELAYS,relative_features,period_metrics
from .macro_attribution import attribute
from .macro_release import driver_signals
from .macro_source_budget import controller as old_budget_controller
from .macro_breadth_inputs import load as load_panel
from .macro_study import ROOT,measure,assert_prefix
from .ml_features import build_features
from .ml_labels import build_labels,_replay as reference_context_replay
from .ml_models import PANELS,FAMILIES,THRESHOLDS,RISK_FLOOR,RUIN_LOG,fit,predict,settled_dates,choose_threshold,importance
from .ml_policy import controller
from .strict_search import COSTS,MAIN
import joblib
import numpy as np

PRIOR=ROOT/'research/breadth_20261029T051405_112061Z'
BASE=ROOT/'research/decade_credit_20261029T023010_497345Z'
YEARS=tuple(range(2020,2027))
OBJECTIVES=('return','calmar')
ACTIONS=('gate','cut25')
RECOVERY_RISK=('tree_joint_core_cut25_calmar','tree_joint_extended_cut25_calmar')
MODE='RETROSPECTIVE_TIME_SEPARATED_ML_CURRENT_ARCHIVED_VINTAGE_NOT_PIT'


def feature_bundle(days,prices,series,raw,lag,reference_context=None):
    result=build_features(days,prices,series,lag)
    for symbol in ('SOXS','QQQ','SPY'):
        rows={r['t'][:10]:r for r in raw[symbol]};history=[];name=symbol+'_dollar_volume20'
        for day in days:
            row=rows[day];p,v=row['c'],row['v']
            if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in (p,v)) or p<=0 or v<0:
                raise ValueError('INVALID_ML_RAW_DOLLAR_VOLUME')
            turnover=p*v;prior=sum(history[-20:])/20 if len(history)>=20 else 0.
            result['rows'][day][name]=math.log(turnover/prior) if turnover>0 and prior>0 else None
            history.append(turnover)
        result['columns'][name]=dict(group='价格与波动',source=symbol,tier='core')
    result['admission']['excluded'].pop('volume',None)
    result['admission']['volume']='Raw price times raw volume; log ratio to preceding20 mean. Split-rounded share volume is not used.'
    if reference_context is not None:
        mapping={'reference_exposure':None,'reference_risk':None,'reference_restore_pending':None}
        for name in mapping:result['columns'][name]=dict(group='原参考策略状态',source='SOXS',tier='core')
        for day in days:
            context=reference_context.get(day)
            values=dict(mapping) if context is None else dict(reference_exposure=context['exposure'],
                reference_risk=float(context['base_state']['risk']),reference_restore_pending=float(context['base_state'].get('restore_pending',False)))
            result['rows'][day].update(values)
        result['admission']['reference_state']='Past-only main-cost reference account shadow; model actual inventory remains governed by replay controls and recovery features.'
    return result


def replay(bars,ends,price,dividends,forecasts,action,cost,*,margin=None,restore_decider=None):
    foundation=price_controller(dict(foundation='relative70'),price,{},ends)
    overlay=controller(action,forecasts,price,ends,[b['date'] for b in bars],restore_decider=restore_decider)
    def apply(day,p,q,nav,pending,state):return overlay(day,p,q,nav,foundation(day,p,q,nav,pending,state),state)
    result=simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1,trade_start=START,
        borrow=cost[0],extra_slippage=cost[1],dividends=dividends,risk_control=apply,margin=margin)
    return result,overlay.events


def metrics(account,ends,events,active):
    result={**measure(account,ends,START,events),**macro_stats(account,events)}
    result['active_metrics']=period_metrics(account,ends,active,END)
    result['annual']={str(y):period_metrics(account,ends,max(START,f'{y}-01-01'),min(END,f'{y}-12-31')) for y in range(2016,2027)}
    return result


def with_threshold(predictions,threshold,fit_before):
    return {d:{**v,'threshold':threshold,'fit_before':fit_before} for d,v in predictions.items()}


def profile_id(family,panel,action,objective):return '_'.join((family,panel,action,objective))


def benchmarks(days,bars,ends,price,dividends,series,folder):
    signals={lag:rule_signals(days,series,lag) for lag in DELAYS}
    drivers={lag:driver_signals(days,series,lag) for lag in DELAYS}
    configs=[rule_configs()[2],rule_configs()[3],*rule_configs()[4:]]
    results=[]
    for config in configs:
        delays={}
        for lag in DELAYS:
            runs=[]
            for cost in COSTS:
                foundation=price_controller(dict(foundation='relative70'),price,{},ends)
                overlay=(rule_controller(config,signals[lag][config['source']],price,ends) if 'action' in config else
                    old_budget_controller(config,drivers[lag],price,ends) if config['id']=='credit50_rates50' else None)
                def apply(day,p,q,nav,pending,state):
                    pending=foundation(day,p,q,nav,pending,state)
                    return overlay(day,p,q,nav,pending,state) if overlay and day>='2020-01-01' else pending
                account=simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1,trade_start=START,
                    borrow=cost[0],extra_slippage=cost[1],dividends=dividends,risk_control=apply)
                runs.append(metrics(account,ends,overlay.events if overlay else [],'2020-01-01'))
            delays[str(lag)]=dict(runs=runs)
        results.append(dict(id=config['id']+'_activate2020',config=config,active_from='2020-01-01',delays=delays))
    atomic_write(folder/'benchmarks.json',canonical(results))
    return results


def train(features,labels,days,bars,ends,price,dividends,reference,folder):
    forecasts={};choices={};folds=[];group_scores=[];ablations={}
    for family in FAMILIES:
        for panel in PANELS:
            first=2025 if panel=='full36_short' else 2020
            for action in ACTIONS:
                for objective in OBJECTIVES:
                    key=profile_id(family,panel,action,objective)
                    forecasts[key]={lag:{} for lag in DELAYS};choices[key]={}
            for year in YEARS:
                if year<first:continue
                fit_before=f'{year}-01-01';val_start=f'{year-1}-01-01';val_end=f'{year-1}-12-31'
                training=settled_dates(labels,START,f'{year-2}-12-31',val_start)
                final_dates=settled_dates(labels,START,val_end,fit_before)
                validation=settled_dates(labels,val_start,val_end,fit_before)
                val_days=[d for d in days if val_start<=d<=val_end and d in ends]
                test_days=[d for d in days if d.startswith(str(year)) and d in ends]
                inner=fit(family,panel,features[0],labels,training)
                val_predictions=predict(inner,features[0],val_days)
                val_ref=period_metrics(reference,ends,val_start,val_end)
                candidates={}
                frame=[b for b in bars if b['date']<=val_end]
                for action in ACTIONS:
                    candidates[action]=[]
                    for threshold in THRESHOLDS:
                        account,events=replay(frame,ends,price,dividends,with_threshold(val_predictions,threshold,val_start),action,COSTS[MAIN])
                        candidate=dict(threshold=threshold,metrics=period_metrics(account,ends,val_start,val_end),status=account['status'],events=len(events))
                        candidates[action].append(candidate)
                    for objective in OBJECTIVES:
                        key=profile_id(family,panel,action,objective)
                        choices[key][str(year)]=dict(threshold=choose_threshold(candidates[action],val_ref,objective),
                            validation_reference=val_ref,candidates=candidates[action])
                model=fit(family,panel,features[0],labels,final_dates,columns=inner['columns'])
                joblib.dump(model,folder/'models'/(family+'_'+panel+'_'+str(year)+'.joblib'))
                max_end=max(labels[d]['label_end'] for d in final_dates)
                if max_end>=fit_before:raise ValueError('ML_UNSETTLED_TRAINING_LABEL')
                folds.append(dict(family=family,panel=panel,test_year=year,inner_train_dates=training,
                    validation_label_dates=validation,final_train_dates=final_dates,max_final_label_end=max_end,
                    max_inner_label_end=max(labels[d]['label_end'] for d in training),fit_before=fit_before,
                    selected_columns=model['columns'],column_admission_from='INNER_TRAIN_ONLY',target_failures={a:sum(not labels[d][a]['alive'] for d in final_dates) for a in ('hold','gate','cut25')}))
                group_scores.append(dict(family=family,panel=panel,test_year=year,validation_group_shift_loss=importance(inner,features[0],labels,validation)))
                for lag in DELAYS:
                    predictions=predict(model,features[lag],test_days)
                    for action in ACTIONS:
                        for objective in OBJECTIVES:
                            key=profile_id(family,panel,action,objective)
                            forecasts[key][lag].update(with_threshold(predictions,choices[key][str(year)]['threshold'],fit_before))
                if panel=='joint_extended':
                    groups=sorted({features[0]['columns'][c]['group'] for c in inner['columns'] if features[0]['columns'][c]['group']!='价格与波动'})
                    parent=profile_id(family,panel,'cut25','return')
                    for group_index,group in enumerate(groups):
                        key=parent+'_dropgroup'+str(group_index)
                        entry=ablations.setdefault(key,dict(family=family,panel=panel,group=group,parent=parent,forecasts={}))
                        reduced=fit(family,panel,features[0],labels,final_dates,columns=inner['columns'],drop_group=group)
                        entry['forecasts'].update(with_threshold(predict(reduced,features[0],test_days),choices[parent][str(year)]['threshold'],fit_before))
                print(json.dumps(dict(stage='TRAINED',family=family,panel=panel,year=year,train=len(final_dates),columns=len(model['columns']))),flush=True)
    return forecasts,choices,folds,group_scores,ablations


def evaluate_profiles(forecasts,days,bars,ends,price,dividends,reference,folder,*,recovery=None):
    full=[];accounts={};event_rows={};prefix_checks=0
    for key,by_lag in forecasts.items():
        action='gate' if '_gate_' in key else 'cut25';active='2025-01-01' if '_full36_short_' in key else '2020-01-01'
        delays={}
        for lag in DELAYS:
            runs=[]
            for index,cost in enumerate(COSTS):
                decider=None if recovery is None else recovery(key,lag)
                account,events=replay(bars,ends,price,dividends,by_lag[lag],action,cost,restore_decider=decider)
                runs.append(metrics(account,ends,events,active))
                if index==MAIN:
                    name=key+'_'+str(lag);accounts[name]=account;event_rows[name]=events
                    atomic_write(folder/'accounts'/(name+'.json'),canonical(account));atomic_write(folder/'accounts'/(name+'_events.json'),canonical(events))
                    cutoff='2024-12-31' if active.startswith('2025') else '2019-12-31'
                    if [r for r in account['ledger'] if r['date']<=cutoff]!=[r for r in reference['ledger'] if r['date']<=cutoff]:
                        raise ValueError('ML_PRE_TRAINING_REFERENCE_CHANGED')
                    for boundary in ('2020-12-31','2022-12-31'):
                        frame=[b for b in bars if b['date']<=boundary]
                        dd=None if recovery is None else recovery(key,lag)
                        prefix,pe=replay(frame,ends,price,dividends,{d:r for d,r in by_lag[lag].items() if d<=boundary},action,cost,restore_decider=dd)
                        assert_prefix(account,events,prefix,pe,boundary);prefix_checks+=1
                    if decider is not None:
                        atomic_write(folder/'recovery_decisions'/(name+'.json'),canonical(decider.predictions))
            delays[str(lag)]=dict(runs=runs)
        full.append(dict(id=key,action=action,active_from=active,delays=delays,
            survives_all_24=all(r['alive'] for v in delays.values() for r in v['runs'])))
        print(json.dumps(dict(stage='REPLAYED',profile=key)),flush=True)
    return full,accounts,event_rows,prefix_checks


def report(result):
    lines=['# SOXS日线与宏观联合机器学习研究','',
        '**当前/归档宏观版本＋发布滞后代理，回顾性时间隔离研究；不代表严格PIT或独立未来样本外。**',
        '完整账本2016-10-14至2026-10-14；2016—2019开发，常规模型2020年起逐年向前检验。短史/方法36项模型仅2025年起，单列窗口。',
        'SOXS/QQQ/SPY已完成日线、相对原始成交额、原参考状态与36宏观构成104原始特征；两油价为扩展代理，短史/新方法不回填。模型为固定Ridge与浅层GBDT。',
        '每年只用标签终点早于拟合边界的样本；训练内选择列、填补、缩放和参数，内部上一年验证只选预设动作阈值。',
        '标签比较20未来交易日的原策略、禁新增、一次回补25%并禁新增；闭环干预至少持有20交易日，到期日是入险时已知的程序退出，额外恢复仍只在完整周末。',
        '主成本借券5%、额外单边10bp、费用3.6bp、恢复额外25bp，计分配款与复利；六成本、四发布延迟均使用同一年度锁定模型与阈值，不重选。','',
        '|模型路径|ML作用窗口|作用期年化|作用期最大收盘回撤|Calmar|完整十年年化|24格存活|',
        '|---|---|---:|---:|---:|---:|---|']
    for row in result['profiles']:
        run=row['delays']['0']['runs'][MAIN];m=run['active_metrics'];full=run['metrics']
        values=[f"{m['cagr']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}" if m.get('calmar') is not None else '—'] if 'cagr' in m else ['失效']*3
        lines.append('|'+ '|'.join([row['id'],row['active_from'],*values,f"{full['cagr']:.2%}" if 'cagr' in full else '失效',str(row['survives_all_24'])])+'|')
    lines+=['','原参考2020起同期：'+json.dumps({k:result['reference_active'].get(k) for k in ('cagr','max_drawdown','calmar')},ensure_ascii=False)+'。',
        '全史探索摘要：'+json.dumps(result['summary'],ensure_ascii=False)+'。','',
        '固定规则同起点对照见benchmarks.json：相对70%参考、旧信用50/50及24分来源规则都在2020才启用增量宏观干预，前史沿用相同参考；与原从2016启用的历史产物身份区分。','',
        '## 入险与恢复分开','',
        '风险模型/阈值先冻结，恢复模型只比较已有实际宏观增量库存的“本周半额”与“下一合法周半额”。每决策日全部分支总权重1，原门禁优先，模型最多推迟一周。',
        '预先固定两条风险路径（tree联合core/extended、cut25、Calmar选择），分别接Ridge/树恢复模型；没有按检验期成绩挑风险来源。',
        '|恢复组合|2020起年化|最大收盘回撤|Calmar|24格存活|','|---|---:|---:|---:|---|']
    for row in result['recovery_profiles']:
        m=row['delays']['0']['runs'][MAIN]['active_metrics'];values=[f"{m['cagr']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}" if m.get('calmar') is not None else '—'] if 'cagr' in m else ['失效']*3
        lines.append('|'+ '|'.join([row['id'],*values,str(row['survives_all_24'])])+'|')
    lines+=['','## 常规模型原发布主成本逐年','',
        '|路径|年份|实际收益|年内最大收盘回撤|Calmar|','|---|---:|---:|---:|---:|']
    for row in result['profiles']+result['recovery_profiles']:
        for year in range(int(row['active_from'][:4]),2027):
            m=row['delays']['0']['runs'][MAIN]['annual'][str(year)]
            values=[f"{m['total_return']:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}" if m.get('calmar') is not None else '—'] if 'total_return' in m else ['失效']*3
            lines.append('|'+ '|'.join([row['id'],str(year),*values])+'|')
    lines+=['','## 解释与核验','',
        'folds.json记录每个年度的训练/验证日期、最晚已结算标签、训练内列准入；models/及predictions.json保存年度锁定模型和逐周分数。',
        'group_importance.json是内部验证的经济组四周平移诊断，不是因果重要性；group_ablation.json按组移除重训并沿用父阈值，单列闭环结果。',
        'labels.json及recovery_labels.json保留破产标记、相同收益样本、实际库存与前缀审计；标签动作价值不是全年收益，最终成绩来自自有仓位连续账户。',
        'stress.json单列借券10%＋额外单边30bp和30%/50%保证金代理，attributions.json保存完整路径分段。',
        '数据版本、稀少危机、短训练窗口及参考状态标签到模型状态的分布偏移仍限制结论；已反复观察的历史不是新未来证据。',
        '不修改旧策略/预算/旧结果，不连接私有账户、不下单、不晋升，日报保持暂停。']
    return '\n'.join(lines)+'\n'


def run():
    from .ml_recovery_labels import build_recovery_labels
    from .ml_recovery import fit_models,make_decider
    old=json.loads((PRIOR/'protocol.json').read_bytes());protected={**old['source_hashes'],**old['protected_source_hashes']}
    verify_hashes(protected)
    names=('ml_study','ml_models','ml_policy','ml_features','ml_labels','ml_recovery_labels','ml_recovery')
    hashes={str(Path(__file__).with_name(n+'.py')):hashlib.sha256(Path(__file__).with_name(n+'.py').read_bytes()).hexdigest() for n in names}
    days,bars,ends,prices,dividends,audit,series,frozen=audited_inputs(ETF,PANEL)
    _,raw_inputs=load_inputs(ETF);raw_bars=raw_inputs['raw']
    panel=load_panel(PANEL);series={n:{**v,'metadata':panel['series'][n]['metadata']} for n,v in series.items()}
    folder=ROOT/'research'/('ml_joint_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    (folder/'models').mkdir(parents=True);(folder/'recovery_models').mkdir(parents=True)
    versions={n:importlib.metadata.version(n) for n in ('numpy','pandas','scikit-learn','scipy','joblib','threadpoolctl','cloudpickle','narwhals','exchange-calendars')}
    protocol=dict(start=START,end=END,mode=MODE,source_hashes=hashes,protected_source_hashes=protected,frozen_input_hashes=frozen,
        versions=versions,models=FAMILIES,panels=PANELS,objectives=OBJECTIVES,actions=ACTIONS,thresholds=THRESHOLDS,
        risk_floor=RISK_FLOOR,horizon=20,training_ruin_log=RUIN_LOG,feature_minimum_train_nonmissing=26,
        development='2016Oct-2018 fit /2019 inner validation /2020 onward annual expanding; label_end strictly before all fit boundaries',
        costs=COSTS,main_cost=COSTS[MAIN],delays=DELAYS,short_window_first_test=2025,
        recovery_risk_profiles=RECOVERY_RISK,recovery_models=FAMILIES,
        historical_pit=False,orders_enabled=False,selection='All prespecified profiles reported; no90% filter or test-year retuning')
    atomic_write(folder/'protocol.json',canonical(protocol))
    for name in hashes:atomic_write(folder/'source_snapshot'/Path(name).name,Path(name).read_bytes())
    price=relative_features(days,prices,ends);dividends=dividends['SOXS']
    context_account,reference_context,_,_=reference_context_replay(bars,ends,price,dividends,COSTS[MAIN],START)
    features={lag:feature_bundle(days,prices,series,raw_bars,lag,reference_context) for lag in DELAYS}
    labels=build_labels(bars,ends,price,dividends)
    atomic_write(folder/'labels.json',canonical(labels));atomic_write(folder/'feature_admission.json',canonical(features[0]['admission']))
    for lag in DELAYS:atomic_write(folder/'features'/(str(lag)+'.json'),canonical(features[lag]))
    for boundary in ('2020-12-31','2022-12-31'):
        dd=[d for d in days if d<=boundary];pp={s:[r for r in rows if r['session']<=boundary] for s,rows in prices.items()}
        ss={s:{**v,'rows':[r for r in v['rows'] if r['date']<=boundary]} for s,v in series.items()}
        frame=[b for b in bars if b['date']<=boundary]
        _,prefix_context,_,_=reference_context_replay(frame,ends,price,dividends,COSTS[MAIN],START)
        for lag in DELAYS:
            rr={s:[r for r in rows if r['t'][:10]<=boundary] for s,rows in raw_bars.items()}
            prefix=feature_bundle(dd,pp,ss,rr,lag,prefix_context)
            if prefix['rows']!={d:features[lag]['rows'][d] for d in dd}:raise ValueError('ML_FEATURE_PREFIX_CHANGED')
    reference,ref_events=replay(bars,ends,price,dividends,{},'gate',COSTS[MAIN])
    expected=json.loads((BASE/'accounts/RELATIVE70_REFERENCE_0.json').read_bytes())
    if reference!=expected:raise ValueError('ML_BASELINE_PARITY_FAILED')
    if context_account!=reference:raise ValueError('ML_REFERENCE_CONTEXT_PARITY_FAILED')
    forecasts,choices,folds,group_scores,ablations=train(features,labels['rows'],days,bars,ends,price,dividends,reference,folder)
    atomic_write(folder/'predictions.json',canonical(forecasts));atomic_write(folder/'threshold_choices.json',canonical(choices))
    atomic_write(folder/'folds.json',canonical(folds));atomic_write(folder/'group_importance.json',canonical(group_scores))
    full,accounts,events,prefix_count=evaluate_profiles(forecasts,days,bars,ends,price,dividends,reference,folder)
    benchmark_results=benchmarks(days,bars,ends,price,dividends,series,folder)
    ablation_results=[]
    for key,item in ablations.items():
        account,event=replay(bars,ends,price,dividends,item['forecasts'],'cut25',COSTS[MAIN])
        ablation_results.append({k:v for k,v in item.items() if k!='forecasts'}|dict(id=key,result=metrics(account,ends,event,'2020-01-01')))
    atomic_write(folder/'group_ablation.json',canonical(ablation_results))
    recovery_labels=build_recovery_labels(bars,ends,price,dividends)
    atomic_write(folder/'recovery_labels.json',canonical(recovery_labels))
    recovery_models={};recovery_audit=[];recovery_forecasts={}
    for risk in RECOVERY_RISK:
        panel_name='joint_extended' if 'joint_extended' in risk else 'joint_core'
        for family in FAMILIES:
            key=risk+'_restore_'+family;models={}
            for year in YEARS:
                model,fit_audit=fit_models(family,panel_name,features[0],recovery_labels['rows'],year)
                recovery_audit.append(dict(profile=key,year=year,**fit_audit))
                if model is not None:
                    models[year]=model;joblib.dump(model,folder/'recovery_models'/(key+'_'+str(year)+'.joblib'))
            recovery_models[key]=models;recovery_forecasts[key]=forecasts[risk]
    atomic_write(folder/'recovery_fit_audit.json',canonical(recovery_audit))
    def decider(key,lag):return make_decider(recovery_models[key],features[lag])
    restored,ra,re,rpc=evaluate_profiles(recovery_forecasts,days,bars,ends,price,dividends,reference,folder,recovery=decider)
    accounts.update(ra);events.update(re);prefix_count+=rpc
    attrs={};stress=[]
    for row in full+restored:
        key=row['id']
        for lag in DELAYS:
            name=key+'_'+str(lag)
            if accounts[name]['status']=='PASS_PRICE_PROXY':attrs[name]=attribute(reference,accounts[name],events[name],START)
        f=(recovery_forecasts if key in recovery_forecasts else forecasts)[key][0]
        stress_row=dict(id=key)
        for label,cost,margin in (('strict_cost',(.1,.003),None),('margin30',COSTS[MAIN],.3),('margin50',COSTS[MAIN],.5)):
            d=decider(key,0) if key in recovery_models else None
            account,event=replay(bars,ends,price,dividends,f,row['action'],cost,margin=margin,restore_decider=d)
            stress_row[label]=metrics(account,ends,event,row['active_from'])
        stress.append(stress_row)
    reference_active=period_metrics(reference,ends,'2020-01-01',END)
    pool=[r for r in full if r['active_from']=='2020-01-01' and r['survives_all_24']]
    active=lambda r:r['delays']['0']['runs'][MAIN]['active_metrics']
    summary=dict(best_return_descriptive=max(pool,key=lambda r:active(r).get('cagr',-1e9))['id'] if pool else None,
        best_calmar_descriptive=max(pool,key=lambda r:active(r).get('calmar') or -1e9)['id'] if pool else None,
        profiles_surviving_all_24=sum(r['survives_all_24'] for r in full),profile_count=len(full),
        interpretation='Observed-history descriptive ranking; no promotion or independent future OOS claim')
    verify_hashes({**hashes,**protected,**frozen})
    verification=dict(reference_full_account_parity=True,feature_prefix=True,account_event_pending_prefix_checks=prefix_count,
        latest_fold_training_label_checks=len(folds),risk_label_audit=labels['audit'],recovery_label_audit=recovery_labels['audit'],
        source_input_hashes_unchanged=True,max_attribution_log_error=max((abs(v['log_identity_error']) for v in attrs.values()),default=None),orders_enabled=False)
    result=dict(start=START,end=END,mode=MODE,profiles=full,recovery_profiles=restored,summary=summary,
        reference_active=reference_active,reference_full=research.metrics(reference,ends,START,END),
        benchmarks=benchmark_results,verification=verification,input_audit=audit,historical_pit=False,orders_enabled=False)
    for name,value in (('results',result),('summary',summary),('attributions',attrs),('stress',stress),('verification',verification)):
        atomic_write(folder/(name+'.json'),canonical(value))
    atomic_write(folder/'report.md',report(result).encode('utf-8'))
    print(json.dumps(dict(report=str(folder/'report.md'),summary=summary)),flush=True)
    return folder


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.parse_args();run()
