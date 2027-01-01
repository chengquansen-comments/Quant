"""Zero-intervention identity on both clocks; verify controls on actual and synthetic inventory."""
from .z8_mur_fit import *
def worker(job):
    c,sc=job
    x,m=sim(c,F,1.075,sc,True,strength=0.)
    ref=load(fp(sourcePressure.location(sc+'-raw'),c,G,sc+'-raw'))
    _,p,h=j.checks.stress(x,m);j.checks.invariant(x)
    parts=np.stack([m['peak_'+q]for q in ('equity','pending','buy_first','tie_first')],1)
    err=[]
    for name in ref:
        y={'pressure':p,'heavy':h,'parts':parts}.get(name,x.get(name))
        np.testing.assert_array_equal(y,ref[name],err_msg=name)
        err.append(np.max(abs(y-ref[name])))
    assert not x['intervention'][:,[3,4,8]].any()
    return dict(cost=c,case=sc,maximum=max(err),minutes=sum(m['minutes']))
def run():
    if sealed(parityC):return
    assert all(sealed(p)for p in stages)
    freeze(parityC,[planC,*stages],dict(test='三项干预关掉，正常和延迟一期分别与275E锁定及交接修订版逐值核对。合成置换、空篮、单币、增加和删除成员、软折扣界限及批准风险上限。'))
    try:
        rng=np.random.default_rng(276);n=0
        for size in range(8):
            for _ in range(100):
                base=rng.random(size)*.35;ok=rng.random(size)>.3;base*=ok
                pre=base*rng.uniform(.6,1.3,size);tilt=pre*rng.uniform(.9,1.1)
                ix=rng.permutation(size);allow=float(rng.choice([0.,.0125,.025,.05]))
                g=rng.uniform(1.,1.3);remaining=rng.uniform(.1,1.)
                for net in (True,False):
                    y,a0=offset.down(base,pre,tilt,allow,net)
                    alt,a1=offset.down(base[ix],pre[ix],tilt[ix],allow,net)
                    np.testing.assert_allclose(y[ix],alt,atol=1e-12)
                    assert np.all(y<=np.maximum(tilt,pre)+1e-10) and 0.<=a0<=allow+1e-10
                    grant,d=offset.growth(base,y,g,remaining,allow,net)
                    assert 1.<=grant<=g and d<=allow+1e-10
                    np.testing.assert_allclose(offset.growth(base[ix],y[ix],g,remaining,allow,net),(grant,d),atol=1e-12)
                    f0,s=offset.claim(base,y,allow);assert 0<=s<=allow+1e-10
                    np.testing.assert_allclose(offset.claim(base[ix],y[ix],allow)[0],f0[ix],atol=1e-12)
                    assert np.array_equal(f0>1e-10,base>1e-10)
                    assert not y[~ok].any()
                    n+=1
        rows=list(serial(worker,[(c,s)for c in costs for s in ('normal','single')]))
        csvout(parityC,'proof',rows);end(parityC,random=n)
    except Exception:fail(parityC);raise
if __name__=='__main__':run()
