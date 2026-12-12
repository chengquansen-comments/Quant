"""RR-6 / 009. Staged vs fast recovery with a common independent parent account."""
from collections import Counter
from dataclasses import replace

import numpy as np
import pandas as pd

from tools.market import all_weather_awrr_skip_support as source
from tools.market import all_weather_awrr_tactical as audit
from tools.market.all_weather_dest1_analysis import slices
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import js,sha
from tools.market.all_weather_v21 import engine,metrics


OUT=source.OUT.parent/'009'
PLAN='3cccf08012234db977fe0dab95df50f3952c0b09'
HASH='b6fbb4eb388462d6c239cc0e830ecdcf43ee7bbd8a82598db06d97721e1a60c7'
RETAIN=np.array([1.,.95,.85])
STAGES=('STAGED','FAST')
SCENARIOS=audit.COSTS
ASSETS=source.FULL


def signals(m,window=21,threshold=0.,entry=3):
    stock=m.returns[:,[0,5]].mean(axis=1)
    bond=m.returns[:,1:3] @ np.array([.6,.4])
    delta=np.log1p(np.c_[stock,bond])-np.log1p(m.cash_returns)[:,None]
    rolling=pd.DataFrame(delta).rolling(window,min_periods=window).sum().to_numpy()
    levels={k:0 for k in STAGES}
    up=down=0
    rows=[]
    for t in range(m.start-1,len(m.dates)-1):
        eq,treasury=rolling[t]
        known=np.isfinite(rolling[t]).all()
        stress=known and eq<threshold and treasury<threshold
        down=down+1 if stress else 0
        up=up+1 if known and not stress else 0
        old=levels.copy()
        for key in STAGES:
            if down==entry:levels[key]=max(1,levels[key])
            if down==2*entry:levels[key]=2
            if up==3:levels[key]=0 if key=='FAST' else max(0,levels[key]-1)
            if up==6:levels[key]=0
        rows.append(dict(signal=m.dates[t],open=m.dates[t+1],equity_log_excess=eq,bond_log_excess=treasury,
                         state='UNKNOWN' if not known else 'STRESS' if stress else 'CLEAR',
                         stress_run=down,clear_run=up,**levels,**{k+'_change':levels[k]-old[k] for k in STAGES}))
    return pd.DataFrame(rows)


def segment(day):
    return 'early' if day<='2015-12-31' else 'middle' if day<='2020-12-31' else 'late'


def cycles(state,key):
    active=state[key].to_numpy()>0
    boundary=np.r_[False,active,False]
    starts=np.flatnonzero(~boundary[:-1]&boundary[1:])
    stops=np.flatnonzero(boundary[:-1]&~boundary[1:])
    raw,merged=[],[]
    for start,stop in zip(starts,stops,strict=True):
        complete=stop<len(active)
        end=min(stop,len(active)-1)
        deep=state[key].iloc[start:stop].max()==2
        if merged and start-merged[-1]['end']<=21:
            event=merged[-1]
            event.update(end=end,deep=event['deep'] or deep,complete=complete,count=event['count']+1)
        else:
            merged.append(dict(start=start,end=end,deep=deep,complete=complete,count=1))
        raw.append(dict(start=start,end=end,deep=deep,complete=complete,group_id=len(merged)))
    for items in (raw,merged):
        for i,event in enumerate(items,1):
            first=event['start']
            last=event['end']
            event.update(id=i,route=key,segment=segment(state.open.iloc[first]),entry_signal=state.signal.iloc[first],
                         entry_trade=state.open.iloc[first],exit_signal=state.signal.iloc[last] if event['complete'] else '',
                         exit_trade=state.open.iloc[last] if event['complete'] else '',last_mark=state.open.iloc[last])
    return raw,merged


def support(m):
    designs=[('main',21,0.,3),('short',20,0.,3),('long',22,0.,3),('lower',21,-.001,3),
             ('higher',21,.001,3),('early',21,0.,2),('late',21,0.,4)]
    summaries,runs=[],[]
    for name,window,cut,entry in designs:
        state=signals(m,window,cut,entry)
        row=dict(design=name,window=window,threshold=cut,entry=entry)
        for side in ('STRESS','CLEAR'):
            take=state.state.eq(side).to_numpy()
            starts=np.flatnonzero(take & ~np.r_[False,take[:-1]])
            stops=np.flatnonzero(take & ~np.r_[take[1:],False])
            heads=starts[np.r_[True,np.diff(starts)>21]]
            samples=Counter(segment(state.signal.iloc[j]) for j in heads)
            row.update({side+'_groups':len(heads),side+'_segments':len(samples),side+'_runs':len(starts),
                        **{side+'_'+k:samples[k] for k in ('early','middle','late')}})
            for j,end in zip(starts,stops,strict=True):
                runs.append(dict(design=name,side=side,group=int(np.searchsorted(heads,j,side='right')),
                                 first=state.signal.iloc[j],last=state.signal.iloc[end],sessions=end-j+1))
        raw,merged=cycles(state,'STAGED')
        completed=[q for q in merged if q['complete']]
        counts=Counter(q['segment'] for q in completed)
        row.update(complete_cycles=sum(q['complete'] for q in raw),merged=len(completed),
                   deep=sum(q['deep'] for q in completed),segments=len(counts),right_censored=len(merged)-len(completed),
                   **{k:counts[k] for k in ('early','middle','late')})
        summaries.append(row)
        if name=='main':primary=state
    save(OUT/'support.csv',pd.DataFrame(summaries))
    save(OUT/'qualification_runs.csv',pd.DataFrame(runs))
    save(OUT/'signals.csv',primary)
    r=summaries[0]
    observed=[r[k] for k in ('STRESS_groups','CLEAR_groups','complete_cycles','merged','early','middle','late','deep')]
    print('Observed counts',observed,flush=True)
    assert observed==[58,56,42,31,10,7,14,25],observed
    passed=min(r['STRESS_groups'],r['CLEAR_groups'],r['merged'],r['deep'])>=8 and min(
        r['STRESS_segments'],r['CLEAR_segments'],r['segments'])>=2
    js(OUT/'support_gate.json',dict(passed=passed,main=r))
    assert passed
    return primary


def overlay(m,parent,packets,state,key,constant=None):
    goals={}
    audit_rows=[]
    held=parent[['w_'+a for a in ASSETS[:-1]]].to_numpy()
    for j in range(len(state)):
        t=m.start-1+j
        changed=key in STAGES and state.at[j,key+'_change']!=0
        if t not in packets and not changed:continue
        assert t in packets or j>0
        source_w=packets[t][0] if t in packets else held[j-1]
        ratio=constant if key=='CASH' else RETAIN[state.at[j,key]]
        w=source_w*ratio
        groups=np.bincount(source.dr.GROUPS,weights=w)
        factor=np.minimum(1.,source.dr.ROUTE_CAPS/np.maximum(groups,1e-15))
        w*=factor[source.dr.GROUPS]
        assert w.min()>=0 and w.sum()<=1.+1e-10
        goals[t]=w
        audit_rows.append(dict(signal=m.dates[t],route=key,ratio=ratio,state_change=changed,
                    parent_order=t in packets,trimmed=float(ratio*source_w.sum()-w.sum()),
                    **{'base_'+a:v for a,v in zip(ASSETS[:-1],source_w,strict=True)},
                    **{'target_'+a:v for a,v in zip(ASSETS,source.full(w),strict=True)}))
    return goals,audit_rows


def cash_fit(m,parent,packets,state,required):
    blank=np.zeros(len(m.dates),bool)
    def residual(x):
        targets,_=overlay(m,parent,packets,state,'CASH',x)
        trial=source.dr.x1.replay(m,'CASH',targets,blank,10)[0]
        return trial.w_BIL.mean()-required
    lo,hi=0.,1.
    assert residual(lo)>=0.>=residual(hi)
    for _ in range(32):
        x=(lo+hi)/2
        gap=residual(x)
        if gap>0:lo=x
        else:hi=x
    return (lo+hi)/2


def replay(bank,key,fee,m,book,guard):
    f,o,packet,error=source.dr.x1.replay(m,key,book,guard,fee)
    bank[key,fee,'regular']=f,o,error
    if fee==10:
        for mode in source.dr.MODES[1:]:
            delayed,trades,_,e=source.dr.x1.replay(m,key,book,guard,fee,mode,packets=packet)
            bank[key,fee,mode]=delayed,trades,e
    return packet


def main():
    assert sha(OUT.parent/'009_plan.md')==HASH
    inputs={}
    def load(name):
        p=source.verified(name)
        inputs[name]=sha(p)
        return pd.read_csv(p,float_precision='round_trip')
    m,guard,book,cov,limits=source.load_inputs()
    assert len(m.dates)-m.start==4654
    scale=load('fixed-scale/scale_audit.csv').query('route=="S95-RB40" and tradable').set_index('date')
    raw=load('paths/RB40-targets.csv').set_index('date')
    base_files=tuple(load('fixed-scale/paths/S95-RB40'+suffix) for suffix in ('-targets.csv','.csv.gz','-orders.csv.gz'))
    for t,w in book.items():
        if t+1>=len(m.dates):continue
        date=m.dates[t]
        record=scale.loc[date]
        original=raw.loc[date,list(('Equity','TLT','IEF','GLD','DBC'))].to_numpy(dtype=float,copy=True)
        if guard[t]:original[4]*=2
        original=source.dr.x1.expand(original,[.5,.5])
        np.testing.assert_allclose(w,original*record.actual_pre_guard_capital,atol=1e-12,rtol=0)
        _,share=audit.risk(audit.post_guard(original*.95,guard[t]),cov[t])
        assert (share>limits[t]+2e-9)==(record.disposition=='FALLBACK_ORIGINAL')
        assert audit.risk(audit.post_guard(w,guard[t]),cov[t])[1]<=limits[t]+2e-9
    assert len(scale)==222 and scale.disposition.eq('SCALED').sum()==188
    state=support(m)
    bank={}
    packets={b:replay(bank,'B',b,m,book,guard) for b in (10,20,5)}
    base_checks=[]
    for b,mode in SCENARIOS:
        f,o,_=bank['B',b,mode]
        base_checks.append(audit.reconcile('B',b,mode,f,o,{'B':base_files}))
    save(OUT/'baseline_checks.csv',pd.DataFrame(base_checks))
    for key in ('A0','SPY'):
        archive=load('paths/'+key+'.csv.gz')
        for b,mode in SCENARIOS:
            rows=archive[(archive.bps==b)&(archive['mode']==mode)].reset_index(drop=True)
            assert list(rows.date)==m.dates[m.start:]
            bank[key,b,mode]=rows,None,None
    js(OUT/'inputs.json',dict(plan=PLAN,plan_hash=HASH,versions=sha(OUT/'versions.csv'),
       data=source.FROZEN,source_manifest=source.MANIFEST_SHA,files=inputs))
    blank=np.zeros(len(m.dates),bool)
    intents=[]
    for key in (*STAGES,'CASH'):
        if key=='CASH':
            required=bank['STAGED',10,'regular'][0].w_BIL.mean()
            ratio=cash_fit(m,bank['B',10,'regular'][0],packets[10],state,required)
        else:ratio=None
        for b in (10,20,5):
            goals,rows=overlay(m,bank['B',b,'regular'][0],packets[b],state,key,ratio)
            intents.extend(dict(bps=b,**q) for q in rows)
            replay(bank,key,b,m,goals,blank)
    assert len(bank)==30
    save(OUT/'combined_targets.csv',pd.DataFrame(intents))
    checks=[]
    for day in ('2009-03-12','2015-08-25','2020-03-23','2022-06-14','2025-04-09'):
        n=m.dates.index(day)+1
        fields={k:getattr(m,k)[:n] for k in ('dates','returns','cash_returns','opens','closes','log_index','bill_open','bill_close')}
        sub=replace(m,month_ends=tuple(t for t in m.month_ends if t<n-1),**fields)
        partial=signals(sub)
        pd.testing.assert_frame_equal(partial,state.iloc[:len(partial)],check_exact=True)
        sub_guard=audit.protection.indicator_states(sub.log_index)['MA'][:,4]
        assert np.array_equal(sub_guard,guard[:n])
        partial_book={t:book[t] for t in sub.month_ends}
        shadow,_,p,_=source.dr.x1.replay(sub,'B',partial_book,sub_guard,10)
        for key in STAGES:
            targets,_=overlay(sub,shadow,p,partial,key)
            f,orders,_,_=source.dr.x1.replay(sub,key,targets,blank[:n],10)
            parent,trades,_=bank[key,10,'regular']
            np.testing.assert_allclose(f.nav,parent.nav.iloc[:len(f)],atol=1e-8,rtol=0)
            pd.testing.assert_frame_equal(orders,trades.iloc[:len(orders)],check_exact=True)
            checks.append(dict(through=day,route=key,decisions=len(partial),orders=len(orders),matched=True))
    save(OUT/'prefix.csv',pd.DataFrame(checks))
    from tools.market.all_weather_awrr_staged_results import analyze
    analyze(m,state,bank,ratio)


if __name__=='__main__':
    main()
