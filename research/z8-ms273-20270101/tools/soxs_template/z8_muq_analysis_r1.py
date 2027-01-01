"""Structural equality, historical path identity and direct validation of the preserved controls."""
from .z8_muq_fit import *
from .z8_muq_handoff import pressC,initialPress,location
from collections import defaultdict
integrated=home/'13-effects'
def run():
    if sealed(integrated):return
    assert all(sealed(p)for p in [fitC,pressC,metricsC,attrC,parityC])
    freeze(integrated,[fitC,pressC,metricsC,attrC,parityC],dict(scope='MS271E 对 MS254C 的四条常规逐值核对及其他环境许可核对沿用原证据。各轮对比旧有效需求、双核原始申请、第三仓审批、加密卖出及全部共同账本。直接检查每条模拟路径的原有两级步长和第三仓主动回收。按严格不容差的年化回撤标准。'))
    try:
        tab=defaultdict(list)
        ms=table(metricsC,'metrics')
        env=table(pressC,'scenarios')
        for md in modes:
            for c in costs:
                paths={k:book(c,k,md)for k in subjects}
                base=paths[G]
                for k,x in paths.items():
                    for ph in ('actual','dual','post','late','native94','earlyClean'):
                        l,h=phases[ph];n=x['nav'][l:h+1]
                        tab['peak'].append(dict(key=k,mode=md,cost=c,phase=ph,cmDD=max(1.-n/np.maximum.accumulate(n))))
                for k in variants:
                    x=paths[k]
                    for ref0 in dict.fromkeys([G,B,parent(k) if parent(k)!=P else G]):
                        y=paths[ref0]
                        for ph in ('actual','dual','post','late','native94','earlyClean','full'):
                            pick0=lambda v:one(ms,key=v,ref=B,cost=c,mode=md,phase=ph)
                            a0,b0=pick0(k),pick0(ref0)
                            def dif(f):return float(a0[f])-float(b0[f])
                            cm=float(a0['calmar'])/float(b0['calmar'])
                            preserve=dif('cagr')>=0 and dif('dd')<=0
                            strict=dif('cagr')>=0 and dif('dd')<=0 and dif('calmar')>=0
                            tab['pairs'].append(dict(key=k,ref=ref0,mode=md,cost=c,phase=ph,dYear=dif('cagr'),dDD=dif('dd'),dCM=dif('calmar'),relative=float(a0['multiple'])/float(b0['multiple'])-1.,cmRatio=cm,turn=dif('turn'),strict=strict,preserved=preserve))
                    for ph in ('actual','dual','post','late'):
                        l,h=phases[ph];sl=slice(l-cut,h-cut)
                        t=x['priority'][sl];gr=x['goal'][sl];br=base['goal'][sl];u=x['transfer'][sl]
                        changed=lambda d:int(sum(np.max(abs(d),axis=1)>1.e-10))
                        sale=x['sales'][sl];old=base['permits'][sl,:,11]
                        delta=x['rows'][l:h,:3]-base['rows'][l:h,:3]
                        moved=abs(x['order'][sl]-base['order'][sl])
                        tab['flow'].append(dict(key=k,mode=md,cost=c,phase=ph,active=changed(sale),sellDelta=changed(sale-old),crDelta=changed(gr[:,:4]-br[:,:4]),sectorDelta=changed(gr[:,4:]-br[:,4:]),allDelta=changed(gr-br),execution=int((moved.max(axis=(1,2))>1.e-7).sum()),parkDelta=int((abs(x['third'][sl]-base['third'][sl])>1e-10).sum()),paused=sum(t[:,7]>1e-10),trimmed=sum(t[:,8]>1e-10),extra=sum(u[:,9]>1e-10),oldClaim=sum(x['prior'][sl]>x['third'][sl]+1.e-10),crypto=S*delta[:,0].sum(),semi=S*delta[:,1].sum(),third=S*delta[:,2].sum(),net=S*delta.sum()))
                    for name in ['nav','cal','core','order','goal','rights','book','rows','turn','third','prior','preProtect','releaseRisk','transfer','priority','inventoryTest']:
                        d0=np.abs(base[name]-x[name])
                        tab['ledger'].append(dict(key=k,cost=c,mode=md,field=name,n=d0.size,changed=np.count_nonzero(d0),peak=d0.max()))
                    for sc in scenes:
                        aa,bb=[load(fp(location(sc+'-'+md),c,r,sc+'-'+md))for r in (k,G)]
                        ch=0;row=dict(key=k,cost=c,mode=md,case=sc)
                        for item in ('nav','cal','pressure','heavy','parts','goal','core','order','rows'):
                            d0=abs(aa[item]-bb[item])
                            row[item]=d0.max()
                            ch+=np.count_nonzero(d0)
                        row.update(exact=ch==0,changed=ch)
                        tag=dict(mode=md,cost=c,phase='actual',case=sc)
                        a0,b0=[one(env,key=r,**tag)for r in (k,G)]
                        row.update(rel=float(a0['multiple'])/float(b0['multiple'])-1.,dYear=float(a0['cagr'])-float(b0['cagr']),dDD=float(a0['dd'])-float(b0['dd']),dCM=float(a0['calmar'])-float(b0['calmar']),dPressure=float(a0['peak'])-float(b0['peak']))
                        tab['alignment'].append(row)

                    m0=load(fp(mother.compatC,c,P,md))
                    for key0 in m0:
                        delta=m0[key0]-x[key0]
                        tab['parent'].append(dict(key=k,cost=c,mode=md,field=key0,max=np.max(abs(delta)),n=delta.size,changed=np.count_nonzero(delta)))
                    for key0,source,compact in [('thirdClaim',base['softflow'][:,3],x['effective'][:,1]),('actualGap',base['softflow'][:,1],x['effective'][:,0]),('passive',base['capitalTest'][:,2:6],x['capitalTest'][:,2:6]),('sale',base['permits'][:,:,11],x['sales']),('mix',base['mixture'][:,:,4],x['mix'][:,:,2]),('target',base['mixture'][:,:,4]*base['overlay'][:,11,None],x['mix'][:,:,3])]:
                        gap=abs(source-compact)
                        tab['inner'].append(dict(key=k,cost=c,mode=md,field=key0,n=gap.size,changed=np.count_nonzero(gap),max=gap.max()))
                    mm=book(c,k,md,True);orig=book(c,G,md,True)
                    for f0 in orig:
                        z0=abs(orig[f0]-mm[f0])
                        tab['minute'].append(dict(key=k,cost=c,mode=md,field=f0,n=z0.size,changed=np.count_nonzero(z0),max=z0.max()))
                    q=x['priority'];sale=x['sales']
                    assert not x['goal'][:982,3].any()
                    assert np.all(sale>=-1e-10)
                    active=0
                    for i,r in enumerate(q):
                        prev=sum(q[i-1,7:9])>1e-10 if i else False
                        margin=max(0.,2.*min(r[1],r[2])-max(0.,r[0]-r[3]))
                        if r[8]>1e-10:
                            assert prev and r[6]==1.
                            active+=1
                        assert r[7]+r[8]<=min(.05 if prev else .025,margin)+1e-8
                        before=sale[i-1]if i else np.zeros_like(sale[i])
                        inc=sale[i]-np.minimum(before,sale[i])
                        cap=.025 if ((before<=1e-10)&(inc>1.e-10)).any()else .05
                        assert inc.sum()<=cap+1.e-9
                    tab['preserved'].append(dict(key=k,cost=c,mode=md,n=len(q),activeRecall=active,sales=int((sale.sum(1)>1.e-10).sum()),sellMax=max(sale.sum(1)),parkMax=max(q[:,7]+q[:,8]),fullMinutes=mm['minutes'].sum()))
        assert len(tab['alignment'])==160
        for name,items in tab.items():csvout(integrated,name,items)
        end(integrated,locked=leadersC(),exact={k:sum(v['exact']for v in tab['alignment']if v['key']==k) for k in variants})
    except Exception:fail(integrated);raise
if __name__=='__main__':run()
