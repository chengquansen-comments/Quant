"""MS211-214 phase comparisons and cash attribution, daily NAV verification."""
from .z8_mua_fit import *
modes=['raw','risk']
def report0(tab,c,pp,k,mode,name):
    x,b=pp[k],pp[name]
    common=dict(cost=c,key=k,mode=mode,ref=name)
    delta=np.diff(np.log(x['nav']/b['nav']));delta[abs(delta)<1.e-12]=0.
    for ph,(l,r) in phases.items():
        if mode=='clean'and l<cut:continue
        tag=dict(**common,phase=ph)
        target=a.metric(x,b,l,r);orig=a.metric(b,b,l,r)
        tab['metrics'].append(dict(**tag,first=dates[l],end=dates[r],refCM=orig['calmar'],refYear=orig['cagr'],refDD=orig['dd'],refSort=orig['sortino'],refN20=orig['n20'],refD20=orig['d20'],vol=vol(x,l,r),refVol=vol(b,l,r),**target))
        if ph in ('full','pre','actual','dual','post','late','lateTwo','native94'):
            for width in (126,252):
                if r-l<width:continue
                for tail in (False,True):
                    q=rb.windows(dates[l:r+1],x['nav'][l:r+1],b['nav'][l:r+1],width,tail)
                    tab['windows'].append(dict(**tag,width=width,tail=int(tail),wins=q['wins'],n=q['count'],joint=sum(v['joint']for v in q['rows']),remainder=q['remainder'],status=q['status']))
                    for v in q['rows']:tab['window_detail'].append(dict(**tag,width=width,tail=int(tail),**v))
        cur=x['rows'][l:r];base=b['rows'][l:r]
        flows=(cur[:,:3]-base[:,:3])*S
        levels=cur[:,4:7].mean(0)/np.maximum(base[:,4:7].mean(0),1.e-10)
        fixed=base[:,:3]*levels
        res=(1.-cur[:,7])/(1.-base[:,7])
        paired=base[:,:2].sum(1)*res+base[:,2]
        rev=cur[:,:2].sum(1)/res+cur[:,2]
        compound=lambda v:np.exp(sum(np.log1p(v)))
        cash=flows.sum(0);nom=compound(cur[:,:3].sum(1))/compound(fixed.sum(1))-1.
        # Exact additive attribution of relative log growth under two net paths.
        left=cur[:,:3].sum(1);right=base[:,:3].sum(1)
        tilt=np.divide(np.log1p(left)-np.log1p(right),left-right,out=1./(1.+left),where=abs(left-right)>1.e-12)
        log=tilt@(flows/S)
        assert abs(log.sum()-np.log1p(target['relative']))<1.e-8
        tab['allocation'].append(dict(**tag,crypto=cash[0],semi=cash[1],third=cash[2],total=sum(cash),logCrypto=log[0],logSemi=log[1],logThird=log[2],equalNom=nom,nomResidual=max(abs((base[:,4:7]*levels).mean(0)-cur[:,4:7].mean(0))),sameReserve=compound(left)/compound(paired)-1.,atBaseReserve=compound(rev)/compound(right)-1.,reserveResidual=max(abs((1.-base[:,7])*res-(1.-cur[:,7]))),deltaReserve=np.mean(cur[:,7]-base[:,7])))
        if mode=='crypto' or r<=cut:continue
        sl=slice(max(0,l-cut),r-cut)
        book=x['book'][sl];raw0=b['book'][sl];orders=x['order'][sl]
        gap=np.maximum(0.,abs(x['prior'][sl])-abs(x['third'][sl]))
        tab['execution'].append(dict(**tag,sessions=len(book),fill=orders[:,:,1].sum()/orders[:,:,0].sum(),sell=orders[:,1:,1].sum()/max(1.e-9,orders[:,1:,0].sum()),costs=book[:,[14,16,17]].sum(),transfer=book[:,16].sum(),fund=book[:,15].sum(),oldDays=sum(gap>1.e-8),waitMean=gap.mean(),meanReserve=cur[:,7].mean(),hold=cur[:,6].mean(),feeDelta=book[:,[14,16,17]].sum()-raw0[:,[14,16,17]].sum(),fundDelta=book[:,15].sum()-raw0[:,15].sum(),transferDelta=book[:,16].sum()-raw0[:,16].sum(),assetChange=sum(x['assets'][sl]!=b['assets'][sl]),semiChange=sum(np.max(abs(x['goal'][sl,4:]-b['goal'][sl,4:]),1)>1.e-9)))
        if ph in ('late','lateTwo','post','dual','actual'):
            for asset in sorted(set(x['assets'][sl])|set(b['assets'][sl])):
                ha=x['assets'][sl]==asset;hb=b['assets'][sl]==asset
                ax=cur[ha,2].sum()*S;bx=base[hb,2].sum()*S
                tab['assets'].append(dict(**tag,asset=asset,days=sum(ha),refDays=sum(hb),net=ax,refNet=bx,gap=ax-bx))
    for ph in ['full','actual','late','post','dual']:
        if mode=='clean'and ph=='full':continue
        l,r=phases[ph]
        for label,parts in [('events',breaks),('fixed63',[(i,min(r,i+63))for i in range(l,r,63)])]:
            gains={}
            for i,(lo,hi)in enumerate(parts):
                q,h=max(lo,l),min(hi,r)
                if q>=h:continue
                val=float(delta[q:h].sum());gains[dates[q]]=val
                tab['events'].append(dict(**common,phase=ph,group=label,n=i,first=dates[q],end=dates[h],amount=val,change=np.expm1(val)))
            positive=sorted((v for v in gains.values()if v>1.e-10),reverse=True)
            tab['concentration'].append(dict(**common,phase=ph,group=label,**rb.concentration(gains),removed=np.expm1(sum(gains.values())-sum(positive[:1])),removed3=np.expm1(sum(gains.values())-sum(positive[:3]))))
    start=cut
    for year in range(2021,2027):
        idx=np.flatnonzero([q.startswith(str(year))and i>=start for i,q in enumerate(dates[1:])]);l=idx[0];r=idx[-1]+1
        tab['years'].append(dict(**common,year=year,n=len(idx),gain=x['nav'][r]/x['nav'][l]-1,base=b['nav'][r]/b['nav'][l]-1,relative=np.expm1(delta[l:r].sum()),without=np.expm1(delta[start:].sum()-delta[l:r].sum())))
def sample(tab,c1,c2,k,mode,ref0):
    d=np.stack([np.diff(np.log(g[k]['nav']/g[ref0]['nav']))for g in (c1,c2)],axis=1)
    for ph in ['full','actual','dual','late','post']:
        if ph=='full'and mode=='clean':continue
        l,h=phases[ph];n=h-l
        cs=np.vstack([np.zeros(2),np.tile(d[l:h],(2,1)).cumsum(0)])
        for width in (63,126):
            rng=np.random.default_rng(188000+width);q,rem=divmod(n,width)
            idx=rng.integers(0,n,(5000,q));tail=rng.integers(0,n,5000)
            draw=np.expm1((cs[idx+width]-cs[idx]).sum(1)+cs[tail+rem]-cs[tail])
            for i,c in enumerate(costs):
                low,mid,high=np.quantile(draw[:,i],[.025,.50,.975])
                tab['sample'].append(dict(key=k,ref=ref0,phase=ph,mode=mode,width=width,cost=c,low=low,mid=mid,high=high,both=(draw.min(axis=1)>0).mean()))
def inspect_overlay(tab,c,k,x,mode):
    f=x['allocationX'];v0=features(c)
    assert f.shape==(1300,3,16)
    before=f[:,:,0];after=f[:,:,1]
    np.testing.assert_array_equal(before>0.,after>0.)
    base=f[:,:,4]
    np.testing.assert_allclose(base,before*(1+f[:,:,3]),rtol=0.,atol=1.e-12)
    assert np.max(abs(after.sum(1)-base.sum(1)))<1.e-12
    assert np.max(abs(f[:,:,3]))<=.1+1.e-12
    q=lambda w:np.sqrt(np.maximum(0.,np.einsum('ni,nij,nj->n',w,v0['cov'],w)))
    old=q(before);new=q(after);adjusted=q(base)
    assert max(new-adjusted)<1.e-8
    np.testing.assert_allclose(f[:,:,10],x['approval'][:,32:35],atol=1.e-9)
    assert np.all(f[:,:,6]<=np.maximum(0.,base-f[:,:,10]-f[:,:,12])+1.e-9)
    prev=np.vstack((np.zeros((1,3)),before[:-1]))
    gain=np.maximum(0.,after-base);give=np.maximum(0.,base-after)
    assert np.max(abs(gain-f[:,:,8]))<1.e-12
    assert np.max(give-f[:,:,6])<1.e-12
    assert np.max(give-np.maximum(before-prev,0.))<1.e-12
    np.testing.assert_array_equal(base,after)
    a1=x['preA']
    assert np.all(a1[:,1]>=a1[:,2]-1.e-10)and np.all(a1[:,2]>=a1[:,3]-1.e-10)
    assert np.all(a1[:,6]<=np.maximum(a1[:,4],.8)+1.e-8)
    if k not in policy.queue:np.testing.assert_array_equal(a1[:,1],a1[:,2])
    np.testing.assert_allclose(x['reviewA'][:,9],(base-before).sum(1),atol=1.e-10)
    for ph in ('actual','earlyClean','dual','late','post','native94'):
        l,h=phases[ph];sl=slice(l-cut,h-cut);v=f[sl]
        diff=v[:,:,1]-v[:,:,0];idx=np.flatnonzero(np.max(abs(diff),axis=1)>1.e-9)
        nd=lambda q:int(np.any(q,axis=1).sum())
        tab['changes'].append(dict(key=k,cost=c,mode=mode,phase=ph,episodes=int(len(idx)>0)+sum(np.diff(idx)>21),up=nd(diff>1.e-9),down=nd(diff<-1.e-9),count=len(idx),wish=nd(v[:,:,5]>1.e-9),free=nd(v[:,:,6]>1.e-9),demand=nd(v[:,:,7]>1.e-9),funded=nd(v[:,:,8]>1.e-9),sold=nd(v[:,:,13]>1.e-9),fundedSum=v[:,:,8].sum()*S,neutral=nd(v[:,:,9]>1.e-10),cash=-diff.sum(1).mean(),meanAdd=np.maximum(0.,diff).sum(1).mean(),meanCut=np.maximum(0.,-diff).sum(1).mean(),riskBefore=old[sl].mean(),riskAfter=new[sl].mean(),maxExcess=max(new[sl]-old[sl])))
        for i,label in enumerate(['ETH','SOL','HYPE']):
            bx=before[sl];ay=after[sl];cov=v0['cov'][sl]
            part=lambda w:np.sum(w[:,i]*np.einsum('ni,ni->n',cov[:,i,:],w))/max(np.sum(q0(w,cov)),1.e-12)
            def q0(w,cov):return np.einsum('ni,nij,nj->n',w,cov,w)
            tab['members'].append(dict(cost=c,key=k,mode=mode,phase=ph,leg=label,eligible=int(np.sum(bx[:,i]>0.)),increase=int(np.sum(diff[:,i]>1.e-9)),prior=bx[:,i].sum()/max(bx.sum(),1.e-12),next=ay[:,i].sum()/max(ay.sum(),1.e-12),risk0=part(bx),risk1=part(ay)))
        if ph=='actual':
            for i in range(1300):
                tab['budget'].append(dict(key=k,cost=c,mode=mode,day=dates[cut+i],gross0=sum(before[i]),gross1=sum(after[i]),authorized=sum(base[i]),riskBudget=adjusted[i],risk0=old[i],risk1=new[i],increase=sum(np.maximum(diff[i],0.)),released=sum(v[i,:,6]),funded=sum(v[i,:,8])))
def floor(tab):
    from .z8_hype_floor import evaluate
    marks=table(matched,'fit')
    for k in keys:
        if k==B:continue
        rows=pick(tab['metrics'],key=k,ref=B,phase='post')
        for q in rows:
            ctrl=one(tab['metrics'],key=B,ref=D,mode=q['mode'],cost=q['cost'],phase='post')
            q['refMultiple']=ctrl['multiple'];q['n']=phases['post'][1]-phases['post'][0]
        result,detail=evaluate(rows,start='2025-09-05',end=dates[-1],count=318,reference=B,matched={c:one(marks,key=k,cost=c)['match']=='1'for c in costs})
        tab['hype'].extend(dict(key=k,allCells=result,**v)for v in detail)
        for ref0 in [B,D,J,E]:
            if k==ref0:continue
            rr=pick(tab['metrics'],key=k,ref=ref0,phase='dual')
            tab['dual'].append(dict(key=k,ref=ref0,n=len(rr),returns=int(sum(v['relative']>=0. for v in rr)),calmar=int(sum(v['excessCM']>=0. for v in rr)),passBoth=all(v['relative']>=0. and v['excessCM']>=0. and v['dd']<=v['refDD'] for v in rr)and len(rr)==4))
def run():
    if sealed(metrics):return
    assert sealed(matched)
    freeze(metrics,[plan,matched],dict(winner=selected(),note='按前813期统一配平参照，净对数增量按三仓日净收益差分解。相同预留以候选可用双核资金份额乘参照单位双核净损益。名义匹配只作归因。'))
    try:
        tab=defaultdict(list)
        for mode in modes:
            data={c:{k:book(c,k,mode)for k in keys}for c in costs}
            for c,pp in data.items():
                for k,x in pp.items():
                    np.testing.assert_allclose(x['nav'],x['cal'][days],atol=1.e-8,rtol=1.e-10)
                    np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],x['rows'][:,:3].sum(1),atol=1.e-10)
                    for i,v in enumerate(x['nav']):tab['nav'].append(dict(cost=c,key=k,mode=mode,day=dates[i],nav=v))
                    for i,v in enumerate(x['cal']):tab['calendar'].append(dict(cost=c,key=k,mode=mode,i=i,nav=v))
                    if k in active:inspect_overlay(tab,c,k,x,mode)
                    for name in [B,D,J,E]:
                        if k!=name:report0(tab,c,pp,k,mode,name)
            for k in active:
                for name in (B,D):sample(tab,*[data[c]for c in costs],k,mode,name)
        floor(tab)
        for name,rr in tab.items():csvout(metrics,name,rr)
        end(metrics,winner=selected(),modes=modes)
    except Exception:fail(metrics);raise
if __name__=='__main__':run()
