"""State and fee-consistent changes for J22-J25, applied to the current permitted targets only."""
from .z8_j24_inputs import *
conditions=list(conditions)+['vlag','vhalf','vstale']
def factors(raw,P,beta,both,x,par):
    weak,rising,repair=flags(P)
    desire=np.zeros(len(P))
    if par['sol']:
        desire=np.minimum(.5,solrisk(raw,x,par['look']))
    else:
        desire=np.minimum(.50,1-par['beta']/np.maximum(beta,1.e-12)).clip(0)*both
        if par['weak']:desire*=weak
    held=0.;relief=False;repeat=up=0
    scale=[]
    for i,want in enumerate(desire):
        if par['fast'] and not par['weak']:
            if weak[i] or not both[i]:relief=False
            elif held>0 and repair[i]:relief=True
            if relief:want=0.
        if want>held:
            incr=(.05 if par['sol']else .10)*(1 if not repeat else 2)
            held=min(want,held+incr);repeat+=1;up=0
        else:
            repeat=0
            up=up+1 if rising[i] else 0
            speed=.05
            if par['fast']and rising[i]:speed=.25 if up>=2 and repair[i]else .15
            held=max(want,held-speed)
        if par['sol']and raw[i,2]==0:held=0.;repeat=0
        scale.append(1.-held)
    return np.asarray(scale)
def build(c):
    ds=feeds()[0];raw,P,beta,both,x=panel24(c)
    controls={'dyn25':raw};mult={j1:np.ones(len(ds))}
    for k,par in settings.items():
        m=factors(raw,P,beta,both,x,par)
        for n in (982,1097):
            np.testing.assert_array_equal(m[:n],factors(raw[:n],P[:n],beta[:n],both[:n],x[:n-1],par))
        assert min(m)>=.5 and max(m)<=1.
        controls[k]=raw.copy()
        if par['sol']:
            controls[k][:,2]*=m
            mult[k]=np.ones(len(ds))
        else:mult[k]=m
    store(root/(c+'_budget.npz'),dates=ds,keys=list(mult),scales=np.stack(list(mult.values())),beta=beta,both=both,weak=flags(P)[0],repair=flags(P)[2],rising=flags(P)[1])
    return controls
@lru_cache(None)
def scales(c):
    with np.load(root/(c+'_budget.npz'))as z:
        assert z['dates'].tolist()==du.dates
        return dict(zip(z['keys'].tolist(),z['scales']))
def realized_schedule(c,k,case,schedule):
    current=k;want=[]
    for i in range(len(du.dates)):
        if schedule:current=schedule.get(i,current)
        want.append(scales(c)[current][i])
    if case in ('delay','vlag'):want=[1.,*want[:-1]]
    actual=[];v=1.;stalled=0
    for r in want:
        if case=='vhalf':v+=.5*(r-v)
        elif case=='vstale' and v>r and stalled<2:stalled+=1
        else:v=r;stalled=0
        actual.append(v)
    return np.array(actual)
def engine(c,k,case='normal',schedule=None,native=None,alt=None):
    mult=realized_schedule(c,k,case,schedule)
    raw=du.control[c]['dyn25']
    def bind(ctx,key,books,rb,ref,scenario,**kw):
        original,tr=locally(du.budget_bind,cfg=cfg)(ctx,key,books,rb,ref,scenario,**kw)
        start=du.dates.index(ctx.ds[0])
        prior_v=None;debit=0.;prior_sol=0.
        def alloc(i,total,carry,prior_core,common):
            nonlocal prior_v,debit,prior_sol
            # Do not recycle the new cash into other sleeves. Count the unscaled risk for funding.
            shadow=carry.copy();at=start+i
            if prior_v is not None:shadow[4:]=prior_v
            if prior_sol>abs(shadow[2]):shadow[2]=prior_sol
            old=common.copy()
            src=start+max(0,i-1)if scenario=='delay' else at
            shadow_sol=raw[src,2]
            if shadow_sol>old[2]+1.e-12:common[2]=shadow_sol
            reserve,net,marked=original(i,total,shadow,prior_core,common)
            row=alloc.last=original.last
            if shadow_sol>old[2]+1.e-12:common[2]=old[2]*row['cratio']
            prior_sol=shadow_sol*row['cratio']*(total-reserve) if shadow_sol>old[2]+1.e-12 else 0.
            prior_v=common[4:].copy()*(total-reserve)
            r=mult[at];fv=row['vratio']*r;common[4:]*=r
            vdebit=row['reserve'] if fv==1. else 1.-(1.-row['reserve'])*fv
            turn=abs(vdebit-debit)*sum(abs(old[4:])) if native is None else 0.
            debit=vdebit
            net+=total*(row['resize']-turn)*ctx.fee
            row.update(unscaled_v=row['vratio'],defense=r,vratio=fv,resize=turn,third=net)
            return reserve,net,marked
        alloc.observe=original.observe
        return alloc,tr
    module=SimpleNamespace(**(vars(du)|dict(budget_bind=bind,settled=m20.observed().__globals__['du'].settled)))
    run=locally(parent.engine,du=module,cfg=cfg,spec=spec,setup=locally(parent.setup,cfg=cfg))
    return run(c,k,case,schedule,native,alt)
