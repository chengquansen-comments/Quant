"""Five-session tail classification with annual own-account label reconstruction."""
import argparse
import collections
import datetime as dt
import hashlib
import json
from pathlib import Path

from tools.data_center.storage import UTC,atomic_write,canonical
from .breadth_study import inputs,ETF,PANEL
from .decade_credit_study import verify_hashes
from .decade_study import START,END,DELAYS,relative_features,period_metrics,replay as control_replay
from .macro_study import ROOT,assert_prefix
from .ml_study import replay as old_replay,metrics
from .strict_search import COSTS,MAIN
from .tail_state_policy import replay,STATE_COLUMNS,ENTRY_PROBABILITY,RESET_PROBABILITY,HOLD_SESSIONS
from .tail_state_labels import build_rows,HORIZON,TAIL_LOSS
from .tail_state_models import fit,predict,prediction_metrics
import joblib

PRIOR=ROOT/'research/ml_joint_20261029T165505_975565Z'
CURRENT='ridge_joint_no_soxs_cut25_return'
PROFILES=tuple((family,source) for family in ('logit','tree') for source in ('own','reference'))
ACTIVE='2020-01-01'
YEARS=tuple(range(2020,2027))


def read(path):return json.loads(Path(path).read_bytes())


def digest(value):return hashlib.sha256(canonical(value)).hexdigest()


def settled(rows,before):return {d:r for d,r in rows.items() if r['label_end']<before}


def provider(models,features):
    # Identical historical prefixes recur in label branches; cache only the exact observable state.
    cache={};stats=dict(hits=0,predictions=0)
    def score(day,context):
        model=models.get(int(day[:4]))
        if model is None:return None
        state=context['state_features'];key=(day,tuple(state[c] for c in STATE_COLUMNS))
        if key not in cache:
            cache[key]=predict(model,features['rows'][day],state,day);stats['predictions']+=1
        else:stats['hits']+=1
        return cache[key]
    score.stats=stats
    return score


def model_summary(model):return {k:v for k,v in model.items() if k!='pipeline'}


def classification(rows,predictions,models):
    dates=[d for d in sorted(rows) if d>=ACTIVE and d in predictions and predictions[d]['probability'] is not None]
    def measure(selected):
        return prediction_metrics([rows[d]['tail_event'] for d in selected],
            [predictions[d]['probability'] for d in selected],
            [models[int(d[:4])]['train_prevalence'] for d in selected])
    return dict(all=measure(dates),annual={str(y):measure([d for d in dates if d.startswith(str(y))]) for y in YEARS},
        inactive_cut_applicable=measure([d for d in dates if rows[d]['cut_applicable']]),
        interpretation='Own-portfolio conditional labels; active hedged states differ across policies; common reference probe reported separately')


def common_probe(reference_rows,models,features):
    probabilities={}
    for d,row in reference_rows.items():
        if int(d[:4]) in models:
            probabilities[d]=dict(probability=predict(models[int(d[:4])],features['rows'][d],row['context']['state_features'],d))
    return dict(metrics=classification(reference_rows,probabilities,models),
        probabilities=probabilities,context='Same frozen relative70 reference context/hold5 target for every model; diagnostic only, not traded')


def train_profile(family,source_name,features,reference_labels,bars,ends,price,dividends,folder):
    key=family+'_'+source_name;models={};score=provider(models,features);all_rows={};audits=[];folds=[];prefix_checks=0
    previous=None;previous_boundary=None
    for year in YEARS:
        boundary=f'{year}-01-01';right=min(END,f'{year}-12-31')
        training=settled(reference_labels if source_name=='reference' or year==2020 else all_rows,boundary)
        model=fit(family,features,training,fit_before=boundary);models[year]=model
        joblib.dump(model,folder/'models'/(key+'_'+str(year)+'.joblib'))
        folds.append(dict(profile=key,year=year,label_source='shared_reference_bootstrap' if year==2020 else source_name,
            **model_summary(model),training_states_sha256=digest({d:r['context']['state_features'] for d,r in training.items()}),
            training_targets_sha256=digest({d:(r['label_end'],r['tail_event']) for d,r in training.items()})))
        frame=[b for b in bars if b['date']<=right]
        source=replay(frame,ends,price,dividends,score,COSTS[MAIN])
        if previous is not None:
            assert_prefix(source[0],source[1],previous[0],previous[1],previous_boundary);prefix_checks+=1
        anchors=[b['date'] for b in frame if b['date']>=START and b['date'] in ends and b['date'] not in all_rows]
        labels=build_rows(frame,ends,price,dividends,score,COSTS[MAIN],anchors,source=source)
        all_rows.update(labels['rows']);audits.append(dict(year=year,**labels['audit'],excluded=labels['excluded']))
        atomic_write(folder/'label_batches'/(key+'_'+str(year)+'.json'),canonical(labels))
        previous=source;previous_boundary=right
        atomic_write(folder/'fold_progress'/(key+'.json'),canonical(folds))
        print(json.dumps(dict(stage='annual_model_and_own_labels',profile=key,year=year,
            train_dates=len(training),new_labels=len(labels['rows']),tail_events=labels['audit']['positive_tail_events'],
            status=source[0]['status'])),flush=True)
    atomic_write(folder/'own_labels'/(key+'.json'),canonical(dict(rows=all_rows,audit=audits)))
    atomic_write(folder/'training_folds'/(key+'.json'),canonical(folds))
    evaluation=classification(all_rows,previous[3],models)
    probe=common_probe(reference_labels,models,features)
    atomic_write(folder/'classification'/(key+'.json'),canonical(dict(own=evaluation,common_reference_probe=probe)))
    return dict(id=key,family=family,label_source=source_name,models=models,source=previous,labels=all_rows,
        audits=audits,folds=folds,classification=evaluation,common_probe=probe,
        prefix_checks=prefix_checks,cache=dict(score.stats))


def evaluate_profile(trained,features,bars,ends,price,dividends,folder):
    key=trained['id'];delays={};prefix_checks=0
    for lag in DELAYS:
        runs=[]
        for ci,cost in enumerate(COSTS):
            score=provider(trained['models'],features[lag])
            account,event,contexts,predictions=replay(bars,ends,price,dividends,score,cost)
            runs.append(metrics(account,ends,event,ACTIVE))
            if ci!=MAIN:continue
            if lag==0 and (account,event,contexts,predictions)!=trained['source']:
                raise ValueError('TAIL_ANNUAL_FINAL_MAIN_ACCOUNT_CHANGED')
            name=key+'_'+str(lag)
            atomic_write(folder/'accounts'/(name+'.json'),canonical(account))
            atomic_write(folder/'accounts'/(name+'_events.json'),canonical(event))
            atomic_write(folder/'accounts'/(name+'_contexts.json'),canonical(contexts))
            atomic_write(folder/'predictions'/(name+'.json'),canonical(predictions))
            for boundary in ('2020-12-31','2022-12-31','2026-09-30'):
                frame=[b for b in bars if b['date']<=boundary]
                prefix,pe,pc,pp=replay(frame,ends,price,dividends,provider(trained['models'],features[lag]),cost)
                assert_prefix(account,event,prefix,pe,boundary)
                if pc!={d:r for d,r in contexts.items() if d<=boundary} or pp!={d:r for d,r in predictions.items() if d<=boundary}:
                    raise ValueError('TAIL_ACTUAL_STATE_OR_PREDICTION_PREFIX_CHANGED')
                prefix_checks+=1
        delays[str(lag)]=dict(runs=runs)
    return dict(id=key,family=trained['family'],label_source=trained['label_source'],delays=delays,
        survives_all_24=all(r['alive'] for v in delays.values() for r in v['runs']),
        classification=trained['classification'],common_probe=trained['common_probe']['metrics'],
        prefix_checks=prefix_checks)


def controls(old_predictions,bars,ends,price,dividends,folder):
    results=[];parity=0
    for key in ('PURE_BASELINE','RELATIVE70_REFERENCE','CURRENT_ML_CANDIDATE'):
        delays={}
        for lag in (DELAYS if key=='CURRENT_ML_CANDIDATE' else (0,)):
            runs=[]
            for ci,cost in enumerate(COSTS):
                if key=='PURE_BASELINE':
                    account,event=control_replay(dict(foundation='pure'),bars,ends,price,{},None,dividends,cost)
                else:
                    forecasts=old_predictions[str(lag)] if key=='CURRENT_ML_CANDIDATE' else {}
                    account,event=old_replay(bars,ends,price,dividends,forecasts,'cut25',cost)
                runs.append(metrics(account,ends,event,ACTIVE))
                if ci==MAIN:
                    atomic_write(folder/'accounts'/(key+'_'+str(lag)+'.json'),canonical(account))
                    atomic_write(folder/'accounts'/(key+'_'+str(lag)+'_events.json'),canonical(event))
                    if key=='CURRENT_ML_CANDIDATE':
                        if account!=read(PRIOR/'accounts'/(CURRENT+'_'+str(lag)+'.json')) or event!=read(PRIOR/'accounts'/(CURRENT+'_'+str(lag)+'_events.json')):
                            raise ValueError('TAIL_CURRENT_CANDIDATE_REPLAY_CHANGED')
                        parity+=1
                    else:
                        path=ROOT/'research/decade_credit_20261029T023010_497345Z/accounts'/(key+'_0.json')
                        if account!=read(path):raise ValueError('TAIL_FIXED_CONTROL_CHANGED:'+key)
                        parity+=1
            delays[str(lag)]=dict(runs=runs)
        if key!='CURRENT_ML_CANDIDATE':delays={str(lag):delays['0'] for lag in DELAYS}
        results.append(dict(id=key,delays=delays,target=.625 if key=='PURE_BASELINE' else .7,
            description='Original weekend-only no mechanical covering' if key=='PURE_BASELINE' else 'Frozen protected comparator'))
    return results,parity


def stress_profile(trained,features,bars,ends,price,dividends):
    result=dict(id=trained['id'])
    for name,cost,margin in (('strict_cost',(.1,.003),None),('margin30',COSTS[MAIN],.3),('margin50',COSTS[MAIN],.5)):
        account,event,_,_=replay(bars,ends,price,dividends,provider(trained['models'],features),cost,margin=margin)
        result[name]=metrics(account,ends,event,ACTIVE)
    return result


def cells(m,annual=False):
    key='total_return' if annual else 'cagr'
    return [f"{m[key]:.2%}",f"{m['max_drawdown']:.2%}",f"{m['calmar']:.3f}" if m.get('calmar') is not None else '—'] if key in m else ['不可用']*3


def markdown(result):
    lines=['# SOXS短期尾损与自身账户标签研究','',
        '固定账本2016-10-14至2026-10-14；2016—2019共享原参考冷启动，2020起逐年只拟合此前已结算的5日标签。当前/归档宏观版本加发布时钟代理，非严格PIT；已观察历史，非独立未来证据。',
        '每次回补25%实际股数，概率≥25%触发、≤10%重新武装；完整周决策、20交易日防守期和原两半恢复保持。无年度never、无阈值网格或90%淘汰线。',
        '自身标签每年承接该路径此前锁定模型形成的真实连续账户；原参考标签路径是同模型、同输入的消融对照。目标是未来5交易日原仓开盘/成交后开盘/日高最低权益损失≥10%或失败，既有风险段保留，期间禁新入险。','',
        '|主成本、2020起作用窗口|年化|最大收盘回撤|Calmar|十年年化|入险次数|价格存活|','|---|---:|---:|---:|---:|---:|---|']
    for row in result['controls']+result['profiles']:
        run=row['delays']['0']['runs'][MAIN];m=run['active_metrics'];full=run['metrics']
        lines.append('|'+ '|'.join([row['id'],*cells(m),f"{full['cagr']:.2%}" if 'cagr' in full else '不可用',
            str(run.get('events',{}).get('MACRO_ENTER',0)),str(run['alive'])])+'|')
    lines+=['','PURE_BASELINE是原62.5%目标、周末不足补空且超标不机械回补；其破产后不报告正常全期年化。RELATIVE70_REFERENCE含原保护，不能混称纯baseline。主成本借券5%+额外单边10bp，另计3.6bp费用、恢复25bp及分配款。','',
        '## 同期连续账户逐年实际收益','',
        '|路径|年度|实际收益|年内收盘回撤|Calmar|','|---|---:|---:|---:|---:|']
    for row in result['controls']+result['profiles']:
        for y,m in row['delays']['0']['runs'][MAIN]['annual'].items():
            lines.append('|'+ '|'.join([row['id'],y,*cells(m,True)])+'|')
    lines+=['','## 风险概率质量','',
        '各路径自有账本标签分布不同，另用同一原参考状态及目标作共同诊断。Brier越低越好；基准概率只取相应年度过去训练尾部发生率。Precision/recall没有预测或正例时为未知，不填0冒充。','',
        '|路径|共同参考Brier|过去均值Brier|共同参考召回|自身状态Brier|过去均值Brier|自身召回|','|---|---:|---:|---:|---:|---:|---:|']
    for row in result['profiles']:
        p=row['common_probe']['all'];o=row['classification']['all']
        def show(v):return f'{v:.4f}' if v is not None else '—'
        lines.append('|'+ '|'.join([row['id'],*[show(v) for v in (p['brier'],p['baseline_brier'],p['recall'],o['brier'],o['baseline_brier'],o['recall'])]])+'|')
    lines+=['','## 证据与限制','',
        'models/、training_folds/保存年度模型和训练标签身份；own_labels/、label_batches/保存真实状态、hold/cut25分支和逐项前缀审计，禁止以参考净值代替候选账户。原参考冷启动共享部分明确标记。',
        'accounts/、predictions/保留各延迟主成本完整账本/成交/末日意图及真实状态。results.json含六成本×四延迟、逐年与分类质量；stress.json单列严成本和30%/50%保证金代理。失败不会被删去或继续虚构交易。',
        '固定阈值是假设，不是用户风险承诺；价格正净值与真实券商保证金可用性不同。训练窗口短、危机少、宏观修订、真实借券/资金费率和ETF/合约基差仍限制结论。',
        '旧源码/模型/输入/旧产物哈希保持；不改变任何历史策略或Step，不连接私有账户、不交易或晋升，日报仍暂停。']
    return '\n'.join(lines)+'\n'


def run():
    old=read(PRIOR/'protocol.json');protected={**old['source_hashes'],**old['protected_source_hashes'],**old['frozen_input_hashes']}
    old_artifacts={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in PRIOR.rglob('*') if p.is_file()}
    control_paths=[ROOT/'research/decade_credit_20261029T023010_497345Z/accounts'/(name+'_0.json') for name in ('PURE_BASELINE','RELATIVE70_REFERENCE')]
    old_artifacts.update({str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in control_paths})
    verify_hashes({**protected,**old_artifacts})
    names=('tail_state_study','tail_state_policy','tail_state_labels','tail_state_models',
        'test_tail_state_study','test_tail_state_policy','test_tail_state_labels','test_tail_state_models')
    source_hashes={str(Path(__file__).with_name(n+'.py')):hashlib.sha256(Path(__file__).with_name(n+'.py').read_bytes()).hexdigest() for n in names}
    folder=ROOT/'research'/('tail_state_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'));(folder/'models').mkdir(parents=True)
    protocol=dict(start=START,end=END,active_from=ACTIVE,profiles=PROFILES,initial_equity=20000.,prior=str(PRIOR),
        source_hashes=source_hashes,protected_source_hashes=protected,frozen_prior_artifact_hashes=old_artifacts,
        horizon_sessions=HORIZON,tail_loss=TAIL_LOSS,entry_probability=ENTRY_PROBABILITY,reset_probability=RESET_PROBABILITY,
        holding_sessions=HOLD_SESSIONS,cut_fraction=.25,state_columns=STATE_COLUMNS,
        models=dict(logit=dict(C=.1,class_weight=None,max_iter=2000),tree=dict(max_iter=100,max_depth=3,max_leaf_nodes=7,min_samples_leaf=20,l2=10)),
        features='All67 core non-shadow daily/macro columns plus10 actual account states; training-only admission/imputation/scaling',
        label_source='Own: annual frozen policy actual prefix, shared pre2020 reference bootstrap. Reference: frozen reference ablation. New tail entries suppressed only inside future5 label branches',
        fit='Annual expanding, label_end strictly before Jan1, no threshold tuning or never; same locked model across costs/lags',
        costs=COSTS,main_cost=COSTS[MAIN],delays=DELAYS,orders_enabled=False,historical_pit=False,
        automation='PAUSED',selection='All4 paths reported; observed-history study, no promotion or independent future OOS claim')
    atomic_write(folder/'protocol.json',canonical(protocol))
    for path in source_hashes:atomic_write(folder/'source_snapshot'/Path(path).name,Path(path).read_bytes())
    print(json.dumps(dict(stage='protocol_saved',folder=str(folder))),flush=True)
    days,bars,ends,prices,dividends,audit,_,frozen=inputs(ETF,PANEL)
    price=relative_features(days,prices,ends);dividends=dividends['SOXS']
    features={lag:read(PRIOR/'features'/(str(lag)+'.json')) for lag in DELAYS}
    base=replay(bars,ends,price,dividends,lambda d,c:None,COSTS[MAIN])
    if base[0]!=read(control_paths[1]):raise ValueError('TAIL_NO_MODEL_REFERENCE_PARITY_FAILED')
    anchors=[d for d in days if d>=START and d in ends]
    reference=build_rows(bars,ends,price,dividends,lambda d,c:None,COSTS[MAIN],anchors,source=base)
    atomic_write(folder/'reference_labels.json',canonical(reference));print(json.dumps(dict(stage='reference_labels',audit=reference['audit'])),flush=True)
    trained=[]
    for family,source in PROFILES:
        trained.append(train_profile(family,source,features[0],reference['rows'],bars,ends,price,dividends,folder))
    for family in ('logit','tree'):
        pair=[r for r in trained if r['family']==family]
        if any(pair[0]['folds'][0][k]!=pair[1]['folds'][0][k] for k in ('training_states_sha256','training_targets_sha256')):
            raise ValueError('TAIL_COMMON_BOOTSTRAP_NOT_IDENTICAL')
    control_results,control_checks=controls(read(PRIOR/'predictions.json')[CURRENT],bars,ends,price,dividends,folder)
    profiles=[evaluate_profile(r,features,bars,ends,price,dividends,folder) for r in trained]
    stress=[stress_profile(r,features[0],bars,ends,price,dividends) for r in trained]
    verify_hashes({**source_hashes,**protected,**old_artifacts,**frozen})
    verification=dict(no_model_full_reference_account=True,frozen_control_full_account_event_checks=control_checks,
        shared_bootstrap_training_identity=True,annual_actual_account_prefix_checks=sum(r['prefix_checks'] for r in trained),
        account_event_pending_state_prediction_prefix_checks=sum(r['prefix_checks'] for r in profiles),
        reference_label_shared_prefix_checks=reference['audit']['shared_prefix_checks'],
        own_label_shared_prefix_checks=sum(a['shared_prefix_checks'] for r in trained for a in r['audits']),
        training_fold_settlement_checks=sum(len(r['folds']) for r in trained),
        frozen_sources_inputs_artifacts_unchanged=True,orders_enabled=False)
    result=dict(start=START,end=END,active_from=ACTIVE,profiles=profiles,controls=control_results,stress=stress,
        verification=verification,historical_pit=False,orders_enabled=False,input_audit=audit)
    atomic_write(folder/'results.json',canonical(result));atomic_write(folder/'stress.json',canonical(stress))
    atomic_write(folder/'verification.json',canonical(verification));atomic_write(folder/'report.md',markdown(result).encode('utf-8'))
    print(json.dumps(dict(stage='complete',report=str(folder/'report.md'),verification=verification)),flush=True)
    return folder


if __name__=='__main__':
    argparse.ArgumentParser(description=__doc__).parse_args();run()
