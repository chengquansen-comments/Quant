from pathlib import Path
"""Audit shock reductions, pressure windows, independent return differences and timing."""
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

    trg=get('targets')
    shocks=.01*np.array([[-20,5,2.5,-10,-15,-20,0],[-15,-20,-10,-10,5,-15,0],[-10,-15,-7.5,5,15,-10,0],[-15,-10,-5,-10,-10,-15,0]])
    ts=get('training');pick=get('selection');audit={}
    for i,v in ts.iterrows():
        t=(a.yr>=v.year-(3 if v.key=='S10a' else 7 if v.key=='S10b' else 5))&(a.yr<v.year)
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
    cashlayers=[];modes=[];times=[]
    for k,g in day.groupby('key',sort=False):
        assert len(g)==n and g.decision.tolist()==list(a.days[a.start-1:-1])
        lv=g.new_level.to_numpy()
        modes.append(dict(key=k,reduced_days=sum(lv>0),deep_days=sum(lv>=2),transitions=sum(g.old_level!=lv),gross_mean=1-z.loc[k,'BIL'],simulated=k in ['S09d','SHAM']))
        for i in np.flatnonzero(g.old_level.to_numpy()!=lv):
            x=g.iloc[i]
            times.append(dict(key=k,decision=x.decision,execution=dates[i],from_level=x.old_level,to_level=x.new_level,scale=x.scale,shadow_dd=x.shadow_dd,own_dd=x.own_dd))
    export('risk_summary',modes);export('transitions',times)
    for k in ['SHAM','S09d','S09','S06','S06a','S06b']:
        assert trg[trg.key==k].signal.tolist()==trg[trg.key=='P06'].signal.tolist()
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
                for b in [1,2,keys.index('P06'),keys.index('P07c')]:
                    diff=logs[:,j]-logs[:,b]
                    leave.append(dict(key=k,ref=keys[b],kind='year' if name in years0 else 'event',name=name,edge=diff[mask].sum(),ex_wealth=np.expm1(diff[~mask].sum())))
        for b in [0,1,2,4,5,9,keys.index('SHAM'),keys.index('S09c'),keys.index('S09d')]:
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
        for ref in ['WALK','L02c','L01','P06','P06d','SHAM','S01','S05','S07','S08','P07c','S09c','S09d']:
            b=keys.index(ref);diff=links[j]-links[b];q=diff.sum(0)/T
            assert abs(q.sum()-(logs[:,j]-logs[:,b]).sum()/T)<1.e-10
            bridge.append(dict(key=k,ref=ref,annual_log=q.sum(),gross=q[:-1].sum(),**dict(zip(SY+['fee'],q))))
    for mode,U in r.items():
        val=lambda k:np.log1p(U[:,keys.index(k)]).sum()/T
        for anchor,x,y,joint,topic in [
            ('L02c','P06','S08c','S08','slow + fast'),
            ('P06','S08','S05','S08d','slow + early'),
            ('P06','S08','S07','S08e','slow + repair'),
            ('L02c','S09c','P06','S09','capital + fast'),
            ('SHAM','S09d','P06','S09','capital + fast at fixed clock')]:
            b,ar,dr,both=map(val,[anchor,x,y,joint])
            inter.append(dict(mode=mode,topic=topic,anchor=anchor,x=x,y=y,joint=joint,
                delta_x=ar-b,delta_y=dr-b,interaction=both-ar-dr+b,total=both-b))
    export('attribution',bridge);export('interaction',inter)
    # Paired circular blocks, family simultaneous bands; prior designs treated as seen.
    intervals=[];b1=keys.index('L02c');b2=keys.index('P06')
    for size in [21,63,126]:
        rng=np.random.default_rng(3103);length=np.minimum(size,n-np.arange(0,n,size))
        c=np.vstack([np.zeros(len(keys)),np.tile(logs,(2,1)).cumsum(0)])
        draws=[]
        for _ in range(100):
            starts=rng.integers(n,size=(100,len(length)))
            draws.append(np.expm1((c[starts+length]-c[starts]).sum(1)/T))
        draws=np.vstack(draws)
        radius=np.quantile(np.maximum.reduce([abs((draws[:,4:]-draws[:,[b]])-(ann[4:]-ann[b])).max(1) for b in (b1,b2)]),.95)
        for ref in ['L02c','P06','P07c','SHAM','S01','S09c','S09d','P06d','L01']:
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
        cmp=info[info.key=='P06'].set_index('mode').loc[['high','shares','weight']]
        pool=get('results')
        gate=pool[(pool.key==k)&pool['mode'].isin(['regular','high'])]
        risk4=(gate.max_drawdown<=.1).all() and (gate.daily_es95<=bound).all()
        reserve=bool(risk4 and (press.max_drawdown<=.1).all() and (press.cagr>cmp.cagr+1e-12).all())
        inc=next(t['delta'] for t in eq if t['key']==k and t['ref']=='P06')
        prior=next((t['adj_lo'] for t in intervals if t['key']==k and t['ref']=='P06' and t['block']==63),np.nan)
        positive=sum((logs[mask,j]-logs[mask,b2]).sum()>1e-12 for mask in (a.win['2008-15'],a.win['2016-20'],a.win['2021起']))
        g=influence[(influence.key==k)&(influence.ref=='P06')]
        best=lambda field:g[g.kind==field].nlargest(1,'edge').iloc[0]
        yr=best('year');ev=best('event')
        target=h.cagr>=.15 and h.max_drawdown<=.1
        stable=bool(target and h.daily_es95<=bound and positive>=2 and prior>0 and reserve and inc>0 and yr.ex_wealth>0 and ev.ex_wealth>0 and h.role not in ['posthoc','diagnostic'])
        row=dict(loop=h['loop'],key=k,name=h['name'],version=h.version,role=h.role,risk_both_windows_both_costs=risk4,pressure_pass=reserve,goal=target,stable=stable,capital=1.e5,terminal=1.e5*np.exp(logs[:,j].sum()),
           vol_match_vs_P06=inc,positive_segments=positive,over20_dd=press.loc['high','max_drawdown'],return20=press.loc['high','cagr'],cost_delay_max_dd=press.max_drawdown.max(),
           ex_year=yr.ex_wealth,ex_event=ev.ex_wealth,best_year=yr['name'],best_event=ev['name'],adjusted_floor=prior)
        for col in ['cagr','max_drawdown','sharpe','calmar','sortino','daily_es95','volatility','stock','beta','BIL','turnover']:
            row[col]=h[col]
            for b in anchors+['P06','P07c']:row['vs_'+b+'_'+col]=h[col]-z.loc[b,col]
        summ.append(row)
    export('screen',summ)
    ranks=z[~z.role.isin(['posthoc','diagnostic'])].sort_values(['max_drawdown','cagr'],ascending=[True,False])
    export('frontier',ranks[ranks.cagr>ranks.cagr.cummax().shift(fill_value=-1)+1.e-12].reset_index())
    for key,ref in [('P06','P06d'),('P06','SHAM'),('P06','L02c'),('S01','P06'),('S09','S09c'),('S09','S09d'),('S09e','S09c')]:
        x=z.loc[key];y=z.loc[ref]
        cashlayers.append(dict(key=key,ref=ref,realized_risk=1-x.BIL,ref_risk=1-y.BIL,bill_gap=x.BIL-y.BIL,delta=x.cagr-y.cagr,dd_gain=y.max_drawdown-x.max_drawdown))
    export('matching',cashlayers)
    # Check the ten round checkpoints against the independent final five-element pass
    assert len(get('checkpoints'))==10
    five0=get('five');check=get('checkpoints')
    basefive=five0[five0['mode']=='regular'].set_index('key').loc[check.key]
    for col in ['wood5','wood21','false5','up','down','ulcer','longest','over10','es','turnover','BIL','cagr','max_drawdown']:
        np.testing.assert_allclose(basefive[col].values,check[col].values,atol=1.e-9,rtol=0)
    audit.update(reviewed=10,accounts=len(keys),target_pass=sum(bool(q['goal']) for q in summ),
                 within_drawdown=sum(q['max_drawdown']<=.10 for q in summ),primary_within_drawdown=sum(q['max_drawdown']<=.10 and q['role']=='lead' for q in summ))
    (out/'evaluation.json').write_bytes((json.dumps(audit,default=int,indent=2)+'\n').encode())
    print('PASS',audit)
if __name__=='__main__':
    cmd=argparse.ArgumentParser();cmd.add_argument('--out',type=Path,default=root/'replay');compute(cmd.parse_args().out)

