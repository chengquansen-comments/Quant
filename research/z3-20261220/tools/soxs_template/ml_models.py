"""Small fixed model families and time-purged supervision, isolated from trading code."""
import math
from pathlib import Path
import sys

DEPENDENCIES=Path(__file__).resolve().parents[2]/'data/local/soxs_template/ml_dependencies'
if str(DEPENDENCIES) not in sys.path:sys.path.insert(0,str(DEPENDENCIES))

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.multioutput import MultiOutputRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

PANELS=('price','macro_core','joint_core','joint_no_soxs','joint_extended','full36_short')
FAMILIES=('ridge','tree')
THRESHOLDS=(None,0.,.01,.02)
RISK_FLOOR=.10
RUIN_LOG=math.log(1e-6)


def targets(row):
    def growth(branch):
        value=branch['log_return'] if branch['alive'] else RUIN_LOG
        if not isinstance(value,(int,float)) or not math.isfinite(value):raise ValueError('INVALID_ML_TARGET')
        return value
    hold=growth(row['hold'])
    return [growth(row['gate'])-hold,growth(row['cut25'])-hold,max(0.,1-row['tail_risk'])]


def admitted_columns(metadata,panel):
    if panel not in PANELS:raise ValueError('INVALID_ML_PANEL')
    result=[]
    for name,item in metadata.items():
        price=item['group'] in ('价格与波动','原参考策略状态');tier=item['tier']
        include=(price if panel=='price' else not price and tier=='core' if panel=='macro_core' else
                 tier=='core' and item['source']!='SOXS' if panel=='joint_no_soxs' else
                 tier=='core' if panel=='joint_core' else tier!='short_history_or_method' if panel=='joint_extended' else True)
        if include:result.append(name)
    return sorted(result)


def matrix(rows,dates,columns):
    result=np.array([[np.nan if rows[d].get(c) is None else rows[d][c] for c in columns] for d in dates],dtype=float)
    if np.isinf(result).any():raise ValueError('INFINITE_ML_FEATURE')
    return result


def settled_dates(labels,left,right,fit_before):
    return [d for d,r in sorted(labels.items()) if left<=d<=right and r['label_end']<fit_before]


def fit(family,panel,features,labels,train_dates,*,columns=None,drop_group=None):
    if family not in FAMILIES or len(train_dates)<60:raise ValueError('INSUFFICIENT_ML_TRAINING')
    candidates=columns or admitted_columns(features['columns'],panel)
    if drop_group is not None:candidates=[c for c in candidates if features['columns'][c]['group']!=drop_group]
    raw=matrix(features['rows'],train_dates,candidates)
    columns=[c for c,count in zip(candidates,np.isfinite(raw).sum(axis=0)) if count>=26]
    if not columns:raise ValueError('NO_TRAINABLE_ML_COLUMNS')
    x=matrix(features['rows'],train_dates,columns);y=np.array([targets(labels[d]) for d in train_dates])
    center=y.mean(axis=0);scale=y.std(axis=0);scale=np.maximum(scale,1e-6)
    estimator=(Ridge(alpha=10.) if family=='ridge' else MultiOutputRegressor(HistGradientBoostingRegressor(
        learning_rate=.05,max_iter=100,max_leaf_nodes=7,max_depth=3,min_samples_leaf=20,
        l2_regularization=10.,early_stopping=False,random_state=0)))
    pipeline=make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),StandardScaler(),estimator)
    with threadpool_limits(limits=1):pipeline.fit(x,(y-center)/scale)
    return dict(family=family,panel=panel,columns=columns,pipeline=pipeline,target_center=center,target_scale=scale,
        fit_dates=list(train_dates),drop_group=drop_group)


def predict(model,features,dates):
    if not dates:return {}
    x=matrix(features['rows'],dates,model['columns'])
    with threadpool_limits(limits=1):values=model['pipeline'].predict(x)*model['target_scale']+model['target_center']
    if not np.isfinite(values).all():raise ValueError('NONFINITE_ML_PREDICTION')
    return {d:dict(gate_gain=float(v[0]),cut_gain=float(v[1]),tail_loss=max(0.,float(v[2]))) for d,v in zip(dates,values)}


def choose_threshold(rows,reference,objective):
    if objective not in ('return','calmar'):raise ValueError('INVALID_ML_OBJECTIVE')
    eligible=[r for r in rows if r['metrics'].get('cagr') is not None and
              r['metrics']['max_drawdown']>=reference['max_drawdown']-1e-8]
    if not eligible:return None
    def key(row):
        m=row['metrics'];calmar=m.get('calmar')
        calmar=-1e9 if calmar is None else calmar
        priority=(m['cagr'],calmar) if objective=='return' else (calmar,m['cagr'])
        return (*[round(v,8) for v in priority],row['threshold'] is None)
    return max(eligible,key=key)['threshold']


def importance(model,features,labels,dates):
    """Held-back four-week group shifts; diagnostic dependence, not causal attribution."""
    if len(dates)<8:return {}
    x=matrix(features['rows'],dates,model['columns']);y=np.array([targets(labels[d]) for d in dates])
    with threadpool_limits(limits=1):base=model['pipeline'].predict(x)
    target=(y-model['target_center'])/model['target_scale'];loss=float(np.mean((base-target)**2))
    groups=sorted({features['columns'][c]['group'] for c in model['columns']});result={}
    for group in groups:
        indices=[i for i,c in enumerate(model['columns']) if features['columns'][c]['group']==group]
        changed=x.copy();changed[:,indices]=np.roll(x[:,indices],4,axis=0)
        with threadpool_limits(limits=1):pred=model['pipeline'].predict(changed)
        result[group]=float(np.mean((pred-target)**2))-loss
    return result
