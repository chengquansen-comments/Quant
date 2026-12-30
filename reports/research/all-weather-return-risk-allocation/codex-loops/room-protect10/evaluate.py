from pathlib import Path
"""Audit risk-credit routing, pressure windows, independent return differences and timing."""
from protect import a,root,V,keys,anchors,costs,bound,years,SY,save,gz,read
import pandas as pd, numpy as np, argparse,json
def series(v):
    return np.flatnonzero(np.diff(np.r_[0,v.astype(int),0])).reshape(-1,2)
def compute(out):
    a.build()
    def get(n):return read(out/(n+'.csv'))
    def export(n,z):return save(out/(n+'.csv'),z)
    dates=a.dates;n=len(dates);T=years(dates)
    rr=read(out/'returns.csv.gz')
    r={m:rr[[k+'_'+m for k in keys]].values for m in costs}
    ret=r['regular'];logs=np.log1p(ret);ann=np.expm1(logs.sum(axis=0)/T)
    info=get('results');info=info[info.window=='full']
    z=info[info['mode']=='regular'].set_index('key')
    np.testing.assert_allclose(ann,z.loc[keys].cagr,rtol=0,atol=1.e-10)
    led=read(out/'ledger.csv.gz')
    daily={k:v for k,v in led.groupby('key',sort=False)}
    day=read(out/'states.csv.gz')
    transfers=get('transfer')
    trg=get('targets')
    shocks=.01*np.array([[-20,5,2.5,-10,-15,-20,0],[-15,-20,-10,-10,5,-15,0],[-10,-15,-7.5,5,15,-10,0],[-15,-10,-5,-10,-10,-15,0]])
    ts=get('training');pick=get('selection');audit={}
    for i,v in ts.iterrows():
        t=(a.yr>=v.year-(3 if v.key=='P10a' else 7 if v.key=='P10b' else 5))&(a.yr<v.year)
        assert dates[t][0]==v['first'] and dates[t][-1]==v['last']
        vals=[];ok=True
        for m in ('regular','high'):
            p=a.risk(r[m][:,keys.index(v.source)],t)
            ok &= p['max_drawdown']<=.1 and p['daily_es95']<=bound
            vals.append(p['cagr'])
        assert abs(v.score-min(vals))<1e-10 and v.eligible==ok
    for v in pick.itertuples():
        q=ts[(ts.key==v.key)&(ts.year==v.year)&(ts.eligible==1)].sort_values('score',ascending=False,kind='stable')
        assert v.selected==(q.source.iloc[0] if len(q) else 'L01')
        assert v.eligible==len(q)
        f=trg[trg.execution.str.startswith(str(v.year))]
        m=f[f.key==v.key]
        assert set(m.source)=={v.selected}
        np.testing.assert_allclose(m[SY].values,f[f.key==v.selected][SY].values,rtol=0,atol=1e-10)
    audit.update(training=len(ts),picks=len(pick))
    # No double-counting of a target carried across many events.
    amounts=[];recipients=[]
    for k,g in transfers.groupby('key'):
        assert max(abs(g.cash-g.momentum-g.delayed))<1.e-10
        assert (g.sent<=g.cash+1e-9).all()
        if k!='P02c':assert (g.net_var_used<=g.release_var+1.e-12).all()
        for row in g.itertuples():
            guards=set(row.protected.split()) if isinstance(row.protected,str)else set()
            for sym in guards:assert getattr(row,'in_'+sym)<1.e-10
        def fraction(v,b):return v/b if b>1.e-10 else np.nan
        for group,mask in [('all',g.cash>=-1e-10),('monthly',g.signal.isin(a.days[t] for t in a.marks)),('active',g.cash>1.e-8)]:
            q=g[mask]
            if not len(q):continue
            amounts.append(dict(key=k,kind=group,n=len(q),released=int((q.cash>1.e-8).sum()),sent_days=int((q.sent>1.e-8).sum()),avg_available=q.cash.mean(),avg_momentum=q.momentum.mean(),avg_delay=q.delayed.mean(),avg_transfer=q.sent.mean(),avg_clamp=q.equity_clamp.mean(),cash_use=fraction(q.sent.sum(),q.cash.sum()),var_use=fraction(q.net_var_used.sum(),q.release_var.sum()),no_variance=int(((q.release_var<1e-15)&(q.cash>1e-8)).sum()),no_asset=int(((q.cash>1e-8)&q.eligible.isna()).sum())))
        for sym in SY[:6]:
            outw=g['out_'+sym];inw=g['in_'+sym]
            recipients.append(dict(key=k,asset=sym,out_dates=int((outw>1e-8).sum()),in_dates=int((inw>1e-8).sum()),avg_out=outw.mean(),avg_in=inw.mean(),in_share=fraction(inw.sum(),g.sent.sum())))
    export('funding',amounts);export('receivers',recipients)
    modes=[];events=[];times=[];legs=[];cashlayers=[]
    for k,b in day.groupby('key',sort=False):
        assert len(b)==n and b.decision.tolist()==a.days[a.start-1:-1]
        if k=='P05e':continue
        j=keys.index(k);comp=keys.index('P02' if k in ['P09','P09b','P09c'] else 'P01' if k=='P09a' else 'L02c')
        diff=logs[:,j]-logs[:,comp]
        st=b.scale.to_numpy()
        active=st<1.-1e-8;spans=series(active)
        months=b.decision.values
        modes.append(dict(key=k,ref=keys[comp],reduced_days=int(active.sum()),episodes=len(spans),deep_days=int((st<=.50).sum()),minimum=min(st),rebalance_count=int(sum(b.old_level!=b.new_level)),days_above_base=int(sum(diff[active]>0.)),active_log=diff[active].sum(),other_log=diff[~active].sum(),conditional_risk=1-z.loc[k,'BIL']))
        for i,(l,h) in enumerate(spans):
            right=h==n;rec=min(n,h+5)
            gross=diff[l:h];base=ret[l:h,comp]
            events.append(dict(key=k,ref=keys[comp],num=i+1,signal=months[l],entry=dates[l],last=dates[h-1],exit=dates[h] if h<n else '',open_end=int(right),days=h-l,
                      loss_day_delta=gross[base<0].sum(),up_day_delta=gross[base>=0].sum(),net_log=gross.sum(),after5_log=diff[h:rec].sum(),fees=daily[k].fee.values[l:h].sum(),delta_fee=daily[k].fee.values[l:h].sum()-daily[keys[comp]].fee.values[l:h].sum()))
        for x in b[b.old_level!=b.new_level].itertuples():
            ix=a.days.index(x.decision)+1-a.start
            times.append(dict(key=k,decision=x.decision,execution=dates[ix],from_level=x.old_level,to_level=x.new_level,scale=x.scale,shadow_dd=x.shadow_dd,own_dd=x.own_dd))
    export('risk_summary',modes);export('episodes',events);export('transitions',times)
    links=[];eq=[];leave=[];slices=[];shock=[];years0={str(y):a.yr==y for y in sorted(set(a.yr))}
    stress=read(root/'parent/windows.csv').window.tolist()[3:]
    def match(x,target):
        if x.std()<=target+1e-14:return x,1.
        l,h=0.,1.
        for _ in range(48):
            mid=(l+h)*.5
            if (a.rf+(x-a.rf)*mid).std()<=target:l=mid
            else:h=mid
        return a.rf+l*(x-a.rf),l
    for j,k in enumerate(keys):
        q=daily[k];v=ret[:,j]
        income=np.column_stack([q[['pnl_'+s for s in SY]].values,-q.fee.values])/np.r_[100000.,q.nav.values[:-1],][:,None]
        assert np.max(abs(income.sum(1)-v))<1e-10
        link=income*np.divide(logs[:,j],v,out=np.ones(n),where=v!=0)[:,None]
        links.append(link)
        for name,mask in {**a.win,**years0}.items():
            stats=a.risk(v,mask)
            slices.append(dict(key=k,window=name,**stats,log_vs_base=logs[mask,j].sum()-logs[mask,1].sum(),log_vs_70=logs[mask,j].sum()-logs[mask,2].sum()))
            if name in stress or name in years0:
                for b in [1,2]:
                    diff=logs[:,j]-logs[:,b]
                    leave.append(dict(key=k,ref=keys[b],kind='year' if name in years0 else 'event',name=name,edge=diff[mask].sum(),ex_wealth=np.expm1(diff[~mask].sum())))
        for b in [0,1,2,keys.index('P01')]:
            target=min(v.std(),ret[:,b].std())
            u,x=match(v,target);f,y=match(ret[:,b],target)
            assert abs(u.std()-f.std())<1e-12
            c=a.risk(u,a.win['全期']);ref=a.risk(f,a.win['全期'])
            eq.append(dict(key=k,ref=keys[b],fraction=x,ref_fraction=y,ref_cagr=ref['cagr'],delta=c['cagr']-ref['cagr'],**c))
        for tag,weight in [('target',trg[trg.key==k][SY].values),('held',q[SY].values)]:
            loss=-weight@shocks.T
            for l,scenario in enumerate(['liquidity','rates','inflation','delever']):
                shock.append(dict(key=k,kind=tag,scenario=scenario,max_loss=loss[:,l].max(),mean=loss[:,l].mean(),above=int(sum(loss[:,l]>.1))))
    export('equal_vol',eq);export('influence',leave);export('windows',slices);export('stress',shock)
    bridge=[];inter=[]
    for j,k in enumerate(keys):
        for ref in ['WALK','L02c','L01','P01','P02','P01d','P05','P05e','P07c','P09e']:
            b=keys.index(ref);diff=links[j]-links[b];q=diff.sum(0)/T
            assert abs(q.sum()-(logs[:,j]-logs[:,b]).sum()/T)<1.e-10
            bridge.append(dict(key=k,ref=ref,annual_log=q.sum(),gross=q[:-1].sum(),**dict(zip(SY+['fee'],q))))
    for mode,U in r.items():
        val=lambda k:np.log1p(U[:,keys.index(k)]).sum()/T
        b=val('L02c');ar=val('P02');dr=val('P05');both=val('P09')
        inter.append(dict(mode=mode,asset=ar-b,day=dr-b,interaction=both-ar-dr+b,total=both-b,
            routing_only=ar-val('P01'),routing_in_risk=both-val('P09a'),routing_interaction=both-val('P09a')-ar+val('P01')))
    export('attribution',bridge);export('interaction',inter)

    # Paired circular blocks, family simultaneous bands; prior designs treated as seen.
    intervals=[];b1=keys.index('L02c');b2=keys.index('L01')
    for size in [21,63,126]:
        rng=np.random.default_rng(3103);length=np.minimum(size,n-np.arange(0,n,size))
        c=np.vstack([np.zeros(len(keys)),np.tile(logs,(2,1)).cumsum(0)])
        draws=[]
        for _ in range(100):
            starts=rng.integers(n,size=(100,len(length)))
            draws.append(np.expm1((c[starts+length]-c[starts]).sum(1)/T))
        draws=np.vstack(draws)
        radius=np.quantile(np.maximum.reduce([abs((draws[:,4:]-draws[:,[b]])-(ann[4:]-ann[b])).max(1) for b in (b1,b2)]),.95)
        for ref in ['L02c','L01','P01','P02','P05','P07','P09e']:
            b=keys.index(ref)
            for j,k in enumerate(keys):
                if b==j:continue
                q=draws[:,j]-draws[:,b];lo,hi=np.quantile(q,[.025,.975])
                delta=ann[j]-ann[b];adjust=radius if b in [b1,b2] and j>=4 else np.nan
                intervals.append(dict(key=k,ref=ref,block=size,delta=delta,lo=lo,hi=hi,adj_lo=delta-adjust,adj_hi=delta+adjust,positive=(q>0).mean()))
    export('bootstrap',intervals)
    summ=[];rank=[];influence=pd.DataFrame(leave)
    for j,k in enumerate(keys):
        h=z.loc[k];press=info[info.key==k].set_index('mode').loc[['high','shares','weight']]
        cmp=info[info.key=='L01'].set_index('mode').loc[['high','shares','weight']]
        reserve=bool((press.max_drawdown<=.1).all() and (press.cagr>cmp.cagr+1e-12).all())
        inc=next(t['delta'] for t in eq if t['key']==k and t['ref']=='L01')
        prior=next((t['adj_lo'] for t in intervals if t['key']==k and t['ref']=='L01' and t['block']==63),np.nan)
        positive=sum((logs[mask,j]-logs[mask,b2]).sum()>1e-12 for mask in (a.win['2008-15'],a.win['2016-20'],a.win['2021起']))
        g=influence[(influence.key==k)&(influence.ref=='L01')]
        best=lambda field:g[g.kind==field].nlargest(1,'edge').iloc[0]
        yr=best('year');ev=best('event')
        target=h.cagr>=.15 and h.max_drawdown<=.1
        stable=bool(target and h.daily_es95<=bound and positive>=2 and prior>0 and reserve and inc>0 and yr.ex_wealth>0 and ev.ex_wealth>0 and h.role not in ['posthoc','diagnostic'])
        row=dict(loop=h['loop'],key=k,name=h['name'],version=h.version,role=h.role,goal=target,stable=stable,capital=1.e5,terminal=1.e5*np.exp(logs[:,j].sum()),
           vol_match_vs70=inc,positive_segments=positive,over20_dd=press.loc['high','max_drawdown'],return20=press.loc['high','cagr'],cost_delay_max_dd=press.max_drawdown.max(),
           ex_year=yr.ex_wealth,ex_event=ev.ex_wealth,best_year=yr['name'],best_event=ev['name'],adjusted_floor=prior)
        for col in ['cagr','max_drawdown','sharpe','calmar','sortino','daily_es95','volatility','stock','beta','BIL','turnover']:
            row[col]=h[col]
            for b in anchors:row['vs_'+b+'_'+col]=h[col]-z.loc[b,col]
        summ.append(row)
    export('screen',summ)
    ranks=z[~z.role.isin(['posthoc','diagnostic'])].sort_values(['max_drawdown','cagr'],ascending=[True,False])
    export('frontier',ranks[ranks.cagr>ranks.cagr.cummax().shift(fill_value=-1)+1.e-12].reset_index())
    for key,ref in [('P05','P05f'),('P06','P06d'),('P07','P07d'),('P08','P08c')]:
        x=z.loc[key];y=z.loc[ref]
        cashlayers.append(dict(key=key,ref=ref,realized_risk=1-x.BIL,ref_risk=1-y.BIL,bill_gap=x.BIL-y.BIL,delta=x.cagr-y.cagr,dd_gain=y.max_drawdown-x.max_drawdown))
    export('matching',cashlayers)
    # Verify released funding against the independent eligible legs and official event states
    assert len(get('checkpoints'))==10
    five0=get('five');check=get('checkpoints')
    basefive=five0[five0['mode']=='regular'].set_index('key').loc[check.key]
    for col in ['wood5','wood21','false5','up','down','ulcer','longest','over10','es','turnover','BIL','cagr','max_drawdown']:
        np.testing.assert_allclose(basefive[col].values,check[col].values,atol=1.e-9,rtol=0)
    audit.update(reviewed=10,accounts=len(keys),target_pass=sum(bool(q['goal']) for q in summ),
                 within_drawdown=sum(q['max_drawdown']<=.10 for q in summ),primary_within_drawdown=sum(q['max_drawdown']<=.10 and q['role']=='primary' for q in summ))
    (out/'evaluation.json').write_bytes((json.dumps(audit,default=int,indent=2)+'\n').encode())
    print('PASS',audit)
if __name__=='__main__':
    cmd=argparse.ArgumentParser();cmd.add_argument('--out',type=Path,default=root/'replay');compute(cmd.parse_args().out)

