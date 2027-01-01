"""Independent whole-account replay of both locked JMS overlays inside MS185EM."""
from .z8_mtt_plan import *
from .z8_jms117_engine import stage,initial_data,r10,motor,h
from .z8_jms108_run import inner
import contextlib,io
from types import SimpleNamespace as NS
raw=home/'01b-raw'

def warm(c,raw,late,guard0,alpha,buffer):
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
        z0=1.+buffer[max(0,j-int(late))]
        return old(inc*z0,held*z0,v,third)
    with patch.object(a.a.eng,'early_bank',bank),patch.object(r10,'risk',cap):
        y,trace=engine(c,'109b',scale=alpha)
    assert len(hit)==1 and index[-1]==cut-1
    np.testing.assert_array_equal(ref,p.v[-cut-1:-1]*(1-p.share[-cut-1:-1,None])*1.075)
    np.testing.assert_array_equal(y['rows'][-cut:,8],p.share[-cut-1:-1])
    n0=y['nav'][-cut-1:];cal=y['cal'][-days[cut]-1:]
    assert not y['rows'][-cut:,16].any()
    return dict(nav=n0/n0[0],cal=cal/cal[0],rows=y['rows'][-cut:],early=trace,bridge=y['bridge'])
def attach(c,x,w,late,protect,alpha,buffer):
    u=warm(c,w[:cut].astype('f8').tobytes(),late,protect,alpha,buffer)
    n0=u['nav'];c0=u['cal'];r0=u['rows']
    y=dict(x,nav=np.r_[n0[:-1],n0[-1]*x['nav'][cut:]/x['nav'][cut]],cal=np.r_[c0[:-1],c0[-1]*x['cal'][days[cut]:]/x['nav'][cut]],turn=np.r_[r0[:,10],x['turn'][cut:]],
        rows=np.r_[r0[:,:8],x['rows'][cut:]],bridge=u['bridge'],early=u['early'],earlyrows=r0)
    np.testing.assert_allclose(y['nav'],y['cal'][days],rtol=1e-10,atol=1e-10)
    np.testing.assert_allclose(np.diff(y['nav'])/y['nav'][:-1],y['rows'][:,:3].sum(1),rtol=0,atol=1e-10)
    return y

def late(c,w,sc='normal',scale=1.075,minute=True):
    old=a.a.pack(c);proxy=a.a.eng.inp(c)
    np.testing.assert_array_equal(proxy['base'][:982],old['no03B'][:982])
    raw=proxy['base'].copy();raw[:982]=w[:982]
    seen=[0,0]
    def mainfn(cc):
        assert c==cc
        seen[0]+=1
        return dict(old,no03B=w)
    def earlyfn(cc):
        assert c==cc
        seen[1]+=1
        return dict(proxy,base=raw)
    with patch.object(a.a,'pack',mainfn),patch.object(a.a.eng,'inp',earlyfn),contextlib.redirect_stdout(io.StringIO()):
        x,qs,mm=a.replayN(c,B,a.spec(B),inner(c),scale=scale,sc=sc,minute=minute)
    assert min(seen)>0,seen
    if minute:assert mm is not None and sum(mm['minutes'])==2723100
    assert not x['goal'][:982,3].any()
    np.testing.assert_allclose(x['nav'],x['cal'][days],atol=1.e-8,rtol=1.e-10)
    np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],x['rows'][:,:3].sum(1),rtol=0.,atol=1.e-10)
    if scale==1.075:np.testing.assert_array_equal(x['nav'][:cut+1],ex.host(c)['nav'][:cut+1])
    return x,mm

def replay(c,w,level=1.075,sc='normal',minute=True,guard=True,mask=None):
    buffer=ex.cushion(c).copy();history={}
    if mask is not None:buffer*=mask
    def limit(self,i,f0,held,add,eq):
        v,third=self.old[i];r=1.+buffer[cut+max(0,i-int(sc=='single'))]
        def amount(f):
            y=motor.guard.cleared(held,add,f,eq)
            y[4:]=v
            return y
        def pressure0(f):
            y=amount(f);y[:4]*=r
            return self.risk(y,third)
        if f0>0 and np.any(abs(add[:4])>1.e-10):
            f,_,before=motor.upper_allowed(pressure0,f0,.8,16,False)
        else:f=f0;before=pressure0(f)
        assert 0<=f<=f0
        entry=[i,f0,f,before,pressure0(f),(f0-f)*sum(abs(add[:4]))*eq]
        self.limits.append(entry)
        history[i]=[self.risk(amount(f),third),entry[4]]
        return f
    h.CARRY.clear()
    with h.ledger(c,'joint',sc,level), (patch.object(motor.Gate,'limit',limit)if guard else contextlib.nullcontext()):
        x,m=late(c,w[cut:],sc,level,minute)
    y=attach(c,x,w,sc=='single',guard,level,buffer)
    if guard:
        v=np.stack([history[i]for i in range(1300)])
        np.testing.assert_allclose(v[:,1],y['limits'][:,4],atol=1.e-10)
        assert np.max(v[:,0]-v[:,1])<1.e-10
        y['internal']=v[:,1]
        y['limits']=y['limits'].copy();y['limits'][:,4]=v[:,0]
    else:y['internal']=y['limits'][:,4].copy()
    assert np.max(abs(y['goal'])-abs(y['rights'][:,7:14]))<1.e-8
    assert min(y['decision'][:,22]-np.maximum(y['prior'],y['third']))>=-1.e-8
    return y,m
def fp(p,c,k,label='normal'):return p/(c+'-'+k+'-'+label+'.npz')
def storex(p,c,k,x,m,label='normal'):
    z.store(fp(p,c,k,label),**x)
    if m is not None:z.store(fp(p,c,k,label+'-mm'),**m)
def worker(c):
    stats=[]
    for k in keys:
        w=j.intent(c,k)
        if k!=B:
            q=j.target(c,*j.config(k))[0]
            np.testing.assert_array_equal(q,w)
            assert np.array_equal(w[:,0],j.intent(c,B)[:,0])
        x,m=replay(c,w,guard=k!=B)
        ref,mm=(j.baseline(c)if k==B else (load(j.pf(j.T,c,k+'-normal')),load(j.pf(j.T,c,k+'-normal-minute'))))
        for f in ['nav','cal','turn','book','rows','core','goal','order','rights','decision','third','prior','approval']:
            np.testing.assert_allclose(x[f],ref[f],atol=1.e-8,rtol=1.e-10,err_msg=f)
        for f in mm:np.testing.assert_array_equal(m[f],mm[f],err_msg=f)
        assert sum(m['minutes'])==2723100
        if k!=B:np.testing.assert_allclose(x['limits'][:,4],load(j.pf(norm.U0,c,k+'-normal'))['data'][:,0],atol=1.e-10)
        j.checks.invariant(x)
        storex(raw,c,k,x,m)
        stats.append(dict(cost=c,key=k,days=N,decisions=1300,minutes=int(sum(m['minutes'])),err=max(abs(x['nav']-ref['nav'])),guard=k!=B,edge=x['nav'][cut],terminal=x['nav'][-1]))
        print(c,k,'checked',stats[-1],flush=True)
    return stats
def run():
    if sealed(raw):return
    assert sealed(plan)
    freeze(raw,[plan,j.I,j.E,j.T,norm.W0],dict(retry='首轮缺少SimpleNamespace导入，保留失败，原规则不变',failure=digest(home/'01-raw/failed_run.json'),scope='双核时钟和原份额由MS185EM上游给定，分别重算加密目标、仓龄前后授权、三仓资金流转、实际库存和成交。比较统一压力时限额只对获批仓位计算，另存内置缓冲。'))
    try:
        with ProcessPoolExecutor(2)as pool:rows=sum(pool.map(worker,costs),[])
        csvout(raw,'parity',rows);end(raw,config=ids)
    except Exception:fail(raw);raise
if __name__=='__main__':run()