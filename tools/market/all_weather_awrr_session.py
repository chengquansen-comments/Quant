"""AW-RR-LOOP-006. Select from closed-session information before loading labels."""
from collections import Counter

import numpy as np
import pandas as pd

from tools.market import all_weather_awrr_last_route as last
from tools.market import all_weather_awrr_switch_space as prior
from tools.market.all_weather_awrr_skip_support import FULL, load_inputs
from tools.market.all_weather_dest1_analysis import PERIODS, STRESS, slices
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import js, sha, years
from tools.market.all_weather_v21 import engine, metrics


OUT=prior.OUT.parent/'006'
PLAN='4a1aa0895a8f1d1ea6c7eeeb8549ecc5c2280af5'
INPUTS={
    '006_plan.md':'2cb18e4686ccece52346c45515bd810dcd21c53e73413690f309856f089531c0',
    '006/versions.csv':'f057bc945826458299be65cefbaa94eb3f6d641f4e1a08cd1200b4142e0a5d51',
    '004/decisions.csv':'7b140de291a906bb68651d4b35dace9bab576fd72e86def4eb933bcde2e59d5e',
    '004/observations.csv':'d8a4864642dcbe203ce58e4f02c909d58b3ccccfd5efe9bdf880c8c91f08f34e',
}
NEW=('SESSION','TOTAL')
VERSIONS={k:f'RR006-{k}@1.0.0' for k in NEW}
VERSIONS.update({k:prior.VERSIONS[k] for k in 'BMT'})


def select(opening,close,targets,previous,t):
    # Use the current post-protection capital weights, including the bill sleeve.
    paths=[k for k in 'BMT' if k in targets[t] and k in targets[previous]]
    intra=np.log(close[previous+1:t+1]/opening[previous+1:t+1]).sum(axis=0)
    night=np.log(opening[previous+1:t+1]/close[previous:t]).sum(axis=0)
    error=np.max(abs(intra+night-np.log(close[t]/close[previous])))
    assert error<1e-12
    spreads=np.stack([targets[t][k]-targets[t]['B'] for k in paths])
    scores=spreads @ np.column_stack((intra-night,intra+night))
    assert (scores[0]==0.).all()
    return paths,scores,intra,night,error


def signals(m,books):
    marks=list(books)
    opening=np.c_[m.opens,m.bill_open]
    closing=np.c_[m.closes,m.bill_close]
    panel=pd.read_csv(prior.OUT/'eligibility.csv',float_precision='round_trip')
    targets={}
    for t,(date,rows) in zip(marks,panel.groupby('date'),strict=True):
        assert m.dates[t]==date
        targets[t]={r.path:np.array([getattr(r,k) for k in FULL]) for r in rows.itertuples() if r.eligible}
        assert list(targets[t])==list(books[t])
    decisions=[dict(t=marks[0],date=m.dates[marks[0]],execute=m.dates[m.start],
                    eligible=''.join(books[marks[0]]),common='',SESSION='B',TOTAL='B',scored=False)]
    prices=[]
    for u,t in zip(marks,marks[1:]):
        group,scores,intra,night,error=select(opening,closing,targets,u,t)
        truncated=select(opening[:t+1],closing[:t+1],{u:targets[u],t:targets[t]},u,t)
        assert truncated[0]==group and np.array_equal(truncated[1],scores)
        intent=dict(t=t,previous_close=m.dates[u],date=m.dates[t],execute=m.dates[t+1],
                    eligible=''.join(books[t]),common=''.join(group),scored=len(group)>1,
                    identity_error=error,prefix_identical=True)
        for j,route in enumerate(NEW):
            chosen=group[int(scores[:,j].argmax())]
            intent[route]=chosen
            intent[route+'_distance']=np.abs(targets[t][chosen]-targets[t]['B']).sum()
            for i,k in enumerate(group):
                intent[route+'_'+k]=scores[i,j]
        decisions.append(intent)
        for i,asset in enumerate(FULL):
            prices.append(dict(start=m.dates[u],close=m.dates[t],asset=asset,days=t-u,intraday=intra[i],
                       overnight=night[i],close_to_close=np.log(closing[t,i]/closing[u,i])))
    choices=pd.DataFrame(decisions)
    previous=pd.read_csv(last.OUT/'decisions.csv')
    assert choices.date.tolist()==previous.signal.tolist()
    choices['LAST']=previous.selected
    scored=choices[choices.scored]
    assert Counter(choices.common[1:])=={'B':24,'BMT':132,'BT':57,'BM':8}
    assert Counter(scored.SESSION)=={'B':84,'M':39,'T':74}
    assert (scored.SESSION!=scored.LAST).sum()==124 and (scored.SESSION!=scored.TOTAL).sum()==114
    distance=scored.loc[scored.SESSION!='B','SESSION_distance'].mean()
    assert round(distance*100,2)==27.36
    starts=choices.scored & (~choices.scored.shift(fill_value=False) | choices.SESSION.ne(choices.SESSION.shift()))
    assert Counter(choices.loc[starts,'SESSION'])=={'B':51,'M':24,'T':44}
    choices['event_start']=starts
    choices['segment']=np.select([choices.date<='2015-12-31',choices.date<='2020-12-31'],['early','middle'],'late')
    assert scored.SESSION.nunique()==3
    assert choices[choices.scored].groupby('segment').SESSION.nunique().eq(3).all()
    save(OUT/'price_components.csv',pd.DataFrame(prices))
    save(OUT/'choices.csv',choices.drop(columns='t'))
    return choices


def account_values(m,guard,books,choices):
    d,windows=slices(m)
    span=years(d)
    rf=m.cash_returns[m.start:]
    archived=pd.read_csv(prior.OUT/'daily.csv.gz',float_precision='round_trip')
    reference=pd.read_csv(prior.OUT/'comparison.csv').set_index(['route','bps'])
    prior_edge=pd.read_csv(prior.OUT/'contrasts.csv').set_index('bps')
    ledgers,orders,summary,rows,contrasts=[],[],[],[],[]
    for cost in (10,20):
        values={}
        net={}
        gross={}
        for key,version in VERSIONS.items():
            selected=choices[key].tolist() if key in NEW else [key if key in options else 'B' for options in books.values()]
            targets={t:books[t][k] for t,k in zip(books,selected,strict=True)}
            f,o,_,err=prior.x1.replay(m,key,targets,guard,cost)
            assert err<1e-7 and len(f)==4654 and o.execution_date.is_unique
            np.testing.assert_allclose(o.fee,o.notional*cost/1e4,atol=1e-8,rtol=0)
            if key in NEW:
                ledgers.append(f.assign(version=version,bps=cost))
                orders.append(o.assign(version=version,bps=cost))
            else:
                old=archived[(archived.bps==cost)&(archived.route==key)]
                assert old.date.tolist()==f.date.tolist()
                np.testing.assert_allclose(old[['nav','cost','cash']],f[['nav','cost','cash']],rtol=0,atol=2e-7)
            r=metrics.returns(f)
            stats=metrics.risk_metrics(r,rf,span)
            net[key]=np.log1p(r)
            gross[key]=net[key]+np.log1p(f.cost.to_numpy()/f.nav.to_numpy())
            values[key]=stats
            summary.append(dict(route=key,version=version,bps=cost,**stats,
                         switches=sum(a!=b for a,b in zip(selected,selected[1:])),
                         annual_turnover=f.turnover.iloc[1:].sum()/span,fees_usd=f.cost.sum(),
                         stock=(f.w_SPY+f.w_QQQ).mean(),BIL=f.w_BIL.mean(),max_money_error=err))
        best=max(('TOTAL','B','M','T'),key=lambda k:values[k]['cagr'])
        diff=net['SESSION']-net[best]
        holdings=gross['SESSION']-gross[best]
        x=values['SESSION']
        spy=prior_edge.loc[cost,'spy_cagr']
        cap=reference.loc[('B',cost),'es95_limit']
        contrasts.append(dict(bps=cost,reference=best,cagr_edge=x['cagr']-values[best]['cagr'],
            spy_gap=spy-x['cagr'],gap_closed_vs_B=(x['cagr']-values['B']['cagr'])/(spy-values['B']['cagr']),
            annual_holdings_log=holdings.sum()/span,annual_fee_log=(diff-holdings).sum()/span,
            annual_net_log=diff.sum()/span,es_limit=cap,es_ok=x['daily_es95']<=cap,dd_ok=x['max_drawdown']<=.157748))
        for label,(take,kind) in windows.items():
            if label=='全期':continue
            rows.append(dict(bps=cost,reference=best,window=label,sessions=take.sum(),
                category='segment' if label in PERIODS else 'stress' if label in STRESS else kind,
                log_edge=diff[take].sum(),surviving_log_edge=diff[~take].sum()))
    save(OUT/'daily.csv.gz',pd.concat(ledgers,ignore_index=True))
    save(OUT/'orders.csv.gz',pd.concat(orders,ignore_index=True))
    save(OUT/'comparison.csv',pd.DataFrame(summary))
    pairs=pd.DataFrame(contrasts)
    save(OUT/'contrasts.csv',pairs)
    periods=pd.DataFrame(rows)
    save(OUT/'periods.csv',periods)
    primary=periods[periods.bps==10]
    largest=primary.loc[primary.groupby('category').log_edge.idxmax()]
    removed=largest[largest.category.isin(['calendar_year','stress'])]
    assert len(removed)==2
    tests=dict(gain_10bp=pairs.iloc[0].cagr_edge>=.003,positive_20bp=pairs.iloc[1].cagr_edge>0,
               drawdown=pairs.dd_ok.all(),tail=pairs.es_ok.all(),
               segments=(primary[primary.category=='segment'].log_edge>0).sum()>=2,
               leaveouts=(removed.surviving_log_edge>0).all())
    return dict(status='SUPPORTED' if all(tests.values()) else 'FAIL',gates=tests,
                excluded=removed.to_dict(orient='records'))


def prediction(m,choices):
    # No label table is read until every score, selection and account trade has been fixed.
    labels=pd.read_csv(last.OUT/'observations.csv',float_precision='round_trip')
    expected=dict(zip(choices.date,[*choices.date.tolist()[1:],m.dates[-1]],strict=True))
    assert labels.signal.map(expected).eq(labels.mature_at).all()
    assert labels.first_open.eq(labels.signal.map(dict(zip(choices.date,choices.execute,strict=True)))).all()
    assert (labels.mature_at>labels.signal).all() and len(labels)==590
    panel=choices.iloc[1:].reset_index(drop=True).copy()
    panel['mature_at']=panel.date.map(expected)
    values=labels.pivot(index='signal',columns='path',values='log_return').loc[panel.date,list('BMT')].to_numpy()
    for k in NEW:
        panel[k+'_label']=values[np.arange(len(panel)),panel[k].map({'B':0,'M':1,'T':2})]
    save(OUT/'evaluation_clock.csv',panel[['date','execute','mature_at','common','scored','SESSION','TOTAL',
                                       'SESSION_label','TOTAL_label']])
    n=len(panel)
    starts=np.random.default_rng(6006).integers(0,n,(10000,(n+5)//6))
    draw=((starts[:,:,None]+np.arange(6))%n).reshape(10000,-1)[:,:n]
    idx=np.vstack([np.arange(n),draw])
    active=panel.scored.to_numpy()
    counts=active[idx].sum(axis=1)
    assert counts[0]==197 and counts.min()>0
    a,b=panel.SESSION_label.to_numpy(),panel.TOTAL_label.to_numpy()
    edge=np.where(active,a-b,0.)[idx].sum(axis=1)/counts
    neutral=np.zeros(len(idx))
    groups=[]
    for category in ('BMT','BT','BM'):
        take=panel.common.eq(category).to_numpy()
        weight=take[idx].sum(axis=1)
        reference=np.zeros(len(idx))
        group_values=values[take][:,['BMT'.index(k) for k in category]]
        assert np.isfinite(group_values).all()
        for k in category:
            using=panel.SESSION.eq(k).to_numpy() & take
            aggregate=np.where(take,values[:,'BMT'.index(k)],0.)[idx].sum(axis=1)
            reference+=using[idx].sum(axis=1)*aggregate/np.maximum(weight,1)
        neutral+=np.where(take,a,0.)[idx].sum(axis=1)-reference
        for key,score in [('SESSION',a),('TOTAL',b)]:
            selected=panel.loc[take,key]
            groups.append(dict(group=category,rule=key,months=take.sum(),**{k:int(selected.eq(k).sum()) for k in 'BMT'},
                       hit_rate=(score[take]==group_values.max(axis=1)).mean(),overlap_004=selected.eq(panel.loc[take,'LAST']).mean(),
                       mean_label=score[take].mean(),session_minus_total=(a[take]-b[take]).mean(),
                       session_minus_neutral=a[take].mean()-reference[0]/take.sum()))
    neutral/=counts
    save(OUT/'prediction_groups.csv',pd.DataFrame(groups))
    low,high=np.quantile(edge[1:],[.025,.975])
    status='FAIL' if min(edge[0],neutral[0])<=0 else ('SUPPORTED' if low>0 else 'INSUFFICIENT')
    return dict(status=status,scored_months=197,session_minus_total=edge[0],session_minus_neutral=neutral[0],
                main_interval=[low,high],neutral_interval=np.quantile(neutral[1:],[.025,.975]).tolist(),
                seed=6006,block_length=6,draws=10000)


def main():
    for file,digest in INPUTS.items():
        assert sha(OUT.parent/file)==digest,file
    m,guard,_,cov,limits=load_inputs()
    books=last.audited_inputs(m,guard,cov,limits)
    choices=signals(m,books)
    js(OUT/'checks.json',dict(plan=PLAN,inputs=INPUTS,prior_003=last.INPUTS,
        decisions=len(choices),prefix_checks=int(choices.prefix_identical.eq(True).sum()),
        max_identity_error=choices.identity_error.max(),frozen_choices_sha=sha(OUT/'choices.csv')))
    account=account_values(m,guard,books,choices)
    forecast=prediction(m,choices)
    accepted=account['status']==forecast['status']=='SUPPORTED'
    js(OUT/'result.json',dict(version=VERSIONS['SESSION'],prediction=forecast,account=account,
          disposition='DEVELOPMENT_ONLY' if accepted else 'STOP',promoted=False,sample='seen'))


if __name__=='__main__':
    main()
