"""Post-hoc diagnostics, never used for selection. Original masks and transaction feedback remain separate."""
from .z8_mtt_book_r1 import *
from . import z8_mtt_book_r1 as book,z1_audit_engine as allocation,z8_mts_core as core
marks=R/'z2-baseline-transfer-audit_20261219/ledger.json'
shares=R/'z3-sleeves-verified_20261219/ledger.json'
def upstream(c,key,x,y):
    orig=read(marks)[c];s=np.asarray(read(shares)[c]['shares'])
    arr=np.asarray(orig['marks']);ix=orig['sessions'].index(dates[cut])
    px=arr[:,:,0].copy()
    assert ix==253 and orig['dates']==dates[cut:]
    def split(prices):
        rule=allocation.Rule(.55,.25,'2month',252,.35,1.)
        info=allocation.outer(orig['sessions'],prices,arr[:,:,1],rule,start=ix,fee_rate=.001 if c=='main'else .003,detail=True)
        return info['leg']/info['nav'][:,None],info['trades']
    test,_=split(px)
    np.testing.assert_allclose(test,s,atol=1.e-12)
    # Observed net difference per unit of the original capital slot. Never applies a later return to an earlier date.
    delta=(x['rows'][cut:,0]-y['rows'][cut:,0])/(1.075*s[:-1,0])
    base=px[ix+1:,0]/px[ix:-1,0]
    assert min(base+delta)>0.
    px[ix+1:,0]*=np.cumprod(1.+delta/base)
    new,trades=split(px)
    change=new/s
    panel=dict(orig,marks=arr.copy());panel['marks'][:,:,0]=px
    g=core.policy.energy(panel,dates[cut:-1])
    def ratio(n):
        r=px[1:]/px[:-1]-1.
        stop=np.arange(ix,len(px)-1);stop[0]-=1
        sample=np.lib.stride_tricks.sliding_window_view(r,n,axis=0)
        v=np.maximum(1.e-6,sample[stop-n].std(2,ddof=1))
        return v[:,1]/v.sum(1)
    votes=np.stack([ratio(n)for n in (63,126,252)],axis=1)
    if key==B:
        np.testing.assert_allclose(votes,core.votes(c),atol=1.e-12)
        np.testing.assert_allclose(g,core.signs(c),atol=1.e-12)
    w=j.intent(c,key).copy();w[cut:]*=change[:,:1]
    u=inner(c);v=change[:,1]
    modified=dict(u,w=u['w']*v[:,None],ret=u['ret']*v[:-1],parts=u['parts']*v[:-1,None])
    # Pass the new two-vote vector through both calls. Check the old feed before replacing it.
    src=inspect.getsource(core.replayN)
    tag='        if i:np.testing.assert_allclose(r,ratios[i],atol=1.e-10,rtol=0.)'
    assert src.count(tag)==1
    env=dict(vars(core),before=core.votes(c),votes=lambda cc:votes,signs=lambda cc:g)
    exec(compile(src.replace(tag,"        if i:np.testing.assert_allclose(r,before[i],atol=1.e-10,rtol=0.)\n        r=ratios[i]"),'<MS188 upstream>', 'exec'),env)
    with patch.object(a,'replayN',env['replayN']),patch.object(book,'inner',lambda cc:modified):
        out,_=replay(c,w,minute=False,guard=key!=B)
    if key==B:
        for q0 in ['nav','cal','book','rights','order','core','third']:np.testing.assert_allclose(out[q0],x[q0],atol=1.e-8,rtol=1.e-10)
    return out,dict(count=len(trades),maxDiff=max(abs(new[:,0]-s[:,0])),meanDiff=np.mean(abs(new[:,0]-s[:,0])),voteChanges=int(sum(np.any((votes[:,::2]>.5)!=(core.votes(c)[:,::2]>.5),axis=1)))),np.column_stack([s[:,0],new[:,0]])
def worker(c):
    data={k:load(fp(raw,c,k))for k in keys}
    out=[];xf=[]
    for typ in ['noHype','flow']:
        for k in keys:
            w=j.intent(c,k).copy();detail={}
            if typ=='noHype':
                w[:,3]=0.
                x,_=replay(c,w,minute=False,guard=k!=B)
                assert not np.any(x['goal'][:,3])
                np.testing.assert_allclose(x['nav'][:1092],data[k]['nav'][:1092],rtol=1.e-10)
            else:
                x,detail,sh=upstream(c,k,data[k],data[B])
                for ii,v in enumerate(sh):xf.append(dict(key=k,cost=c,day=dates[cut+ii],prior=v[0],response=v[1]))
            z.store(fp(signal,c,k,typ),**{name:x[name]for name in ['nav','cal','rows','turn','goal','order','third','core','approval']})
            if k==B:b0=x
            for ph in ['actual','late','dual','post','lateTwo']:
                l,r=phases[ph];orig=a.metric(b0,b0,l,r)
                out.append(dict(key=k,mode=typ,cost=c,phase=ph,refCM=orig['calmar'],refDD=orig['dd'],**detail,**a.metric(x,b0,l,r)))
            print(c,k,typ,flush=True)
    csvout(signal,c+'-shares',xf)
    return out
def run():
    if sealed(signal):return
    assert sealed(raw)
    freeze(signal,[plan,raw],dict(experiment='事后上下游敏感性。noHype 在各版已生成申请后把 HYPE 归零，不把该额指定分给别币，原广度和信号不动，不等价于历史未上市。flow 仅为一次因果反馈诊断。按两次完整回放的加密净贡献差除以期初原资本份额及基础倍率，加入原独立加密参考日收益。原253日预热、252倒波动、双月25点带、上下限及调拨成本不变，重算份额、投票、势能，两仓申请和半导体净损益分量按新旧份额比变化，完整重放。保持原保护与时钟。未改正式上游定义，未迭代自融资。不能当作独立重建的加密策略净值。',marks=digest(marks),shares=digest(shares)))
    try:
        with ProcessPoolExecutor(2)as pool:rows=sum(pool.map(worker,costs),[])
        csvout(signal,'diagnostics',rows);end(signal,diagnostic=True)
    except Exception:fail(signal);raise
if __name__=='__main__':run()