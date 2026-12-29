"""后验归因、配对区间、压力与收益边界；不改变交易。"""
from study import *
def evaluate(out):
    a.build()
    def readout(f):return read(out/(f+'.csv'))
    d=a.dates;n=len(d);t=years(d)
    rr=read(out/'returns.csv.gz')
    info=readout('results')
    valid=info[info.window=='full']
    z=valid[valid['mode']=='regular'].set_index('key')
    names=z.index.tolist()
    assert names==KEYS
    df=read(out/'ledger.csv.gz')
    subset=readout('targets')
    sections=read(ROOT/'parent/windows.csv')
    periods={str(y):a.yr==y for y in np.unique(a.yr)}
    event=sections.window.to_list()[3:]
    refs=['WALK','L01']
    idxs=[names.index(k)for k in refs]
    returns={m:rr[[k+'_'+m for k in names]].values for m in COSTS}
    r=returns['regular'];lg=np.log1p(r)
    ann=np.expm1(lg.sum(0)/t)
    np.testing.assert_allclose(ann,z.cagr,rtol=1.e-10)
    slices=[];leave=[];equal=[];effects=[];link=[];bands=[];rank=[];periods5=[]
    def shrink(v,goal):
        if v.std()<=goal+1.e-15:return 1.,v
        low=0.;high=1.
        for _ in range(55):
            mid=(low+high)/2
            if (a.rf+mid*(v-a.rf)).std()<=goal:low=mid
            else:high=mid
        return low,a.rf+low*(v-a.rf)
    for j,k in enumerate(names):
        h=df[df.key==k];before=np.r_[1e5,h.nav.values[:-1]]
        dollars=h[['pnl_'+s for s in SY]].values
        pnl=np.c_[dollars,-h.fee.values]/before[:,None]
        v=r[:,j]
        frac=np.divide(lg[:,j],v,out=np.ones_like(v),where=v!=0.)
        linked=pnl*frac[:,None]
        assert abs(linked.sum()-lg[:,j].sum())<1e-9
        link.append(linked)
        for label,mask in {**a.win,**periods}.items():
            stats=a.risk(v,mask)
            slices.append(dict(key=k,window=label,**stats,vs_walk=lg[mask,j].sum()-lg[mask,idxs[0]].sum(),vs_ref=lg[mask,j].sum()-lg[mask,idxs[1]].sum()))
            if label in periods or label in event:
                for b in idxs:
                    g=lg[:,j]-lg[:,b]
                    leave.append(dict(key=k,ref=names[b],kind='year' if label in periods else 'event',name=label,log_change=g[mask].sum(),ex_wealth=np.expm1(g[~mask].sum())))
        for b in idxs:
            goal=min(v.std(),r[:,b].std())
            p,x=shrink(v,goal);q,y=shrink(r[:,b],goal)
            assert abs(x.std()-y.std())<1.e-12
            delta=a.risk(x,a.win['全期']);ref=a.risk(y,a.win['全期'])
            equal.append(dict(key=k,ref=names[b],scale=p,ref_scale=q,**delta,ref_cagr=ref['cagr'],gain=delta['cagr']-ref['cagr']))
        worst=np.argsort(v)[:int(np.ceil(.05*n))]
        for c,sym in enumerate(SY+['fee']):
            effects.append(dict(key=k,asset=sym,mean_weight=h[sym].mean() if c<7 else None,annual_log=linked[:,c].sum()/t,tail_contribution=-pnl[worst,c].mean(),pnl=(pnl[:,c]*before).sum()))
    save(out,'slices',slices);save(out,'influence',leave);save(out,'equal_vol',equal);save(out,'contribution',effects)
    bridge=[]
    for j,k in enumerate(names):
        for b in idxs+[names.index('L02c'),names.index('L07c'),names.index('L08d')]:
            delta=(link[j]-link[b]).sum(0)/t
            bridge.append(dict(key=k,ref=names[b],net_log=delta.sum(),fee_effect=delta[-1],asset_effect=delta[:-1].sum(),**dict(zip(SY,delta[:-1]))))
    save(out,'bridge',bridge)
    cross=[]
    for m,R in returns.items():
        value=lambda k:np.log1p(R[:,names.index(k)]).sum()/t
        w=value('WALK');e=value('L09a');f=value('L07');q=value('L09')
        cross.append(dict(mode=m,engine=e-w,defense=f-w,interaction=q-f-e+w,combined=q-w))
    save(out,'interaction',cross)
    for length in (21,63,126):
        rng=np.random.default_rng(3103)
        block=np.minimum(length,n-np.arange(0,n,length))
        c=np.vstack([np.zeros(len(names)),np.tile(lg,(2,1)).cumsum(0)])
        sim=[]
        for _ in range(100):
            start=rng.integers(n,size=(100,len(block)))
            sim.append(np.expm1((c[start+block]-c[start]).sum(1)/t))
        sim=np.vstack(sim)
        radius=np.quantile(np.maximum.reduce([abs((sim[:,4:]-sim[:,[b]])-(ann[4:]-ann[b])).max(1)for b in idxs]),.95)
        for b in idxs:
            for j,k in enumerate(names):
                if j==b:continue
                edge=sim[:,j]-sim[:,b];point=ann[j]-ann[b]
                lo,hi=np.quantile(edge,[.025,.975])
                bands.append(dict(key=k,ref=names[b],block=length,n=10000,seed=3103,gain=point,lo=lo,hi=hi,adj_lower=point-radius,adj_upper=point+radius,positive=(edge>0).mean()))
    save(out,'bootstrap',bands)
    summary=[]
    for j,k in enumerate(names):
        row=z.loc[k]
        c=valid[valid.key==k].set_index('mode')
        stress=c.loc[['high','shares','weight']]
        pressures=valid[valid.key=='L01'].set_index('mode').loc[stress.index]
        target=bool(row.cagr>=.15 and row.max_drawdown<=.10)
        pass_stress=bool((stress.max_drawdown<=.10).all() and (stress.cagr>pressures.cagr+1.e-12).all())
        pos=sum((lg[ix,j]-lg[ix,idxs[1]]).sum()>1.e-12 for ix in [a.win['2008-15'],a.win['2016-20'],a.win['2021起']])
        def biggest(label):
            return max([u for u in leave if u['key']==k and u['ref']=='L01' and u['kind']==label],key=lambda u:u['log_change'])
        ev=biggest('event');yr=biggest('year')
        eq=next(q['gain']for q in equal if q['key']==k and q['ref']=='L01')
        lo=next((q['adj_lower']for q in bands if q['key']==k and q['ref']=='L01' and q['block']==63),0.)
        proof=bool(target and row.daily_es95<=BOUND and pass_stress and eq>0 and lo>0 and ev['ex_wealth']>0 and yr['ex_wealth']>0 and pos>=2 and row.role!='posthoc')
        candidate=dict(loop=row['loop'],key=k,name=row['name'],version=row.version,role=row.role,both=target,stable=proof,terminal=1e5*np.exp(lg[:,j].sum()),
            cagr_gap=.15-ann[j],drawdown_space=.10-row.max_drawdown,rate20=c.loc['high','cagr'],dd20=c.loc['high','max_drawdown'],lag_dd=stress.max_drawdown.max(),
            positive_segments=pos,best_year=yr['name'],ex_year=yr['ex_wealth'],best_event=ev['name'],ex_event=ev['ex_wealth'],matched_vs_L01=eq,adj_low_vs_L01=lo)
        for f in ['cagr','max_drawdown','daily_es95','volatility','sortino','calmar','sharpe','turnover','beta','stock','BIL']:
            candidate[f]=row[f]
            for ref in refs:candidate['vs_'+ref+'_'+f]=row[f]-z.loc[ref,f]
        summary.append(candidate)
    save(out,'screen',summary)
    # 事后选择上界只对给定的已扣费子账户净值成立。
    oracles=[];mt=[];months=np.array([q[:7]for q in d])
    for family,mask in [('fixed',((V['loop']<=8)&(V.role!='posthoc'))),('primary',V.role=='primary'),('all_causal',V.role!='posthoc')]:
        choices=np.flatnonzero(mask.values);best=np.zeros(n)
        for mo in sorted(set(months)):
            flags=months==mo
            total=lg[flags][:,choices].sum(0)
            winner=choices[np.argmax(total)]
            best[flags]=lg[flags,winner]
            mt.append(dict(family=family,month=mo,retroactive_best=names[winner],selected_log=total.max(),count=len(choices)))
        oracles.append(dict(family=family,accounts=len(choices),**a.risk(np.expm1(best),a.win['全期'])))
    save(out,'hindsight',oracles);save(out,'hindsight_months',mt)
    # 固定菜单的非支配点。两项事后资金匹配不参与。
    rank=z[z.role!='posthoc'].sort_values(['max_drawdown','cagr'],ascending=[True,False])
    front=rank[rank.cagr>rank.cagr.cummax().shift(fill_value=-1)+1e-12]
    save(out,'frontier',front.reset_index())
    print('PASS',len(names),'paths, within DD',int(sum(z.max_drawdown<=.10)),'successes',int(sum(z.target)))
if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('--out',type=Path,default=ROOT/'replay')
    evaluate(cli.parse_args().out)

