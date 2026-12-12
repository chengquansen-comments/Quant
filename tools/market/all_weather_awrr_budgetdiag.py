"""Portfolio validation and matched decision-month attribution."""
from tools.market.all_weather_awrr_budgetlab import O,B, V,h,save,metrics,years,STRESS,PERIODS,s
import numpy as np
import pandas as pd

def run():
    h.init_data()
    daily=pd.read_csv(O/'replay.csv')
    table=daily.query("fee==10 and mode=='regular'").set_index('key')
    assert len(table)==len(V)==51 and len(daily)==235
    returns={}
    summary=[]
    months={}
    year=h.days.str[:4]
    names=list(year.unique())
    masks={j:year.eq(j).values for j in names}
    masks.update({j:h.days.between(*s.W[j]).values for j in [*PERIODS,*STRESS]})
    for k,row in table.iterrows():
        f=pd.read_csv(O/f'daily/{k}.csv.gz',float_precision='round_trip')
        assert h.days.tolist()==f.date.tolist()
        for r in daily.query('key==@k').itertuples():
            nav=np.r_[1e5,f[str(r.fee)+'_'+r.mode].values]
            ret=np.diff(nav)/nav[:-1]
            assert abs(metrics.cagr(ret,h.span)-r.cagr)<1e-10
            assert abs((1-nav/np.maximum.accumulate(nav)).max()-r.max_drawdown)<1e-10
            assert abs(np.sort(ret)[:233].mean()+r.daily_es95)<1e-10
        returns[k]=metrics.returns(f)
        if k.endswith('STATIC'):continue
        m=pd.read_csv(O/f'months/{k}.csv')
        assert len(m)==222 and (m.rc<=m.limit+3e-9).all()
        assert (m.filter(regex='^budget_').sum(axis=1)-1).abs().max()<1e-10
        if k.endswith('EQ'):assert (m.vol<=m.B_vol+1.1e-10).all()
        months[k]=m
    def ld(k):return np.log1p(returns[k])-np.log1p(returns[B])
    periods=[]
    for k,row in table.iterrows():
        z=daily[daily.key==k]
        r=returns[k]
        d=ld(k)
        parts={}
        for name,i in masks.items():
            parts[name]=d[i].sum()
            periods.append(dict(key=k,period=name,log_edge=parts[name],**metrics.risk_metrics(r[i],h.rf[i],years(h.days[i]))))
        event=max(STRESS,key=parts.get)
        y=max(names,key=parts.get)
        ext={}
        if k in months:
            f=months[k]
            ext=dict(mean_budget=f.chosen.mean(),mean_erc_input=f.budget_EQ.mean(),mean_equity_rc=f.rc.mean(),mean_vol=f.vol.mean(),
                unused=f.remaining.mean(),riskier=(f.vol>f.B_vol+1e-10).sum(),up=(f.chosen>40).sum(),down=(f.chosen<40).sum(),
                trim=(f.chosen<f.requested).sum(),fallback=f.back_to_B.sum(),risk_all=z.risk_ok.all(),
                at20=z.loc[z.fee==20,'cagr'].iloc[0],lag_shares=z.loc[z['mode']=='delay_frozen_shares','cagr'].iloc[0],
                lag_target=z.loc[z['mode']=='delay_resize_frozen_target','cagr'].iloc[0])
        summary.append(dict(key=k,delta=row.cagr-table.at[B,'cagr'],vs_room=row.cagr-table.at['ROOM','cagr'],**ext,
               equal_to_room=metrics.same_risk(r,returns['ROOM'],h.rf,h.span)['equal_risk_delta_cagr'],
               **metrics.same_risk(r,returns[B],h.rf,h.span),best_year=y,best_event=event,positive_segments=sum(parts[j]>1e-10 for j in PERIODS),
               ex_year=d.sum()-parts[y],ex_event=d.sum()-parts[event]))
    save(O/'periods.csv',pd.DataFrame(periods))
    draws=[]
    for L in (63,21,126):
        n=len(h.rf)
        lens=np.minimum(L,n-np.arange(0,n,L))
        starts=np.random.default_rng(6102).integers(n,size=(10000,len(lens)))
        def simulate(a):
            z=np.r_[0.,np.cumsum(np.tile(np.log1p(a),2))]
            return np.expm1((z[starts+lens]-z[starts]).sum(axis=1)/h.span)
        anchors={k:simulate(returns[k]) for k in [B,'ROOM']}
        mx=np.zeros(10000)
        for k in months:
            data=simulate(returns[k])
            for ref,base in anchors.items():
                diff=data-base
                estimate=table.at[k,'cagr']-table.at[ref,'cagr']
                mx=np.maximum(mx,abs(diff-estimate))
                draws.append(dict(key=k,reference=ref,block=L,estimate=estimate,lo=np.quantile(diff,.025),hi=np.quantile(diff,.975),positive=(diff>0).mean()))
        w=np.quantile(mx,.95)
        for z in draws:
            if z['block']==L:
                z.update(adj_lo=z['estimate']-w,adj_hi=z['estimate']+w)
    bootstrap=pd.DataFrame(draws)
    save(O/'bootstrap.csv',bootstrap)
    final=table.join(pd.DataFrame(summary).set_index('key')).join(bootstrap.query("block==63 and reference==@B").set_index('key')[['lo','hi','adj_lo','adj_hi']])
    save(O/'summary.csv',final.reset_index())
    inter=[]
    for policy in ['FIX','UP','DOWN','DUAL','EQ','MAX']:
        def impact(a):return (ld(a+'-'+policy)-ld('W-'+policy)).sum()/h.span
        inter.append(dict(policy=policy,move_basic=impact('M'),move_rv=impact('V'),both=impact('U'),
            residual_interaction=impact('U')-impact('M')-impact('V'),remove=impact('N')))
    save(O/'interactions.csv',pd.DataFrame(inter))
    f=months[B][['signal','execution','headroom','B_vol','B_rc','limit','stock_sign','rv_stock','max_feasible']].copy()
    f['group']=np.select([months['W-EQ'].chosen>40,months['W-MAX'].chosen>40],['dual_room','equity_only'],'no_room')
    f['segment']=np.select([f.execution<'2016',f.execution<'2021'],[1,2],3)
    for k,m in months.items():
        f[k]=m.log_net-months[B].log_net
    save(O/'monthly_edges.csv',f)
    events=[]
    for k in ['W-MAX','W-EQ','W-DOWN','W-UP','W-DUAL','U-DUAL','T-DUAL','ROOM']:
        action=np.sign(months[k].chosen-40)
        for i,g in f.groupby(action.ne(action.shift()).cumsum()):
            sign=action.iloc[g.index[0]]
            if sign==0:continue
            events.append(dict(key=k,direction=sign,first=g.execution.iloc[0],last_signal=g.signal.iloc[-1],months=len(g),
                 truncated=g.index[-1]==221,first_boundary=g.index[0]==0,log_gain=g[k].sum(),
                 base_return=np.expm1(months[B].log_net.loc[g.index].sum()),net_return=np.expm1(months[k].log_net.loc[g.index].sum())))
    save(O/'events.csv',pd.DataFrame(events))
    states=[]
    for lab,mask in [('all',np.ones(len(f),bool)),('early',f.segment==1),('middle',f.segment==2),('late',f.segment==3)]:
        for test,flag in [('space',f.group),('high',f.B_vol>.10),('trend',f.stock_sign>0),('allowed_trend',np.where(f.max_feasible>40,np.where(f.stock_sign>0,'pos','neg'),'none'))]:
            for state,q in f[mask].groupby(flag[mask]):
                for k in ['W-MAX','W-EQ','W-DOWN','W-DUAL','ROOM','U-DUAL','T-DUAL']:
                    states.append(dict(segment=lab,test=test,state=state,key=k,months=len(q),runs=1+(np.diff(q.index)>1).sum(),
                            sum_log=q[k].sum(),mean_log=q[k].mean(),positive=(q[k]>1e-10).sum()))
    save(O/'states.csv',pd.DataFrame(states))
if __name__=='__main__':run()
