from core_study import *
def analysis(out,rr,daily,main,goals,save):
    N=keys.index('WALK')
    d=a.dates;Y=yrs(d);n=len(d);R=np.stack([rr[k,'regular'] for k in keys],1)
    log=np.log1p(R);annual=np.expm1(log.sum(0)/Y)
    stats=pd.DataFrame(main);base=stats[stats.window=='full'];g=pd.DataFrame(goals)
    z=base[base['mode']=='regular'].set_index('key')
    assert np.max(abs(annual-z.loc[keys].cagr.values))<1e-10
    walk_bad=np.argsort(R[:,N])[:int(np.ceil(.05*n))]
    spy_bad=np.argsort(a.stocks_ret)[:len(walk_bad)]
    parts=[];window=[];match=[];influence=[];tail=[];boot=[];linked=[]
    def scale(v,tgt):
        if v.std()<=tgt+1e-15:return 1.,v
        b=fit(lambda x:(a.rf+x*(v-a.rf)).std()<=tgt)
        return b,a.rf+b*(v-a.rf)
    event=pd.read_csv(root/'parent/windows.csv')
    yrs0={str(t):a.yr==t for t in np.unique(a.yr)}
    for j,k in enumerate(keys):
        v=R[:,j];rows=daily[k]
        before=np.r_[1.e5,rows[:-1,0]]
        pnl=np.c_[rows[:,10:],-rows[:,2]]/before[:,None]
        assert np.max(abs(pnl.sum(1)-v))<1.e-9
        ix=np.argsort(v)[:len(walk_bad)]
        euler=g[g.key==k][['rc_'+s for s in sy]].values
        comp=pnl*np.divide(log[:,j],v,out=np.ones(n),where=v!=0)[:,None]
        linked.append(comp)
        dd=1-np.r_[1.e5,rows[:,0]]/np.maximum.accumulate(np.r_[1.e5,rows[:,0]])
        end=np.argmax(dd);begin=np.argmax(np.r_[1.e5,rows[:end,0]])
        worst=np.c_[rows[begin:end,10:],-rows[begin:end,2]].sum(0)/before[begin]
        assert abs(worst.sum()+dd.max())<1.e-9
        for i,s in enumerate(sy+['fee']):
            parts.append(dict(key=k,asset=s,mean_weight=rows[:,3+i].mean() if i<7 else None,mean_rc=euler[:,i].mean() if i<7 else None,annual_log=comp[:,i].sum()/Y,
                    own_tail=pnl[ix,i].mean(),walk_tail=pnl[walk_bad,i].mean(),spy_tail=pnl[spy_bad,i].mean(),worst_drawdown=worst[i],stock_shock_annuity=pnl[spy_bad,i].sum()))
        same=(pnl[:,0]+pnl[:,5]<0)&(pnl[:,3]<0)&(pnl[:,4]<0)
        tail.append(dict(key=k,days=len(ix),common_loss_days=same[ix].sum(),share=v[ix][same[ix]].sum()/v[ix].sum(),walk_es=-v[walk_bad].mean(),spy_bad=v[spy_bad].mean(),bond_bad=pnl[spy_bad,1:3].mean(0).sum(),joint_worst=worse(v),active_limit=(g[g.key==k].stock_rc>=g[g.key==k].limit-1.e-8).sum()))
        for label,t in {**a.win,**yrs0}.items():
            q=a.risk(v,t)
            window.append(dict(key=k,window=label,**q,vs_WALK=log[t,j].sum()-log[t,N].sum(),vs_FIRST=log[t,j].sum()-log[t,1].sum()))
            if label in yrs0 or label in event.window.values[3:]:
                for b in [1,N]:
                    gain=log[:,j]-log[:,b]
                    influence.append(dict(key=k,ref=keys[b],kind='year' if label in yrs0 else 'event',name=label,log_delta=gain[t].sum(),ex_wealth=np.expm1(gain[~t].sum())))
        for b in [1,N]:
            tgt=min(v.std(),R[:,b].std());av,x=scale(v,tgt);aq,y=scale(R[:,b],tgt)
            assert abs(x.std()-y.std())<1.e-12
            test=a.risk(x,a.win['全期']);ref=a.risk(y,a.win['全期'])
            match.append(dict(key=k,ref=keys[b],factor=av,ref_factor=aq,**test,ref_cagr=ref['cagr'],delta=test['cagr']-ref['cagr']))
    save('sleeves',parts);save('windows',window);save('influence',influence);save('equal_vol',match);save('tail',tail)
    diffs=[]
    for j,k in enumerate(keys):
        for b in [1,N]:
            effect=(linked[j]-linked[b]).sum(0)/Y
            diffs.append(dict(key=k,ref=keys[b],**dict(zip(sy+['fee'],effect)),total=effect.sum()))
    save('attribution',diffs)
    # 资金、模拟情景与历史压力表。全部后验标签均不参与配置。
    stressrows=[];assetyears=[];ablate=[];pair=[];coverage=[]
    walks=keys.index('WALK');fp=keys.index('FIRST')
    snapshots=pd.DataFrame(goals)
    gold_prices=a.cl[a.start:,3]/a.cl[a.start-1:-1,3]
    gold_year=max(np.unique(a.yr),key=lambda y:np.log(gold_prices[a.yr==y]).sum())
    fullmask=a.win['全期']
    for j,k in enumerate(keys):
        obs=snapshots[snapshots.key==k]
        total=linked[j]
        for tag,w in [('月末目标',obs[sy].values),('收盘持仓',daily[k][:,3:10])]:
            stress_matrix=-w@scenarios.T
            for name,dmg in zip(shocks+['worst'],list(stress_matrix.T)+[stress_matrix.max(1)]):
                stressrows.append(dict(key=k,when=tag,scenario=name,avg=dmg.mean(),worst=dmg.max(),above12=int(sum(dmg>.12+1e-10)),above1524=int(sum(dmg>.1524+1e-10))))
        for y in np.unique(a.yr):
            b=a.yr==y
            assetyears.append(dict(key=k,year=y,**dict(zip(sy+['fee'],total[b].sum(0))),total=total[b].sum(),gold_fund=np.expm1(np.log(gold_prices[b]).sum())))
        z0=z.loc[k];idxrisk=obs['tail'].to_numpy()
        coverage.append(dict(key=k,months=len(obs),pct_stock_rc_limit=np.mean(obs.stock_rc>=obs.limit-2e-8),above_es=sum(idxrisk>bound+1.e-10),above_vol=sum(obs.vol>.1+1.e-10),
            stock_avg=z0.stock,remaining_bill=z0.BIL,stock_drift_over_65=int(np.sum(daily[k][:,3]+daily[k][:,8]>.65)),
            metrics_pass=bool(z0.sharpe>=1 and z0.sortino>=1.4 and z0.calmar>=.75),
            spy_gap=.11369306968428854-z0.cagr,final_metrics_pass=bool(z0.cagr>=.11369306968428854 and z0.sharpe>=1.1 and z0.sortino>=1.6 and z0.calmar>=.8 and z0.tail_pass and z0.max_drawdown<=ddcap)))
    # 选档的额外收益必须独立于原年度日历下的底仓改变。
    select=pd.read_csv(out/'selection.csv',keep_default_na=False)
    decomposition=[];calendar=[];aggregates=[];limits={};factors=[]
    for fam in families:
        fk=select[select.family==fam].set_index('year')
        if fam=='OLD':
            core='FIRST';fixed=rolling='WALK'
        else:
            core=fam+'-BASE';fixed=fam+'-FIX';rolling=fam+'-ROLL'
        u=keys.index(core);j=keys.index(rolling);l=keys.index(fixed)
        release=(fk.index[fk.opened==1]).to_numpy()
        closed=(fk.index[fk.lost==1]).to_numpy()
        yrflags=np.isin(a.yr,release)
        sameframes=[('all',a.yr>=2008),('since2014',a.yr>=2014),('since2022',a.yr>=2022),('released',yrflags)]
        for segment,ix in sameframes:
            if not ix.any():continue
            old=(log[ix,N]-log[ix,1]).sum()
            pure=(log[ix,u]-log[ix,1]).sum()
            static_effect=(log[ix,l]-log[ix,N]).sum()
            reselection=(log[ix,j]-log[ix,l]).sum()
            gain=(log[ix,j]-log[ix,N]).sum()
            assert abs(static_effect+reselection-gain)<1.e-10
            decomposition.append(dict(family=fam,window=segment,days=ix.sum(),old_enhance=old,new_core=pure,old_choices=static_effect,reselection=reselection,
                total=gain,new_enhance=(log[ix,j]-log[ix,u]).sum(),wealth=np.expm1(gain)))
        k1=g[g.key==rolling].reset_index(drop=True);k0=g[g.key==core].reset_index(drop=True)
        for y,t in fk.iterrows():
            mask=a.yr==y;mo=a.yearmap==y
            exposure=(daily[rolling][mask,3:10]-daily[core][mask,3:10]).mean(0)
            used=np.abs(k1.loc[mo,sy].values-k0.loc[mo,sy].values).sum(1)/2
            calendar.append(dict(family=fam,year=y,strict=t.strict,original=t.original,opened=t.opened,lost=t.lost,safe=t.safe,eligible=t.eligible,
                exposure_shift=used.mean(),active_months=int((used>1.e-8).sum()),stock_increment=exposure[0]+exposure[5],reserve_used=-exposure[-1],
                vol_change=(k1.loc[mo,'vol']-k0.loc[mo,'vol']).mean(),es_change=(k1.loc[mo,'tail']-k0.loc[mo,'tail']).mean(),
                vs_walk=(log[mask,j]-log[mask,N]).sum(),vs_fixed=(log[mask,j]-log[mask,l]).sum(),vs_core=(log[mask,j]-log[mask,u]).sum(),
                annual=np.expm1(log[mask,j].sum()),walk_year=np.expm1(log[mask,N].sum())))
        gain=(log[yrflags,j]-log[yrflags,N]).sum()
        item=dict(family=fam,core=core,rolling=rolling,base_return=annual[u],base_es=z.loc[core,'daily_es95'],base_dd=z.loc[core,'max_drawdown'],
            safe_total=int(fk.safe.sum()),eligible_total=int(fk.eligible.sum()),years=int(sum(fk.strict!='FIRST')),new_years=len(release),removed_years=len(closed),new_list=' '.join(map(str,release)),lost_list=' '.join(map(str,closed)),
            opens_gain=gain,opens_wealth=np.expm1(gain),since2014=(log[a.yr>=2014,j]-log[a.yr>=2014,N]).sum(),post2022=(log[a.yr>=2022,j]-log[a.yr>=2022,N]).sum(),
            own_years=int(sum(fk.own!='FIRST')),total_gain=annual[j]-annual[N],return_roll=annual[j],dd_roll=z.loc[rolling,'max_drawdown'],tail_roll=z.loc[rolling,'daily_es95'])
        aggregates.append(item);limits[rolling]=item
        for k in [core,fixed,rolling]:
            i=keys.index(k)
            for b in [1,N,u]:
                total=(linked[i]-linked[b])
                for per,m0 in sameframes:
                    if not m0.any():continue
                    v=total[m0].sum(axis=0)
                    factors.append(dict(key=k,ref=keys[b],window=per,**dict(zip(sy+['fee'],v)),total=v.sum()))
    save('decomposition',decomposition);save('capacity',aggregates);save('deployment',calendar)
    save('asset_deltas',pd.DataFrame(factors).drop_duplicates())
    save('shock',stressrows);save('leg_years',assetyears);save('coverage',coverage)
    impact=pd.DataFrame(influence)
    for span in [21,63,126]:
        rng=np.random.default_rng(3103);length=np.minimum(span,n-np.arange(0,n,span))
        c=np.vstack([np.zeros(len(keys)),np.tile(log,(2,1)).cumsum(0)])
        dist=[]
        for _ in range(100):
            q=rng.integers(n,size=(100,len(length)))
            dist.append(np.expm1((c[q+length]-c[q]).sum(axis=1)/Y))
        sim=np.vstack(dist)
        radius=np.quantile(np.maximum.reduce([abs((sim[:,4:]-sim[:,[b]])-(annual[4:]-annual[b])).max(1) for b in [1,N]]),.95)
        for b in [1,N]:
            for j,k in enumerate(keys[4:],4):
                pair=sim[:,j]-sim[:,b];delta=annual[j]-annual[b]
                lo,hi=np.quantile(pair,[.025,.975])
                boot.append(dict(key=k,ref=keys[b],block=span,delta=delta,lo=lo,hi=hi,corrected_lo=delta-radius,corrected_hi=delta+radius,positive=(pair>0).mean()))
    save('bootstrap',boot)
    def worst_leave(k,kind):
        A=impact[(impact.key==k)&(impact['ref']=='WALK')&(impact.kind==kind)].nlargest(1,'log_delta').iloc[0]
        return A['name'],A.ex_wealth
    score=[]
    for j,k in enumerate(keys):
        best,remain=worst_leave(k,'year');stress,res=worst_leave(k,'event')
        q=z.loc[k]
        low=next((m['corrected_lo'] for m in boot if m['key']==k and m['ref']=='WALK' and m['block']==63),None)
        eq=next(m['delta'] for m in match if m['key']==k and m['ref']=='WALK')
        robust=True
        for mode in ['high','shares','weight']:
            p=base[base['mode']==mode].set_index('key')
            robust &= (p.loc[k,'max_drawdown']<=ddcap and p.loc[k,'cagr']>p.loc['WALK','cagr'])
        pos=sum((log[mask,j]-log[mask,N]).sum()>0 for mask in [a.win['2008-15'],a.win['2016-20'],a.win['2021起']])
        it=limits.get(k,{})
        unlocked=bool(it and it['new_years']>0 and it['opens_gain']>0 and it['since2014']>0 and it['base_es']<z.loc['FIRST','daily_es95'])
        stable=bool(unlocked and q.target and q.tail_pass and q.daily_es95<z.loc['WALK','daily_es95'] and robust and remain>0 and res>0 and pos>=2 and low and low>0 and eq>0)
        h=dict(key=k,name=spec.loc[k,'name'],version=spec.loc[k,'version'],terminal=daily[k][-1,0],target=q.target,tail_pass=q.tail_pass,unlock_pass=unlocked,stable=stable)
        for col in ['cagr','max_drawdown','sortino','calmar','sharpe','daily_es95','beta','stock','BIL','volatility','turnover']:
            h[col]=q[col]
            for b in anchors:h['vs_'+b+'_'+col]=q[col]-z.loc[b,col]
        score.append(dict(**h,positive_windows=pos,pressure=robust,eq_vol_vs_walk=eq,year=best,ex_year=remain,event=stress,ex_event=res,lower=low))
    save('screen',score)
    print('complete',len(score),'target',sum(y['target']for y in score),'stable',sum(y['stable']for y in score))
def worse(v):
    return v.min()
def run(out):
    a.build()
    reader=lambda n:pd.read_csv(out/(n+'.csv'),float_precision='round_trip')
    x=reader('results')
    ledger=pd.read_csv(out/'ledger.csv.gz',float_precision='round_trip')
    returns=pd.read_csv(out/'returns.csv.gz',float_precision='round_trip')
    rr={(k,m):returns[k+'_'+m].values for k in keys for m in a.costs}
    daily={k:ledger[ledger.key==k].iloc[:,:17].values for k in keys}
    def save(n,d):pd.DataFrame(d).to_csv(out/(n+'.csv'),index=False,encoding='utf-8-sig')
    analysis(out,rr,daily,x,reader('targets'),save)
if __name__=='__main__':
    c=argparse.ArgumentParser()
    c.add_argument('--out',type=Path,default=root/'replay')
    run(c.parse_args().out)

