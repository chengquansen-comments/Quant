"""R8 diagnosis and purged expanding annual forecasts. No allocation optimizer."""

import json
import numpy as np
import pandas as pd

from tools.market import all_weather_stage1 as s
from tools.market import all_weather_stage0 as old
from tools.market import all_weather_macro_inputs as inputs
from tools.market.all_weather_stage1_evidence import events
from tools.market.all_weather_technical_signals import write_json
from tools.market.all_weather_v21 import metrics

OUT=inputs.OUT
PRICE=['spy21','tlt21','corr63','vol20over252','weak5']
MACRO=['real21','breakeven21','usd21']
MODELS={'N':[],'P':PRICE,'M':MACRO,'PM':PRICE+MACRO,
        **{'P+'+a:PRICE+[a] for a in MACRO}}


def distances(m,aligned,shade):
    w=pd.DataFrame(np.c_[m.log_index,np.log(m.bill_close/m.bill_close[0])],columns=old.ASSETS)
    p=s.signals(m,shade)
    x=pd.DataFrame({'date':m.dates,'spy21':np.expm1(w.SPY.diff(21)),
                    'tlt21':np.expm1(w.TLT.diff(21)),
                    'corr63':w.SPY.diff().rolling(63).corr(w.TLT.diff()),
                    'vol20over252':p.vol,'weak5':p.weak})
    for n in (5,21,63):
        for key,k in [('DFII10','real'),('DGS10','nominal'),('T10YIE','breakeven')]:
            x[f'{k}{n}']=100*aligned[key].diff(n)
        x[f'usd{n}']=100*np.log(aligned.DTWEXBGS).diff(n)
        x[f'label{n}']=((w.SPY.shift(-n)-w.SPY<0.)&(w.TLT.shift(-n)-w.TLT<0.)).where(w.SPY.shift(-n).notna()).astype('float')
    signs=x[['real21','usd21']]
    x['quadrant']=np.select([signs.isna().any(axis=1),(signs.real21>0)&(signs.usd21>0),
                            (signs.real21>0)&(signs.usd21<0),(signs.real21<0)&(signs.usd21>0),
                            (signs.real21<0)&(signs.usd21<0)],
                           ['UNKNOWN','Q1','Q2','Q3','Q4'],default='ZERO')
    for a in inputs.FACTORS:x[a]=aligned[a]
    return x,w


def event_library(m,w,shade,x,explain):
    r=pd.DataFrame(np.c_[m.returns,m.cash_returns],columns=old.ASSETS)
    r['bond6040']=.60*r.TLT+.40*r.IEF
    ret={}
    labels=pd.DataFrame({'date':m.dates})
    for n in (5,21,63):
        a=np.expm1(np.log1p(r).rolling(n).sum())
        flags={'D'+str(n):a[['SPY','TLT']].lt(0).all(axis=1),
               'IEF'+str(n):a[['SPY','IEF']].lt(0).all(axis=1),
               'PXY'+str(n):a[['SPY','bond6040']].lt(0).all(axis=1),
               'RISK4_'+str(n):a[list(old.ASSETS[:-1])].lt(0).sum(axis=1)>=4,
               'RISK5_'+str(n):a[list(old.ASSETS[:-1])].lt(0).all(axis=1)}
        for k,z in flags.items():labels[k]=z.where(a.SPY.notna()).astype('float')
    nav=np.r_[np.full(m.start-1,np.nan),engine_cap(),shade.nav]
    dd=1.-nav/pd.Series(nav).cummax()
    labels['D21_DD8']=labels.D21.eq(1).mul(dd.ge(.08)).where(dd.notna()&labels.D21.notna()).astype('float')
    parts=[];states=[];traces=[]
    columns=[f'pnl_{a}' for a in old.ASSETS[:-1]]
    for name in labels.columns[1:]:
        z=labels[name]
        groups=events(z.iloc[m.start:].eq(1.).to_numpy(),m.dates[m.start:])
        for j,(ii,jj,a,b,n) in enumerate(groups,1):
            i,k=ii+m.start,jj+m.start
            end=min(k+63,len(w)-1)
            event_id=f'{name}-{j:03}'
            cum=r.iloc[i:k+1][list(old.ASSETS)].add(1.).prod()-1.
            peak=shade.nav.iloc[ii-1] if ii else engine_cap()
            ledger=shade.iloc[ii:jj+1]
            pnl=np.r_[ledger[columns].sum().to_numpy(),ledger.reserve_pnl.sum(),-ledger.cost.sum()]/peak
            event_return=nav[k]/nav[i-1]-1.
            np.testing.assert_allclose(pnl.sum(),event_return,atol=1e-10)
            complete_return=w.iloc[k+21]-w.iloc[k] if k+21<len(w) else None
            record=dict(event_id=event_id,definition=name,start=a,end=b,sessions=k-i+1,qualifying=n,
                        left_truncated=ii==0,right_truncated=(k+10>=len(w)),
                        return_total=event_return,recovery21=nav[k+21]/nav[k]-1. if k+21<len(w) else np.nan,
                        recovery63=nav[k+63]/nav[k]-1. if k+63<len(w) else np.nan,
                        both_rebound21=bool(complete_return is not None and complete_return.SPY>0 and complete_return.TLT>0),
                        earliest_decision_date=a,expost_macro_basis='FRED current vintage; explanation only')
            record.update({f'ret_{asset}':float(v) for asset,v in cum.items()})
            parts.append(record)
            if name=='D21':
                q=dict(event_id=event_id,pre_date=m.dates[i-1],start=a,end=b,pre_quadrant=x.quadrant.iloc[i-1])
                for j,k0 in enumerate((*old.ASSETS,'fees')):q[f'pnl_{k0}']=pnl[j]
                for code in inputs.FACTORS:
                    q[code+'_pre_visible']=x[code].iloc[i-1]
                    q[code+'_inside_expost']=explain[code].iloc[k]-explain[code].iloc[i-1]
                    q[code+'_recover21_expost']=(explain[code].iloc[k+21]-explain[code].iloc[k]) if k+21<len(w) else np.nan
                for shift in list(range(21))+[21,28,42,63]:
                    if k+shift<=end:
                        traces.append(dict(event_id=event_id,sessions_after_end=shift,date=m.dates[k+shift],
                                           recovery_total=nav[k+shift]/nav[k]-1.,
                                           **{code:x[code].iloc[k+shift] for code in inputs.FACTORS}))
                states.append(q)
    return pd.DataFrame(parts),pd.DataFrame(states),pd.DataFrame(traces),labels


def engine_cap():
    from tools.market.all_weather_v21.engine import CAPITAL
    return CAPITAL


def conditional(m,w,shade,x):
    rf=pd.DataFrame(np.c_[m.returns,m.cash_returns],columns=old.ASSETS)
    n=len(w)
    portfolio=np.r_[np.full(m.start-1,np.nan),engine_cap(),shade.nav]
    es=np.full(n,np.nan)
    dd=np.full(n,np.nan)
    pr=np.r_[np.nan,portfolio[1:]/portfolio[:-1]-1]
    sync=np.log1p(rf[list(old.ASSETS[:-1])]).rolling(21).sum().lt(0).sum(axis=1).to_numpy()
    for t in range(m.start,n-21):
        path=portfolio[t:t+22]
        dd[t]=np.max(1.-path/np.maximum.accumulate(path))
        es[t]=-np.sort(pr[t+1:t+22])[:2].mean()
    rows=[]; protect=[]; quads=[]
    for j in (5,21,63):
        fwd=np.expm1(w.shift(-j)-w)
        for group,flag in [('实际利率上升',x[f'real{j}'].gt(0)),('通胀代理上升',x[f'breakeven{j}'].gt(0)),
                           ('美元走强',x[f'usd{j}'].gt(0)),('实际利率与美元同升',x[f'real{j}'].gt(0)&x[f'usd{j}'].gt(0)),
                           *[(q,x.quadrant.eq(q)) for q in ('Q1','Q2','Q3','Q4','ZERO','UNKNOWN')]]:
            take=(flag & fwd.SPY.notna() & (x.index>=m.start)).to_numpy()
            if not take.any():continue
            ids=np.flatnonzero(take)
            distinct=[]
            for v in ids:
                if not distinct or v-distinct[-1]>=j: distinct.append(v)
            for a in old.ASSETS:
                y=fwd.loc[take,a]
                rows.append(dict(signal=group,days=j,asset=a,n=len(y),nonoverlap_n=len(distinct),
                                 mean=y.mean(),median=y.median(),nonoverlap_mean=fwd[a].iloc[distinct].mean()))
                lose=take&fwd.SPY.lt(0.).to_numpy()
                protect.append(dict(signal=group,days=j,asset=a,stock_down_n=int(lose.sum()),
                                    conditional=fwd.loc[lose,a].mean(),positive=fwd.loc[lose,a].gt(0.).mean()))
            if j==21 and group.startswith(('Q','ZERO','UNKNOWN')):
                quads.append(dict(quadrant=group,n=len(ids),nonoverlap_n=len(distinct),
                                  D21_future=x.loc[take,'label21'].mean(),
                                  all5_future_rate=np.mean(sync[ids+21]==5),
                                  mean_forward_drawdown=np.nanmean(dd[ids]),mean_forward_es95=np.nanmean(es[ids]),
                                  **{a:fwd.loc[take,a].mean() for a in old.ASSETS}))
    return pd.DataFrame(rows),pd.DataFrame(protect),pd.DataFrame(quads)


def logit(x,y,z):
    mu=x.mean(axis=0)
    sd=x.std(axis=0)
    keep=sd>1e-12
    x=(x[:,keep]-mu[keep])/sd[keep]
    z=(z[:,keep]-mu[keep])/sd[keep]
    x=np.c_[np.ones(len(x)),x];z=np.c_[np.ones(len(z)),z]
    b=np.zeros(x.shape[1])
    r=np.eye(len(b));r[0,0]=0.
    prob=lambda q:1./(1.+np.exp(-np.clip(q,-35.,35.)))
    for k in range(35):
        p=prob(x@b)
        h=x.T@((p*(1.-p))[:,None]*x)+r
        step=np.linalg.solve(h,x.T@(p-y)+r@b)
        b-=step
        if np.max(np.abs(step))<1e-8:return prob(z@b),prob(x@b),b,k+1
    raise ArithmeticError('Fixed model did not converge')


def predictions(m,x,n,extra,omit_2022=False):
    valid=x[PRICE+MACRO].notna().all(axis=1)&x[f'label{n}'].notna()&(x.index>=m.start)
    idx=np.flatnonzero(valid)
    y=x[f'label{n}'].to_numpy()
    dates=np.array(m.dates)
    years=np.array([d[:4] for d in dates])
    pieces=[];coeff=[];eligibility=[]
    for year in sorted(set(years[m.start:])):
        a=int(np.flatnonzero(years==year)[0])
        training=idx[idx+n<a]
        if omit_2022:
            spans_2022=(dates[training]<='2022-12-31')&(dates[training+n]>='2022-01-01')
            training=training[~spans_2022]
        test=idx[years[idx]==year]
        # Both calendar and data-count minimum. 252*5 is a reference; permit official holidays/brief publication gaps only.
        five_years=bool(len(training) and pd.Timestamp(str(dates[a]))>=pd.Timestamp(str(dates[training[0]]))+pd.DateOffset(years=5))
        usable=five_years and len(training)>=1200 and len(test)>0 and len(np.unique(y[training]))==2
        eligibility.append(dict(info_delay=extra,horizon=n,year=year,train_n=len(training),test_n=len(test),
                                five_calendar_years=five_years,usable=usable,omit_2022=omit_2022,
                                first_train=dates[training[0]] if len(training) else ''))
        if not usable:continue
        assert max(training)+n<a
        for model,columns in MODELS.items():
            if model=='N':
                p=np.repeat(y[training].mean(),len(test));p0=np.repeat(y[training].mean(),len(training));b=np.array([p[0]]);it=0
            else:
                xx=x[columns].to_numpy()
                p,p0,b,it=logit(xx[training],y[training],xx[test])
            cutoff=np.quantile(p0,.80)
            pieces.extend(dict(info_delay=extra,horizon=n,fold=year,case=model,t=i,date=dates[i],actual=y[i],p=v,
                               alert=bool(v>=cutoff),train_threshold=cutoff,train_end=dates[training[-1]],
                               latest_matured_train_label=dates[max(training)+n],earliest_full_return_session=dates[i+1])
                          for i,v in zip(test,p,strict=True))
            coeff.append(dict(info_delay=extra,horizon=n,fold=year,case=model,iterations=it,ntrain=len(training),
                              first_train=dates[training[0]],coef=json.dumps(b.tolist())))
    return pd.DataFrame(pieces),pd.DataFrame(coeff),pd.DataFrame(eligibility)


def model_scores(ds):
    q=ds.sort_values('p',ascending=False)
    p=q.p.clip(1e-10,1.-1e-10).to_numpy()
    y=q.actual.to_numpy()
    if not len(y):return {}
    brier=np.mean((p-y)**2)
    loss=-np.mean(y*np.log(p)+(1.-y)*np.log1p(-p))
    pos=int(sum(y));neg=len(y)-pos
    agg=q.groupby('p',sort=False).actual.agg(['sum','size'])
    tp=agg['sum'].cumsum().to_numpy()
    fp=(agg['size']-agg['sum']).cumsum().to_numpy()
    ap=np.sum(np.diff(np.r_[0,tp])*tp/np.maximum(tp+fp,1))/pos if pos else np.nan
    auc=np.trapezoid(np.r_[0.,tp/pos],np.r_[0.,fp/neg]) if pos and neg else np.nan
    return dict(n=len(y),base_rate=np.mean(y),brier=brier,logloss=loss,pr_auc=ap,roc_auc=auc,
                calibration_bias=np.mean(p-y),actual_alert_rate=ds.alert.mean())


def alerts(pred,library):
    eligible=[]
    t_by_date=pred.drop_duplicates('date').set_index('date').t
    available=set(t_by_date.index)
    q=library[library.definition.eq('D21')&(~library.right_truncated)]
    positions=set(pred.t)
    dmap={v:k for k,v in t_by_date.items()}
    n=len(t_by_date)
    for row in q.itertuples():
        if row.start not in available or row.end not in available:continue
        t,e=t_by_date.loc[row.start],t_by_date.loc[row.end]
        a=[p for p in range(t-21,t) if p in positions]
        follow=[p for p in range(e+1,e+22) if p in positions]
        if len(a)>=16 and len(follow)>=16:eligible.append((row.event_id,t,e,a,follow,row.both_rebound21))
    rows=[]
    for key,g in pred.groupby('case'):
        u=g.set_index('t')
        ranking=u.sort_values(['p'],ascending=False,kind='stable')
        outcome=[]
        points=set(ranking.head(int(np.floor(n*.2))).index)
        for event,ts,end,earlier,follow,rebounded in eligible:
            left=sorted(points.intersection(earlier))
            outcome.append(dict(case=key,event_id=event,hit=bool(left),lead=ts-left[0] if left else None,
                                pre_probability=u.loc[earlier,'p'].mean(),recovery_probability=u.loc[follow,'p'].mean(),
                                start=dmap[ts],end=dmap[end],both_rebounded21=rebounded))
        fastest={}
        for _,t,_,a,_,_ in eligible:
            for j in a:fastest.setdefault(j,[]).append(t)
        required=int(np.ceil(len(eligible)*.5))
        caught=set()
        stop=None
        for i,t in enumerate(ranking.index,1):
            caught.update(fastest.get(t,[]))
            if len(caught)>=required and required>0:
                stop=i;break
        alarm_flag=u.index.isin(points)
        negatives=u.actual.eq(0)
        lead=[d['lead'] for d in outcome if d['hit']]
        rows.append(dict(case=key,evaluation='fixed retrospective alert frequency',risk_support=len(eligible),
                         recovery_support=sum(d['both_rebounded21'] for d in outcome),
                         recovery_coverage=len(eligible),years=len({d['start'][:4] for d in outcome}),
                         target_alert_rate=.2,event_recall=len(lead)/len(eligible) if eligible else np.nan,
                         median_lead=np.median(lead) if lead else np.nan,
                         false_positive_rate=float((alarm_flag&negatives).sum()/negatives.sum()),
                         fixed_50pct_event_recall_alert_rate=stop/n if stop else np.nan,
                         fixed_50pct_event_recall_false_positive=(
                            ranking.head(stop).actual.eq(0).sum()/negatives.sum() if stop else np.nan)))
        yield rows[-1],outcome


def influence(pred,library):
    rows=[]
    for (delay,h),g in pred.groupby(['info_delay','horizon']):
        p=g.pivot(index=['date','t','actual'],columns='case',values='p').reset_index()
        for case in ('M','PM','P+real21','P+breakeven21','P+usd21'):
            gain=(p.P-p.actual)**2-(p[case]-p.actual)**2
            definitions={'全部':np.zeros(len(p),dtype=bool)}
            definitions|={yy:p.date.str.startswith(yy).to_numpy() for yy in p.date.str[:4].unique()}
            for v in library[library.definition.eq('D21')].itertuples():
                q=p.date.between(v.start,v.end).to_numpy()
                if q.any():definitions[v.event_id]=q
            masks={k:f for k,f in definitions.items() if f.any()}
            for key,flag in definitions.items():
                reduction=float(gain[~flag].mean())
                values0=p[~flag]
                p0=np.square(values0.P-values0.actual).mean()
                rows.append(dict(case=case,delay=delay,horizon=h,excluded=key,removed=len(p[flag]),
                                 day_gain=float(gain[flag].sum()),brier_rel_gain=reduction/p0,remaining=len(values0)))
            if case=='PM' and len(p)>126:
                for block in (21,63,126):
                    rng=np.random.default_rng(s.SEED+block)
                    k=len(p)
                    count=int(np.ceil(k/block))
                    ix=rng.integers(0,k,size=(2000,count))
                    lens=np.full(count,block);lens[-1]=k-block*(count-1)
                    trace=np.r_[0.,np.cumsum(np.tile(gain,2))]
                    d=(trace[ix+lens]-trace[ix]).sum(axis=1)/k
                    bounds=np.quantile(d,[.025,.975])
                    rows.append(dict(case=case,delay=delay,horizon=h,excluded='bootstrap',block=block,
                                     effective_blocks=k//block,draws=2000,lo=bounds[0],hi=bounds[1],positive=np.mean(d>0)))
    return pd.DataFrame(rows)


def exposures(m,shade,x):
    a=pd.DataFrame(np.c_[m.returns,m.cash_returns],columns=old.ASSETS)
    f=pd.DataFrame({'real_bp':100*x.DFII10.diff(),
                    'breakeven_bp':100*x.T10YIE.diff(),
                    'usd_log_pct':100*np.log(x.DTWEXBGS).diff()})
    total=[];details=[]
    stock=shade.set_index('t')[[f'w_{k}' for k in old.ASSETS[:-1]]]
    for length in (126,252,504):
        for t in m.month_ends:
            begin=max(1,t-length+1)
            if t<m.start:continue
            v=f.iloc[begin:t+1]
            use=v.notna().all(axis=1).to_numpy()
            n=int(use.sum())
            if n<length*.8:continue
            d=v[use].to_numpy()
            yy=a.iloc[begin:t+1].loc[v.index[use]].to_numpy()
            sd=d.std(axis=0)
            if np.min(sd)<1e-10:continue
            z=np.c_[np.ones(n),(d-d.mean(axis=0))/sd]
            b=np.linalg.lstsq(z,yy,rcond=None)[0]
            residuals=yy-z@b
            vc=np.cov(d,rowvar=False)*252
            e=np.cov(residuals,rowvar=False)*252
            stocks=stock.loc[t].to_numpy()
            w=old.cash_weight(stocks)
            betas=b[1:]/sd[:,None]
            beta=betas@w
            risks=beta*(vc@beta)
            resid=w@e@w
            total.append(dict(date=m.dates[t],period=length,observations=n,
                              factor_real=risks[0],factor_inflation=risks[1],factor_usd=risks[2],
                              total_factor=sum(risks),residual=resid,total_variance=sum(risks)+resid,
                              standardized_condition=np.linalg.cond(z),real_usd_corr=np.corrcoef(d.T)[0,2]))
            U=np.linalg.pinv(z.T@z)
            for j in range(7):
                error=residuals[:,j] if j<6 else residuals@w
                q=betas[:,j] if j<6 else beta
                g=z*error[:,None]
                meat=g.T@g
                for lag in range(1,6):
                    t0=g[lag:].T@g[:-lag]
                    meat+=(1.-lag/6.)*(t0+t0.T)
                se=np.sqrt(np.maximum(0.,np.diag(U@meat@U)))[1:]/sd
                details.extend(dict(date=m.dates[t],period=length,tracked_asset=(*old.ASSETS,'组合')[j],
                                    factor=code,beta=q[i],lo=q[i]-1.96*se[i],hi=q[i]+1.96*se[i],
                                    observations=n,ex_ante_for_next_session=True) for i,code in enumerate(f))
    t=pd.DataFrame(total)
    d=pd.DataFrame(details)
    if not d.empty:
        summary=d.groupby(['period','tracked_asset','factor']).beta.agg(
          ['size','median','std',('positive_fraction',lambda a: (a>0).mean())]).reset_index()
    else:
        summary=pd.DataFrame(columns=['period','tracked_asset','factor','size','median','std','positive_fraction'])
    return d,t,summary


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    m,base,guard,manifest,shade=s.frozen()
    p=dict(research=inputs.IDENTITY,protocol=s.VERSION,baseline=f'{old.BASE}@1.2.0',
        model='Newton solution fixed L2 C=1, unpenalized intercept; train-only normalization',
        feature_groups=MODELS,threshold='training 80th percentile; diagnostic fixed top20% OOS frequency, fixed50% event recall',
        labels=[5,21,63],primary=21,asset_window=[5,21,63],max_input_staleness_calendar_days=15,
        holdout='history reused; 5 civil years and >=1200 complete labeled sessions; purge every train label ending on/after first test date',
        macro_visibility='ALFRED first print next strictly later XNYS; >30d backfills explanatory only; 0/+1 sessions',
        horizons='start=next full XNYS; no macro portfolio rule in this Stage',
        bootstrap=dict(draws=2000,seed=s.SEED,blocks=[21,63,126]),
        recovery_definition='full follow-up with both SPY and TLT positive over next 21 sessions',
        gate=dict(relative_brier_improvement=.02,nonworse_logloss=True,two_historical_segments=True,
                  positive_after_remove2022=True,positive_after_remove_largest_event=True,
                  risk_events=8,recovery_events=8,event_years=3,improved_recall_or_lead=True))
    write_json(OUT/'macro_prediction_protocol.json',p)
    panel,current=inputs.run(m)
    runs=[];features=[];coef=[];audit=[];table=[];no22=[]
    for extra,d in panel.items():
        x,w=distances(m,d,shade)
        if extra==0:
            lib,attr,return_paths,labels=event_library(m,w,shade,x,current)
            returns,protection,quadrants=conditional(m,w,shade,x)
            factor,fcov,stability=exposures(m,shade,x)
        for n in (5,21,63):
            predictions_out,b,c=predictions(m,x,n,extra)
            if len(predictions_out):runs.append(predictions_out)
            if len(b):coef.append(b)
            audit.append(c)
        check,_,c=predictions(m,x,21,extra,omit_2022=True)
        if len(check):no22.append(check)
        audit.append(c)
        features.append(x.assign(info_delay=extra).merge(labels,on='date'))
    all_preds=pd.concat(runs,ignore_index=True) if runs else pd.DataFrame()
    model_support=[]; event_rows=[]; inf=pd.DataFrame()
    if len(all_preds):
        for (e,n,case),d in all_preds.groupby(['info_delay','horizon','case']):
            sub={'全期':d,'去2022':d.loc[~d.date.str.startswith('2022')],
                 '早段':d.loc[d.date.le('2015-12-31')],
                 '中段':d.loc[d.date.between('2016-01-01','2020-12-31')],
                 '后段':d.loc[d.date.ge('2021-01-01')]}
            for label,g in sub.items():
                if len(g):table.append(dict(info_delay=e,horizon=n,case=case,window=label,**model_scores(g)))
        for e,d in all_preds.query('horizon==21').groupby('info_delay'):
            for a,b in alerts(d,lib):
                model_support.append(a|dict(info_delay=e))
                event_rows.extend(row|dict(info_delay=e) for row in b)
        inf=influence(all_preds,lib)
    tall=pd.DataFrame(table)
    removed=[]
    for f in no22:
        for k,z in f.groupby('case'):
            removed.append(dict(case=k,info_delay=z.info_delay.iloc[0],horizon=21,
                                start=z.date.min(),end=z.date.max(),**model_scores(z)))
    without_2022=pd.DataFrame(removed)
    support=pd.DataFrame(model_support)
    verdict=dict(macro=inputs.IDENTITY,status='BLOCKED',why='No joint eligible train/prediction coverage')
    if len(tall) and len(tall.query("info_delay==0 and horizon==21 and window=='全期'")):
        primary=tall.query("info_delay==0 and horizon==21").set_index(['case','window'])
        model,price=primary.loc['PM','全期'],primary.loc['P','全期']
        years=[t for t in ('早段','中段','后段') if ('PM',t) in primary.index and primary.loc['PM',t].n>=126]
        improvement=1-model.brier/price.brier
        eventset=inf[(inf.case=='PM')&(inf.delay==0)&(inf.horizon==21)&inf.excluded.str.startswith('D21-')]
        top=eventset.sort_values('day_gain',ascending=False).head(1)
        positive_removed=bool(len(top) and top.iloc[0].brier_rel_gain>0.)
        sharp=support.query("info_delay==0").set_index('case')
        report=sharp.loc['PM']
        enough=(len(years)>=2 and report.risk_support>=8 and report.recovery_support>=8 and report.years>=3)
        erosion=without_2022.query('info_delay==0').set_index('case') if len(without_2022) else without_2022
        good_without_2022='PM' in erosion.index and erosion.loc['PM','brier']<erosion.loc['P','brier']
        evidence=(improvement>=.02 and model.logloss<=price.logloss and
                  sum(primary.loc['PM',a].brier<primary.loc['P',a].brier for a in years)>=2 and positive_removed and
                  good_without_2022 and
                  (report.event_recall>sharp.loc['P'].event_recall or report.median_lead>sharp.loc['P'].median_lead))
        res=inf.query("case=='PM' and delay==0 and horizon==21 and excluded=='bootstrap' and block==63")
        verdict=dict(macro=inputs.IDENTITY,status='INSUFFICIENT' if not enough else 'REJECTED' if not evidence else
                     'PROVISIONAL' if res.empty or res.iloc[0].lo<=0 else 'HISTORICALLY-SUPPORTED',
                     brier_rel_improvement=float(improvement),model_brier=float(model.brier),price_brier=float(price.brier),
                     model_logloss=float(model.logloss),price_logloss=float(price.logloss),n=int(model.n),
                     sufficient_history_segments=len(years),complete_risk_events=int(report.risk_support),
                     complete_recovery_events=int(report.recovery_support),event_years=int(report.years),
                     best_event_removed_positive=positive_removed,train_2022_removed_positive=bool(good_without_2022))
    tables={
        'stock_bond_joint_drawdown_events':lib,'macro_event_attribution':attr,'macro_recovery_paths':return_paths,
        'macro_regime_daily':pd.concat(features,ignore_index=True),'real_yield_usd_quadrants':quadrants,
        'conditional_asset_returns':returns,'conditional_hedge_performance':protection,
        'macro_factor_exposure':factor,'macro_factor_covariance_risk':fcov,'macro_factor_stability':stability,
        'macro_prediction_walkforward':all_preds,'macro_training_coverage':pd.concat(audit,ignore_index=True),
        'macro_incremental_information':tall,'macro_factor_ablation':tall.loc[tall.case.str.startswith('P+')] if len(tall) else tall,
        'macro_model_coefficients':pd.concat(coef,ignore_index=True) if coef else pd.DataFrame(),
        'macro_event_support':support,'macro_warning_events':pd.DataFrame(event_rows),'macro_period_influence':inf,
        'macro_retrained_without_2022':without_2022,
    }
    for k,t in tables.items():
        t.to_csv(OUT/(k+'.csv'),index=False,encoding='utf-8-sig',float_format='%.13g')
    write_json(OUT/'verdicts.json',verdict)
    print('Macro',verdict,flush=True)


if __name__=='__main__':
    run()
