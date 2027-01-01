"""Common MS185EM account. Scale crypto requests only, not either V7 input or its boost policy."""
from .z8_jms117_design import *
from . import z8_r10_book_r1 as r10,z8_jms117_design as design
@lru_cache(10)
def available(c,sc):
    x,mm=last.baseline(c,sc)
    return x,mm
@lru_cache(2)
def initial_data(c):
    p=official(c)
    v=p.v[-cut-1:-1]*(1.-p.share[-cut-1:-1,None])*1.075
    return v,p.w[-cut-1:-1].copy()
@lru_cache(2)
def stage(c):
    p=h.bank0(c)
    m=h.early.engine()
    return m,official(c)
@lru_cache(30)
def warm(c,raw,late,guard0):
    engine,p=stage(c);hit=[]
    ref=initial_data(c)[0]
    w=np.frombuffer(raw,dtype='f8').reshape(cut,4)
    def bank(cc,sem,th,wide):
        assert cc==c and sem=='live'and th=='price'and not wide
        def cached(*args):
            assert not hit;hit.append(1)
            weight=p.w.copy()
            if late:weight[-cut:-1]=w[:-1]
            else:weight[-cut-1:-1]=w
            return NS(**(vars(p)|dict(w=weight)))
        return cached
    index=[];old=r10.risk
    def cap(inc,held,v,third):
        j=len(index)-len(p.ds)+1+cut
        index.append(j)
        if j<0 or not guard0:return old(inc,held,v,third)
        z0=1.+cushion(c)[max(0,j-int(late))]
        return old(inc*z0,held*z0,v,third)
    with patch.object(a.a.eng,'early_bank',bank),patch.object(r10,'risk',cap):
        y,trace=engine(c,'109b',scale=1.075)
    assert len(hit)==1 and index[-1]==cut-1
    np.testing.assert_array_equal(ref,p.v[-cut-1:-1]*(1-p.share[-cut-1:-1,None])*1.075)
    np.testing.assert_array_equal(y['rows'][-cut:,8],p.share[-cut-1:-1])
    n0=y['nav'][-cut-1:];cal=y['cal'][-days[cut]-1:]
    assert not y['rows'][-cut:,16].any()
    return dict(nav=n0/n0[0],cal=cal/cal[0],rows=y['rows'][-cut:],early=trace,bridge=y['bridge'])
def attach(c,x,w,late,protect):
    u=warm(c,w[:cut].astype('f8').tobytes(),late,protect)
    n0=u['nav'];c0=u['cal'];r0=u['rows']
    y=dict(x,nav=np.r_[n0[:-1],n0[-1]*x['nav'][cut:]/x['nav'][cut]],cal=np.r_[c0[:-1],c0[-1]*x['cal'][days[cut]:]/x['nav'][cut]],turn=np.r_[r0[:,10],x['turn'][cut:]],
        rows=np.r_[r0[:,:8],x['rows'][cut:]],bridge=u['bridge'],early=u['early'],earlyrows=r0)
    np.testing.assert_allclose(y['nav'],y['cal'][days],rtol=1e-10,atol=1e-10)
    np.testing.assert_allclose(np.diff(y['nav'])/y['nav'][:-1],y['rows'][:,:3].sum(1),rtol=0,atol=1e-10)
    return y
def pre_v(x):
    return x['rights'][:,11:14]/(1.-x['book'][:,4:5]/S)/x['approval'][:,12:13]
def replay(c,w,alpha=1.,sc='normal',minute=False,guard=True):
    assert 0.<alpha<=1. and len(w)==N+1
    q=w*alpha;history=[];buffer=cushion(c)
    def limit(self,i,f0,held,add,eq):
        v,third=self.old[i];r=1.+buffer[cut+max(0,i-int(sc=='single'))]
        def pressure0(f):
            y=motor.guard.cleared(held,add,f,eq)
            y[:4]*=r;y[4:]=v
            return self.risk(y,third)
        if f0>0 and np.any(abs(add[:4])>1.e-10):
            f,_,before=motor.upper_allowed(pressure0,f0,.8,16,False)
        else:f=f0;before=pressure0(f)
        assert 0<=f<=f0
        entry=[i,f0,f,before,pressure0(f),(f0-f)*sum(abs(add[:4]))*eq]
        self.limits.append(entry);history.append(entry)
        return f
    h.CARRY.clear()
    with h.ledger(c,'crypto',sc,alpha), (patch.object(motor.Gate,'limit',limit)if guard else nullcontext()), (last.fast()if not minute else nullcontext()):
        x,mm=last.replay(c,q[cut:],sc,1.075,minute)
    if guard:assert len(history)>=1300,len(history)
    y=attach(c,x,q,sc=='single',guard)
    ref=available(c,sc)[0]
    error=np.max(np.abs(pre_v(x)-pre_v(ref)))
    assert error<1.e-10,(c,sc,error)
    y['v7_error']=np.array(error)
    return y,mm
def prove():
    for c in costs:
        w=context(c)[0]
        x=attach(c,host(c),w,False,False)
        for tag in ['nav','cal','turn','rows','bridge']:np.testing.assert_allclose(host(c)[tag],x[tag],atol=1e-11,rtol=1e-12)
        assert np.array_equal(w,bank(c)[B])
        yield dict(cost=c,error=np.max(abs(host(c)['nav']-x['nav'])),observations=N)
@lru_cache(4)
def bank(c,p=I):return load(p/(c+'.npz'))
def run():
    if (I/'results.json').exists():return check(I)
    check(D)
    seal(I,'inputs',[D,h.I,h.E],dict(experiment='先验证正式路径、前缀、置换、缺席成员、无资格与双币路径。后段主压保持V7原申请逐日一致性。初始代理原时点及份额复核。旧代表按相同的加密配平尺另测，不放入100项。'),__file__)
    hashed={};signals=[];tests=[]
    tape,levels,coins,ops,end=inputs()
    for c in costs:
        w,cap,ds=context(c);output={B:w}
        for k in diag:output[k]=h.intent(c,k)
        pt=panel(c);ref,features,ok=pt
        for key,(axis,j) in fixed.items():
            v,s=target(c,axis,j);output[key]=v;assert not v[:1091,3].any()
            np.testing.assert_array_equal(v[:,0],w[:,0])
            extra=v[:-1,1:].sum(1)-w[:-1,1:].sum(1);hit=abs(extra)>1e-10
            signals.append(dict(key=key,cost=c,changed=int(sum(np.max(abs(v[:-1]-w[:-1]),1)>1e-10)),up=sum(extra>1e-10),down=sum(extra< -1e-10),post=sum(hit[1091:]),early=sum(hit[:cut]),addRuns=sum(np.diff(np.r_[0,extra>1e-10].astype(int))>0),
                             trimRuns=sum(np.diff(np.r_[0,extra< -1.e-10].astype(int))>0),meanChange=np.mean(extra),maxChange=max(extra)))
            if c=='main':
                for pm in permutations(range(3)):
                    ix=[0,*[q+1 for q in pm]]
                    p1=ref,features[:,pm],ok[:,pm]
                    other=rules.generate(p1,w[:,ix],cap,axis,j)[0]
                    err=np.max(abs(other-v[:,ix]));assert err<1e-10
                    tests.append(dict(case='order',key=key,order=str(pm),error=err))
                for m in ([0,1,2,4]if axis==0 else []):
                    sel=np.arange(m)%3
                    pa=ref,features[:,sel].copy(),ok[:,sel].copy()
                    wr=w[:,[0,*list(sel+1)]].copy()
                    if m==4:wr[:,-1]=0;pa[2][:,-1]=False;pa[1][:,-1]=0.
                    other=rules.generate(pa,wr,cap,axis,j)[0]
                    if m==4:np.testing.assert_allclose(other[:,:4],v,atol=1.e-10)
                    if m==2:np.testing.assert_allclose(other[:1091],v[:1091,:3],atol=1.e-10)
                    tests.append(dict(case='member',key=key,order=m,error=0))
                for stop in (109,922,1091):
                    y=rules.generate(tuple(t[:stop]for t in pt),w[:stop],cap[:stop],axis,j)[0]
                    np.testing.assert_array_equal(y,v[:stop])
        for k,x in output.items():hashed[c,k]=hashlib.sha256(x.tobytes()).hexdigest()
        z.store(I/f'{c}.npz',**output)
        z.store(I/f'base-{c}.npz',early=initial_data(c)[0],late=pre_v(host(c)),cushion=cushion(c))
    seen={};same={}
    for k in [*fixed,*diag]:same[k]=seen.setdefault(tuple(hashed[c,k]for c in costs),k)
    assert len(set(same[k]for k in fixed))==100
    save(I,'aliases.json',same)
    csvout(I,'parity',list(prove()));csvout(I,'preflight',tests);csvout(I,'signals',signals)
    done(I,unique=len(seen),loops=len(fixed))
if __name__=='__main__':
    try:run()
    except Exception:fail(I);raise
