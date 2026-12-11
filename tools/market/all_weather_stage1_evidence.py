"""Stage 1A/1B evidence, matched comparisons, falsification and verdicts."""

import json
from pathlib import Path
import numpy as np
import pandas as pd
import exchange_calendars as xc

from tools.market import all_weather_stage1 as s
from tools.market import all_weather_stage0 as old
from tools.market import all_weather_technical_signals as archive
from tools.market.all_weather_v21 import engine,metrics


def events(mask,index,gap=10):
    points=np.flatnonzero(mask)
    if not len(points):return []
    groups=np.split(points,np.flatnonzero(np.diff(points)>gap+1)+1)
    return [(g[0],g[-1],index[g[0]],index[g[-1]],len(g)) for g in groups]


def paired_state(r,ref,cash,years):
    common,a,b=metrics.match_scales(r,ref,cash)
    x,y=cash+a*(r-cash),cash+b*(ref-cash)
    return x,y,dict(equal_cagr=metrics.cagr(x,years),ref_equal_cagr=metrics.cagr(y,years),
        equal_delta=metrics.cagr(x,years)-metrics.cagr(y,years),k=a,k_ref=b,
        matched_vol=common*np.sqrt(252),residual_bp=abs(x.std(ddof=1)-y.std(ddof=1))*np.sqrt(252)*10000)


def boot(x,y,n=63,draws=2000):
    rng=np.random.default_rng(s.SEED+n)
    length=len(x)
    def totals(z,idx,lens):
        z=np.r_[0.,np.cumsum(np.tile(np.log1p(z),2))]
        return (z[idx+lens]-z[idx]).sum(axis=1)
    size=int(np.ceil(length/n))
    start=rng.integers(0,length,size=(draws,size))
    lens=np.full(size,n);lens[-1]=length-n*(size-1)
    delta=np.expm1(totals(x,start,lens)*252/length)-np.expm1(totals(y,start,lens)*252/length)
    p=np.quantile(delta,[.025,.975])
    return dict(block=n,draws=draws,effective_blocks=length//n,lo=p[0],hi=p[1],positive=np.mean(delta>0))


def r1hedge(m,g):
    close=np.c_[m.closes,m.bill_close]
    daily=np.c_[m.returns,m.cash_returns]
    names=np.array(['TLT','GLD','DBC'])
    ids=np.array([1,3,4])
    rows=[]
    for t in m.month_ends:
        backward=daily[t-62:t+1]
        downs=backward[:,0]<0
        cond=backward[downs][:,ids].mean(axis=0) if downs.sum()>=15 else np.full(3,np.nan)
        cash=close[t,5]/close[t-63,5]
        rel=(close[t,ids]/close[t-63,ids])/cash-1.
        for name,elig,score in [('H1',np.isfinite(cond),cond),('H2',rel>0,rel),
                                ('H3',np.isfinite(cond)&(rel>0),cond),
                                ('H4',np.isfinite(cond)&(rel<0)&(cond<0),-cond)]:
            winner=''
            if name!='H4':
                elig=elig.copy();elig[2]&=not g[t,4]
                if elig.any():winner=names[np.argmax(np.where(elig,score,-np.inf))]
            else:
                winner='BIL' if elig.all() else ''
            for i,a in enumerate(names):
                row=dict(case=name,date=m.dates[t],asset=a,signal=('UNKNOWN' if name!='H2' and downs.sum()<15 else
                         'TRUE' if (elig[i] if name!='H4' else elig.all()) else 'FALSE'),
                         stock_down_count=downs.sum(),conditional=cond[i],excess_bil=rel[i],receiver=winner,
                         dbc_filtered=bool(a=='DBC' and g[t,4]) )
                for n in (21,63):
                    if t+n<len(m.dates):
                        fut=daily[t+1:t+1+n]
                        w=fut[:,0]<0
                        row[f'fwd{n}_excess']=close[t+n,ids[i]]/close[t,ids[i]]/(close[t+n,5]/close[t,5])-1.
                        row[f'fwd{n}_stockdown']=fut[w,ids[i]].mean() if w.any() else np.nan
                    else:
                        row[f'fwd{n}_excess']=row[f'fwd{n}_stockdown']=np.nan
                rows.append(row)
    return pd.DataFrame(rows)


def retrospective(m,frames,extra_events):
    comp=[]; common=[]; comparisons=[]; intervals=[]; inf=[]
    shadow=frames[s.BASE,10,0]
    rf=m.cash_returns[m.start:]
    dates=shadow.date
    dr={k:metrics.returns(v) for k,v in frames.items()}
    r=pd.DataFrame(m.returns[:,[0,1]])
    j=np.log1p(r).rolling(21).sum().lt(0).all(axis=1).iloc[m.start:].to_numpy()
    separated=events(j,list(dates))
    risk_events={f'{a}~{b}': (i,k) for i,k,a,b,_ in separated}
    bench=dr['SPY',10,0]
    scored={**s.W,'风险匹配可用段':(m.dates[m.start+252+21],old.END)}
    for k,f in frames.items():
        case,cost,delay=k
        for name,(a,b) in scored.items():
            use=dates.between(a,b).to_numpy()
            if use.sum()<4:continue
            ret=dr[k][use]
            cash=rf[use]
            years=((pd.Timestamp(dates[use].iloc[-1])-pd.Timestamp(dates[use].iloc[0])).days+1)/365.2425
            v=metrics.risk_metrics(ret,cash,years)
            index=dates[use].str[:7]
            monthly=pd.Series(1.+ret,index=index).groupby(level=0).prod()-1.
            spy_month=pd.Series(1.+dr['SPY',cost,0][use],index=index).groupby(level=0).prod()-1.
            up=monthly[spy_month.gt(0)]
            down=monthly[spy_month.lt(0)]
            v.update(up_capture=float(np.expm1(np.log1p(up).mean())/np.expm1(np.log1p(spy_month[up.index]).mean())),
                     down_capture=float(np.expm1(np.log1p(down).mean())/np.expm1(np.log1p(spy_month[down.index]).mean())),
                     downside_vol=float(np.sqrt(np.mean(np.minimum(ret-cash,0.)**2)*252)),
                     turnover=f.loc[use,'turnover'].sum()/years,total_cost=f.loc[use,'cost'].sum())
            eq=paired_state(ret,dr[s.BASE,cost,0][use],cash,years)[2]
            mean={f'avg_{a}':f.loc[use,f'w_{a}'].mean() for a in old.ASSETS}
            comp.append(dict(case=case,version=s.VERSION,bps=cost,delay=delay,window=name,
                        sessions=int(use.sum()),start=dates[use].iloc[0],end=dates[use].iloc[-1],**v,**eq,**mean))
            refs=['G50','G-MATCH'] if case.startswith(('R1-GOLD','G-NEAR')) else [s.BASE,'S-CASH'] if case.startswith(('R2','S-NEAR')) else []
            for ref in refs:
                # Delayed comparisons hold execution delays constant whenever the alternate is available.
                rk=(ref,cost,delay)
                x,y,result=paired_state(ret,dr.get(rk,dr[ref,cost,0])[use],cash,years)
                comparisons.append(dict(case=case,reference=ref,bps=cost,delay=delay,window=name,**result))
                if name=='全期' and delay==0:
                    for block in (21,63,126):
                        intervals.append(dict(case=case,reference=ref,bps=cost,**boot(x,y,block)))
        refs=['G50','G-MATCH'] if case=='R1-GOLD63' else [s.BASE,'S-CASH'] if case=='R2-SYNC' else []
        if delay==0 and cost in (10,20):
            for referee in refs:
                x,y,_=paired_state(dr[k],dr[referee,cost,0],rf,len(rf)/252.)
                d=np.log1p(x)-np.log1p(y)
                iyear=dates.str[:4].to_numpy()
                masks={a:iyear==a for a in sorted(set(iyear))}
                positions=np.arange(len(d))
                masks|={name:(positions>=a)&(positions<=b) for name,(a,b) in risk_events.items()}
                masks|={name:(positions>=a)&(positions<=b) for name,(a,b) in extra_events.get(case,{}).items()}
                for name,cut in masks.items():
                    inf.append(dict(case=case,reference=referee,bps=cost,excluded=name,
                        excluded_log_pp=d[cut].sum()*100,remaining_log_annual=d[~cut].mean()*252))
    for fee in s.FEES:
        r={k:v for (k,c,d),v in dr.items() if c==fee and d==0}
        common_ref=min(r,key=lambda k:r[k].std())
        rows=[]
        for k,v in r.items():
            x,y,z=paired_state(v,r[common_ref],rf,len(rf)/252.)
            rows.append(dict(case=k,bps=fee,floor_anchor=common_ref,**z))
        common+=rows
    return pd.DataFrame(comp),pd.DataFrame(comparisons),pd.DataFrame(intervals),pd.DataFrame(inf),pd.DataFrame(common)


def audit_cycles(frame,reference,orders,levels):
    filled=orders[(orders.case=='R2-SYNC')&(orders.bps==10)&(orders.delay==0)&orders.transaction]
    td={d:i for i,d in enumerate(frame.date)}
    signal_level={d:int(levels[t]) for d,t in zip(frame.date,frame.t,strict=True)}
    rows=[]; first=None; recover=None; last=0
    for order in filled.itertuples():
        level=signal_level.get(order.signal_date,0)
        here=td[order.execution_date]
        if last==0 and level>0:first=here;recover=None
        if level<last and recover is None:recover=here
        if level==0 and first is not None:
            start=first
            valley=int(reference.nav.iloc[first:here+1].idxmin())
            a=metrics.returns(frame)
            b=metrics.returns(reference)
            effect=lambda l,r:float(np.expm1(np.log1p(a[l:r]).sum())-np.expm1(np.log1p(b[l:r]).sum()))
            rows.append(dict(start=frame.date.iloc[start],trough=frame.date.iloc[valley],
                             first_recovery=frame.date.iloc[recover],complete=order.execution_date,
                             right_censored=False,to_trough_gain=effect(start,valley+1),
                             rebound_gain=effect(valley+1,here+1),net_increment=effect(start,here+1),
                             fee_delta=(frame.cost.iloc[start:here+1]-reference.cost.iloc[start:here+1]).sum()))
            first=None;recover=None
        last=level
    if first is not None:
        rows.append(dict(start=frame.date.iloc[first],right_censored=True))
    return pd.DataFrame(rows)


def gold_periods(m,cand,fixed,gamma,orders):
    target=gamma.loc[gamma.case.eq('R1-GOLD63')].copy()
    delta=target.nominal.diff().fillna(target.nominal)
    change=target.loc[delta.ne(0)].assign(direction=np.sign(delta[delta.ne(0)]).to_numpy())
    fills=orders[(orders.case=='R1-GOLD63')&(orders.bps==10)&(orders.delay==0)]
    change=change.merge(fills[['signal_date','execution_date','transaction','shares_delta_GLD','shares_delta_TLT']],
                       left_on='date',right_on='signal_date',how='left')
    positions={d:j for j,d in enumerate(cand.date)}
    rows=[];indices={}
    for i,row in enumerate(change.itertuples()):
        if row.execution_date not in positions:
            rows.append(dict(signal_date=row.date,transaction=False,right_censored=True))
            continue
        first=positions[row.execution_date]
        next_day=change.execution_date.iloc[i+1] if i+1<len(change) else None
        end=positions[next_day]-1 if next_day in positions else len(cand)-1
        if end<first:continue
        sl=slice(first,end+1)
        actual=bool(row.transaction and abs(row.shares_delta_TLT)+abs(row.shares_delta_GLD)>1e-8)
        key=f'GOLD-E{i+1:03}'
        if actual:indices[key]=(first,end)
        ar=metrics.returns(cand)[sl];br=metrics.returns(fixed)[sl]
        window=m.log_index[m.start+end]-m.log_index[m.start+first-1]
        block_nav=np.r_[1.,np.cumprod(1.+ar)]
        rows.append(dict(event=key,signal_date=row.date,first=row.execution_date,last=cand.date.iloc[end],
                         direction=row.direction,nominal=row.nominal,feasible=row.actual,transaction=actual,
                         right_censored=(next_day not in positions),asset_GLD_vs_TLT=np.expm1(window[3]-window[1]),
                         delta_return=np.prod(1.+ar)-np.prod(1.+br),annual_vol_ar=ar.std(ddof=1)*np.sqrt(252),
                         max_drawdown=float(np.max(1.-block_nav/np.maximum.accumulate(block_nav))),
                         fee_delta=(cand.cost.iloc[sl]-fixed.cost.iloc[sl]).sum()))
    return pd.DataFrame(rows),indices


def verdicts(comp,cross,boots,inf,orders,cycles,g):
    c=comp.query("delay==0").set_index(['case','bps','window'])
    x=cross.query("delay==0 and case=='R1-GOLD63'")
    table=x.set_index(['reference','bps','window'])
    raw=[c.loc['R1-GOLD63',bp,'全期'] for bp in (10,20)]
    base=[c.loc['G50',bp,'全期'] for bp in (10,20)]
    gold=g[g.case.eq('R1-GOLD63')].copy()
    gold['direction']=np.sign(gold.actual.diff().fillna(0))
    gold['direction']=np.sign(gold.nominal.diff().fillna(0)).where(gold.actual.diff().abs()>1e-10,0)
    fill=orders[(orders.case=='R1-GOLD63')&(orders.bps==10)&(orders.delay==0)&orders.transaction]
    gold=gold.merge(fill[['signal_date','execution_date','shares_delta_TLT','shares_delta_GLD']],left_on='date',right_on='signal_date',how='left')
    gold['nonzero_pair']=gold[['shares_delta_TLT','shares_delta_GLD']].fillna(0.).abs().sum(axis=1)>1e-8
    gold['date_year']=gold.date.str[:4]
    count=gold.loc[gold.nonzero_pair&gold.direction.ne(0)].groupby('direction').date_year.agg(events='size',years='nunique')
    sides=all(i in count.index and count.loc[i,'events']>=8 and count.loc[i,'years']>=3 for i in (-1.,1.))
    z=inf[(inf.case=='R1-GOLD63')&inf.excluded.ne('2022')]
    # Check specifically the largest favorable year and the largest favorable joint-state event.
    keep=z.groupby(['reference','bps',z.excluded.str.len().eq(4)])['excluded_log_pp'].idxmax()
    influence_ok=bool((z.loc[keep,'remaining_log_annual']>0).all())
    gpass=(sides and influence_ok and all(table.loc[r,b,'全期'].equal_delta>0 and
                    sum(table.loc[r,b,p].equal_delta>0 for p in ('早段','中段','后段'))>=2
                   for r in ('G50','G-MATCH') for b in (10,20))
           and all(table.loc[r,10,'全期'].equal_delta>=.0015 for r in ('G50','G-MATCH'))
           and all(q.max_drawdown<=r.max_drawdown+.005 and q.daily_es95<=1.05*r.daily_es95
                   for q,r in zip(raw,base,strict=True))
           and all(c.loc['R1-GOLD63',bp,w].max_drawdown<=c.loc['G50',bp,w].max_drawdown+.005
                   for bp in (10,20) for w in ('金融危机','疫情急跌')))
    size=cycles.loc[~cycles.right_censored,'start'] if len(cycles) else pd.Series(dtype=str)
    s_main,control=c.loc['R2-SYNC',10,'全期'],c.loc[s.BASE,10,'全期']
    spass=(len(size)>=8 and size.str[:4].nunique()>=3 and s_main.max_drawdown<=control.max_drawdown-.01 and
           s_main.daily_es95<=control.daily_es95*.95 and s_main.equal_delta>=0 and
           s_main.cagr>=control.cagr-.003 and s_main.up_capture>=control.up_capture-.03 and
           c.loc['R2-SYNC',20,'全期'].daily_es95<c.loc[s.BASE,20,'全期'].daily_es95)
    def state(case,ok,enough):
        if not enough:return 'INSUFFICIENT'
        if not ok:return 'REJECTED'
        return 'PROVISIONAL' if (boots.loc[(boots.case==case)&(boots.block==63),'lo']<=0).any() else 'HISTORICALLY-SUPPORTED'
    return {'R1-GOLD63':state('R1-GOLD63',gpass,sides),'R2-SYNC':state('R2-SYNC',spass,len(size)>=8 and size.str[:4].nunique()>=3),
            'R1-HEDGE63':'DIAGNOSTIC'},gold,count.reset_index()


def run():
    s.OUT.mkdir(parents=True,exist_ok=True)
    m,base,guard,src,shade=s.frozen()
    ids={k:f'{k}@1.2.0' for k in s.NAMES}
    ids['S0']=f'{old.BASE}@1.2.0'
    protocol=dict(version=s.VERSION,source_commit=s.SOURCE_SHA,panel_sha256=src['data_sha256'],ids=ids,fees=s.FEES,
                  thresholds=dict(gold=[0,.02,.04],gold_steps=[0,.025,.05],sync=[1.15,1.25,1.35],
                                  recovery=[1.05,3,5],protection=[1.,.95,.90]),
                  benchmark_cash_rule='only reduce positions; 8% forecast target using past252 days',
                  execution_delay='one XNYS open; frozen original target shares from signal close',
                  detector='63d stock correlation mean, historical 252d 75th percentile shifted; min126',
                  delay_cancellation='delay-only fixed-order sensitivity: preserves the frozen decision; no second signal selection while order is pending',
                  anchor='all history seen',bootstrap=dict(draws=2000,seed=s.SEED,blocks=[21,63,126]))
    archive.write_json(s.OUT/'protocol.json',protocol)
    s.states_test();s.prefix_tests(m,base,guard,shade);s.replay_tests(m,base,shade)
    variants,levels,gold,state,features=s.specs(m,base,guard,shade)
    clocks=s.market_statements(m)
    frame={};orders=[]
    for fee in s.FEES:
        b=s.spy.buy_hold(m,fee)
        b=b.assign(w_SPY=1.,w_TLT=0.,w_IEF=0.,w_GLD=0.,w_DBC=0.,w_BIL=0.)
        frame['SPY',fee,0]=b
        for case,spec in variants.items():
            for delay in (0,1):
                audit=True
                frame[case,fee,delay],o=s.replay(m,spec,fee,delay,audit)
                orders+=o
        print('Stage 1B fee',fee,flush=True)
    # Use the independent, unscaled realized path available by each rebalance as a risk forecast.
    for fee in s.FEES:
        for case in ('R1-GOLD63','R2-SYNC','G-MATCH','G50'):
            unscaled=frame[case,fee,0]
            v=s.series_from_frame(unscaled,m)
            prior_level=levels.get(case,np.zeros(len(m.dates),dtype='int8'))
            scale=s.scale_monthly(m,{t:min(1.,.08/(np.sqrt(252)*v[t])) for t in m.month_ends if np.isfinite(v[t])})
            # Preserve the economic target and DBC rules while applying risk dose at the independent monthly clock.
            gold_core=s.transfer_book(m,{t:leg_raw(m,t) for t in m.month_ends},guard,
                        gold.loc[gold.case.eq(case)].set_index('t').nominal.to_dict(),case)[0] if case.startswith(('G','R1')) else base
            spec=s.overlay(m,gold_core,prior_level,scale,case+'-RISK')
            frame[spec.case,fee,0],_=s.replay(m,spec,fee)
    orders=pd.DataFrame(orders)
    for key in ('signal','target'):
        orders[key+'_time_utc']=orders[key+'_date'].map(clocks)
    orders['actual_simulated_execution_utc']=orders.execution_date.map(
        lambda d:xc.get_calendar('XNYS').session_open(d).isoformat())
    earliest={a:b for a,b in zip(m.dates[:-1],m.dates[1:],strict=True)}
    orders['earliest_possible_open_utc']=orders.signal_date.map(earliest).map(
        {d:xc.get_calendar('XNYS').session_open(d).isoformat() for d in orders.execution_date.unique()})
    orders['observation_available_utc']=orders.signal_date.map(clocks)
    orders['original_publication_utc_proxy']=orders.observation_available_utc
    orders['dataset_version']=s.SOURCE_SHA
    cycle=audit_cycles(frame['R2-SYNC',10,0],frame[s.BASE,10,0],orders,levels['R2-SYNC'])
    intervals={}
    bydate={d:i for i,d in enumerate(shade.date)}
    for row in cycle[~cycle.right_censored].itertuples():
        intervals[f'GUARD-{row.start}']=(bydate[row.start],bydate[row.complete])
    gperiod,gold_indexes=gold_periods(m,frame['R1-GOLD63',10,0],frame['G50',10,0],gold,orders)
    comp,cross,boots,inf,rank=retrospective(m,frame,{'R2-SYNC':intervals,'R1-GOLD63':gold_indexes})
    verdict,gold_events,counts=verdicts(comp,cross,boots,inf,orders,cycle,gold)
    hd=r1hedge(m,guard)
    methods=[]
    for case,ref in [('R1-GOLD63','G-MATCH'),('R1-GOLD63','G-MATCH-WF'),('R2-SYNC','S-CASH'),
                     ('R2-SYNC','S-CASH-WF'),('R1-GOLD63-RISK','G50-RISK'),('R2-SYNC-RISK','S-RISK')]:
        for b in s.FEES:
            for w in ('全期','风险匹配可用段','早段','中段','后段'):
                p=comp[(comp.bps==b)&(comp.delay==0)&(comp.window==w)].set_index('case')
                if case in p.index and ref in p.index:
                    lhs,rhs=p.loc[case],p.loc[ref]
                    vals={f'actual_avg_residual_{k}':lhs[f'avg_{k}']-rhs[f'avg_{k}'] for k in old.ASSETS}
                    methods.append(dict(case=case,matched_reference=ref,bps=b,window=w,
                        actual_risk_residual=lhs.volatility-rhs.volatility,**vals))
    state['entry_status']=state.entry.map({1:'TRUE',0:'FALSE',-1:'UNKNOWN'})
    state['recovery_status']=state.recovery.map({1:'TRUE',0:'FALSE',-1:'UNKNOWN'})
    gold['observation_release_utc']=gold.date.map(clocks)
    results={'comparison':comp,'paired_comparison':cross,'bootstrap':boots,'period_influence':inf,
        'common_risk_rank':rank,'orders_fills':orders,'gold_signals':gold,'r1_gold_events':gold_events,
        'r1_gold_support':counts,'guard_state':state,'guard_features':features.reset_index(names='t'),
        'guard_cycles':cycle,'hedge_diagnostic':hd,'match_residuals':pd.DataFrame(methods),
        'r1_gold_event_attribution':gperiod}
    for key,df in results.items():
        df.to_csv(s.OUT/(key+'.csv.gz' if key in ('orders_fills','guard_state') else key+'.csv'),
                  index=False,encoding='utf-8-sig',float_format='%.13g')
    pd.DataFrame({'date':shade.date,**{f'{k}_{b}_{delay}':f.nav for (k,b,delay),f in frame.items()}}).to_csv(
        s.OUT/'all_daily_nav.csv.gz',index=False,float_format='%.14g')
    selected={k:f for k,f in frame.items() if k[0] in (s.BASE,'R1-GOLD63','R2-SYNC','G-MATCH','S-CASH','R1-GOLD63-RISK','R2-SYNC-RISK')}
    pd.concat([f.assign(case=k[0],bps=k[1],delay=k[2]) for k,f in selected.items()],ignore_index=True).to_csv(
        s.OUT/'key_daily_ledger.csv.gz',index=False,float_format='%.14g')
    archive.write_json(s.OUT/'verdicts.json',verdict)
    print(verdict,flush=True)


def leg_raw(m,t):
    from tools.market.all_weather_v21 import pipe_a
    c=pipe_a.estimate(m.returns,t)
    sign=np.sign(m.log_index[t-21]-m.log_index[t-210])
    return archive.frozen.cap_weights(archive.frozen.cap_weights(archive.frozen.risk_parity(c))*(1.+.4375*sign))


if __name__=='__main__':
    run()
