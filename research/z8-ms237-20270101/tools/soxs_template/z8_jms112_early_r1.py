"""Replay the unchanged proxy engine and charge the actual inventory difference at the seam."""
from .z8_jms112_design import *
import hashlib
faildir=I
I=root/'01-requests-r1'
@lru_cache(1)
def engine():
    return a.a.entry(a.a.settings())[0].__globals__['endpoints']()[1]
@lru_cache(2)
def bank0(c):return a.a.eng.early_bank(c,'live','price',False)
def runearly(c,w,scale=1.075,late=False):
    assert w.shape==(cut,4) and not w[:,3].any()
    hits=[]
    def bank(cc,sem,th,wide):
        assert cc==c and sem=='live'and th=='price'and not wide
        def plug(values):
            assert not hits
            hits.append(1)
            if late:values[-cut:-1]=w[:-1]
            else:values[-cut-1:-1]=w
        return a.a.m.d.locally(bank0(c),plug=plug)
    with patch.object(a.a.eng,'early_bank',bank):
        y,trace=engine()(c,'109b',scale=scale)
    assert len(hits)==1
    nav=y['nav'][-cut-1:];cal=y['cal'][-days[cut]-1:]
    np.testing.assert_allclose(cal[days[:cut+1]],nav,atol=1.e-10)
    return dict(rows=y['rows'][-cut:],early=trace,nav=nav/nav[0],cal=cal/cal[0],bridge=y['bridge'])
@lru_cache(32)
def initial(c,stamp,scale,late):return runearly(c,np.frombuffer(stamp,dtype='f8').reshape(cut,4),scale,late)
def join(c,x,w,scale=1.075,sc='normal'):
    z0=initial(c,w[:cut].astype('f8').tobytes(),scale,sc=='single')
    n=z0['nav'];t=z0['cal']
    y=dict(x,nav=np.r_[n[:-1],x['nav'][cut:]/x['nav'][cut]*n[-1]],
        cal=np.r_[t[:-1],x['cal'][days[cut]:]/x['nav'][cut]*n[-1]],
        rows=np.r_[z0['rows'][:,:8],x['rows'][cut:]],turn=np.r_[z0['rows'][:,10],x['turn'][cut:]],
        bridge=z0['bridge'],early=z0['early'],earlyrows=z0['rows'])
    np.testing.assert_allclose(y['nav'],y['cal'][days],rtol=1.e-10)
    np.testing.assert_allclose(np.diff(y['nav'])/y['nav'][:-1],y['rows'][:,:3].sum(1),atol=1.e-10,rtol=0)
    return y
def available(c):
    w,g,ds=context(c)
    tape=load(Q/f'main-{c}.npz')
    assert np.array_equal(tape['cut'][-N:],ds[:-1])
    weights=np.r_[bank0(c)('R',c).share[-cut-1:-1],np.ones(N-cut)]
    return w,weights,tape['gain'][-N:]
def run():
    if (I/'results.json').exists():return check(I)
    check(D)
    seal(I,'applications-r1',[D,Q,U,cold,M,first/'04-validation'],dict(repair='初次校验输出缺少摘要库导入，保留失败；规则及样本不变，核对原先保存的主成本全部请求。',failure=digest(faildir/'failed_run.json'),
        note='前段在原代理所有建仓前替换原始申请，波动、资本与调拨重算。原路径净值、权益、换手、桥接和中间日历全对齐。验证成分标签、空篮、迟到成员和截断。事后空间按五期从含保持原样的101个动作族中选对数收益最高，补计额外变动费。仅用于估计，无新审批、周末按原相对形状。另比较去全段加密净损益后的账本作为归因。'),__file__)
    support=[];tests=[];space=[];seen={};identity={}
    tape,fl,members,ops,end=inputs()
    info=rules.indicators(*inputs())
    for d0 in ['2021-09-20','2024-12-31','2025-09-04','2026-06-30']:
        r=rules.indicators(tape,fl,members,ops,d0)
        for col,full in zip([r[0],*r[1]],[info[0],*info[1]]):assert col=={d:q for d,q in full.items()if d<=d0}
        tests.append(dict(case='prefix',key=d0,error=0))
    for c in costs:
        w,weights,gain=available(c);s0=host(c);w0,cap,ds=context(c)
        assert np.array_equal(w,w0) and not w[:1091,3].any()
        test=join(c,s0,w)
        for name in ('nav','cal','turn','rows','bridge'):
            err=np.max(abs(test[name]-s0[name]))
            np.testing.assert_allclose(test[name],s0[name],rtol=1e-13,atol=1e-12)
            tests.append(dict(case=c,key=name,error=err))
        applied={B:w}
        for k,(axis,recipe)in fixed.items():
            v,st=target(c,axis,recipe);applied[k]=v
            assert not v[:1091,3].any()
            delta=v[:-1]-w[:-1];changed=np.max(abs(delta),axis=1)>1e-10
            support.append(dict(cost=c,key=k,changes=sum(changed),proxy=sum(changed[:cut]),early=sum(changed[cut:1091]),post=sum(changed[1091:]),cash=sum(delta.sum(1)<-1.e-10),adds=sum(delta.sum(1)>1.e-10),btc=sum(delta[:,0]>1.e-10),runs=sum(np.diff(np.r_[0,changed].astype(int))>0)))
            if c=='main':
                for pm in permutations(range(3)):
                    if pm==(0,1,2):continue
                    ix=[0,*[i+1 for i in pm]];r0=panel(c);p=(r0[0],r0[1][:,pm],r0[2][:,pm])
                    y=rules.compute(p,w[:,ix],cap,axis,recipe)[0]
                    err=np.max(abs(y-v[:,ix]));assert err<1e-10
                    tests.append(dict(case=k,key=str(pm),error=err))
                if axis==0:
                    for n in (0,1,2,4):
                        sel=np.arange(n)%3
                        r0=panel(c);p=(r0[0],r0[1][:,sel].copy(),r0[2][:,sel].copy())
                        q=w[:,[0,*list(sel+1)]].copy()
                        if n==4:q[:,-1]=0;p[1][:,-1]=0;p[2][:,-1]=False
                        y=rules.compute(p,q,cap,axis,recipe)[0]
                        if n==4:np.testing.assert_allclose(y[:,:4],v,atol=1.e-10)
                        if n==2:np.testing.assert_allclose(y[:1091],v[:1091,:3],atol=1.e-10)
                        tests.append(dict(case=k,key='size'+str(n),error=0))
        if c=='main':
            old=load(faildir/'main.npz')
            for k in old:np.testing.assert_array_equal(applied[k],old[k])
        z.store(I/f'{c}.npz',**applied)
        for key,arr in applied.items():identity[c,key]=hashlib.sha256(arr.tobytes()).hexdigest()
        diff=np.stack([(item[:-1]-w[:-1])*weights[:,None] for item in applied.values()])
        ret=np.diff(s0['nav'])/s0['nav'][:-1]
        y=(diff*gain).sum(2)
        assert np.all(1.+ret+y>0.)
        for n in [5,1,21]:
            idx=np.arange(0,N,n);best=np.add.reduceat(np.log1p(ret+y),idx,axis=1).argmax(0)
            choose=best[np.arange(N)//n];v=diff[choose,np.arange(N)]
            tax=np.abs(np.diff(v,axis=0,prepend=np.zeros((1,4)))).sum(1);tax[-1]+=sum(abs(v[-1]))
            for fee in [False,True]:
                net=ret+(v*gain).sum(1)-tax*(.001 if c=='main'else .003)*fee
                nav=np.r_[1.,(1+net).cumprod()]
                cal=s0['cal']*(nav/s0['nav'])[np.searchsorted(days,np.arange(len(s0['cal'])),side='right')-1]
                rate=nav[-1]**(365.25/days[-1])-1
                space.append(dict(cost=c,n=n,extra=fee,cagr=rate,dd=max(1-cal/np.maximum.accumulate(cal)),cm=rate/max(1-nav/np.maximum.accumulate(nav)),terminal=nav[-1],fee=tax.sum()*(.001 if c=='main'else .003)*S*fee))
    aliases={}
    for k in applied:aliases[k]=seen.setdefault(tuple(identity[c,k]for c in costs),k)
    for tag,lines in [('support',support),('proof',tests),('space',space)]:csvout(I,tag,lines)
    save(I,'aliases.json',aliases);done(I,unique=len(seen),cases=len(fixed))
if __name__=='__main__':
    try:run()
    except Exception:fail(I);raise

