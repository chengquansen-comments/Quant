"""LOOP-007. Four ranking rules on the same point-in-time portfolio set."""
from collections import Counter

import numpy as np
import pandas as pd

from tools.market import all_weather_awrr_skip_support as frozen
from tools.market import all_weather_awrr_tactical as previous
from tools.market.all_weather_dest1_analysis import PERIODS, STRESS, slices
from tools.market.all_weather_rr2b import COLLAPSE, SLEEVES
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_rr2c_joint import expected_returns
from tools.market.all_weather_rr2c_oracle import grid
from tools.market.all_weather_stage1r import js, sha, years
from tools.market.all_weather_v21 import engine, metrics, pipe_a


OUT=frozen.OUT.parent/'007'
PLAN='4d7e2992dae88dc53e23196509cc62a4f9599d72'
RULES=('SR','SO','CVAR','CDAR')
VERSIONS={'B':'S95-RB40@1.0.0',**{k:f'RR007-{k}@1.0.0' for k in RULES}}
TOL=2e-9
TAIL=11


def read_inputs():
    assert sha(OUT.parent/'007_plan.md')=='5c02f1e72256c42f4c22904fe19c9760bd6572c56f2c0b77a6d0187c0502981f'
    assert pd.read_csv(OUT/'versions.csv').set_index('route').version.to_dict()==VERSIONS
    hashes={}
    def read(name):
        p=frozen.verified(name)
        hashes[name]=sha(p)
        return pd.read_csv(p,float_precision='round_trip')
    m,guard,b,cov,limits=frozen.load_inputs()
    base='fixed-scale/paths/S95-RB40'
    history=(read(base+'-targets.csv'),read(base+'.csv.gz'),read(base+'-orders.csv.gz'))
    prime=read('paths/RB40-targets.csv').set_index('date')
    schedule=read('fixed-scale/scale_audit.csv').query('route=="S95-RB40" and tradable').set_index('date')
    anchors=read('comparison.csv').query('window=="全期" and route in ["A0","SPY"]').set_index(['route','bps','mode'])
    forecasts=read('joint_forecasts.csv').pivot(index='date',columns='sleeve',values='shrunk')
    marks=[t for t in b if t+1<len(m.dates)]
    assert len(marks)==222 and marks[0]==m.start-1 and len(m.dates)-m.start==4654
    assert [m.dates[t] for t in marks]==list(schedule.index)
    assert schedule.disposition.value_counts().to_dict()=={'SCALED':188,'FALLBACK_ORIGINAL':34}
    for t in marks:
        day=m.dates[t]
        factor=schedule.at[day,'actual_pre_guard_capital']
        assert abs(factor-b[t].sum())<1e-12
        raw=prime.loc[day,list(SLEEVES[:-1])].to_numpy(dtype=float,copy=True)
        raw[4]*=2 if guard[t] else 1
        np.testing.assert_allclose(b[t],frozen.dr.x1.expand(raw,[.5,.5])*factor,rtol=0,atol=2e-12)
    js(OUT/'inputs.json',dict(plan=PLAN,source=frozen.FROZEN,source_manifest=frozen.MANIFEST_SHA,
       versions=VERSIONS,sha256=hashes,annualization=252,lookback=210,tail_count=TAIL,months=len(marks),
       clock='XNYS monthly close to regular next open; original daily DBC guard and BIL reserve'))
    return m,guard,{t:b[t] for t in marks},cov,limits,history,forecasts,anchors


def score(panel,t,protected,base,cov,limit,recipes):
    """The candidate generator has no future-return or preselected rank argument."""
    data=panel[:t+1]
    sleeve=data @ COLLAPSE
    collapsed=COLLAPSE.T@cov@COLLAPSE
    capital=np.r_[base[0]+base[5],base[1:5],1.-base.sum()]
    recipe=np.vstack((capital,recipes))
    pre=recipe @ COLLAPSE.T
    post=pre.copy()
    if protected:
        post[:,-1]+=.5*post[:,4]
        post[:,4]*=.5
    # Only the shrunk estimate is used. Other RR-2C views have no role in ranking.
    anchor=np.r_[post[0,0]+post[0,5],post[0,1:5],post[0,6]]
    mu=expected_returns(sleeve,t,collapsed,anchor,np.zeros(5))['shrunk']
    component=post*(post@cov)
    denominator=component[:,:6].sum(axis=1)
    stock=np.divide(component[:,0]+component[:,5],denominator,
                    out=np.full(len(post),np.inf),where=denominator>0.)
    vol=np.sqrt(component.sum(axis=1))
    permitted=(stock<=limit+TOL)&(vol>=.9*vol[0]-TOL)&(vol<=vol[0]+TOL)
    ids=np.flatnonzero(permitted)
    assert ids.size and ids[0]==0
    weights=post[ids]
    r=data[-210:]@weights.T
    excess=r-data[-210:,-1,None]
    downside=np.sqrt(252*np.mean(np.minimum(0.,excess)**2,axis=0))
    wealth=np.cumprod(1.+r,axis=0)
    peaks=np.maximum.accumulate(np.maximum(wealth,1.),axis=0)
    drawdowns=1.-wealth/peaks
    cvar=-np.partition(r,TAIL-1,axis=0)[:TAIL].mean(axis=0)
    cdar=np.partition(drawdowns,-TAIL,axis=0)[-TAIL:].mean(axis=0)
    forecast=weights[:,:6] @ np.r_[mu,mu[0]]
    sharpe=forecast/vol[ids]
    sortino=np.divide(forecast,downside,out=np.zeros_like(forecast),where=downside>0.)
    assert np.isfinite([forecast,sharpe,sortino,downside,cvar,cdar]).all()
    valid=dict(B=ids==0, SR=np.ones(len(ids),bool),SO=downside>0.,
               CVAR=cvar<=cvar[0]+TOL,CDAR=cdar<=cdar[0]+TOL)
    pick={}
    for k,mask in valid.items():
        if not mask.any():raise ValueError(f'No valid weights at {t} for {k}')
        pick[k]=int(np.argmax(np.where(mask,sortino if k=='SO' else sharpe,-np.inf)))
    records=[]
    for k,j in pick.items():
        start=ids[j]
        mask=valid[k]
        records.append(dict(route=k,version=VERSIONS[k],grid_id=int(start-1),pre_guard=pre[start],
            final=post[start],common_grid=len(ids)-1,eligible_including_B=int(mask.sum()),
            excluded=int((~mask).sum()),only_B=bool(mask.sum()==1 and mask[0]),
            sr_rejected=not mask[pick['SR']],changed_vs_sr=not np.allclose(post[start],post[ids[pick['SR']]],atol=1e-12,rtol=0),
            stock_rc=stock[start],stock_limit=limit,volatility=vol[start],base_vol=vol[0],expected_excess=forecast[j],
            sr=sharpe[j],so=sortino[j],downside=downside[j],cvar=cvar[j],cdar=cdar[j],
            cvar_limit=cvar[0],cdar_limit=cdar[0],drawdown=drawdowns[:,j],scenario=r[:,j]))
    return records,mu,ids


def build(m,guard,parent,covs,limits,forecast_archive):
    recipes=grid()
    assert recipes.shape==(1743,6) and np.unique(recipes,axis=0).shape==(1743,6)
    assert (recipes>=0).all() and np.max(abs(recipes.sum(axis=1)-1))<1e-12
    caps=np.c_[recipes[:,0],recipes[:,1:3].sum(axis=1),recipes[:,3:5]]
    assert np.all(caps<=frozen.dr.ROUTE_CAPS+TOL)
    panel=np.c_[m.returns,m.cash_returns]
    books={k:{} for k in VERSIONS}
    records,forecasts,tails,checks=[],[],[],[]
    for t,base in parent.items():
        day=m.dates[t]
        cov=pipe_a.estimate(panel,t)*252
        np.testing.assert_allclose(cov,covs[t],atol=1e-13,rtol=0)
        rows,mu,ids=score(panel,t,guard[t],base,cov,limits[t],recipes)
        ref=forecast_archive.loc[day,list(SLEEVES[:-1])].to_numpy()
        np.testing.assert_allclose(mu,ref,atol=1e-12,rtol=0)
        forecasts.append(dict(date=day,history=t,prior_only=t<756,max_abs_error=max(abs(mu-ref)),**dict(zip(SLEEVES,mu))))
        short=panel[:t+1]
        sub_cov=pipe_a.estimate(short,t)*252
        test,test_mu,test_ids=score(short,t,guard[t],base,sub_cov,limits[t],recipes)
        assert np.array_equal(ids,test_ids) and np.array_equal(mu,test_mu)
        assert all(a['grid_id']==b['grid_id'] and np.array_equal(a['final'],b['final']) for a,b in zip(rows,test,strict=True))
        checks.append(dict(date=day,grid=len(ids)-1,prefix_identical=True))
        for row in rows:
            version=row['route']
            pre=row.pop('pre_guard')
            post=row.pop('final')
            books[version][t]=pre[:6]
            dd=row.pop('drawdown')
            scenario=row.pop('scenario')
            episodes=np.cumsum(dd<=1e-14)
            # Every underwater run starts after a new peak. Window-start episodes are censored.
            for kind,loss in [('CVAR',-scenario),('CDAR',dd)]:
                ix=np.argsort(-loss,kind='stable')[:TAIL]
                assert abs(row[kind.lower()]-loss[ix].mean())<1e-12
                counts=Counter(episodes[ix])
                row[kind+'_max_same_episode']=max(counts.values())
                row[kind+'_unique_episodes']=len(counts)
                for j in ix:
                    tails.append(dict(decision=day,route=version,measure=kind,
                                      historical_day=m.dates[t-209+j],loss=loss[j],episode_in_window=episodes[j]))
            records.append(dict(date=day,execute=m.dates[t+1],guard=guard[t],**row,
                **{prefix+'_'+a:x for prefix,w in [('pre',pre),('post',post)] for a,x in zip(frozen.FULL,w,strict=True)}))
    counts=[q['grid'] for q in checks]
    assert (min(counts),np.median(counts),max(counts))==(29,169,307)
    assert sum(not row['prior_only'] for row in forecasts)==198
    save(OUT/'forecast_check.csv',pd.DataFrame(forecasts))
    save(OUT/'prefix_grid.csv',pd.DataFrame(checks))
    save(OUT/'tail_days.csv.gz',pd.DataFrame(tails))
    monthly=pd.DataFrame(records)
    save(OUT/'monthly.csv',monthly)
    return books,monthly


def execute(m,guard,books,history):
    bank={}
    checks=[]
    baseline=[]
    for k,book in books.items():
        packets=None
        for b,mode in previous.COSTS:
            f,o,p,error=frozen.dr.x1.replay(m,k,book,guard,b,mode,packets=packets)
            if (b,mode)==(10,'regular'):packets=p
            if k=='B':
                baseline.append(previous.reconcile('B',b,mode,f,o,{'B':history}))
            np.testing.assert_allclose(o.fee,o.notional*b/10000.,atol=1e-8,rtol=0)
            assert len(f)==4654 and error<1e-7 and f.cash.min()>=0.
            bank[k,b,mode]=(f,o)
            checks.append(dict(route=k,bps=b,mode=mode,max_money_error=error,orders=len(o),
                               fee_residual=f.cost.sum()-o.fee.sum(),min_cash=f.cash.min()))
    save(OUT/'baseline_checks.csv',pd.DataFrame(baseline))
    save(OUT/'ledger_checks.csv',pd.DataFrame(checks))
    for i,name in enumerate(('daily','orders')):
        save(OUT/(name+'.csv.gz'),pd.concat([v[i].assign(route=k,bps=b,mode=mode)
             for (k,b,mode),v in bank.items()],ignore_index=True))
    return bank


def main():
    m,guard,b,cov,limits,history,forecasts,anchors=read_inputs()
    books,monthly=build(m,guard,b,cov,limits,forecasts)
    bank=execute(m,guard,books,history)
    from tools.market.all_weather_awrr_risk_grid_results import analyze
    analyze(m,bank,monthly,anchors)


if __name__=='__main__':
    main()
