"""Side-by-side normalized stress and original internal alarms. No changes to orders or returns."""
from .z8_jms117_measure import *
from .z8_jms117_explain import F0
W0=root/'07b-comparable'
def run():
    if (W0/'results.json').exists():return check(W0)
    for p in (T,U0,F0):check(p)
    seal(W0,'normalize',[T,U0,F0],dict(why='同口径重新核实已完成的下单前压力。保留审批原附加缓冲警戒，独立列出未重复计该缓冲的压力。实际库存、价格、旧仓、V7、第三仓和已批增量不变。实际资金缺口按后一列判定。'),__file__)
    tests=[];days0=[];details=[];totals=[];err=0.
    for k in list(dict.fromkeys(reps()+['R008','R060','R081'])):
        selected=k in reps();scs=scenes if selected else ['normal','single']
        for c in costs:
            stages=[]
            for sc in scs:
                folder=T if selected else F0
                x=load(pf(folder,c,k+'-'+sc))
                m=load(pf(folder,c,k+'-'+sc+('-minute' if selected else '-min')))
                alt=load(pf(U0,c,k+'-'+sc));values=alt.pop('data')
                for field,y in alt.items():
                    er=np.max(abs(y-x[field]))
                    err=max(err,float(er))
                    np.testing.assert_allclose(y,x[field],rtol=1.e-10,atol=1.e-10)
                np.testing.assert_allclose(values[:,2],x['limits'][:,4],rtol=1e-11,atol=1e-11)
                old=checks.stress(x,m)[0]
                revised=dict(x,limits=x['limits'].copy())
                revised['limits'][:,4]=values[:,0]
                current,v,heavy=checks.stress(revised,m)
                if selected:
                    origin=load(T/(c+'-'+k+'-'+sc+'-riskpath.npz'))
                    for mode in ('raw','risk'):
                        np.testing.assert_allclose(origin[mode][:,0],checks.stress(x,m)[1],rtol=1e-11)
                else:
                    b,bm=available(c,sc);_,bv,bh=checks.stress(b,bm)
                    origin={'raw':np.column_stack((v,heavy,bv,bh))}
                for mode,vals in origin.items():
                    stages.append((mode,sc,np.column_stack((v,heavy,vals[:,2:]))))
                tests.append(dict(key=k,cost=c,scene=sc,internal=old['peak'],alarms=old['hits'],comparable=current['peak'],day=current['pressureDay'],
                    cause=current['source'],hits=current['hits'],preHit=sum(values[:,1]>=1.),newHit=sum((values[:,1]<1)&(values[:,0]>=1.)),actualHit=sum(m['peak_equity']>=1),
                    pendingHit=sum(m['peak_pending']>=1.),fastBuyHit=sum(m['peak_buy_first']>=1.),tieHit=sum(m['peak_tie_first']>=1.)))
                for i in np.flatnonzero((values[:,2]>=1.)|(v>=1.)):
                    days0.append(dict(key=k,cost=c,scene=sc,first=dates[i+cut],last=dates[i+cut+1],guard=values[i,3]-1.,
                        held=values[i,1],admitted=values[i,0],extra=values[i,0]-values[i,1],withBuffer=values[i,2],heldMarked=m['peak_equity'][i],
                        pending=m['peak_pending'][i],firstBuy=m['peak_buy_first'][i],sameMinute=m['peak_tie_first'][i],total=v[i],
                        BTC=values[i,5],ETH=values[i,6],SOL=values[i,7],HYPE=values[i,8],v7=sum(abs(values[i,9:])),third=values[i,4]))
            for mode in sorted(set(x[0]for x in stages)):
                vv=[(sc,arr)for group,sc,arr in stages if group==mode]
                combined=np.maximum.reduce([a0 for _,a0 in vv]);i=int(np.argmax(combined[:,0]))
                chosen=vv[int(np.argmax([q[i,0]for _,q in vv]))][0]
                totals.append(dict(cost=c,key=k,mode=mode,scenes=len(vv),peak=combined[i,0],day=dates[cut+i],scene=chosen,hits=int(sum(combined[:,0]>=1)),
                    refHits=int(sum(combined[:,2]>=1)),heavy=int(sum(combined[:,1]>=1)),refHeavy=int(sum(combined[:,3]>=1))))
    csvout(W0,'summary',totals);csvout(W0,'components',tests)
    if days0:csvout(W0,'events',days0)
    done(W0,maximumError=err,paths=len(tests))
if __name__=='__main__':
    try:run()
    except Exception:fail(W0);raise
