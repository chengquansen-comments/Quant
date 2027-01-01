"""Attribution and matched paths of investment overlays; no new strategies."""
from .z8_mur_fit import *
from collections import defaultdict
integrated=home/'13-effects'
def run():
    if sealed(integrated):return
    assert all(sealed(p)for p in [fitC,pressC,metricsC,attrC,parityC])
    freeze(integrated,[fitC,pressC,metricsC,attrC,parityC],dict(scope='逐项对275E及185EM，分开汇总触发时点、软申请、目标、成交与最终账本。对数差按双端及第三仓控制分解。每个风险口径单列，等风险同时包含额度缩放，不强行归于时点。'))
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
                for ph in ('actual','dual','post','late','native94','earlyClean'):
                    l,h=phases[ph];lg=lambda k:np.log(paths[k]['nav'][h]/paths[k]['nav'][l])
                    g=lg(G)
                    a0,b0,d0,h0,j0,e=[lg(k)-g for k in variants]
                    interaction=h0-a0-b0;synergy=j0-h0-d0
                    assert abs(a0+b0+d0+interaction+synergy-j0)<1e-10
                    tab['interaction'].append(dict(cost=c,mode=md,phase=ph,down=a0,up=b0,water=d0,both=h0,joint=j0,lean=e,duplex=interaction,extraWater=j0-h0,cross=synergy,leanDelta=e-j0))
                for k in variants:
                    x=paths[k]
                    for ref0 in dict.fromkeys([G,B,parent(k),*([F,leadersC()[0]]if k==L0 else []),*([U]if k==H else []),*([C]if k==F else [])]):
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
                        sale=x['sales'][sl];old=base['sales'][sl]
                        delta=x['rows'][l:h,:3]-base['rows'][l:h,:3]
                        moved=abs(x['order'][sl]-base['order'][sl])
                        tab['flow'].append(dict(key=k,mode=md,cost=c,phase=ph,active=changed(sale),sellDelta=changed(sale-old),crDelta=changed(gr[:,:4]-br[:,:4]),sectorDelta=changed(gr[:,4:]-br[:,4:]),allDelta=changed(gr-br),execution=int((moved.max(axis=(1,2))>1.e-7).sum()),parkDelta=int((abs(x['third'][sl]-base['third'][sl])>1e-10).sum()),paused=sum(t[:,7]>1e-10),trimmed=sum(t[:,8]>1e-10),extra=sum(u[:,9]>1e-10),oldClaim=sum(x['prior'][sl]>x['third'][sl]+1.e-10),crypto=S*delta[:,0].sum(),semi=S*delta[:,1].sum(),third=S*delta[:,2].sum(),net=S*delta.sum()))
                    for name in ['nav','cal','core','order','goal','rights','book','rows','turn','third','prior','preProtect','releaseRisk','transfer','priority','inventoryTest']:
                        d0=np.abs(base[name]-x[name])
                        tab['ledger'].append(dict(key=k,cost=c,mode=md,field=name,n=d0.size,changed=np.count_nonzero(d0),peak=d0.max()))
                    for sc in scenes:
                        aa,bb=[load(fp(pressC,c,r,sc+'-'+md))for r in (k,G)]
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
                    z0=x['intervention'];trace=x['priority']
                    actions=z0[:,[3,4,8]]>1.e-10
                    zcount=np.maximum(0.,x['book'][:,4]/S-np.maximum(x['prior'],x['third']))
                    assert abs(z0[:,3]-x['mix'][:,:,3].sum(1)+z0[:,2]).max()<1e-9
                    assert np.all(z0[:,9]<=z0[:,7]+1.e-9)
                    assert np.all(z0[:,9]>=1.-1.e-9)
                    assert np.max(abs(x['nativeBTC'][:,0]-x['nativeBTC'][:,1]))<=1e-10
                    for j0,key in enumerate(('down','water','up')):
                        i0=(3,4,8)[j0]
                        bound=np.where(np.r_[False,actions[:-1,j0]],.05,.025)
                        assert np.all(z0[:,i0]<=bound+1.e-10)
                        if k not in ((A,H,F,L0),(C,F,L0),(U,H,F,L0))[j0]:assert not actions[:,j0].any()
                    for i0,row in enumerate(z0):
                        tab['trace'].append(dict(key=k,cost=c,mode=md,day=dates[cut+i0],end=dates[cut+i0+1],**dict(zip('base pre tilted down claimMove reference requested native deduction adjusted sector available finalSemi btc on'.split(),row)),need=x['effective'][i0,1],passive=x['capitalTest'][i0,5],active=trace[i0,8],fund=x['book'][i0,4]/S,held=x['prior'][i0],crypto=abs(x['core'][i0,:4]).sum(),semi=abs(x['core'][i0,4:]).sum()))
                    for ph in ('actual','dual','post','earlyClean','late','native94'):
                        l,h=phases[ph];sl=slice(l-cut,h-cut)
                        a2=actions[sl];z2=z0[sl];x0=x['rows'][l:h];b0=base['rows'][l:h]
                        active=a2.any(1)
                        gain=np.diff(np.log(x['nav'][l:h+1]/base['nav'][l:h+1]))
                        focus=active.sum();b0mask=base['priority'][sl,6]>0.
                        demand=x['effective'][sl,1]-base['effective'][sl,1]
                        xgap=x['capitalTest'][sl,2]-base['capitalTest'][sl,2]
                        tab['usage'].append(dict(key=k,mode=md,cost=c,phase=ph,down=sum(a2[:,0]),gross=sum(a2[:,2]),water=sum(a2[:,1]),days=focus,overlap=sum(a2.sum(1)>1),requestLower=sum(demand<-1e-10),requestHigher=sum(demand>1e-10),avgDown=z2[:,3].mean(),avgCut=z2[:,8].mean(),claimMove=z2[:,4].mean(),unspent=zcount[sl].mean(),baseConflict=sum(b0mask),passiveCount=sum(x['capitalTest'][sl,5]>1e-10),activeCount=sum(trace[sl,8]>1e-10),avgCoreGapDiff=xgap.mean(),reserve=(x0[:,7]-b0[:,7]).mean(),park=(x0[:,6]-b0[:,6]).mean(),avgHeldC=(x0[:,4]-b0[:,4]).mean(),avgHeldS=(x0[:,5]-b0[:,5]).mean(),on=gain[active].sum(),off=gain[~active].sum(),log=gain.sum()))
        assert len(tab['alignment'])==192
        for name,items in tab.items():csvout(integrated,name,items)
        end(integrated,locked=leadersC(),exact={k:sum(v['exact']for v in tab['alignment']if v['key']==k) for k in variants})
    except Exception:fail(integrated);raise
if __name__=='__main__':run()
