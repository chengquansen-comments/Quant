"""Fixed five-session tail classifiers using only settled, actual-account labels."""
import datetime as dt
import math

from .ml_models import np, SimpleImputer, StandardScaler, make_pipeline, threadpool_limits, matrix
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

FAMILIES=('logit','tree')
STATE_COLUMNS=('state_exposure','state_drawdown','state_base_risk','state_base_restore_pending',
    'state_relative_weak','state_tail_active','state_tail_inventory_fraction','state_base_intent_fraction',
    'state_tail_armed','state_tail_sessions_remaining')
TRIGGER=.25


def _date(value):
    if not isinstance(value,str) or dt.date.fromisoformat(value).isoformat()!=value:
        raise ValueError('INVALID_TAIL_MODEL_DATE')
    return value


def _row(feature_row,state_features):
    if not isinstance(feature_row,dict) or not isinstance(state_features,dict):
        raise ValueError('INVALID_TAIL_MODEL_FEATURES')
    return {**feature_row,**{c:state_features.get(c) for c in STATE_COLUMNS}}


def fit(family,features,label_rows,*,fit_before):
    """Reject unsettled inputs; the caller chooses the strictly past training window."""
    _date(fit_before)
    if family not in FAMILIES or not isinstance(label_rows,dict):raise ValueError('INVALID_TAIL_MODEL_SPEC')
    if len(label_rows)<60:raise ValueError('INSUFFICIENT_TAIL_MODEL_DATES')
    if not isinstance(features,dict) or not isinstance(features.get('columns'),dict) or not isinstance(features.get('rows'),dict):
        raise ValueError('INVALID_TAIL_MODEL_FEATURES')
    dates=sorted(label_rows);augmented={};targets=[];ends=[]
    for day in dates:
        _date(day);row=label_rows[day]
        if not isinstance(row,dict):raise ValueError('INVALID_TAIL_MODEL_LABEL')
        end=_date(row.get('label_end'))
        if not day<end<fit_before:raise ValueError('UNSETTLED_TAIL_MODEL_LABEL')
        if row.get('date',day)!=day or not isinstance(row.get('tail_event'),bool):
            raise ValueError('INVALID_TAIL_MODEL_LABEL')
        context=row.get('context',{})
        if day not in features['rows'] or not isinstance(context,dict):raise ValueError('MISSING_TAIL_MODEL_CONTEXT')
        augmented[day]=_row(features['rows'][day],context.get('state_features'))
        targets.append(int(row['tail_event']));ends.append(end)
    candidates=sorted(c for c,item in features['columns'].items()
        if item['tier']=='core' and item['group']!='原参考策略状态')+list(STATE_COLUMNS)
    if len(candidates)!=len(set(candidates)):raise ValueError('DUPLICATE_TAIL_MODEL_COLUMN')
    raw=matrix(augmented,dates,candidates)
    columns=[c for c,n in zip(candidates,np.isfinite(raw).sum(axis=0)) if n>=26]
    if not columns:raise ValueError('NO_TRAINABLE_TAIL_MODEL_COLUMNS')
    y=np.asarray(targets,dtype=int);positive=int(y.sum());n=len(y)
    model=dict(family=family,fit_before=fit_before,fit_date=fit_before,max_label_end=max(ends),
        fit_dates=dates,columns=columns,class_counts={'negative':n-positive,'positive':positive},
        train_prevalence=positive/n,training_rows=n,minimum_nonmissing=26,threshold=TRIGGER,
        pipeline=None,constant_probability=None,constant_fallback=False,
        historical_pit=False,training_target='FIVE_SESSION_MIN_EQUITY_LOSS_GE_10PCT_OR_FAILURE')
    if positive in (0,n):
        model.update(constant_probability=(positive+.5)/(n+1),constant_fallback=True,
            fallback_reason='ONE_SETTLED_CLASS_JEFFREYS_PRIOR')
        return model
    estimator=(LogisticRegression(C=.1,class_weight=None,solver='lbfgs',max_iter=2000,random_state=0)
        if family=='logit' else HistGradientBoostingClassifier(learning_rate=.05,max_iter=100,
            max_depth=3,max_leaf_nodes=7,min_samples_leaf=20,l2_regularization=10.,
            early_stopping=False,random_state=0))
    pipeline=make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),StandardScaler(),estimator)
    with threadpool_limits(limits=1):pipeline.fit(matrix(augmented,dates,columns),y)
    model['pipeline']=pipeline
    return model


def predict(model,feature_row,state_features,day):
    _date(day);boundary=_date(model['fit_before']);end=_date(model['max_label_end'])
    if boundary>day or end>=boundary:raise ValueError('TAIL_MODEL_FUTURE_LEAKAGE')
    x=matrix({day:_row(feature_row,state_features)},[day],model['columns'])
    if model.get('constant_fallback',False):value=model['constant_probability']
    else:
        pipeline=model['pipeline']
        with threadpool_limits(limits=1):probabilities=pipeline.predict_proba(x)
        value=float(probabilities[0,list(pipeline.classes_).index(1)])
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<=value<=1:
        raise ValueError('INVALID_TAIL_MODEL_PROBABILITY')
    return float(value)


def prediction_metrics(y,prob,prior_prob):
    """Compare with each forecast's past-training mean; repeated weeks are not independent."""
    actual=np.asarray(y,dtype=float);pred=np.asarray(prob,dtype=float);prior=np.asarray(prior_prob,dtype=float)
    if actual.ndim!=1 or pred.shape!=actual.shape:raise ValueError('INVALID_TAIL_SCORE_SHAPE')
    if prior.ndim==0:prior=np.full(actual.shape,float(prior))
    if prior.shape!=actual.shape:raise ValueError('INVALID_TAIL_SCORE_SHAPE')
    if (not np.isfinite(actual).all() or not np.isin(actual,[0.,1.]).all()
        or not np.isfinite(pred).all() or not np.isfinite(prior).all()
        or ((pred<0)|(pred>1)).any() or ((prior<0)|(prior>1)).any()):
        raise ValueError('INVALID_TAIL_SCORE_VALUE')
    n=len(actual);selected=pred>=TRIGGER;positive=actual==1.;tp=int((selected&positive).sum())
    def loss(p):
        p=np.clip(p,1e-15,1-1e-15)
        return float(np.mean(-actual*np.log(p)-(1-actual)*np.log1p(-p))) if n else None
    brier=float(np.mean((pred-actual)**2)) if n else None
    baseline_brier=float(np.mean((prior-actual)**2)) if n else None
    return dict(count=n,positive_count=int(positive.sum()),predicted_positive_count=int(selected.sum()),
        threshold=TRIGGER,brier=brier,log_loss=loss(pred),baseline_brier=baseline_brier,
        baseline_log_loss=loss(prior),precision=tp/int(selected.sum()) if selected.any() else None,
        recall=tp/int(positive.sum()) if positive.any() else None,
        brier_skill_vs_past_mean=1-brier/baseline_brier if baseline_brier is not None and baseline_brier>0 else None)
