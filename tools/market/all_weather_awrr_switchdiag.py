"""Open-to-open condition diagnostics and calendar-matched strategy contrasts."""
from tools.market import all_weather_awrr_switchmix as a
from tools.market.all_weather_awrr_switchmix import O,KEYS,W,PERIODS,STRESS,metrics,save,verified,years,s
import numpy as np
import pandas as pd

def diagnostics():
    a.init()
    m=a.m
    x=pd.read_csv(O/'replay.csv')
    orig=pd.read_csv(verified('comparison.csv')).query('window=="全期" and route=="A0"').set_index(['bps','mode'])
    y=x.query("fee==10 and mode=='regular'").set_index('key')
    stocks=m.opens[np.array(a.T)+1][:,[0,5]]
    prices=stocks[1:]/stocks[:-1]-1
    states=pd.read_csv(O/'months/J.csv')
    states['forward_spy']=np.r_[prices[:,0],np.nan]
    states['forward_qqq']=np.r_[prices[:,1],np.nan]
    states['spread']=states.forward_qqq-states.forward_spy
    states['trend']=np.where(states.ma200>0,'up','down')
    states['relative']=np.where(states.rs63>0,'lead','lag')
    states['state']=states.trend+'-'+states.relative
    states['segment']=np.select([states.open<'2016',states.open<'2021'],[1,2],3)
    r={}
    months={}
    for k in KEYS:
        p=pd.read_csv(O/f'daily/{k}.csv.gz',float_precision='round_trip')
        months[k]=pd.read_csv(O/f'months/{k}.csv')
        for name,g in p.groupby('key'):
            assert g.date.tolist()==a.days.tolist()
            r[name]=metrics.returns(g)
            if name==k:
                assert abs(metrics.cagr(r[k],a.span)-y.at[k,'cagr'])<1e-10
                assert abs(months[k].log_net.sum()-np.log1p(r[k]).sum())<1e-10
        states['log_'+k]=months[k].log_net-months['B'].log_net
    save(O/'monthly_attribution.csv',states)
    group=[]
    complete=states.iloc[:-1]
    for seg,p in [('all',complete),*complete.groupby('segment')]:
        for col in ['state','room','trend','relative']:
            for z,f in p.groupby(col):
                runs=(np.diff(f.index)!=1).sum()+1
                group.append(dict(segment=seg,field=col,state=z,months=len(f),runs=runs,spy=f.forward_spy.mean(),
                    qqq=f.forward_qqq.mean(),win=(f.spread>0).mean(),avg_spread=f.spread.mean(),median=f.spread.median(),
                    ex_best=f.spread.drop(f.spread.idxmax()).mean(),min_spread=f.spread.min(),max_spread=f.spread.max(),
                    stock=(f.SPY+f.QQQ).mean(),split=f.split.mean(),actual_qqq=f.QQQ.mean(),J_log_gain=f.log_J.sum(),
                    room_log_gain=f.log_ROOM.sum(),step_log_gain=f.log_STEP.sum()))
    save(O/'conditions.csv',pd.DataFrame(group))
    periods=[]
    windows={w:a.days.between(*s.W[w]).values for w in [*PERIODS,*STRESS]}
    yy=list(a.days.str.slice(0,4).unique())
    windows.update({z:a.days.str.startswith(z).values for z in yy})
    rows=[]
    for k in KEYS:
        z=months[k]
        d=np.log1p(r[k])-np.log1p(r['B'])
        parts={}
        for label,mask in windows.items():
            parts[label]=d[mask].sum()
            periods.append(dict(key=k,window=label,log_gain=parts[label],
                **metrics.risk_metrics(r[k][mask],a.rf[mask],years(a.days[mask]))))
        year=max(yy,key=parts.get)
        event=max(STRESS,key=parts.get)
        g=x[x.key==k]
        hit=all(v.max_drawdown<=.157748 and v.daily_es95<=orig.at[(v.fee,v.mode),'daily_es95']*1.05 for v in g.itertuples())
        rows.append(dict(key=k,**y.loc[k].to_dict(),delta=y.at[k,'cagr']-y.at['B','cagr'],delta_room=y.at[k,'cagr']-y.at['ROOM','cagr'],
            vs_const=y.at[k,'cagr']-y.at['SPLIT-'+k,'cagr'],vs_static=y.at[k,'cagr']-y.at['FIX-'+k,'cagr'],
            higher=int((z.split>.50001).sum()),lower=int((z.split<.49999).sum()),blocked=z.blocked.sum(),
            positive_segments=sum(parts[j]>0 for j in PERIODS),best_year=year,ex_year=d.sum()-parts[year],
            best_event=event,ex_event=d.sum()-parts[event],risk_all=hit,**metrics.same_risk(r[k],r['B'],a.rf,a.span)))
    save(O/'periods.csv',pd.DataFrame(periods))
    draws=[]
    cap=pd.read_csv(O/'cap_daily.csv.gz')
    for k,g in cap.groupby('key'):r['CAP-'+k]=metrics.returns(g)
    for L in (63,21,126):
        n=len(a.days)
        lens=np.minimum(L,n-np.arange(0,n,L))
        at=np.random.default_rng(6173).integers(0,n,size=(10000,len(lens)))
        def draw(x):
            cum=np.r_[0.,np.cumsum(np.tile(np.log1p(x),2))]
            return np.expm1((cum[at+lens]-cum[at]).sum(axis=1)/a.span)
        ref=draw(r['B'])
        family=[]
        for k in KEYS:
            cohort=draw(r[k])
            for match in ['B','CAP-'+k,'SPLIT-'+k,'ROOM']:
                diff=cohort-(ref if match=='B' else draw(r[match]))
                beta=metrics.cagr(r[k],a.span)-metrics.cagr(r[match],a.span)
                if match=='B':family.append(abs(diff-beta))
                draws.append(dict(key=k,reference=match,block=L,delta=beta,lo=np.quantile(diff,.025),hi=np.quantile(diff,.975),positive=(diff>0).mean()))
        width=np.quantile(np.max(family,axis=0),.95)
        for v in draws:
            if v['block']==L and v['reference']=='B':v.update(sim_lo=v['delta']-width,sim_hi=v['delta']+width)
    ci=pd.DataFrame(draws)
    save(O/'bootstrap.csv',ci)
    out=pd.DataFrame(rows).merge(ci.query('block==63 and reference=="B"')[['key','lo','hi','sim_lo','sim_hi']],on='key')
    out=out.merge(pd.read_csv(O/'cap_controls.csv')[['key','active_minus_control','clipped','ratio_gap']],on='key')
    save(O/'summary.csv',out)
    interactions=[]
    for combined,style,risk in [('J','Q','R'),('JR','REV','R'),('ROOM','GQ','GR')]:
        for label,mask in [('full',np.ones(len(a.days),bool)),*[(w,windows[w]) for w in PERIODS]]:
            def ld(k):return (np.log1p(r[k][mask])-np.log1p(r['B'][mask])).sum()/years(a.days[mask])
            interactions.append(dict(key=combined,period=label,style=ld(style),budget=ld(risk),interaction=ld(combined)-ld(style)-ld(risk),joint=ld(combined)))
    save(O/'interaction.csv',pd.DataFrame(interactions))
if __name__=='__main__':diagnostics()
