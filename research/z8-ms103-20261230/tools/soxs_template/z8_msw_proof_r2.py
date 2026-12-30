"""MS63: replay exact parents and test unobserved states."""
from .z8_msw_study_r2 import *
from . import z8_msv_validate as checks
def same(x,y,tag):
    assert sorted(x)==sorted(y),(tag,set(x)^set(y))
    for q,v in y.items():
        assert v.dtype==x[q].dtype and v.shape==x[q].shape,(tag,q)
        np.testing.assert_array_equal(x[q],v,err_msg=f'{tag} {q}')
def runlate(c,k,s):
    impl=m.d.locally(checks.record,late=detailed,family={k:k},sub=lambda c,k,s:gold(c,spec[k].parent,s))
    return impl(c,k,s)
def worker(c):
    rows=[]
    for k in ('63L','63J'):
        p=spec[k].parent
        for s in scenes:
            x,b=runlate(c,k,s)
            if s=='normal':
                y,b['early']=endpoints(spec[k])[1](c,spec[k],None)
                v=eng.join(x,y)
                same(v,origin(c,p),'full')
                h.store(P/f'{c}-{k}.npz',**v)
            got=x|b;ref=gold(c,p,s)
            if p=='61'and s in ('normal','stuck'):ref=ref|eng.load(prior.E/f'{s}-{c}-61.npz')
            if 'arrival'not in ref:got.pop('arrival',None)
            same(got,ref,k+c+s)
            rows.append(dict(key=k,cost=c,parent=p,case=s,n=len(x['nav'])-1,fields=len(ref),maxError=0,
                changed=sum(b['approval'][:,4]),pending=sum((b['approval'][:,4]>0)&(b['approval'][:,38:42].sum(1)>1.e-9)),arrival=int('arrival'in ref)))
            h.store(P/f'{s}-{c}-{k}.npz',**got)
            print(k,c,s,flush=True)
    tab(P/f'parity-{c}.csv',rows)
def challenges():
    rng=np.random.default_rng(6301)
    q=run0.spec['29'];today=legacy.Demand(shock);s=None
    seq=[]
    for i in range(5000):
        plan=rng.uniform(-.7,.7,7);held=rng.uniform(-.4,.4,7);pending=rng.random(7)*.1
        if i%5==0:plan[:]=0.
        if i%3==0:pending[:]=0.
        if i%6==0:plan[:]=abs(plan)
        if i%7==0:held=plan.copy()
        ref=today.observe(plan,held,pending,q)
        s,out=core.advance(s,plan,held,pending)
        np.testing.assert_array_equal(out,ref)
        a0=rng.random(4);a0*=.4/a0.sum();old3=rng.random(4)*.1
        x,cash,stop=core.release(out,a0,old3)
        np.testing.assert_array_equal(today.release(a0,old3,.4),x)
        assert cash==today.cash and stop==today.stop
    for k in ('63L','63J'):
        cfg=spec[k];parent=seed.family[cfg.parent];reverse=0;blocked=0;over=0;conflicts=0
        for i in range(512):
            held=rng.uniform(-.45,.45,7);prev=rng.uniform(-.42,.42,7)
            w=rng.uniform(-.6,.6,7);pending=np.r_[rng.random(4)*.06,np.zeros(3)]
            fee=.1*rng.random()
            if i%4==0:prev*=0
            if i%5==0:w[5:]=[1.e-13,0.]
            if i%9==0:held[:4]=1.;held[4:]=0.;prev[4:]=0.;w[4:]=[0.,.2,.3]
            if i%13==0:held[4]=-.6;prev[4]=.4;w[4]=.5
            if i%17==0:w[:]=0.
            raw=(held,pending,prev,w,fee,np.array([1.05,1.10]),[0,0],guard.stress)
            try:expected=oldrisk.permission(parent,*raw)
            except AssertionError as exc:
                # Reversals may conflict even after refusing ALL new orders.
                assert len(exc.args)==1 and len(exc.args[0])==3
                used,q0,line=exc.args[0]
                assert used>max(q0,line)+1.e-8
                try:admit(cfg,*raw)
                except AssertionError as fresh:
                    np.testing.assert_array_equal(fresh.args[0],exc.args[0])
                    conflicts+=1;continue
                raise AssertionError('parent rejected an accepted state')
            result=admit(cfg,*raw)
            for v,v0 in zip(result,expected):np.testing.assert_array_equal(v,v0)
            reverse+=int(np.any(held[4:]*w[4:]<0))
            blocked+=int(np.any(result[1]==0))
            over+=int(result[2][0]>cfg.ceiling)
        assert reverse and blocked and over
        seq.append(dict(key=k,states=512,matchedRejections=conflicts,reversals=reverse,blocked=blocked,inherited=over))
    # Demand symmetry under any relabeling. The corresponding inventory and outstanding orders move too.
    from itertools import permutations
    s0=None;states=[None]*6
    for day in range(128):
        args=[rng.random(7)*q for q in [.9,.25,.1]]
        s0,x=core.advance(s0,*args)
        for i,p in enumerate(permutations([1,2,3])):
            t=[0,*p,4,5,6]
            states[i],v=core.advance(states[i],*(a0[t]for a0 in args))
            np.testing.assert_array_equal(v,x[t])
    tab(P/'synthetic.csv',seq)
def run():
    valid(D)
    lock(P,'MS63-r2',[D,prior.Q,post],dict(compatibility='公开原有固定预算设置给早段代理，保留原始观测列。',r1=digest(H/'01-exact-r1'/'failed_run.json'),failure=digest(H/'01-exact'/'failed_run.json'),repair='反向旧义务冲突可能在拒绝全部新增后依然超限，母版按断言拒绝。原合成样本全部保留，逐项比较成功值及拒绝的三个数值，零增量也核验压力。未放宽门槛。',test='两版七场景按各原有字段逐值相等。另核验5000次连续回收、6种成分标签置换、每版512次仓位反向、在途、旧仓超限、目标归零和微小名义。影子和组合各算一次。'),names)
    challenges()
    with ProcessPoolExecutor(2)as pool:list(pool.map(worker,COST))
    done(P,cases=28,claims=5000,permutations=768)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(P,e);raise
