"""Episode-purged SOXX duration forecasts and strong-reference SOXS inventory decisions."""
import copy
import datetime as dt
import math
import warnings
from pathlib import Path

from tools.data_center.storage import UTC,canonical,atomic_write
from .breadth_study import inputs,ETF,PANEL
from .decade_inputs import load_inputs
from .decade_study import START,END,DELAYS,relative_features,period_metrics
from .decade_credit_study import verify_hashes
from .macro_study import ROOT
from .tail_state_study import read,CURRENT,PRIOR,cells,digest
from .ml_features import build_features as macro_features
from .ml_study import replay as original_current
from .outer_research_study import save,sha
from .strong_baseline import replay as baseline_replay,cashflow,risk_points
from .soxx_pullback_inputs import prepare
from .pullback_duration import build_episodes,build_labels,training_dates,probability_metrics
from .pullback_duration_models import KINDS,fit_model,predict_model,model_summary
from . import soxx_duration_policy as policy
import joblib

OLD=ROOT/'research/strong_baseline_20261102T084439_983833Z'
FUNDING=ROOT/'perp_funding/assumptions/annualized_20261102T095046_116936Z.json'
STATE=ROOT/'research_states/soxx_duration_v1.json'
TARGETS=('stabilization','old_high')
SOURCES=('fixed10','active_episode','age_depth','logit_price','logit_joint','tree_joint')
LABELS=dict(stabilization='首次止跌确认',old_high='恢复固定前高',constant='历史常数',age_depth='年龄/深度经验',
    logit_price='价格Logistic',logit_joint='价格＋宏观Logistic',tree_joint='浅层树',fixed10='固定10日/提前确认',active_episode='活动回调全期')


def financial_signature(name,risk,entries,cut):
    if name in ('PURE625','RELATIVE70','SYMM50'):return name
    if not any(risk.values()):return 'CURRENT'
    return digest(dict(risk=risk,entries=sorted(entries),cut=cut))


def metrics(account,ends):
    def period(left,right):
        m=period_metrics(account,ends,left,right)
        if 'borrow_charges' in m:m['funding_proxy_charges']=m.pop('borrow_charges')
        return m
    return dict(status=account['status'],failure_date=account['ledger'][-1]['date'] if account['status']!='PASS_PRICE_PROXY' else None,
        full=period(START,END),active2020=period('2020-01-01',END),
        annual={str(y):period(max(START,f'{y}-01-01'),min(END,f'{y}-12-31')) for y in range(2016,2027)},
        fills=len(account['fills']),flat_days=sum(r['short_shares']==0 for r in account['ledger'] if r['date']>='2020-01-01'),
        funding_proxy_charges=sum(r['borrow_charge'] for r in account['ledger']),
        company_action_neutralization=sum(r['distribution_charge'] for r in account['ledger']))


def prediction_diagnostics(labels,predictions,ends):
    probabilities={d:v['probabilities'] for d,v in predictions.items() if v.get('model_available',False) and d in labels}
    dates=sorted(probabilities)
    result=dict(daily=probability_metrics(labels,probabilities),
        weekly=probability_metrics(labels,probabilities,[d for d in dates if d in ends]))
    calibration={}
    for horizon,key in ((5,'p5'),(10,'p10'),(20,'p20')):
        groups=[]
        for lower,upper in ((0.,.25),(.25,.5),(.5,.75),(.75,1.000000001)):
            selected=[d for d in dates if lower<=predictions[d][key]<upper]
            if selected:groups.append(dict(lower=lower,upper=min(upper,1.),rows=len(selected),
                episodes=len({labels[d]['episode_id'] for d in selected}),
                predicted=sum(predictions[d][key] for d in selected)/len(selected),
                observed=sum(labels[d]['class_id']<=(0 if horizon==5 else 1 if horizon==10 else 2) for d in selected)/len(selected)))
        calibration[str(horizon)]=groups
    result['day_weighted_calibration']=calibration
    return result


def paired_prediction(labels,left,right,ends):
    dates=sorted(d for d in set(labels)&set(left)&set(right) if d in ends and left[d].get('model_available') and right[d].get('model_available'))
    episodes={}
    for d in dates:
        y=labels[d]['class_id'];ep=labels[d]['episode_id']
        dl=sum((p-int(i==y))**2 for i,p in enumerate(left[d]['probabilities']))
        dr=sum((p-int(i==y))**2 for i,p in enumerate(right[d]['probabilities']))
        episodes.setdefault(ep,[]).append(dl-dr)
    means={k:sum(v)/len(v) for k,v in episodes.items()}
    return dict(common_weekly_rows=len(dates),episodes=len(means),episode_brier_delta=sum(means.values())/len(means) if means else None,
        episodes_improved=sum(x<0 for x in means.values()),episode_deltas=means,
        meaning='Candidate minus age/depth baseline; negative is better. Episodes are not independent market regimes.')


def train(target,bundle,labels,features,ends,folder):
    predictions={kind:{str(lag):{} for lag in DELAYS} for kind in KINDS};folds=[]
    for year in range(2020,2027):
        before=f'{year}-01-01';selected=training_dates(labels,bundle,before)
        dates=[d for d in selected['dates'] if d in features[0]['rows']]
        test_dates=[d for d in sorted(features[0]['rows']) if before<=d<=min(END,f'{year}-12-31')]
        train_ids={labels[d]['episode_id'] for d in dates};test_ids={bundle['states'][d]['episode_id'] for d in test_dates}
        if train_ids&test_ids:raise ValueError('DURATION_EPISODE_TRAIN_TEST_OVERLAP')
        for kind in KINDS:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always');model=fit_model(kind,features[0],labels,dates,fit_before=before)
            path=folder/'models'/f'{target}_{kind}_{year}.joblib';path.parent.mkdir(parents=True,exist_ok=True);joblib.dump(model,path)
            fold=dict(target=target,year=year,**model_summary(model),selection_audit=selected['audit'],
                test_rows=len(test_dates),test_episode_ids=sorted(test_ids),episode_disjoint=True,warnings=[str(w.message) for w in caught])
            folds.append(fold)
            for lag in DELAYS:
                predictions[kind][str(lag)].update(predict_model(model,features[lag],test_dates))
        print('duration_models '+target+' '+str(year)+' train_episodes='+str(len(train_ids)),flush=True)
    diagnostics={kind:{lag:prediction_diagnostics(labels,p,ends) for lag,p in lags.items()} for kind,lags in predictions.items()}
    paired={kind:{lag:paired_prediction(labels,p,predictions['age_depth'][lag],ends) for lag,p in predictions[kind].items()}
        for kind in ('logit_price','logit_joint','tree_joint')}
    save(folder,'forecasts/'+target+'.json',predictions);save(folder,'folds/'+target+'.json',folds)
    return dict(predictions=predictions,folds=folds,diagnostics=diagnostics,paired=paired)


def markdown(r):
    lines=['# SOXX回调剩余期限预测与SOXS空头决策','',
        '研究输入截至2026-10-14；2020—2026逐年仅用已成熟历史训练，年初仍开放episode排除。今日新报价未接入，这不是实时操作建议。',
        '同一36段5%回调分别预测首次止跌确认与恢复固定前高；两套目标不能当72份独立事件。类别为剩余≤5、6—10、11—20、>20交易日，最后不足20日的行不参与训练/评分。','',
        '|目标|回调数|已结束|成熟行|删失行|', '|---|---:|---:|---:|---:|']
    for target,meta in r['targets'].items():
        lines.append(f"|{LABELS[target]}|{meta['episodes']['episodes']}|{meta['episodes']['closed_episodes']}|{meta['labels']['mature_rows']}|{meta['labels']['censored_rows']}|")
    lines+=['','## 预测质量：完整周决策点、episode等权','',
        '|目标|模型|四类Brier↓|准确率|事件数|', '|---|---|---:|---:|---:|']
    for target,t in r['models'].items():
        for kind in KINDS:
            m=t['diagnostics'][kind]['0']['weekly'];v=m.get('episode_weighted',{})
            lines.append('|'+ '|'.join([LABELS[target],LABELS[kind],f"{v['brier']:.4f}" if v else '不可用',f"{v['accuracy']:.2%}" if v else '不可用',str(m['episodes'])])+'|')
    lines+=['','Brier是四类平方误差之和（0—2），越低越好；按日/按episode、P5/P10/P20和校准分箱另见JSON。训练虽有多日行，独立回调仅数十段。',
        '', '## 同成本强参照：公司行动中性化主代理','', '|策略/主成本|十年年化|最大收盘回撤|Calmar|2020起年化|', '|---|---:|---:|---:|---:|']
    for name,value in r['controls'].items():
        x=value['neutralized']['0']['main']
        active=x['active2020'];lines.append('|'+ '|'.join([name,*cells(x['full']),f"{active['cagr']:.2%}" if active.get('cagr') is not None else '不可用'])+'|')
    lines+=['','年化资金费代理4.8783508%，额外滑点10bp、手续费3.6bp；只复用股票价格路径，不是BN真实十年。主代理对ETF分配款中性化，未把它称为BN股息收费；不调整敏感性另列。','',
        '|目标|预测/规则|额外回补|十年年化|回撤|Calmar|2020起年化|空仓日|', '|---|---|---:|---:|---:|---:|---:|---:|']
    for target,sources in r['strategies'].items():
        for source,cuts in sources.items():
            for cut,scenarios in cuts.items():
                x=scenarios['neutralized']['0']['main'];active=x['active2020']
                lines.append('|'+ '|'.join([LABELS[target],LABELS[source],cut,*cells(x['full']),
                    f"{active['cagr']:.2%}" if active.get('cagr') is not None else '不可用',str(x['flat_days'])])+'|')
    lines+=['','止跌确认以P(剩余>10日)≥50%防守，前高修复以P(>20日)≥50%防守；P5≥50%或目标已结束后，在完整周解除。固定10日对照也可因目标提前结束解除，且等待完整周。',
        '同episode至多一次额外减仓；同周切换到新episode有显式进入事件。全部回补是实际归零，风险期间阻止新增；解除后依原强策略自己的正常补空/恢复状态重入，不还原旧纸面股数。',
        '原ML预测使用对应宏观延迟，所有新模型只训练零额外延迟版本，其余为时点压力；价格模型/经验模型的重复预测不当独立试验。',
        '', '## 边界与核验','',
        'SOXX以raw×有效拆股因子重建，364个旧告警均由半美分舍入界解释；旧文件和全局门禁未改。2026-11-05拆股排除于本研究截止口径。',
        '两个结束目标是可观察定义，不是真实谷底。止跌分支只跟踪该固定前高episode的首次确认；未回旧高前的后续下跌仍由原强策略处理。',
        '预测多久恢复不等于短而深的下跌风险，未来5日追加下跌仅作标签诊断。没有用未来谷底、完整episode长度或未成熟标签训练。',
        '三种模型与年龄/深度基线、强策略及固定防守规则并列；没有自动选优或晋升。公司行动、费用、标记价格与保证金仍为研究代理。',
        '全部成本/宏观0/1/3/5日/公司行动敏感性、逐年、库存和未成交意图见JSON；旧策略及状态保持，日报暂停，不下单。']
    return '\n'.join(lines)+'\n'


def run():
    names=('soxx_pullback_inputs','pullback_duration','pullback_duration_models','soxx_duration_policy','soxx_duration_study',
           'test_soxx_pullback_inputs','test_pullback_duration','test_pullback_duration_models','test_soxx_duration_policy')
    sources={str(Path(__file__).with_name(n+'.py')):sha(Path(__file__).with_name(n+'.py')) for n in names}
    old=read(OLD/'protocol.json');protected={**old['protected_hashes'],**old['source_hashes']};verify_hashes(protected)
    for p in Path(__file__).parent.glob('*.py'):
        if p.stem not in names:protected.setdefault(str(p),sha(p))
    for directory in ('outer_research','benchmark_audits'):
        for p in (ROOT/directory).glob('*.json'):protected.setdefault(str(p),sha(p))
    days,bars,ends,prices,dividends,core_audit,series,frozen=inputs(ETF,PANEL)
    _,raw=load_inputs(ETF);before=copy.deepcopy(raw);soxx=prepare(raw,days);assert raw==before
    assumption=read(FUNDING);rate=float(assumption['symbols']['SOXSUSDT']['annual_short_cost_rate']);frozen[str(FUNDING)]=sha(FUNDING)
    costs={'main':(rate,.001),'stress':(rate*2,.003)}
    identity=dict(version='soxx-duration-v1',inputs=frozen,implementation={p:h for p,h in sources.items() if not Path(p).stem.startswith('test_')},
        targets=TARGETS,lookback=63,trigger_drawdown=.05,maturity=20,classes=[5,10,20,'over20'],
        years=list(range(2020,2027)),kinds=KINDS,sources=SOURCES,cuts=[.25,1.],macro_delays=DELAYS,costs=costs,
        long_horizons=dict(stabilization=10,old_high=20),probability_entry=.5,probability_release5=.5,
        company_action_scenarios=['neutralized','raw_price'],start=START,end=END,decision_clock='COMPLETE_WEEK')
    pid=digest(identity)
    if STATE.exists():
        saved=read(STATE)
        if saved['protocol_id']!=pid:raise ValueError('DURATION_PROTOCOL_CHANGED_REQUIRES_NEW_VERSION')
        verify_hashes(saved['artifacts']);print('ALREADY_COMPLETED '+saved['report']);return Path(saved['report']).parent
    folder=ROOT/'research'/('soxx_duration_'+dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'));folder.mkdir(parents=True)
    save(folder,'protocol.json',dict(**identity,protocol_id=pid,source_hashes=sources,protected_hashes=protected,core_input_audit=core_audit,soxx_input_audit=soxx['audit'],orders_enabled=False,automation='PAUSED'))
    for p in sources:atomic_write(folder/'source_snapshot'/Path(p).name,Path(p).read_bytes())
    print('protocol_saved '+str(folder),flush=True)
    base=build_episodes(days,soxx['total_return']);bundles={'old_high':base,'stabilization':policy.stabilization_bundle(days,soxx['total_return'],base)}
    macros={lag:macro_features(days,prices,series,lag) for lag in DELAYS}
    labels={target:build_labels(days,soxx['total_return'],bundle) for target,bundle in bundles.items()}
    models={};feature_checks=0
    for target,bundle in bundles.items():
        fs={lag:policy.feature_bundle(days,soxx,prices,dividends,bundle,macros[lag]['rows']) for lag in DELAYS}
        for boundary in ('2020-12-31','2022-12-30'):
            ds=[d for d in days if d<=boundary];pb=build_episodes(ds,soxx['total_return'])
            if target=='stabilization':pb=policy.stabilization_bundle(ds,soxx['total_return'],pb)
            assert pb['states']=={d:r for d,r in bundle['states'].items() if d<=boundary}
            for lag in DELAYS:
                pf=policy.feature_bundle(ds,soxx,prices,dividends,pb,macros[lag]['rows'])
                assert pf['rows']=={d:r for d,r in fs[lag]['rows'].items() if d<=boundary};feature_checks+=1
        save(folder,'episodes/'+target+'.json',bundle);save(folder,'labels/'+target+'.json',labels[target])
        models[target]=train(target,bundle,labels[target]['rows'],fs,ends,folder)
    base_price=relative_features(days,prices,ends);old_forecasts=read(PRIOR/'predictions.json')[CURRENT]
    cache={};controls={};parities=0;prefix_checks=0;warmup_checks=0
    def case(name,lag,adjustment,cost_name,risk=None,entries=(),cut=0.):
        nonlocal parities,prefix_checks,warmup_checks
        neutral=adjustment=='neutralized';dv=dividends['SOXS'] if neutral else {};fund,slip=costs[cost_name]
        stream=risk if risk is not None else {d:False for d in days}
        signature=financial_signature(name,stream,entries,cut)
        key=(signature,lag,adjustment,cost_name)
        if key in cache:return cache[key]
        if name in ('PURE625','RELATIVE70','SYMM50'):
            a,e=baseline_replay(name,bars,ends,base_price,dv,old_forecasts[str(lag)],(fund*365.25/365,slip));t={}
        else:
            a,e,t=policy.replay(bars,ends,base_price,dv,old_forecasts[str(lag)],stream,fund,slip,cut,entry_dates=entries)
        x=metrics(a,ends);x.update(additional_cover_fills=sum(z['event']=='DURATION_COVER_FILLED' for z in e),
            duration_entries=sum(z['event']=='DURATION_ENTER' for z in e),remaining_duration_inventory=list(t.values())[-1]['remaining'] if t and a['status']=='PASS_PRICE_PROXY' else None)
        flow=cashflow(a,bars);flow['dollar_contributions']['funding_proxy']=flow['dollar_contributions'].pop('borrow')
        flow['dollar_contributions']['company_action_neutralization']=flow['dollar_contributions'].pop('distribution');x['cashflow']=flow
        stem=name+'_'+digest(key)[:16];save(folder,'accounts/'+stem+'.json',policy.export_account(a,neutral,fund));save(folder,'events/'+stem+'.json',e)
        x['account_path']=str(folder/'accounts'/(stem+'.json'))
        if t:save(folder,'traces/'+stem+'.json',t)
        if name=='CURRENT':
            expected,ee=original_current(bars,ends,base_price,dv,old_forecasts[str(lag)],'cut25',(fund*365.25/365,slip))
            assert a==expected and e==ee;parities+=1
        if neutral and cost_name=='main' and lag==0:
            x['risk_audit']=risk_points(a,bars)
            if name not in ('PURE625','RELATIVE70','SYMM50','CURRENT'):
                current=cache[('CURRENT',0,adjustment,cost_name)]
                raw_current=read(current['account_path'])
                def comparable(rows):return [(r['date'],r['cash'],r['short_shares'],r['nav']) for r in rows if r['date']<'2020-01-01']
                assert comparable(a['ledger'])==comparable(raw_current['ledger']);warmup_checks+=1
                boundary='2022-12-30';bs=[b for b in bars if b['date']<=boundary]
                pa,pe,pt=policy.replay(bs,ends,base_price,dv,old_forecasts[str(lag)],stream,fund,slip,cut,entry_dates=[d for d in entries if d<=boundary])
                assert [r for r in a['ledger'] if r['date']<=boundary]==pa['ledger']
                assert [v for v in e if v['date']<=boundary]==pe
                assert {d:r for d,r in t.items() if d<=boundary}==pt
                assert pa['pending']==(pt[pa['ledger'][-1]['date']]['submitted'] if pa['status']=='PASS_PRICE_PROXY' else None)
                prefix_checks+=1
        cache[key]=x;return x
    for name in ('CURRENT','RELATIVE70','PURE625','SYMM50'):
        controls[name]={}
        for adjustment in ('neutralized','raw_price'):
            controls[name][adjustment]={}
            for lag in (DELAYS if name=='CURRENT' else (0,)):
                controls[name][adjustment][str(lag)]={cost:case(name,lag,adjustment,cost) for cost in costs}
    strategies={};risk_records={}
    for target in TARGETS:
        strategies[target]={};risk_records[target]={}
        for source in SOURCES:
            strategies[target][source]={};risk_records[target][source]={}
            for lag in DELAYS:
                pred=models[target]['predictions'].get(source,{}).get(str(lag),{})
                risk,decisions=policy.risk_stream(days,ends,bundles[target],pred,source,10 if target=='stabilization' else 20)
                entries=[x['date'] for x in decisions if x['entered_new_episode']]
                risk_records[target][source][str(lag)]=decisions
                for cut in (.25,1.):
                    ck='25%' if cut==.25 else '100%'
                    dest=strategies[target][source].setdefault(ck,{})
                    for adjustment in ('neutralized','raw_price'):
                        dest.setdefault(adjustment,{})[str(lag)]={cost:case(target+'_'+source+'_'+ck,lag,adjustment,cost,risk,entries,cut) for cost in costs}
            print('duration_policy_complete '+target+' '+source,flush=True)
    save(folder,'risk_decisions.json',risk_records)
    verify_hashes({**protected,**sources,**frozen})
    model_reports={target:{k:v for k,v in item.items() if k!='predictions'} for target,item in models.items()}
    result=dict(targets={k:dict(episodes=bundles[k]['audit'],labels=labels[k]['audit']) for k in TARGETS},models=model_reports,
        controls=controls,strategies=strategies,funding_assumption=assumption,unique_financial_replays=len(cache),
        model_quality_and_economic_value_separate=True,no_automatic_promotion=True)
    save(folder,'results.json',result)
    save(folder,'verification.json',dict(soxx_fields_checked=soxx['audit']['ohlc_fields_checked'],feature_state_prefix_checks=feature_checks,
        yearly_models=sum(len(v['folds']) for v in models.values()),episode_disjoint_annual_folds=True,uniform_label_maturity_sessions=20,
        original_current_proxy_account_parity=parities,pre2020_account_prefix_parity=warmup_checks,policy_account_event_pending_prefix_checks=prefix_checks,
        unique_financial_replays=len(cache),source_input_old_state_hashes_verified=True,no_strategy_source_modified=True))
    atomic_write(folder/'report.md',markdown(result).encode('utf-8'))
    artifacts={str(p):sha(p) for p in folder.rglob('*') if p.is_file()}
    atomic_write(STATE,canonical(dict(protocol_id=pid,report=str(folder/'report.md'),artifacts=artifacts)))
    print('COMPLETE '+str(folder),flush=True);return folder


if __name__=='__main__':run()
