"""Decision, authorization and realized risk attribution. No rankings or trade selection."""
from .z8_mum_fit import *
out=home/'15-causes'
def run():
    if sealed(out):return
    assert sealed(metricsC)
    freeze(out,[fitC,metricsC],dict(scope='按母版同一风险参考，核对正向额度、仓位目标、实际库存与净损益。对比高低风险动作的效应，再按协方差拆解已实现年化方差。只作描述。'))
    try:
        tab=defaultdict(list)
        for c in costs:
            for mode in modes:
                paths={k:book(c,k,mode)for k in subjects}
                ref=paths[G]
                for k,x in paths.items():
                    for ph in ['earlyClean','actual','dual','post','late','native94']:
                        l,h=phases[ph];sl=slice(l-cut,h-cut)
                        net=x['rows'][l:h,:3];v=np.cov(np.column_stack((net,net.sum(1))).T)[:3,3]*252
                        delta=(net-ref['rows'][l:h,:3]).sum(0)*S
                        p=net.sum(1)
                        assert abs(v.sum()-np.var(p,ddof=1)*252)<1e-9
                        tab['variance'].append(dict(cost=c,mode=mode,key=k,phase=ph,annualVar=sum(v),cryptoVar=v[0],semiVar=v[1],thirdVar=v[2],upPower=252*np.mean(np.maximum(p,0)**2),downPower=252*np.mean(np.minimum(p,0)**2),cryptoCash=delta[0],semiCash=delta[1],thirdCash=delta[2],total=delta.sum()))
                        if k not in variants:continue
                        a=x['heat'][sl];diff=a[:,5]-a[:,4]
                        active=abs(diff)>1e-10
                        t=x['goal'][sl,1:4].sum(1);t0=ref['goal'][sl,1:4].sum(1)
                        changed=abs(t-t0)>1e-9
                        assert not np.any(active&(a[:,4]<=0))
                        extra=x['overlay'][sl,10]-ref['overlay'][sl,10]
                        actual=x['core'][sl,1:4].sum(1)-ref['core'][sl,1:4].sum(1)
                        counts=np.flatnonzero(active)
                        tab['effects'].append(dict(key=k,cost=c,mode=mode,phase=ph,down=sum(diff<-1e-10),up=sum(diff>1e-10),affected=sum(active),episodes=int(len(counts)>0)+sum(np.diff(counts)>21),stateChanges=sum(abs(a[:,7]-ref['overlay'][sl,5])>1e-9),approved=sum(changed),meanChange=np.mean(t-t0),meanHeld=np.mean(actual),avgRequest=extra.mean(),realized=sum(abs(actual)>1e-9),weekday=dates[l],end=dates[h]))
                    if k not in variants:continue
                    assert np.max(abs(x['nativeBTC'][:,1]-x['nativeBTC'][:,0]))<1.e-10
                    for i,r in enumerate(x['heat']):
                        tab['trace'].append(dict(key=k,cost=c,mode=mode,date=dates[cut+i],observed=inputsD(c)['observed'][i],visits=x['visits'][i],risk=r[0],priorMean=r[1],vote=r[2],center=r[3],before=r[4],after=r[5],priorState=r[6],newState=r[7],proposal=r[8],approved=x['goal'][i,1:4].sum(),held=x['core'][i,1:4].sum(),sectorExtra=x['transfer'][i,9]))
                for ph in ['actual','dual','post','late','native94']:
                    l,h=phases[ph]
                    gaps={k:np.log(x['nav'][h]/x['nav'][l]) for k,x in paths.items()}
                    delta={k:gaps[k]-gaps[G]for k in variants}
                    tab['effectsJoint'].append(dict(phase=ph,mode=mode,cost=c,hot=delta['257V'],room=delta['258R'],joint=delta['259J'],cross=delta['259J']-delta['257V']-delta['258R'],lean=delta['260L']))
        for key,rows in tab.items():csvout(out,key,rows)
        end(out,decisions=len(tab['trace']))
    except Exception:fail(out);raise
if __name__=='__main__':run()
