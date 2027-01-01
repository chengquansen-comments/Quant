"""Post-hoc diagnostics. No retuning. Split what the locked MS242F final permission changes."""
from .z8_mui_fit import *
splitC=home/'20-channels'
channels=('pause','sell')
leader='242F'
def experiment(job):
    c,channel=job
    old=protect.protect
    def split(base,upper,held,px,prev,anchor,signal,repair,amp):
        final,state,lock,detail=old(base,upper,held,px,prev,anchor,signal,repair,amp)
        # Same protection memory. Only the transmission to allowed quantities is masked.
        if channel=='pause':after=np.maximum(final,np.minimum(held,upper))
        elif channel=='sell':after=np.where(held>=upper,final,upper)
        else:raise KeyError(channel)
        assert np.all(after<=upper+1.e-9) and np.all(after>=final-1.e-9)
        return after,state,lock,detail
    with patch.object(protect,'protect',split):x,m=sim(c,leader,minute=False)
    u=x['stockTest']
    floor=np.minimum(u[:,:,8],u[:,:,4])
    if channel=='pause':assert (x['goal'][:,1:4]>=floor-1.e-9).all()
    if channel=='sell':
        k=u[:,:,8]>u[:,:,4]
        np.testing.assert_allclose(x['goal'][:,1:4][k],u[:,:,8][k],atol=1.e-9)
    np.testing.assert_allclose(x['nav'],x['cal'][days],atol=1.e-8,rtol=1.e-10)
    z.store(fp(splitC,c,channel),**{f:x[f]for f in ('nav','cal','rows','turn','goal','preProtect','stockTest')})
    print(c,channel,flush=True)
def run():
    if sealed(splitC):return
    assert sealed(metricsC)and sealed(fitC)and sealed(home/'19b-sales')
    assert leadersC()[0]==leader
    freeze(splitC,[fitC,metricsC,home/'19b-sales'],dict(versions={k:'Z8.MS244-242F-'+k+'@0.1.0'for k in channels},scope='看到额外卖出后的价格表现再提出的归因。保留MS242F保护状态和全部既定授权。pause只限制买入，绝不多卖。sell只在原目标不高于持有时允许再多卖。相对MS234A、完整MS242F及正式基线重算原倍率，包含两类操作交互，不作为新候选。两条路径另入扩展家族PBO。'))
    try:
        with ProcessPoolExecutor(int(os.getenv('MUI_N','2')))as pool:list(pool.map(experiment,[(c,ch)for ch in channels for c in costs]))
        rows=[]
        for c in costs:
            for channel in [*channels,leader,G]:
                x=raw(c,channel)if channel in (leader,G)else load(fp(splitC,c,channel))
                for ref in [B,G,leader]:
                    y=raw(c,ref)
                    for ph in ['actual','post','dual','late','may','native94']:
                        l,r=(dates.index('2026-05-11'),dates.index('2026-05-18'))if ph=='may'else phases[ph]
                        nav=x['nav'][l:r+1];v=y['nav'][l:r+1];cal=x['cal'][days[l]:days[r]+1]
                        rows.append(dict(key=channel,cost=c,ref=ref,phase=ph,first=dates[l],last=dates[r],relative=nav[-1]/nav[0]*v[0]/v[-1]-1.,common=max(1.-nav/np.maximum.accumulate(nav)),calendar=max(1.-cal/np.maximum.accumulate(cal)),cash=S*(x['rows'][l:r,:3]-y['rows'][l:r,:3]).sum()))
        csvout(splitC,'results',rows);end(splitC,diagnostic=True)
    except Exception:fail(splitC);raise
if __name__=='__main__':run()