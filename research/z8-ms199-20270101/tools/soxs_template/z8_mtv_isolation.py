"""Supplement only. Keep the semiconductor base unchanged, scale the crypto inputs before the overlay."""
from .z8_mtv_fit_r1 import *
isolate=home/'12-isolate'
pool0=['195F','195WF','196A','197S']
def worker(job):
    c,k=job
    mother=path(c,B);x=path(c,k);m=path(c,k,True);goal=vol(mother,cut)
    assert vol(x,cut)>goal
    old=j.intent
    levels=[(1.,vol(x,cut)/goal-1.)]
    best=abs(levels[0][1]),1.,x,m
    # Train-only linearized exposure seed. The reported paths are rerun with orders.
    ret=x['rows'][cut:train,:3]
    cov=np.cov(np.array([ret[:,0],ret[:,1:].sum(1)]),ddof=1)
    grid=np.linspace(.25,1.,151)
    guess=float(grid[np.argmin(abs(grid**2*cov[0,0]+2*grid*cov[0,1]+cov[1,1]-goal**2/252.))])
    for i in range(4):
        if best[0]<=.005:break
        alpha,gap=levels[-1]
        if i:
            a0,v=levels[-2]
            slope=np.clip((gap-v)/(alpha-a0),.10,2.)
            guess=float(np.clip(alpha-gap/slope,.25,1.))
        if any(abs(q-guess)<1.e-8 for q,_ in levels):break
        def inputs0(cc,key):
            xx=old(cc,key).copy()
            if key==B:xx[cut:]*=guess
            return xx
        with patch.object(j,'intent',inputs0):
            v,mm=sim(c,k)
        np.testing.assert_allclose(ex.pre_v(v),ex.pre_v(mother),atol=1.e-9)
        gap=vol(v,cut)/goal-1.
        levels.append((guess,gap))
        if abs(gap)<best[0]:best=abs(gap),guess,v,mm
    gap,alpha,x,m=best
    storex(isolate,c,k,x,m)
    info,v,heavy=j.checks.stress(x,m)
    rows=[]
    for ph in ('actual','late','post','dual','native94'):
        l,r=phases[ph];b=a.metric(mother,mother,l,r);z0=a.metric(x,mother,l,r)
        cash=S*(x['rows'][l:r,:3]-mother['rows'][l:r,:3]).sum(0)
        rows.append(dict(key=k,cost=c,phase=ph,matched=int(gap<=.005),alpha=alpha,gap=gap,fit=json.dumps(levels),peak13=info['peak'],hits=info['hits'],heavy=info['heavy'],refDD=b['dd'],refCM=b['calmar'],coinDelta=cash[0],semiDelta=cash[1],thirdDelta=cash[2],**z0))
    print(c,k,alpha,gap,flush=True)
    return rows
def run():
    if sealed(isolate):return
    assert sealed(matched)
    freeze(isolate,[plan,matched],dict(why='在观察到双核缩放引起半导体损益差异后追加，不参与排名或准入。覆盖所有四个用浮盈扩张的提议。仅将加密申请缩小，对照为未缩放的原倍率正式版。前813期净收益波动拟合，误差最多0.5%，首步用分仓协方差估计，再用割线法，最多四次。逐条重演，原半导体基础不变，后续批准会变化。1.3倍常规压力另列，未全面重做其余情景。',ids={k:'Z8.MS'+k+'-cryptoMatch@0.1.0' for k in pool0}))
    try:
        with ProcessPoolExecutor(int(os.environ.get('MTV_N','2')))as pool:out=sum(pool.map(worker,[(c,k)for k in pool0 for c in costs]),[])
        csvout(isolate,'compare',out);end(isolate,selected=None,diagnosis=True)
    except Exception:fail(isolate);raise
if __name__=='__main__':run()