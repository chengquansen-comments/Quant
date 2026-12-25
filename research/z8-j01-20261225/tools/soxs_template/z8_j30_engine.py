"""J30 fixed execution accounting, J31 per-order and inventory observers. Simulation only."""
from .z8_j29_run_r3 import *
from . import z8_j29_run_r3 as prev29,z8_j29_checks_r3 as chk29,z8_j24_run as prev25,z3_size80 as legacy
from functools import lru_cache
from datetime import date
root=home.with_name('z8-j30-fixed_20261225')
extra=root.with_name('z8-j31-exec_20261225')
review=root.with_name('z8-j30-robust_20261225')
report=root.with_name('z8-j31-results_20261225')
sizes=[75000,50000,100000,200000,500000,1000000]
mains=[j1,j25,*prev29.primary]
angles=[j25,*prev29.primary]
nearby={j25:prev25.neighbors[j25],**prev29.neighbors}
variants=[*mains,*[x for k in angles for x in nearby[k]]]
spec={j1:parent.spec[j1],**{k:(k,15)for k in variants if k!=j1}}
cfg={k:parent.cfg[j1]for k in variants}
coins=['BTC','ETH','SOL','HYPE']
tags=['normal','delay','thin','cross5','half','stuck','depth_free','fine_lot']
def prepare(two=False):
    state=chk29.cached()
    for c in cost:
        for k in nearby[j25]:
            du.control[c][k]=readw(prev25.root,c,k)
        if two:
            with np.load(basket/(c+'_two.npz'))as a:
                set_two(c,a);du.control[c]=controls(c,a['dyn25'])
        else:
            for k in mains:
                np.testing.assert_array_equal(du.control[c][spec[k][0]],readw(prev29.root,c,spec[k][0]))
    state['control']=du.control
    return state
@lru_cache(None)
def simulator(size,fixed):
    # Source-bound instrumentation. Leave the historical replay and registered parameters untouched.
    src=inspect.getsource(du.settled.replay)
    def change(a,b):
        nonlocal src
        assert src.count(a)==1,a
        src=src.replace(a,b)
    change('    SEED=seed','''    SEED=float(size)
    details=[];coinp=[];closing_target=[];budget=[];indexes=[SEED];limits_hit=[]''')
    change('        nominal=abs(test)*eq','''        nominal=abs(test)*eq''')
    change('        total=nav[-1]','''        total=nav[-1]
        if fixed:
            external=SEED-total
            cash+=external
            liquid0+=external
            total=SEED''')
    change('        hold.append(v7)','''        hold.append(v7)
        budget.append(common*initial)
        anchor0=a[t-1,:,3] if t else price
        closing_target.append(common*initial/anchor0)''')
    change('            f=fraction(held,planned-keep,eq,day)','''            pre=len(capacity)
            f=fraction(held,planned-keep,eq,day)
            unconstrained=(planned-held)*eq/px
            after=(keep+f*(planned-keep)-held)*eq/px
            by_tier=int(len(capacity)!=pre)''')
    change('            request[(abs(request*px)<minimum)', '''            before_min=request.copy()
            request[(abs(request*px)<minimum)''')
    change('            events.append((day,kind,float(f)', '''            limits_hit.append((i,day,float(f),by_tier,eq,unconstrained.copy(),after.copy(),before_min,request.copy(),px.copy(),held.copy(),planned.copy()))
            events.append((day,kind,float(f)''')
    change('                oid=len(orders)','''                oid=len(orders)
                touched=False;deep=False;first_fill=0.''')
    change('                    for h in np.flatnonzero(vol*participation>=lot[j]):','''                    if stressmode=='depth_free' and j<4:
                        vol=np.where(vol>0,(remain+lot[j])/participation,0.)
                    if j<4:
                        touched=touched or bool(np.any(bars[:,1]<limit if buy else bars[:,2]>limit))
                        deep=deep or bool(np.any(vol>0))
                    for h in np.flatnonzero(vol*participation>=lot[j]):''')
    change('                        remain-=amount','''                        if begin==submit:first_fill+=amount
                        remain-=amount''')
    change('                orders.append([day,kind,int(j)', '''                details.append((i,day,j,buy,int(reduce[j]),flat[j],float(r),float(anchor[j]),filled,notional,remain,touched,deep,first_fill))
                orders.append([day,kind,int(j)''')
    change('        legs.append(part)','''        coinp.append(pieces[:4].copy())
        legs.append(part)''')
    change("allocation.observe(i,total,closing,part.copy())","allocation.observe(i,total,SEED if fixed else closing,part.copy())")
    change('        daily.append(float(closing));daily_t.append(turn/start)','''        daily.append(float(indexes[-1]*closing/SEED if fixed else closing))
        daily_t.append(turn/start)
        if day in common_days:indexes.append(daily[-1])''')
    change('    for day,at,closing,bal,saved,v in days:', '''    common_days=set(dates[1:])
    for day,at,closing,bal,saved,v in days:''')
    change('        start=closing','        start=SEED if fixed and day in common_days else closing')
    change('    return dict(legs=np.stack(legs),nav=nav,calendar=daily,','''    rawlegs=np.stack(legs);flows=np.asarray(contributions)
    idx=np.asarray(indexes)
    assert len(idx)==len(nav) and min(idx)>0.
    base=SEED if fixed else nav[:-1]
    np.testing.assert_allclose(rawlegs.sum(1),nav[1:]-base,rtol=0,atol=1.e-5)
    np.testing.assert_allclose(np.diff(idx)/idx[:-1],rawlegs.sum(1)/base,rtol=0,atol=1.e-10)
    if not fixed:np.testing.assert_array_equal(nav,idx)
    weight=(idx[:-1]/base)[:,None]
    contributions=flows*weight
    return dict(legs=rawlegs*weight,nav=idx,calendar=daily,raw=rawlegs,balances=nav,coinp=np.array(coinp),requests=details,
                bounds=limits_hit,chosen=np.array(budget),goals=np.array(closing_target),rawflow=flows,''')
    env=dict(vars(du.settled),size=size,fixed=fixed)
    exec(compile(src,'<J30 accounting>','exec'),env)
    return env['replay']
def run_engine(c,k,size,case='normal',schedule=None,native=None,alt=None,fixed=True):
    fn=simulator(size,fixed)
    facade=SimpleNamespace(observed=lambda:locally(parent.engine,du=SimpleNamespace(settled=SimpleNamespace(replay=fn))))
    code=inspect.getsource(guard24.engine)
    code=code.replace('if prior_v is not None:shadow[4:]=prior_v','if native is None and prior_v is not None:shadow[4:]=prior_v')
    env=dict(vars(guard24),cfg=cfg,spec=spec,realized_schedule=no_v,m20=facade)
    exec(compile(code,'<J30 allocation>','exec'),env)
    keep=du.market
    if case=='fine_lot':
        args=list(du.market);args[4]=args[4].copy();args[4][:4]*=.01
        args[5]=args[5].copy();args[5][:4]=0.;du.market=tuple(args)
    try:
        result=env['engine'](c,k,case,schedule,native,alt)
    finally:du.market=keep
    if native:return result
    a=result.source
    # The parent trace is in currency units. Only the path and contribution series are rebased.
    result.exp=np.r_[0.,np.array([r['actual_usd']for r in result.trace])/a['balances'][1:]]
    return result
