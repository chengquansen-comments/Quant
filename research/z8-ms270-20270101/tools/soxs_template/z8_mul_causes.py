"""Separate released risk from idle cash, requested exposure and later fills. Descriptive attribution only."""
from .z8_mul_fit import *
out=home/'15-causes'
def run():
    if sealed(out):return
    assert sealed(metricsC)
    freeze(out,[fitC,metricsC],dict(scope='按本版自身结算记录复核三类退出与传导。风险额度、增量申请、已批准目标、同期分仓损益分列。以MS251B为同日对照，不将条件分组视为独立样本。'))
    try:
        tab=defaultdict(list)
        for c in costs:
            for mode in modes:
                ref=book(c,G,mode)
                paths={k:book(c,k,mode)for k in variants}
                for k,x in paths.items():
                    lot=x['transmission'];asks=x['transfer'];f=x['exitEvidence'].sum(1)
                    assert np.min(lot[:,9]-lot[:,10])>=-1e-9
                    assert np.max(abs(f[:,0]-f[:,1:4].sum(1)))<1e-9
                    assert np.max(abs(lot[:,11]-asks[:,10]))<1e-9
                    assert np.all(asks[:,8]<=lot[:,10]+1e-9)
                    assert np.max(asks[asks[:,9]>1e-10,5],initial=0.)<=.850001
                    protected=f[:,3]>1.e-10;profit=f[:,1]>1.e-10;loss=f[:,2]>1.e-10
                    sector=abs(x['goal'][:,4:]).sum(1);origin=abs(ref['goal'][:,4:]).sum(1)
                    red=(lot[:,9]-lot[:,10])>1e-10
                    for i,r0 in enumerate(lot):
                        row=dict(key=k,cost=c,mode=mode,date=dates[cut+i],profit=f[i,1],nonprofit=f[i,2],protected=f[i,3],eligible=r0[9],allowed=r0[10],reserved=asks[i,7],requested=asks[i,9],charged=r0[11],weak=r0[5],sync=r0[6],sameDay=r0[7],sectorApproved=sector[i],sectorRef=origin[i])
                        tab['trace'].append(row)
                    for ph in ['actual','dual','post','late','native94']:
                        l,h=phases[ph];w=slice(l-cut,h-cut)
                        valid=asks[w,9]>1e-10
                        tab['effects'].append(dict(key=k,cost=c,mode=mode,phase=ph,settled=sum(f[w,0]>1e-10),profit=sum(profit[w]),nonprofit=sum(loss[w]),protected=sum(protected[w]),credit=sum(lot[w,9]>1e-10),discount=sum(red[w]),active=sum(valid),sync=sum((lot[w,6]>0)&valid),avgExtra=asks[w,9].mean(),avgSector=sector[w].mean(),blocked=sum((lot[w,9]>1e-10)&(lot[w,10]<1e-10)),sectorReduced=sum(sector[w]+1e-9<origin[w]),sectorIncreased=sum(sector[w]>origin[w]+1e-9),release=lot[w,9].sum(),unused=(lot[w,9]-lot[w,10]).sum(),spent=lot[w,11].sum()))
                for k,g in [('253P',G),('254C',G),('255J','253P'),('255J','254C'),('255R','255J'),('256L',T)]:
                    x=paths[k];base=paths.get(g)
                    if base is None:base=book(c,g,mode)
                    for ph in ['actual','dual','post','late','native94']:
                        l,h=phases[ph];w=slice(l-cut,h-cut)
                        ask=x['transfer'][w,9]-base['transfer'][w,9]
                        delta=(x['rows'][l:h,:3]-base['rows'][l:h,:3]).sum(0)*S
                        rel=x['nav'][h]/x['nav'][l]/(base['nav'][h]/base['nav'][l])-1.
                        a0=x['goal'][w,4:];b0=base['goal'][w,4:]
                        tab['pairs'].append(dict(key=k,ref=g,cost=c,mode=mode,phase=ph,asks=sum(abs(ask)>1.e-9),approved=sum(np.max(abs(a0-b0),1)>1.e-9),crypto=delta[0],semi=delta[1],third=delta[2],net=delta.sum(),relative=rel))
        for key,rows in tab.items():csvout(out,key,rows)
        end(out,decisions=len(tab['trace']))
    except Exception:fail(out);raise
if __name__=='__main__':run()
