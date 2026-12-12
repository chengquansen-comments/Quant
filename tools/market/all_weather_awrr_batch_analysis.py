"""AW-RR 010–015 paired performance and one-step-ahead diagnostics."""
import numpy as np
import pandas as pd

from tools.market.all_weather_awrr_batch import (
    OUT,PRIMARY,SHORT,COSTS,MODES,SECTORS,engine,save,js,
)
from tools.market.all_weather_dest1_analysis import PERIODS,STRESS,slices
from tools.market.all_weather_stage1r import years
from tools.market.all_weather_v21 import metrics


def decomposition(f):
    nav=f.nav.to_numpy()
    previous=np.r_[engine.CAPITAL,nav[:-1]]
    legs=f[['stock_pnl','other_pnl','reserve_pnl']].to_numpy()/previous[:,None]
    gross=legs.sum(axis=1)
    cost=f.cost.to_numpy()/previous
    np.testing.assert_allclose(gross-cost,metrics.returns(f),atol=4e-12,rtol=0)
    coef=np.divide(np.log1p(gross),gross,out=np.ones_like(gross),where=gross!=0.)
    result=np.c_[legs*coef[:,None],np.log(nav/(nav+f.cost.to_numpy()))]
    np.testing.assert_allclose(result.sum(axis=1),np.log1p(metrics.returns(f)),atol=4e-12,rtol=0)
    return result


def gap_budget(bank,dates,windows):
    parts,requirements=[],[]
    for fee in (10,20):
        b=bank['B',fee,'regular']
        spy=bank['SPY',fee,'regular']
        diff=decomposition(spy)-decomposition(b)
        rb,rs=metrics.returns(b),metrics.returns(spy)
        for key in ('全期',*PERIODS):
            use=windows[key][0]
            span=years(dates[use])
            v=diff[use].sum(axis=0)/span
            gap=np.sum(np.log1p(rs[use])-np.log1p(rb[use]))/span
            assert abs(v.sum()-gap)<1e-10
            parts.append(dict(bps=fee,window=key,annual_log_spy_minus_B=gap,stock=v[0],defense=v[1],bill=v[2],
                         fees=v[3],fee_usd_gap=spy.cost.to_numpy()[use].sum()-b.cost.to_numpy()[use].sum(),
                         residual=v.sum()-gap))
            for name,dose in [('10%',.1),('20%',.2),('30%',.3),('previous_close_stock',None)]:
                exposure=np.r_[0.,b.stock.to_numpy()[:-1]] if dose is None else np.full(len(rb),dose)
                lo,hi=0.,.1
                for _ in range(60):
                    daily=(lo+hi)/2.
                    if np.log1p(rb[use]+daily*exposure[use]).sum()<np.log1p(rs[use]).sum():lo=daily
                    else:hi=daily
                annual=np.expm1(np.log1p(hi)*use.sum()/span)
                requirements.append(dict(bps=fee,window=key,dose=name,average_capital=exposure[use].mean(),
                    daily_extra=hi,annual_geometric_extra=annual,
                    target_residual=metrics.cagr(rb[use]+hi*exposure[use],span)-metrics.cagr(rs[use],span)))
    save(OUT/'010_gap_attribution.csv',pd.DataFrame(parts))
    save(OUT/'010_required_premium.csv',pd.DataFrame(requirements))


def forecast(data,bank,rf):
    b=metrics.returns(bank['B',10,'regular'])
    excess=np.log1p(b)-np.log1p(rf)
    series=pd.read_csv(OUT/'credit_signal.csv')
    rows=[]
    marks=list(data.book)
    for i,t in enumerate(marks):
        start=t+1-data.start
        end=marks[i+1]+1-data.start if i+1<len(marks) else len(b)
        assert data.dates[t]==series.date.iloc[i] and start<end
        sample=series.iloc[i]
        rows.append(dict(signal=sample.date,mature=data.dates[data.start+end-1],score=sample.score,
             excess_63=excess[start-63:start].sum() if start>=63 else np.nan,
             future_excess=excess[start:end].sum(),pressure=sample.score>=2,
             **{k:sample[k]<0 for k in ('RSP_SPY','HYG_LQD','LQD_IEF')}))
    frame=pd.DataFrame(rows)
    tests=[]
    for key in ('pressure','RSP_SPY','HYG_LQD','LQD_IEF'):
        low=frame.loc[~frame[key],'future_excess']
        high=frame.loc[frame[key],'future_excess']
        tests.append(dict(test=key,low_months=len(low),high_months=len(high),low_mean=low.mean(),
                         high_mean=high.mean(),mean_difference=low.mean()-high.mean()))
    valid=frame.dropna(subset=['excess_63']).copy()
    predictions=[]
    for i in range(60,len(valid)):
        train=valid.iloc[:i]
        point=valid.iloc[i]
        assert train.mature.max()<=point.signal
        out=dict(signal=point.signal,mature=point.mature,train_end=train.mature.max(),train_count=i,actual=point.future_excess)
        for label,features in [('base',['excess_63']),('augmented',['excess_63','score'])]:
            x=np.c_[np.ones(i),train[features].to_numpy(float)]
            beta=np.linalg.lstsq(x,train.future_excess.to_numpy(),rcond=None)[0]
            out[label]=np.r_[1.,point[features].to_numpy(float)]@beta
        predictions.append(out)
    wf=pd.DataFrame(predictions)
    mse={k:float(((wf[k]-wf.actual)**2).mean()) for k in ('base','augmented')}
    verdict=dict(low_minus_high=tests[0]['mean_difference'],expanding_months=len(wf),mse=mse,
         relative_error_reduction=1.-mse['augmented']/mse['base'],
         passed=tests[0]['mean_difference']>0 and mse['augmented']<mse['base'])
    save(OUT/'012_labels.csv',frame)
    save(OUT/'012_signs.csv',pd.DataFrame(tests))
    save(OUT/'012_expanding.csv',wf)
    js(OUT/'012_forecast.json',verdict)
    return verdict


def performance(data,bank):
    v=pd.read_csv(OUT/'versions.csv').set_index('route')
    rows=[]
    ret={}
    for (k,b,mode),f in bank.items():
        start=data.short if k in SHORT else data.start
        cash=data.closes[start:,-1]/data.closes[start-1:-1,-1]-1.
        r=metrics.returns(f)
        ret[k,b,mode]=r
        days=years(f.date)
        market=data.closes[start:,0]/data.closes[start-1:-1,0]-1.
        info=metrics.risk_metrics(r,cash,days)
        rows.append(dict(route=k,version=v.at[k,'version'],scope=v.at[k,'scope'],bps=b,mode=mode,
             first=f.date.iloc[0],last=f.date.iloc[-1],sessions=len(f),**info,
             stock_mean=f.stock.mean(),stock_max=f.stock.max(),bill_mean=f.w_BIL.mean(),
             stock_euler_mean=f.stock_euler.mean() if 'stock_euler' in f else np.nan,
             stock_beta=np.cov(r,market,ddof=1)[0,1]/market.var(ddof=1),
             fees=f.cost.sum(),turnover=f.turnover.iloc[1:].sum()/days,
             industry_mean=f.sector_sum.mean() if 'sector_sum' in f else np.nan,
             largest_industry=f.largest_sector.max() if 'largest_sector' in f else np.nan))
    tab=pd.DataFrame(rows)
    for index,row in tab.query('scope=="full"').iterrows():
        same=tab[tab.bps.eq(row.bps)&tab['mode'].eq(row['mode'])].set_index('route')
        cap=same.loc['A0','daily_es95']*1.05
        spy=same.loc['SPY','cagr']
        tab.loc[index,'es_limit']=cap
        tab.loc[index,'spy_gap']=spy-row.cagr
        tests=dict(beat_spy=row.cagr>spy,dd_ok=row.max_drawdown<=.157748,
                   es_ok=row.daily_es95<=cap,calmar_ok=row.calmar>=.7207)
        for col,value in tests.items():tab.loc[index,col]=bool(value)
        tab.loc[index,'numeric_pass']=all(tests.values())
    save(OUT/'comparison.csv',tab)
    return tab.set_index(['route','bps','mode']),ret


def paired(data,bank,table,ret,rf,dates,windows):
    refs={'STYLE':['EQUAL'],'CREDIT':[],'TREND':['PASSIVE'],'BLEND':['GLOBAL','TREND'],
          'JOINT':['NO-STYLE','NO-CREDIT','NO-TREND','NO-GLOBAL']}
    pairs,periods,leaves,ablation=[],[],[],[]
    aligned={}
    for (k,b,mode),r in ret.items():
        if k in ('B','A0','SPY','SHORT-B','SHORT-CASH'):continue
        primary='SHORT-B' if k=='MF' else 'B'
        references=[primary,'SHORT-CASH'] if k=='MF' else [primary,*refs.get(k,[])]
        f=bank[k,b,mode]
        span=years(f.date)
        for ref in references:
            baseline=bank[ref,b,mode]
            z=ret[ref,b,mode]
            eq=metrics.same_risk(r,z,rf[-len(r):],span)
            a,c=table.loc[k,b,mode],table.loc[ref,b,mode]
            excess=np.log1p(r)-np.log1p(z)
            row=dict(route=k,bps=b,mode=mode,reference=ref,cagr_delta=a.cagr-c.cagr,
                   dd_improvement=c.max_drawdown-a.max_drawdown,es_improvement=c.daily_es95-a.daily_es95,
                   fee_delta=a.fees-c.fees,turnover_delta=a.turnover-c.turnover,
                   stock_delta=a.stock_mean-c.stock_mean,beta_delta=a.stock_beta-c.stock_beta,
                   bill_delta=a.bill_mean-c.bill_mean,correlation=np.corrcoef(r,z)[0,1],
                   annual_net_log=excess.sum()/span,**eq)
            pairs.append(row)
            if ref.startswith('NO-') or ref=='B' and k in PRIMARY:
                diff=(decomposition(f)-decomposition(baseline)).sum(axis=0)/span
                assert abs(diff.sum()-row['annual_net_log'])<1e-10
                ablation.append(dict(**row,stocks_log=diff[0],other_risk_log=diff[1],bill_log=diff[2],fees_log=diff[3]))
            if k in PRIMARY and ref=='B' and (b,mode)==(10,'regular'):
                aligned[k]=(rf+eq['equal_risk_scale']*(r-rf),rf+eq['equal_risk_reference_scale']*(z-rf))
            if k=='MF' or mode!='regular' or b not in (10,20):continue
            groups={'year':{},'stress':{}}
            for name,(mask,_) in windows.items():
                if name=='全期':continue
                group='period' if name in PERIODS else 'stress' if name in STRESS else 'year'
                value=excess[mask].sum()
                if group!='period':groups[group][name]=value
                periods.append(dict(route=k,bps=b,reference=ref,group=group,window=name,obs=mask.sum(),
                   log_delta=value,route_return=np.prod(1.+r[mask])-1,reference_return=np.prod(1.+z[mask])-1))
            for group,parts in groups.items():
                peak=max(parts,key=parts.get)
                amount=max(0.,parts[peak])
                leaves.append(dict(route=k,reference=ref,bps=b,group=group,removed=peak if amount else '',
                                   contribution=amount,remaining=excess.sum()-amount))
    frames=[]
    for name,rows in [('paired',pairs),('periods',periods),('leaveouts',leaves),('015_attribution',ablation)]:
        frame=pd.DataFrame(rows)
        save(OUT/(name+'.csv'),frame)
        frames.append(frame)
    return *frames[:3],aligned


def bootstrap(aligned,span):
    n=len(aligned['JOINT'][0])
    output=[]
    for block in (63,21,126):
        sizes=np.minimum(block,n-np.arange(0,n,block))
        starts=np.random.default_rng(1015).integers(0,n,(10000,len(sizes)))
        def resample(r):
            cum=np.r_[0.,np.cumsum(np.tile(np.log1p(r),2))]
            return np.expm1((cum[starts+sizes]-cum[starts]).sum(axis=1)/span)
        for k in PRIMARY:
            r,z=aligned[k]
            assert abs(r.std()-z.std())<1e-10
            dist=resample(r)-resample(z)
            lo,hi,famlo,famhi=np.quantile(dist,[.025,.975,.025/6,1.-.025/6])
            output.append(dict(route=k,block=block,draws=10000,seed=1015,delta=metrics.cagr(r,span)-metrics.cagr(z,span),
                           low=lo,high=hi,adjusted_low=famlo,adjusted_high=famhi,positive_share=(dist>0).mean()))
    result=pd.DataFrame(output)
    save(OUT/'bootstrap.csv',result)
    return result[result.block==63].set_index('route')


def analyze(data,bank):
    dates,windows=slices(data)
    rf=data.closes[data.start:,-1]/data.closes[data.start-1:-1,-1]-1.
    gap_budget(bank,dates,windows)
    prediction=forecast(data,bank,rf)
    table,ret=performance(data,bank)
    pairs,periods,leave,aligned=paired(data,bank,table,ret,rf,dates,windows)
    stats=bootstrap(aligned,years(dates))
    outcomes={}
    for key in PRIMARY:
        q=pairs[pairs.route.eq(key)].set_index(['reference','bps','mode'])
        r=q.loc['B',10,'regular']
        parts=periods.query('route==@key and reference=="B" and bps==10 and group=="period"')
        removed=leave.query('route==@key and reference=="B" and bps==10')
        assert len(parts)==3 and len(removed)==2
        tests=dict(raw=r.cagr_delta>0,equal=r.equal_risk_delta_cagr>0,cost20=q.loc['B',20,'regular'].cagr_delta>0,
            delays=all(q.loc['B',10,mode].cagr_delta>0 for mode in MODES[1:]),
            periods=(parts.log_delta>0).sum()>=2,leaveouts=(removed.remaining>0).all(),
            adjusted_lower=stats.at[key,'adjusted_low']>0)
        if key=='STYLE':tests['half_point']=r.equal_risk_delta_cagr>=.005
        for ref in {'STYLE':['EQUAL'],'TREND':['PASSIVE'],'BLEND':['GLOBAL','TREND']}.get(key,[]):
            tests['beat_'+ref]=q.loc[ref,10,'regular'].cagr_delta>0
        outcomes[key]=dict(gates=tests,status='DIRECTION_SUPPORTED' if all(tests.values()) else
                   'FAIL' if min(r.cagr_delta,r.equal_risk_delta_cagr)<=0 else 'EXPLORATORY')
    terminal={str(b):{name:bool(table.loc[('JOINT',b,'regular'),name]) for name in
              ('beat_spy','dd_ok','es_ok','calmar_ok','numeric_pass')} for b in (10,20)}
    js(OUT/'result.json',dict(stages={'010':'MEASURED','011':outcomes['STYLE']['status'],
         '012':dict(account=outcomes['CREDIT']['status'],prediction=prediction['passed']),
         '013':outcomes['TREND']['status'],'014':{k:outcomes[k]['status'] for k in ('GLOBAL','BLEND')},
         '015':terminal},comparisons=outcomes,MF='SHORT_HISTORY_DIAGNOSTIC_ONLY',independent='PENDING_NO_SEALED_NEW_DATA',
         sealed_observations=0,matured_months=0,main_candidate=None,next_task=None,promotion='NO_PROMOTION'))
