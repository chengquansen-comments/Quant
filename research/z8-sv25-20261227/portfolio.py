"""J01 linkage and event diagnostics on the completed simulated portfolios."""
from measure_sv import *
def intervals(v):
    peak=low=0
    for i in range(1,len(v)+1):
        if i==len(v) or v[i]>=v[peak]*(1-1.e-12):
            if v[low]<=.9*v[peak]:yield peak,low,i
            peak=low=i
        elif v[i]<v[low]:low=i
def contributions(z):
    x=z['legs'];r=x.sum(1)
    return x*np.divide(np.log1p(r),r,where=r!=0,out=np.ones_like(r))[:,None]
def full(d,stress=None):
    meta=read(d/'protocol.json')
    J=meta['baseline'];K=meta['parameters']['primary'];A=meta['parameters']['secondary']
    aux,data=reader(d);ds=aux['dates'].tolist();table=defaultdict(list)
    for (c,k,t),z in data.items():
        ref=data.get((c,J,t),data[c,J,'normal'])
        n=len(z['nav'])-1;dates=ds[-n-1:]
        assert len(ref['nav'])==n+1
        ticks=(date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days
        info=dict(cost=c,key=k,case=t)
        for p in [z,ref]:
            v=p['nav'];np.testing.assert_allclose(np.diff(v)/v[:-1],p['legs'].sum(1),atol=1e-9)
            assert min(v)>0
        delta=contributions(z)-contributions(ref);gain=delta.sum(1);relative=z['nav'][-1]/ref['nav'][-1]-1
        assert abs(np.expm1(gain.sum())-relative)<1.e-8
        m=wealth(dates,z['nav'],ref['nav'],z['cal'])
        m.update(gross=z['gross'].sum(1).mean(),v7gross=z['gross'][:,1].mean(),turn=z['turn'].sum()*365.25/ticks,
               crypto_log=delta[:,0].sum(),v7_log=delta[:,1].sum(),third_log=delta[:,2].sum())
        if 'book'in z:
            b=z['book'];s=z['target'];f=z['filled'].sum(0);v=z['legs'][:,1];y=ref['legs'][:,1]
            assert min(b[:,0]-np.maximum(b[:,3],b[:,4]))>=-1.e-9
            capital=np.full(n,75000.)if t in ('fixed','native')else z['nav'][:-1]
            op=np.maximum(abs(s),abs(np.vstack((s[0],z['held'][:-1]))*np.r_[1.,capital[:-1]/capital[1:]][:,None]))
            upper=op[:,:6].sum(1)*.15+(op[:,6]+b[:,0])*.05
            m.update(sector=3*(s[:,5]-s[:,4]).mean(),reserve=b[:,0].mean(),fee=z['fees'][:,0].sum(),
                    funding=z['fees'][:,1].sum(),transfer_fee=b[:,10].sum(),third_fee=b[:,9].sum(),
                    v7_fill=ratio(f[1,1],f[1,0]),v7_requested=f[1,0],v7_filled=f[1,1],overlap=max(upper[1:]),
                    fire=ratio(v[y>0].sum(),y[y>0].sum()),missing_days=np.count_nonzero(abs(s[:,4:]-ref['target'][:,4:]).sum(1)>1.e-9))
            if stress is not None:
                press=stress(z['held'],capital)
                m.update(peak=max(press),over85=sum(press>.85))
            nav=aux[c+'v7'][-n-1:]
            events=[i for _,i,_ in intervals(nav) if i+3<=n]
            m.update(recovery_n=len(events),recovery3=np.mean([(v[i:i+3]-y[i:i+3]).sum()for i in events])if events else None)
        table['metrics'].append(dict(**info,**m))
        if t in ('normal','fixed','native'):
            years=np.array([d[:4]for d in dates[:-1]]);before=np.array([d<'2025-09-05'for d in dates[:-1]])
            r=np.diff(ref['nav']);u=ref['nav'][:-1]<np.maximum.accumulate(ref['nav'][:-1])
            for name,on in [('pre',before),('post',~before),('up',r>0),('down',r<0),('rebound',u&(r>0)),
                            *[(yr,yr==years)for yr in np.unique(years)]]:
                if on.any():
                    table['periods'].append(dict(**info,period=name,n=sum(on),relative=np.expm1(gain[on].sum()),
                      crypto_log=delta[on,0].sum(),v7_log=delta[on,1].sum(),third_log=delta[on,2].sum()))
            if k in (A,K):
                for i in range(n):
                    table['daily'].append(dict(**info,day=dates[i],end=dates[i+1],base=ref['legs'][i,1],v7=z['legs'][i,1],
                       net=z['legs'][i].sum(),dlog=gain[i],target_diff=abs(z['target'][i,4:]-ref['target'][i,4:]).sum(),
                       reserve=z['book'][i,0],reference_reserve=ref['book'][i,0]))
    for c in ('main','stress'):
        for k in (K,A):
            q=data[c,k,'normal'];ref=data[c,J,'normal']
            prev=np.r_[0.,(q['legs']-ref['legs']).sum(1)]
            floor=np.minimum(q['gross'].mean(0),ref['gross'].mean(0))
            def match(p):
                mean=p['gross'].mean(0)
                v=p['legs']@np.divide(floor,mean,where=mean>0,out=np.ones_like(floor))
                return np.r_[1.,np.cumprod(1+v)]
            matched=match(q)[-1]/match(ref)[-1]-1
            x=np.log(q['nav']/ref['nav']);groups=meta['parameters']['events']
            inc=np.array([x[b]-x[a]for a,b in groups])
            shares=np.sort(inc[inc>1e-12])[::-1]
            table['composition'].append(dict(cost=c,key=k,relative=np.expm1(x[-1]),equal_gross=matched,positive=len(shares),
                   top1=ratio(sum(shares[:1]),sum(shares)),top3=ratio(sum(shares[:3]),sum(shares)),
                   omit_arithmetic=np.expm1(x[-1]-max(inc)),largest_start=ds[groups[inc.argmax()][0]]))
    for c in ('main','stress'):
        for t,alias in [('walk0','walk'),('walk504','roll')]:data[c,K,alias]=data[c,K,t]
    return table,data,ds

