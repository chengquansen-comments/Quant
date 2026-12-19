"""Fixed, time-purged four-class remaining-duration models; no I/O or trading."""
import collections
import datetime as dt
import math

from .ml_models import np,SimpleImputer,StandardScaler,make_pipeline,threadpool_limits,matrix
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

KINDS=('constant','age_depth','logit_price','logit_joint','tree_joint')
MIN_EPISODES=6
MIN_ROWS=80
MIN_NONMISSING=26
FORBIDDEN_COLUMNS={'class_id','label_end','actual_remaining_if_observed','additional_downside5','recovery_date'}


def _date(value):
    if not isinstance(value,str) or dt.date.fromisoformat(value).isoformat()!=value:
        raise ValueError('INVALID_DURATION_MODEL_DATE')
    return value


def _dates(values):
    if not isinstance(values,(list,tuple)):
        raise ValueError('DUPLICATE_OR_UNSORTED_DURATION_DATES')
    dates=[_date(d) for d in values]
    if dates!=sorted(set(dates)):raise ValueError('DUPLICATE_OR_UNSORTED_DURATION_DATES')
    return dates


def _features(features):
    if not isinstance(features,dict) or not isinstance(features.get('rows'),dict) or not isinstance(features.get('columns'),dict):
        raise ValueError('INVALID_DURATION_FEATURES')
    if any(not isinstance(c,str) or not isinstance(v,dict) or v.get('group') not in ('price','macro') for c,v in features['columns'].items()):
        raise ValueError('INVALID_DURATION_FEATURE_METADATA')
    if set(features['columns']) & FORBIDDEN_COLUMNS:
        raise ValueError('DURATION_LABEL_FIELD_IN_FEATURES')


def training_weights(labels,dates):
    """Each currently selected episode has equal mass; mean row weight is one."""
    counts=collections.Counter(labels[d]['episode_id'] for d in dates)
    if not dates:return np.asarray([],dtype=float)
    return np.asarray([len(dates)/(len(counts)*counts[labels[d]['episode_id']]) for d in dates],dtype=float)


def _prior(labels,dates):
    weights=training_weights(labels,dates)
    counts=np.bincount([labels[d]['class_id'] for d in dates],weights=weights,minlength=4)
    return ((counts+.5)/(counts.sum()+2)).tolist(),counts.tolist()


def _cell(row):
    age,depth=row.get('episode_age'),row.get('depth')
    if age is None or depth is None:return None
    if (isinstance(age,bool) or isinstance(depth,bool) or not isinstance(age,(int,float)) or not isinstance(depth,(int,float))
        or not math.isfinite(age) or not math.isfinite(depth) or age<1 or depth<0):
        raise ValueError('INVALID_DURATION_AGE_DEPTH')
    return str(0 if age<=5 else 1 if age<=20 else 2)+'|'+str(0 if depth<=.10 else 1)


def fit_model(kind,features,labels,dates,*,fit_before):
    """Caller supplies episode-purged dates; this boundary rejects unsettled labels."""
    if kind not in KINDS or not isinstance(labels,dict):raise ValueError('INVALID_DURATION_MODEL_SPEC')
    _features(features);dates=_dates(dates);_date(fit_before)
    episodes=[];ends=[];targets=[]
    for day in dates:
        if day not in labels or day not in features['rows'] or not isinstance(features['rows'][day],dict):
            raise ValueError('MISSING_DURATION_TRAINING_ROW')
        label=labels[day]
        if not isinstance(label,dict):raise ValueError('INVALID_DURATION_LABEL')
        end=_date(label.get('label_end'));episode=label.get('episode_id');target=label.get('class_id')
        if not day<end<fit_before:raise ValueError('UNSETTLED_DURATION_LABEL')
        if (type(target) is not int or target not in range(4) or isinstance(episode,bool)
            or not isinstance(episode,(str,int)) or episode==''):
            raise ValueError('INVALID_DURATION_CLASS_OR_EPISODE')
        if label.get('left_truncated',False):raise ValueError('LEFT_TRUNCATED_DURATION_TRAINING_ROW')
        episodes.append(episode);ends.append(end);targets.append(target)
    ids=sorted(set(episodes),key=str)
    model=dict(kind=kind,effective_kind=kind,fit_before=fit_before,fit_dates=dates,max_label_end=max(ends) if ends else None,
        training_rows=len(dates),training_episode_ids=ids,training_episodes=len(ids),trained_classes=sorted(set(targets)),
        model_available=False,status='UNAVAILABLE_INSUFFICIENT_SETTLED_EPISODES_OR_ROWS',columns=[],pipeline=None,
        constant_probabilities=None,age_depth_cells={},constant_fallback=False,minimum_nonmissing=MIN_NONMISSING,
        weighting='Equal total episode weight over selected matured rows; mean row weight=1',
        preprocessing='Training-row median and unweighted training-row StandardScaler; no test fitting',historical_pit=False)
    if len(dates)<MIN_ROWS or len(ids)<MIN_EPISODES:return model
    prior,counts=_prior(labels,dates)
    model.update(model_available=True,status='AVAILABLE',constant_probabilities=prior,
        raw_class_counts=[targets.count(k) for k in range(4)],weighted_class_counts=counts)
    if kind=='constant':return model
    if len(set(targets))==1:
        model.update(effective_kind='constant',constant_fallback=True,fallback_reason='ONE_TRAINED_CLASS')
        return model
    if kind=='age_depth':
        required=('episode_age','depth')
        admitted=all(c in features['columns'] and features['columns'][c]['group']=='price'
                     and sum(features['rows'][d].get(c) is not None for d in dates)>=MIN_NONMISSING for c in required)
        if not admitted:
            model.update(effective_kind='constant',constant_fallback=True,fallback_reason='AGE_DEPTH_COLUMNS_NOT_ADMITTED')
            return model
        model['columns']=list(required);groups=collections.defaultdict(list)
        for day in dates:
            cell=_cell(features['rows'][day])
            if cell is not None:groups[cell].append(day)
        for cell,selected in groups.items():
            n=len({labels[d]['episode_id'] for d in selected})
            if n>=3:
                probabilities,_=_prior(labels,selected)
                model['age_depth_cells'][cell]=dict(probabilities=probabilities,training_rows=len(selected),training_episodes=n)
        return model
    candidates=sorted(c for c,v in features['columns'].items() if kind!='logit_price' or v['group']=='price')
    raw=matrix(features['rows'],dates,candidates)
    columns=[c for c,n in zip(candidates,np.isfinite(raw).sum(axis=0)) if n>=MIN_NONMISSING]
    if not columns:
        model.update(model_available=False,status='UNAVAILABLE_NO_TRAINABLE_COLUMNS')
        return model
    estimator=(LogisticRegression(C=.1,max_iter=1000,solver='lbfgs',random_state=0) if kind.startswith('logit') else
        HistGradientBoostingClassifier(learning_rate=.05,max_iter=80,max_leaf_nodes=4,max_depth=2,
            min_samples_leaf=30,l2_regularization=10.,early_stopping=False,random_state=0))
    pipeline=make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),StandardScaler(),estimator)
    weights=training_weights(labels,dates)
    with threadpool_limits(limits=1):
        pipeline.fit(matrix(features['rows'],dates,columns),np.asarray(targets,dtype=int),
                     **{type(estimator).__name__.lower()+'__sample_weight':weights})
    model.update(columns=columns,pipeline=pipeline)
    return model


def predict_model(model,features,dates):
    _features(features);dates=_dates(dates);before=_date(model['fit_before'])
    if model.get('max_label_end') is not None and model['max_label_end']>=before:raise ValueError('DURATION_MODEL_FUTURE_LEAKAGE')
    if any(d<before for d in dates):raise ValueError('DURATION_PREDICTION_BEFORE_FIT')
    if any(d not in features['rows'] or not isinstance(features['rows'][d],dict) for d in dates):
        raise ValueError('MISSING_DURATION_PREDICTION_ROW')
    if not model['model_available']:
        return {d:dict(model_available=False,status=model['status'],probabilities=None,p5=None,p10=None,p20=None,p_over20=None,
                       predicted_class=None,fit_before=before,trained_classes=model['trained_classes']) for d in dates}
    kind=model['effective_kind'];values={};sources={}
    if kind in ('constant','age_depth'):
        for d in dates:
            cell=_cell(features['rows'][d]) if kind=='age_depth' else None
            fitted=model['age_depth_cells'].get(cell)
            values[d]=fitted['probabilities'] if fitted else model['constant_probabilities']
            sources[d]='age_depth_cell' if fitted else 'constant_fallback' if kind=='age_depth' or model['constant_fallback'] else 'constant'
    elif dates:
        pipeline=model['pipeline']
        with threadpool_limits(limits=1):raw=pipeline.predict_proba(matrix(features['rows'],dates,model['columns']))
        for day,probabilities in zip(dates,raw):
            complete=[0.]*4
            for label,p in zip(pipeline.classes_,probabilities):complete[int(label)]=float(p)
            values[day]=complete;sources[day]=kind
    result={}
    for day in dates:
        p=[float(v) for v in values[day]]
        if len(p)!=4 or any(not math.isfinite(v) or not 0<=v<=1 for v in p) or not math.isclose(sum(p),1.,abs_tol=1e-9):
            raise ValueError('INVALID_DURATION_PROBABILITIES')
        result[day]=dict(model_available=True,status='AVAILABLE',probabilities=p,p5=p[0],p10=min(1.,p[0]+p[1]),p20=min(1.,sum(p[:3])),
            p_over20=p[3],predicted_class=max(range(4),key=lambda k:p[k]),prediction_source=sources[day],
            fit_before=before,trained_classes=list(model['trained_classes']))
    return result


def model_summary(model):
    return {k:v for k,v in model.items() if k!='pipeline'}
