"""Post-selection controls: measure the original limit on exactly the same orders. Never substitute the shadow decision."""
from .z8_mtu_fit_r1 import *
detaildir=home/'10-diagnostic'
def trace(c,k):
    import inspect
    stack={}
    buf=source(c)[3]
    def observe(i,v,f0,f,held,add,eq,amount,risk,third):
        def prior_limit(q):
            m=amount(q)
            m[:4]*=1.+buf[cut+i]
            return risk(m,third)
        before=engine.motor.upper_allowed(prior_limit,f0,.8,16,False)[0]if f0>0 and np.any(abs(add[:4])>1.e-10)else f0
        stack[i]=[before,f,(f-before)*sum(abs(add[:4]))*eq]
    src=inspect.getsource(engine.replay)
    line='        self.limits.append(entry)'
    assert src.count(line)==1
    env=dict(vars(engine),inspect_order=observe)
    exec(compile(src.replace(line,line+'\n        inspect_order(i,v,f0,f,held,add,eq,amount,self.risk,third)'),'<prior-buffer>', 'exec'),env)
    with patch.object(engine,'replay',env['replay']):
        x,_=sim(c,k,minute=False)
    ref=path(c,k)
    for f in ('nav','order','core','rights','third','book','changes'):
        np.testing.assert_array_equal(x[f],ref[f])
    v=np.stack([stack[i]for i in range(1300)])
    np.testing.assert_allclose(v[:,1],x['limits'][:,2],atol=1.e-10)
    assert min(v[:,2])>=-1.e-8
    return v
def run():
    if sealed(detaildir):return
    assert sealed(matched)
    k=selected()
    freeze(detaildir,[matched,prior.fit],dict(winner=k,scope='事后诊断，锁定候选及仅缓冲方案实际订单不变，在完全相同的持仓、在途、原申请和第三仓占用下另算原缓冲会批准的加密量。仅记录未成交前的新增名义额度，不替代实际成交。另按上一轮已封存的0.5%容差配平参照复核。'))
    try:
        rows=[];compare=[];daily=[]
        for c in costs:
            earlier=prior.ref(c,'clean')
            for alt in [D,J,k]:
                for phase in ['actual','dual','late','post','lateTwo']:
                    l,h=phases[phase]
                    x=path(c,alt);v=a.metric(x,earlier,l,h);b=a.metric(earlier,earlier,l,h)
                    compare.append(dict(key=alt,cost=c,phase=phase,scale=float(prior.info(c,'clean')['base']),gap=vol(x,cut)/vol(earlier,cut)-1.,refDD=b['dd'],refCM=b['calmar'],**v))
            for alt in dict.fromkeys([k,'191G']):
                v=trace(c,alt)
                x=path(c,alt);f=x['changes']
                for i in range(1300):daily.append(dict(cost=c,key=alt,day=dates[i+cut],buffer=f[i,8],old=f[i,9],previous=v[i,0],granted=v[i,1],extra=v[i,2],third=(f[i,4]-f[i,5])*S))
                for phase in ['actual','dual','late','post','lateTwo']:
                    l,h=phases[phase];sl=slice(l-cut,h-cut)
                    idx=np.where(v[sl,2]>1.e-6)[0]
                    rows.append(dict(key=alt,cost=c,phase=phase,weaker=sum(f[sl,8]<f[sl,9]-1.e-10),changed=len(idx),episodes=int(len(idx)>0)+sum(np.diff(idx)>21),more=v[sl,2].sum(),lessPark=(f[sl,4]-f[sl,5]).sum()*S))
        csvout(detaildir,'buffer',rows);csvout(detaildir,'samefit',compare);csvout(detaildir,'daily',daily)
        end(detaildir,winner=k,diagnostic=True)
    except Exception:fail(detaildir);raise
if __name__=='__main__':run()