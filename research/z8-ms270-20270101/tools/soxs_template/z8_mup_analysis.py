"""Structural deletions, path equality, trade differences and retention are separate claims."""
from .z8_mup_fit import *
from .z8_mup_compat_check import compatC,ident
from .z8_mup_withdraw import out as withdrawal
from collections import defaultdict
integrated=home/'13-effects'
def run():
    if sealed(integrated):return
    assert all(sealed(p)for p in [compatC,fitC,pressC,metricsC,attrC,withdrawal])
    freeze(integrated,[compatC,fitC,pressC,metricsC,attrC,withdrawal],dict(
        purpose='以原始数组逐值比较净值、日历、实际下单、订单、各仓批准目标与压力。精简保留与原规则完全一致、严格不退、独立晋升分别记账。271E核对原逐币卖出步速，不参与追加选优。',
        identities='每组含两个版本下对应的1300期及前109期共同过渡。不同倍率按各自锁定值，在尺度不同时明确为效果比较。原动作为日级，受在途和旧仓实际限制。'))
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
                    for ref0 in dict.fromkeys([G,parent(k)]):
                        y=paths[ref0]
                        for ph in ('actual','dual','post','late','native94','earlyClean','full'):
                            pick0=lambda v:one(ms,key=v,ref=B,cost=c,mode=md,phase=ph)
                            a0,b0=pick0(k),pick0(ref0)
                            def dif(f):return float(a0[f])-float(b0[f])
                            cm=float(a0['calmar'])/float(b0['calmar'])
                            preserve=dif('cagr')>=-.005 and dif('dd')<=.001 and cm>=.995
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
                        if k==E:
                            t=read(pressC/(c+'-'+E+'-'+sc+'-'+md+'-checks.json'))
                            assert min(t['score'],t['permit'])>=1299 and t['key']==ident
                            tab['identity'].append(dict(mode=md,cost=c,case=sc,calls=t['score'],authorizations=t['permit'],equalToParent=ch==0))
                for ph in ('actual','dual','post','late'):
                    l,h=phases[ph]
                    lg=lambda k:np.log(paths[k]['nav'][h]/paths[k]['nav'][l])
                    tab['interaction'].append(dict(cost=c,mode=md,phase=ph,sale=lg(C)-lg(L2),park=lg(W3)-lg(L2),combined=lg(J3)-lg(L2),interaction=lg(J3)-lg(W3)-lg(C)+lg(L2)))
        for name,items in tab.items():csvout(integrated,name,items)
        assert len(tab['identity'])==32 and len(tab['alignment'])==160
        end(integrated,locked=leadersC(),exact={k:sum(v['exact']for v in tab['alignment']if v['key']==k) for k in variants})
    except Exception:fail(integrated);raise
if __name__=='__main__':run()
