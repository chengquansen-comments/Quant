"""Paired counterfactual attribution, event windows and uncertainty."""
from optimize import *
def analyze(out):
    check_files();a.build()
    load=lambda name:read(out/(name+'.csv'))
    ret=read(out/'returns.csv.gz');led=read(out/'ledger.csv.gz')
    d=a.dates;n=len(d);T=years(d)
    guard=a.guard[a.start-1:-1];edges=episode.spans(guard);assert len(edges)==25
    overnight=a.op[a.start:]/a.cl[a.start-1:-1];day=a.cl[a.start:]/a.op[a.start:]
    records=[];attribution=[];boot=[];comparison=[];influence=[];state=[]
    tgs=load('targets')
    stress=read(origin/'parent/windows.csv').window.tolist()[3:]
    def match(r,target,cap=1.):
        lo=0.;hi=cap
        for _ in range(60):
            k=(lo+hi)/2
            if (a.rf+(r-a.rf)*k).std()<=target:lo=k
            else:hi=k
        return lo
    def attributed(k):
        f=led[led.key==k]
        assert np.array_equal(d,f.date.values)
        ledger=episode.inventory(f,d,overnight,day)
        y=ledger['overnight_legs']+ledger['intraday_legs']
        z=np.c_[y,ledger['cost']]
        np.testing.assert_allclose(z.sum(1),ledger['net'],atol=1e-10)
        return ledger,z
    for k in versions:
        if k=='X1':continue
        b='X1'
        adj,con=attributed(k);ref,basecon=attributed(b)
        change=con-basecon
        diff=adj['net']-ref['net']
        # Paired log wealth, preserving overnight ownership and the two boundary fees.
        def account(tag,x):
            return dict(key=k,ref=b,window=tag,log_diff=x.sum(),**dict(zip(SY+['fees'],x)))
        for j,(l,h) in enumerate(edges):
            c=episode.decompose(adj,ref,l,h)
            r=episode.decompose(ref,ref,l,h)
            z=np.r_[c['legs']-r['legs'],c['cost']-r['cost']]
            assert abs(z.sum()-(c['net']-r['net']))<1e-10
            span=a.op[a.start+h]/a.op[a.start+l]-1
            records.append(dict(**account('guard'+str(j+1),z),entry=d[l],exit=d[h],length=h-l,
                dbc_return=span[4],bil_return=span[6],underlying_spread=span[4]-span[6],
                new_return=np.expm1(c['net']),old_return=np.expm1(r['net']),delta=np.expm1(c['net'])-np.expm1(r['net']),
                remaining_log=diff.sum()-z.sum()))
        subtotal=pd.DataFrame([rec for rec in records if rec['key']==k])[SY+['fees']].sum().values
        attribution.extend([account('protected',subtotal),account('outside',change.sum(0)-subtotal),account('full',change.sum(0))])
        assert abs(sum(subtotal)-sum(r['log_diff'] for r in records if r['key']==k))<1e-9
        for title,mask in {**a.win,**{str(y):a.yr==y for y in np.unique(a.yr)}}.items():
            attribution.append(account(title,change[mask].sum(0)))
            if title in stress or title.isdecimal():
                influence.append(dict(key=k,ref=b,scope='year' if title.isdecimal() else 'fixed',period=title,
                 contribution=diff[mask].sum(),remaining_log=diff[~mask].sum(),remaining_wealth=np.expm1(diff[~mask].sum())))
        x=led[led.key==k];y=led[led.key==b];tg=tgs[(tgs.key==k)&(tgs.guard==1)]
        gt=tgs[tgs.key==k]
        state.append(dict(key=k,guard_orders=len(tg),total_orders=len(gt),bond_days=int((gt.defense_move>1e-9).sum()),
            avg_bond_move=gt.defense_move.mean(),max_bond_move=gt.defense_move.max(),
            scale_days=int((gt.coefficient<1.-1e-9).sum()),mean_reduction=1-gt.coefficient.mean(),
            peak_before=gt.pre_loss.max(),peak_final=gt.final_loss.max(),worst_any=gt.worst.max(),
            before_limit_drift=int((gt.raw_rc>gt.limit+1e-8).sum()),realized_stock=(x.SPY+x.QQQ).mean(),
            realized_bil=x.BIL.mean(),**{j:float(x[j].mean()-y[j].mean()) for j in SY}))
        for m in costs:
            r=ret[k+'_'+m].values;s=ret[b+'_'+m].values
            sigma=min(r.std(),s.std())
            for kind in (['raw','vol','funds'] if m=='regular' else ['raw','vol']):
                u=v=1.
                if kind=='vol':
                    u=match(r,sigma);v=match(s,sigma)
                if kind=='funds':
                    g1=1-x.BIL.mean();g2=1-y.BIL.mean();u=min(g1,g2)/g1;v=min(g1,g2)/g2
                lhs=a.risk(a.rf+u*(r-a.rf),a.win['全期']);rhs=a.risk(a.rf+v*(s-a.rf),a.win['全期'])
                if kind=='vol':assert abs(lhs['volatility']-rhs['volatility'])<1e-10
                comparison.append(dict(key=k,ref=b,mode=m,match=kind,factor=u,base_factor=v,cagr=lhs['cagr'],base_cagr=rhs['cagr'],
                    delta=lhs['cagr']-rhs['cagr'],vol=lhs['volatility'],base_vol=rhs['volatility'],dd=lhs['max_drawdown'],base_dd=rhs['max_drawdown']))
    paths=list(versions)
    L=np.log1p(ret[[k+'_regular' for k in paths]].values)
    ann=np.expm1(L.sum(0)/T)
    prefix=np.vstack([np.zeros(len(paths)),np.tile(L,(2,1)).cumsum(0)])
    basecol=paths.index('X1')
    for block in (21,63,126):
        rng=np.random.default_rng(51130)
        length=np.minimum(block,n-np.arange(0,n,block))
        draws=[]
        for _ in range(100):
            ix=rng.integers(n,size=(100,len(length)))
            draws.append(np.expm1((prefix[ix+length]-prefix[ix]).sum(1)/T))
        c=np.vstack(draws)
        delta=c-c[:,[basecol]];real=ann-ann[basecol]
        radius=np.quantile(abs(delta[:,2:]-real[None,2:]).max(axis=1),.95)
        for j,k in enumerate(paths):
            if k=='X1':continue
            lo,hi=np.quantile(delta[:,j],[.025,.975])
            boot.append(dict(key=k,ref='X1',block=block,n=10000,delta=real[j],lo=lo,hi=hi,positive=(delta[:,j]>0).mean(),
                adj_lo=real[j]-radius if j>=2 else None,adj_hi=real[j]+radius if j>=2 else None))
    for f,z in [('episodes',records),('attribution',attribution),('bootstrap',boot),('matched',comparison),('leave_out',influence),('changes',state)]:
        save(out/(f+'.csv'),z)
    print('PASS',len(records),'reconciled pairs')
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,default=base/'replay')
    analyze(parser.parse_args().out)

