"""MS190-193 phase comparisons and cash attribution, daily NAV verification."""
from .z8_mtu_fit_r1 import *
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
    f=x['changes'];w0,orig,st,buf=source(c)
    # The first run before and after is coupled through the live simulated inventory.
    assert f.shape==(1300,11) and np.all(f[:,4]>=f[:,5]-1.e-10)
    assert np.all(f[:,6]>=f[:,7]-1.e-10) and np.all(f[:,9]>=f[:,8]-1.e-10)
    assert np.min(x['decision'][:,22]-np.maximum(x['prior'],x['third']))>=-1.e-8
    for ph in ('actual','earlyClean','dual','late','post','native94'):
        l,h=phases[ph];sl=slice(l-cut,h-cut);v=f[sl]
        money=v[:,6]-v[:,7];blocked=v[:,4]-v[:,5];guard=v[:,9]-v[:,8]
        dates0=np.flatnonzero(np.maximum.reduce([money,blocked,guard,v[:,2]])>1.e-10)
        tab['changes'].append(dict(key=k,cost=c,mode=mode,phase=ph,episodes=int(len(dates0)>0)+sum(np.diff(dates0)>21),passive=int(sum(money>1.e-10)),passiveMean=money.mean(),blocked=sum(blocked>1.e-10),blockMean=blocked.mean(),discount=sum(guard>1.e-10),restored=sum(v[:,2]>1.e-10),repairMean=v[:,2].mean(),constraints=sum(x['limits'][sl,5]>1.e-5),cutRejected=x['limits'][sl,5].sum()))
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
                    for name in [B,D]:
                        if k!=name:report0(tab,c,pp,k,mode,name)
            for k in active:
                for name in (B,D):sample(tab,*[data[c]for c in costs],k,mode,name)
        for name,rr in tab.items():csvout(metrics,name,rr)
        end(metrics,winner=selected(),modes=modes)
    except Exception:fail(metrics);raise
if __name__=='__main__':run()