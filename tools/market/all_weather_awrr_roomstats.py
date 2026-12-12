"""Frozen ROOM first-batch analysis. No alternative selection or new return simulation."""
from itertools import permutations,combinations
import numpy as np
import pandas as pd
from tools.market import all_weather_awrr_roomtune as rt
from tools.market.all_weather_awrr_roomtune import O,V,AB,GRID,WF,R,REF,REG,LAG,SY,W,metrics,years,save,js
from tools.market.all_weather_dest1_analysis import STRESS,s

SINGLE={c:AB[15^b] for c,b in zip('MGRD',(8,4,2,1))}
SC=REG+LAG
def load():
    global dates,rf,Y,win,ret,states,mret
    rt.init()
    dates,rf=rt.dates,rt.rf
    Y=dates.str[:4].astype(int).values
    win={'full':Y>0,'validation':Y>=2014,'2014-17':(Y>=2014)&(Y<=2017),'2018-21':(Y>=2018)&(Y<=2021),'2022-end':Y>=2022}
    win.update({j:dates.between(*s.W[j]).values for j in STRESS})
    win.update({str(y):Y==y for y in np.unique(Y)})
    targets=pd.read_csv(O/'targets.csv.gz')
    states={k:q.reset_index(drop=True) for k,q in targets.groupby('key')}
    mret={(k,b,z):g.net_log.values for (k,b,z),g in pd.read_csv(O/'month_returns.csv.gz').groupby(['key','bps','mode'])}
    ret={}
    fee={}
    stock={}
    keys=list(dict.fromkeys(REF+AB+GRID+[WF]))
    for k in keys:
        path=pd.read_csv(O/f'daily/{k}.csv.gz',float_precision='round_trip')
        for (b,z),q in path.groupby(['bps','mode']):
            assert q.date.tolist()==dates.tolist()
            key=(k,b,z)
            ret[key]=metrics.returns(q)
            fee[key]=q[['fee','turnover']].to_numpy()
            stock[key]=q[W].values
            assert abs(mret[key].sum()-np.log1p(ret[key]).sum())<1e-10
    rows=[]
    for (k,b,z),r in ret.items():
        for name,mask in win.items():
            if name not in ('full','validation') and (z!='regular' or (b!=10 and k not in (R,WF,'B','A0'))):continue
            d=dates[mask];span=years(d);v=rf[mask]
            stats=metrics.risk_metrics(r[mask],v,span)
            x=fee[k,b,z][mask]
            costs=x[:,0].sum();turn=x[:,1].sum()/span
            w=stock[k,b,z][mask]
            es=metrics.risk_metrics(ret['A0',b,z][mask],v,span)['daily_es95']*1.05
            ref=ret[R,b,z][mask]
            nav=np.r_[1.,np.cumprod(1+r[mask])]
            low=np.argmax(1-nav/np.maximum.accumulate(nav))
            high=np.argmax(nav[:low+1])
            rows.append(dict(key=k,window=name,bps=b,mode=z,first=d.iloc[0],last=d.iloc[-1],sessions=mask.sum(),
              **stats,delta=stats['cagr']-metrics.cagr(ref,span),vs_B=stats['cagr']-metrics.cagr(ret['B',b,z][mask],span),
              vs_SPY=stats['cagr']-metrics.cagr(ret['SPY',10,'regular'][mask],span),es_limit=es,risk_ok=stats['max_drawdown']<=.157748 and stats['daily_es95']<=es,
              peak=d.iloc[high-1] if high else 'prior',trough=d.iloc[low-1] if low else 'prior',fees=costs,turnover=turn,
              stock=(w[:,0]+w[:,5]).mean(),stock_peak=(w[:,0]+w[:,5]).max(),**dict(zip(W,w.mean(0))),
              **(metrics.same_risk(r[mask],ref,v,span) if name in ('full','validation') else {})))
    x=pd.DataFrame(rows)
    save(O/'comparison.csv',x[x.window.isin(['full','validation'])])
    save(O/'windows.csv',x[~x.window.isin(['full','validation'])].dropna(axis=1,how='all'))
    return x
def independent_choice():
    cases=[]
    for yr in range(2014,2027):
        mask=(Y>=yr-5)&(Y<yr)
        score=[]
        for k in GRID:
            result=[]
            for b,_ in REG:
                def calc(name):
                    rr=ret[name,b,'regular'][mask]
                    log=np.r_[0.,np.log1p(rr).cumsum()]
                    return np.expm1(log[-1]/years(dates[mask])),1-np.exp((log-np.maximum.accumulate(log)).min()),-np.sort(rr)[:int(np.ceil(len(rr)*.05))].mean()
                c,dd,es=calc(k)
                if dd<=.157748 and es<=calc('A0')[2]*1.05:result.append(c-calc(R)[0])
            if len(result)==2 and min(result)>0:
                v=V.loc[k]
                score.append((-min(result),abs(v.M-4375)/1250+abs(v.R-10)/5+v.F/25,v.F,v.R,v.M,k))
        pick=min(score)[-1] if score else R
        chosen=states[WF]
        q=chosen[chosen.execution.str.startswith(str(yr))]
        assert q.chosen.eq(pick).all()
        orig=states[pick].loc[q.index]
        np.testing.assert_allclose(q[SY],orig[SY],atol=1e-12,rtol=0)
        cases.append(dict(year=yr,selected=pick,positives=len(score),verified=True))
    save(O/'wf_audit.csv',pd.DataFrame(cases))
def ablation(x):
    attrib=[];marginal=[];sub=[];shap=[];interaction=[]
    for b,mode in REG:
        room=states[R]
        for period in ['full','validation']:
            mask=win[period]
            span=years(dates[mask])
            use=room.execution.ge('2014') if period=='validation' else pd.Series(True,index=room.index)
            stats=x[(x.window==period)&(x.bps==b)&(x['mode']==mode)].set_index('key')
            def log(i):return np.log1p(ret[AB[i],b,mode][mask]).sum()/span
            logs=np.array([log(i) for i in range(16)])
            values=np.zeros(4)
            for order in permutations(range(4)):
                i=0
                for j in order:
                    k=i+(8>>j)
                    values[j]+=(logs[k]-logs[i])/24
                    i=k
            assert abs(values.sum()-(logs[15]-logs[0]))<1e-12
            for j,c in enumerate('MGRD'):
                shap.append(dict(bps=b,window=period,module=c,annual_log=values[j],sum_log=values.sum(),direct_log=logs[15]-logs[0]))
            for i,j in combinations(range(4),2):
                u,v=8>>i,8>>j
                changes=[logs[k+u+v]-logs[k+u]-logs[k+v]+logs[k] for k in range(16) if not k&(u|v)]
                interaction.append(dict(bps=b,window=period,pair='MGRD'[i]+'MGRD'[j],mean_second_diff=np.mean(changes)))
            for c,k in SINGLE.items():
                r,p=stats.loc[R],stats.loc[k]
                z=states[k]
                delta=mret[R,b,mode]-mret[k,b,mode]
                cats=np.select([(room.state=='B')|(z.state=='B'),room.attack&z.attack,~room.attack&~z.attack],
                       ['forced_B','both_attack','both_defense'],'changed')
                for cat in ['forced_B','both_attack','both_defense','changed']:
                    active=(cats==cat)&use
                    attrib.append(dict(window=period,bps=b,module=c,allocation=cat,months=active.sum(),net_log=delta[active].sum(),annual_log=delta[active].sum()/span))
                edge=(logs[15]-logs[AB.index(k)])*span-delta[use].sum()
                if period=='full':assert abs(edge)<1e-10
                else:
                    # The position at the preceding year's last close earns the first overnight return.
                    attrib.append(dict(window=period,bps=b,module=c,allocation='opening_boundary',months=0,net_log=edge,annual_log=edge/span))
                marginal.append(dict(window=period,bps=b,module=c,without=k,cagr=r.cagr-p.cagr,equal_vol=-p.equal_risk_delta_cagr,
                        dd=r.max_drawdown-p.max_drawdown,es=r.daily_es95-p.daily_es95,fees=r.fees-p.fees,turnover=r.turnover-p.turnover,
                        attack_full=room[use].attack.sum(),attack_without=z[use].attack.sum(),attack_change=(room.attack[use]!=z.attack[use]).sum(),
                        forced_B=(z.state[use]=='B').sum(),without_cagr=p.cagr))
    for k,data in [('ablation',marginal),('qualification',attrib),('shapley',shap),('interactions',interaction)]:
        save(O/(k+'.csv'),pd.DataFrame(data))

def sampling():
    rows=[]
    for period in ['validation','full']:
        mask=win[period];span=years(dates[mask])
        n=mask.sum();lens=np.minimum(63,n-np.arange(0,n,63))
        idx=np.random.default_rng(3103).integers(n,size=(10000,len(lens)))
        def draw(arr):
            c=np.r_[0.,np.cumsum(np.tile(np.log1p(arr),2))]
            return np.expm1((c[idx+lens]-c[idx]).sum(axis=1)/span)
        for b,_ in REG:
            def base(k):return ret[k,b,'regular'][mask]
            ref=base(R)
            samples=draw(ref)
            for family,group in [('primary',[WF]),('single',list(SINGLE.values())),('grid',[k for k in GRID if k!=R])]:
                for metric in ('raw','equal'):
                    stack=[];mx=np.zeros(10000)
                    for k in group:
                        u,v=base(k),ref
                        if metric=='equal':
                            cash=rf[mask]
                            _,a,z=metrics.match_scales(u,v,cash)
                            u,v=cash+a*(u-cash),cash+z*(v-cash)
                        sign=-1 if family=='single' else 1
                        diff=sign*(draw(u)-(samples if metric=='raw' else draw(v)))
                        est=sign*(metrics.cagr(u,span)-metrics.cagr(v,span))
                        mx=np.maximum(mx,np.abs(diff-est))
                        stack.append(dict(window=period,bps=b,family=family,metric=metric,key=k,
                              orientation='ROOM minus removed' if sign<0 else 'key minus ROOM',estimate=est,
                              lo=np.quantile(diff,.025),hi=np.quantile(diff,.975),positive=(diff>0).mean()))
                    width=np.quantile(mx,.95)
                    for z in stack:
                        z.update(sim_lo=z['estimate']-width,sim_hi=z['estimate']+width)
                    rows.extend(stack)
    save(O/'bootstrap.csv',pd.DataFrame(rows))
    return pd.DataFrame(rows)

def influence(x):
    rows=[];segments=[];neighbors=[]
    validation=win['validation']
    for key in [WF]+[k for k in GRID if k!=R]:
        z=states[key];base=states[R]
        active=(z[SY]-base[SY]).abs().max(axis=1)>1e-8
        use=z.execution.ge('2014')
        for b,mode in REG:
            log=np.log1p(ret[key,b,mode])-np.log1p(ret[R,b,mode])
            d=mret[key,b,mode]-mret[R,b,mode]
            total=log[validation].sum()
            spans=[]
            for _,g in z.groupby(active.ne(active.shift()).cumsum()):
                idx=g.index
                if not active.iloc[idx[0]]:continue
                ids=idx[use.loc[idx]]
                if not len(ids):continue
                spans.append(dict(key=key,bps=b,first=z.execution.iloc[ids[0]],last_open=z.execution.iloc[ids[-1]],months=len(ids),
                    through=z.execution.iloc[ids[-1]+1] if ids[-1]<len(z)-1 else dates.iloc[-1],
                    left_cut=ids[0]!=idx[0],right_cut=ids[-1]==len(z)-1,log_delta=d[ids].sum()))
            for rank,event in enumerate(sorted(spans,key=lambda q:-q['log_delta']),1):segments.append(dict(**event,rank=rank))
            vals={str(y):log[Y==y].sum() for y in range(2014,2027)}
            best=max(vals,key=vals.get)
            top=sorted([q['log_delta'] for q in spans if q['log_delta']>0],reverse=True)
            row=dict(key=key,bps=b,log_delta=total,months=(use&active).sum(),events=len(spans),top_year=best,
                ex_year=total-max(0.,vals[best]),ex_2020=total-vals['2020'],ex_2022=total-vals['2022'],
                ex_event=total-sum(top[:1]),ex_top_three=total-sum(top[:3]),
                unchanged_months_log=d[use&~active].sum(),positive_periods=sum(log[win[i]].sum()>1e-12 for i in ['2014-17','2018-21','2022-end']))
            row['opening_boundary_log']=total-d[use].sum()
            if key==WF:assert abs(row['opening_boundary_log'])<1e-10
            rows.append(row)
    for period in ('validation','full'):
        for b,mode in REG:
            stat=x[(x.bps==b)&(x.window==period)&(x['mode']==mode)].set_index('key')
            for k in GRID:
                for j in GRID:
                    v,w=V.loc[k],V.loc[j]
                    if abs(v.M-w.M)/1250+abs(v.R-w.R)/5+abs(v.F-w.F)/25!=1:continue
                    neighbors.append(dict(key=k,neighbor=j,window=period,bps=b,axis=next(t for t in 'MRF' if v[t]!=w[t]),
                           delta_cagr=stat.at[j,'cagr']-stat.at[k,'cagr'],neighbor_vs_room=stat.at[j,'delta'],
                           neighbor_risk_ok=stat.at[j,'risk_ok'],neighbor_dd=stat.at[j,'max_drawdown'],neighbor_es=stat.at[j,'daily_es95']))
    for n,y in [('influence',rows),('deviations',segments),('neighbors',neighbors)]:save(O/(n+'.csv'),pd.DataFrame(y))
    return rows[0]
def run():
    x=load()
    independent_choice()
    ablation(x)
    ci=sampling()
    diag=influence(x)
    a=x[x.key==WF].set_index(['window','bps','mode'])
    f=a.loc['full',10,'regular']
    v=a.loc['validation',10,'regular']
    alt=a.loc['validation',20,'regular']
    tests=dict(full_9=f.cagr>=.09,validation_25bp=v.delta>=.0025,equal_positive=v.equal_risk_delta_cagr>0,
        cost20=alt.delta>0,both_costs_vs_B=v.vs_B>0 and alt.vs_B>0,
        four_risk_checks=all(a.loc[period,b,mode].risk_ok for period in ['full','validation'] for b,mode in REG))
    lower=ci.query('window=="validation" and bps==10 and key==@WF and metric=="raw"').iloc[0].lo
    robustness=dict(delays=all(a.loc['validation',b,mode].risk_ok and a.loc['validation',b,mode].delta>0 for b,mode in LAG),
        segments=diag['positive_periods']>=2,exclusions=min(diag[k] for k in ('ex_year','ex_event','ex_2020','ex_2022'))>0,
        interval=lower>0)
    verdict='STOP' if not all(tests.values()) else 'INSUFFICIENT' if not all(robustness.values()) else 'OBSERVATION_ONLY'
    js(O/'verdict.json',dict(status=verdict,primary=WF,tests={k:bool(v) for k,v in tests.items()},robustness={k:bool(v) for k,v in robustness.items()},
        gap_full10=.10-f.cagr,gap_fullSPY=-f.vs_SPY,gap_full_calmar=.7207-f.calmar,main_candidate=None,production_changed=False))
    print(a[['cagr','max_drawdown','daily_es95','es_limit','risk_ok','delta','equal_risk_delta_cagr']].head(8).to_string())
    print(verdict,tests,robustness)
if __name__=='__main__':run()
