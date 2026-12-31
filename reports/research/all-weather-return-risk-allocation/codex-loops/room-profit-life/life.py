"""Trade, permission, eligibility and opportunity-cost diagnostics. Labels are post-trade only."""
from optimize import *
def run(out):
    a.build()
    load=lambda n:read(out/(n+'.csv'))
    tx=read(out/'orders.csv.gz').query("mode=='regular'")
    z=read(out/'permissions.csv.gz')
    tg=load('targets')
    s=load('stops')
    rr=read(out/'returns.csv.gz')
    reg=load('results').query("mode=='regular'").set_index('key')
    loc={v:j for j,v in enumerate(a.days)}
    step={a.days[t]:int(a.marks[i+1]+1) for i,t in enumerate(a.marks[:-1])}
    ts={t:i for i,t in enumerate(a.marks)}
    assert np.max(abs(z.drift+z.active-z.sell))<1.e-10
    assert not (z.ask>z.sell+1e-10).any()
    assert not (z[(z.ask>1e-9)&(z.permission==0)].shape[0])
    assert not (z[(~z.key.isin(['X1','S01']))&(z.mandate<=1e-9)&(z.approved>1e-9)].shape[0])
    assert (tg.withdrawn<=tg.executable+1.e-10).all() and (tg.cash_effect+1.e-10>=tg.withdrawn).all()
    assert (tg.executable<=tg.nominal_extra+1e-10).all()
    assert list(tg[tg.key=='XC'].signal)==list(tg[tg.key=='XC4'].signal)
    assert np.allclose(tg.loc[tg.key=='XC4','withdrawn'],0)
    book=[]
    for k,frame in tx.groupby('key'):
        fills=frame.set_index('signal')
        targets=tg[tg.key==k].set_index('signal')
        units=np.zeros(6);unitcost=np.zeros(6);since=np.zeros(6,int)
        for x in frame.itertuples():
            t=loc[x.signal];buyprice=a.op[t+1,:6]
            usd=np.array([getattr(x,j) for j in SY[:6]])
            for j in LEGS:
                if x.kind=='guard':continue
                weight=targets.at[x.signal,'approved_'+SY[j]]
                ret=a.cl[t,j]*.999/unitcost[j]-1 if units[j]>1e-8 else np.nan
                if x.monthly:
                    end=step.get(x.signal)
                    forward=(a.op[end,j]/buyprice[j]-a.op[end,6]/a.op[t+1,6]) if end else np.nan
                    book.append(dict(key=k,asset=SY[j],signal=x.signal,execution=x.execution,inventory_before=units[j],
                        entry_date=a.days[since[j]] if since[j] else '',inventory_age=t+1-since[j] if since[j] else 0,
                        actual_avg=unitcost[j],actual_net_return=ret,approved_extra=weight,executed_usd=usd[j],forward_excess=forward))
            diff=usd/buyprice;held=units+diff
            cost=units*unitcost+np.maximum(usd,0)*1.001
            unitcost=np.where(held<1.e-8,0.,np.where(diff>1.e-10,cost/np.maximum(held,1.e-8),unitcost))
            since=np.where(held<1.e-8,0,np.where(units<1.e-8,t+1,since))
            units=np.where(held<1e-8,0,held)
            assert held.min()>-1e-7
    zz=z.merge(pd.DataFrame(book),on=['key','asset','signal'],how='left',validate='one_to_one')
    assert len(zz)==len(versions)*222*5 and zz.execution.notna().all()
    for col in ['gain','mfe','age','reference_cost','ref_active']:
        assert zz.groupby(['signal','asset'])[col].nunique().max()==1
    gz(out/'lifecycle.csv.gz',zz)
    counts=[]
    for (k,leg),z0 in list(zz.groupby(['key','asset']))+[((k,'ALL'),q)for k,q in zz.groupby('key')]:
        h=z0[z0.extra>1e-9]
        re=h[h.approved_streak>=2]
        x=h[h.approved_extra>1e-9]
        f=x[x.forward_excess.notna()]
        swing=abs(z0.gain)>1e-9
        r=z0[(z0.sell>1e-9)&(z0.mandate>1e-9)&(z0.ref_active==1)&swing]
        counts.append(dict(key=k,asset=leg,eligible=int(z0.permission.sum()),proposed=int((z0.ask>1.e-9).sum()),
           actual=int(len(h)),actual_months=h.signal.nunique(),repeat=len(re),repeat_months=re.signal.nunique(),
           final=len(x),final_repeat=sum(re.approved_extra>1e-9),complete=len(f),beats_bill=sum(f.forward_excess>0),
           fully_cut=int(sum((h.mandate<=1.e-9))),positive_lots=int(sum(x.actual_net_return>0)),missing_lots=int(x.actual_net_return.isna().sum()),
           ref_vs_lot_diff=int(((r.actual_net_return>0)!=(r.gain>0))[r.actual_net_return.notna()].sum()),
           held_sell_count=len(r[r.actual_net_return.notna()]),drift_mass=z0.drift.sum(),active_mass=z0.active.sum(),kept_mass=x.approved_extra.sum(),
           displaced=z0.displaced.sum(),avg_excess=f.forward_excess.mean(),gross_weighted=(f.approved_extra*f.forward_excess).sum()))
    save(out/'opportunities.csv',counts)
    # Complete monthly accounts, aligned to successive regular opens. Sum entry cost once.
    ev=load('episodes')
    bykey={k:x for k,x in ev.groupby('key',sort=False)}
    bykey['X1']=bykey['XH'].assign(log_diff=0.)
    effects=[]
    for k,b in [('X1','XN'),('XH','X1'),('XH','XN'),('XA','XH'),('XA','XA4'),('XB','XA'),('XB','XB3'),
                ('XC','XB'),('XC','XC4'),('XC4','XB'),('XC3','XC'),('XL2','XA'),('XL4','XB'),('XB5','XH'),('XA5','XH')]:
        f=bykey[k];h=bykey[b];dif=f.log_diff.values-h.log_diff.values
        assert list(f.entry)==list(h.entry)
        log=np.log1p(rr[k+'_regular'].values)-np.log1p(rr[b+'_regular'].values)
        years0=rr.date.str[:4]
        yearly=pd.Series(log).groupby(years0).sum()
        d=reg.loc[k].cagr-reg.loc[b].cagr
        effects.append(dict(key=k,ref=b,cagr_delta=d,mdd_delta=reg.loc[k].max_drawdown-reg.loc[b].max_drawdown,
            annual_turnover_delta=reg.loc[k].turnover-reg.loc[b].turnover,months=len(f),up=sum(dif>1e-10),down=sum(dif< -1e-10),flat=sum(abs(dif)<=1e-10),
            net_log=log.sum(),best_month=f.entry.iloc[int(dif.argmax())],best_log=max(dif),no_best_month_wealth=np.expm1(log.sum()-max(dif)),
            best_year=yearly.idxmax(),no_best_year_wealth=np.expm1(log.sum()-yearly.max())))
    save(out/'mechanism.csv',effects)
    # Compare each confirmed cut with the no-sale clock, separating overlapping legs from calendar episodes.
    events=[];exits=[]
    for k in s.key.unique():
        sub=tg[tg.key==k].set_index('signal')
        tr=tx[tx.key==k].set_index('signal')
        for r in s[(s.key==k)&(s.after>s.before)].itertuples():
            j=SY.index(r.asset);t=loc[r.decision]
            end=next((int(h+1)for h in a.marks if h>t),None)
            h=min(len(a.days)-1,t+6)
            look=a.op[end,j]/a.op[t+1,j]-a.op[end,6]/a.op[t+1,6] if end else None
            qty=sub.at[r.decision,'withdraw_'+r.asset]
            events.append(dict(key=k,asset=r.asset,decision=r.decision,execution=r.execution,level=r.after,approved=sub.at[r.decision,'approved_'+r.asset],
                actual_target_reduction=qty,trade_usd=tr.at[r.decision,r.asset],mfe=r.mfe,giveback=r.giveback,
                next_open_excess=look,month_end=a.days[end] if end else '',five_day_excess=a.op[h,j]/a.op[t+1,j]-a.op[h,6]/a.op[t+1,6] if t+6<len(a.days) else None))
    save(out/'stop_legs.csv',events)
    # Reconstruct overlapping-window free account-level episodes.
    led=read(out/'ledger.csv.gz')
    overnight=a.op[a.start:]/a.cl[a.start-1:-1];day=a.cl[a.start:]/a.op[a.start:]
    def account(k):return episode.inventory(led[led.key==k],a.dates,overnight,day)
    active=account('XC');placebo=account('XC4')
    for l,h in zip(a.marks,list(a.marks[1:])+[len(a.days)-1]):
        picked=[v for v in events if v['key']=='XC' and l<=loc[v['decision']]<h and v['actual_target_reduction']>1e-9]
        if not picked:continue
        i=loc[picked[0]['execution']]-a.start
        j=h+1-a.start
        new=episode.decompose(active,placebo,i,j);old=episode.decompose(placebo,placebo,i,j)
        complete=j<len(a.dates)
        if complete:
            for v,f in [(new,active),(old,placebo)]:
                for name in ('net','cost'):v[name]-=f['cost'][j]
        exits.append(dict(start=a.dates[i],end=a.dates[j] if complete else '',complete=int(complete),hits=len(picked),
                         relative_log=new['net']-old['net'],fee_log=new['cost']-old['cost'],
                         down_log=new['down']-old['down'],up_log=new['up']-old['up']))
    save(out/'stop_cycles.csv',exits)
    print('PASS',len(zz),'asset decisions',len(events),'level increases',len(exits),'clock pairs')
if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('--out',type=Path,default=base/'replay')
    run(cli.parse_args().out)
