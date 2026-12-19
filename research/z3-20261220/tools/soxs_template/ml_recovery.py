"""Time-purged recovery gain models, scored with the replay's current inventory state."""
import collections
import datetime as dt
import math

from .ml_models import (np,Ridge,HistGradientBoostingRegressor,SimpleImputer,StandardScaler,
    make_pipeline,threadpool_limits,admitted_columns,matrix,RUIN_LOG)

START='2016-10-14'
STATE_COLUMNS=('state_exposure','state_inventory_nav_fraction')
TREE_KWARGS=dict(learning_rate=.05,max_iter=100,max_leaf_nodes=7,max_depth=3,
                 min_samples_leaf=20,l2_regularization=10.,early_stopping=False,random_state=0)


def _date(value):
    if not isinstance(value,str) or dt.date.fromisoformat(value).isoformat()!=value:
        raise ValueError('INVALID_ML_RECOVERY_MODEL_DATE')
    return value


def _number(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
        raise ValueError('INVALID_ML_RECOVERY_MODEL_NUMBER')
    return value


def _target(row):
    now,wait=row['restore_now'],row['wait_one_week']
    if not isinstance(now.get('alive'),bool) or not isinstance(wait.get('alive'),bool):
        raise ValueError('INVALID_ML_RECOVERY_OUTCOME')
    if now['alive'] and wait['alive']:return _number(row.get('gain'))
    def growth(branch):return _number(branch.get('log_return')) if branch['alive'] else RUIN_LOG
    return growth(now)-growth(wait)


def fit_models(family,panel,features,recovery_rows,test_year):
    """Fit one fixed annual model; labels must settle strictly before that year starts."""
    if family not in ('ridge','tree') or panel not in ('joint_core','joint_extended'):
        raise ValueError('INVALID_ML_RECOVERY_MODEL_SPEC')
    if type(test_year) is not int or not 2020<=test_year<=2026:raise ValueError('INVALID_ML_RECOVERY_TEST_YEAR')
    if (not isinstance(features,dict) or not isinstance(features.get('rows'),dict)
        or not isinstance(features.get('columns'),dict) or not isinstance(recovery_rows,list)):
        raise ValueError('INVALID_ML_RECOVERY_TRAINING_INPUT')
    cutoff=f'{test_year}-01-01';selected=[];purged=[]
    for row in recovery_rows:
        if not isinstance(row,dict):raise ValueError('INVALID_ML_RECOVERY_TRAINING_ROW')
        day=_date(row.get('decision_date'))
        if not START<=day<cutoff:continue
        end=_date(row.get('label_end'))
        if end<=day:raise ValueError('INVALID_ML_RECOVERY_LABEL_INTERVAL')
        if end>=cutoff:purged.append(end);continue
        selected.append(row)
    selected.sort(key=lambda r:(r['decision_date'],_date(r.get('entry_date',r['decision_date']))))
    grouped=collections.defaultdict(dict);date_counts=collections.Counter()
    for row in selected:
        day=row['decision_date'];entry=_date(row.get('entry_date',day));context=row.get('context',{})
        if entry>day:raise ValueError('INVALID_ML_RECOVERY_ENTRY_DATE')
        exposure=_number(context.get('exposure'));inventory=_number(context.get('inventory_nav_fraction'))
        if exposure<0 or inventory<0:raise ValueError('INVALID_ML_RECOVERY_TRAINING_STATE')
        grouped[day].setdefault((exposure,inventory),row)
        date_counts[day]+=1
    representatives=[];used=[]
    for day,states in sorted(grouped.items()):
        ordered=sorted(states,key=lambda state:(state[1],state[0]))
        state=ordered[(len(ordered)-1)//2];row=states[state];representatives.append(row)
        used.append(dict(decision_date=day,entry_date=row.get('entry_date',day),exposure=state[0],
            inventory_nav_fraction=state[1],input_rows_for_date=date_counts[day],distinct_states_for_date=len(states)))
    # Choose by observable state before reading any outcomes; targets never break ties.
    input_targets=np.array([_target(r) for r in selected],dtype=float)
    dates=[r['decision_date'] for r in representatives];weights=np.ones(len(dates),dtype=float)
    targets=np.array([_target(r) for r in representatives],dtype=float)
    def failed(rows):return sum(not r['restore_now']['alive'] or not r['wait_one_week']['alive'] for r in rows)
    audit=dict(family=family,panel=panel,test_year=test_year,fit_date=cutoff,total_input_rows=len(recovery_rows),
        input_rows=len(selected),train_rows=len(selected),
        train_rows_definition='SETTLED_CONTEXT_ROWS_BEFORE_DATE_REPRESENTATIVE_SELECTION',
        unique_dates=len(grouped),fitted_rows=len(representatives),train_dates=dates,sample_weights=weights.tolist(),
        date_weight_sums={d:1. for d in dates},used_date_representatives=used,
        representative_rule='DEDUP_EXPOSURE_INVENTORY; SORT_INVENTORY_THEN_EXPOSURE; LOWER_MEDIAN; SAME_STATE_EARLIEST_ENTRY',
        representative_selection_uses_targets=False,
        input_zero_targets=int((input_targets==0.).sum()),input_failed_rows=failed(selected),
        zero_targets=int((targets==0.).sum()),failed_rows=failed(representatives),
        max_input_label_end=max((r['label_end'] for r in selected),default=None),
        max_training_label_end=max((r['label_end'] for r in representatives),default=None),
        purged_unsettled_rows=len(purged),max_purged_label_end=max(purged,default=None),
        fixed_rule='PREDICTED_GAIN>0_RESTORE_NOW; OTHERWISE_WAIT',
        failure_target_logfloor=RUIN_LOG,threshold_tuning=False)
    if len(grouped)<60:
        audit.update(status='INSUFFICIENT_SETTLED_DECISION_DATES',minimum_unique_dates=60,columns=[])
        return None,audit
    candidates=admitted_columns(features['columns'],panel)+list(STATE_COLUMNS)
    augmented={}
    for i,row in enumerate(representatives):
        day=row['decision_date'];context=row.get('context',{})
        if day not in features['rows']:raise ValueError('MISSING_ML_RECOVERY_TRAINING_FEATURE_DATE')
        exposure=_number(context.get('exposure'));inventory=_number(context.get('inventory_nav_fraction'))
        if exposure<0 or inventory<0:raise ValueError('INVALID_ML_RECOVERY_TRAINING_STATE')
        augmented[i]={**features['rows'][day],STATE_COLUMNS[0]:exposure,STATE_COLUMNS[1]:inventory}
    keys=list(augmented);raw=matrix(augmented,keys,candidates)
    nonempty={c:len({dates[i] for i in range(len(dates)) if np.isfinite(raw[i,j])}) for j,c in enumerate(candidates)}
    columns=[c for c in candidates if nonempty[c]>=26]
    x=matrix(augmented,keys,columns)
    center=float(np.average(targets,weights=weights))
    scale=max(float(np.sqrt(np.average((targets-center)**2,weights=weights))),1e-6)
    estimator=Ridge(alpha=10.) if family=='ridge' else HistGradientBoostingRegressor(**TREE_KWARGS)
    imputer=SimpleImputer(strategy='median',keep_empty_features=True)
    scaler=StandardScaler()
    with threadpool_limits(limits=1):
        imputer.fit(x);filled=imputer.transform(x)
        scaler.fit(filled,sample_weight=weights)
        estimator.fit(scaler.transform(filled),(targets-center)/scale,sample_weight=weights)
    pipeline=make_pipeline(imputer,scaler,estimator)
    model=dict(family=family,panel=panel,columns=columns,pipeline=pipeline,target_center=center,
        target_scale=scale,fit_date=cutoff,fit_dates=dates,max_label_end=audit['max_training_label_end'])
    audit.update(status='FITTED',columns=columns,nonempty_unique_dates=nonempty,
        estimator_kwargs={'alpha':10.} if family=='ridge' else dict(TREE_KWARGS),
        imputer_kwargs=dict(strategy='median',keep_empty_features=True),
        imputer_fit_unique_dates=len(dates),target_center=center,target_scale=scale,
        scaler_weighted=True,estimator_weighted=True,
        visibility=features.get('admission',{}).get('visibility'),historical_pit=False)
    return model,audit


def make_decider(models_by_year,features):
    """Score actual eligible replay states; absent annual models retain fixed restoration."""
    if not isinstance(models_by_year,dict) or not isinstance(features,dict) or not isinstance(features.get('rows'),dict):
        raise ValueError('INVALID_ML_RECOVERY_DECIDER_INPUT')
    predictions=[]
    def decide(day,price,shares,nav,remaining):
        _date(day)
        for value in (price,shares,nav,remaining):_number(value)
        if price<=0 or shares<0 or nav<=0 or remaining<0:raise ValueError('INVALID_ML_RECOVERY_REPLAY_STATE')
        exposure=_number(shares*price/nav);inventory=_number(remaining*price/nav)
        year=int(day[:4]);model=models_by_year.get(year,models_by_year.get(str(year)))
        record=dict(date=day,price=price,shares=shares,nav=nav,remaining=remaining,
            exposure=exposure,inventory_nav_fraction=inventory)
        if model is None:
            predictions.append({**record,'score':None,'fit_date':None,'restore_now':True,
                                'fallback':True,'reason':'NO_SETTLED_ANNUAL_MODEL'})
            return True
        fit_date=_date(model['fit_date'])
        if fit_date>day or _date(model.get('max_label_end',fit_date))>=fit_date:
            raise ValueError('ML_RECOVERY_MODEL_FUTURE_LEAKAGE')
        if day not in features['rows']:raise ValueError('MISSING_ML_RECOVERY_PREDICTION_FEATURE_DATE')
        row={**features['rows'][day],STATE_COLUMNS[0]:exposure,STATE_COLUMNS[1]:inventory}
        x=matrix({day:row},[day],model['columns'])
        with threadpool_limits(limits=1):value=model['pipeline'].predict(x)
        score=_number(float(np.asarray(value).reshape(-1)[0]*model['target_scale']+model['target_center']))
        restore=score>0.
        predictions.append({**record,'score':score,'fit_date':fit_date,'restore_now':restore,'fallback':False})
        return restore
    decide.predictions=predictions
    return decide
