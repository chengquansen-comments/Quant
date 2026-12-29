"""Research adapter for MS02, two nominated legs within one absolute principal cap."""
from .z8_msd_design import *
from . import z8_jlr96_review as orig
from .z8_ms_checks import base_scaled
@lru_cache(None)
def early_approval():
    src=inspect.getsource(orig.close)
    assert src.count('np.count_nonzero(third)<=1')==1
    env=vars(orig).copy()
    exec(compile(src.replace('np.count_nonzero(third)<=1','np.count_nonzero(third)<=2'),'<two requests, one reserve>','exec'),env)
    return m.d.locally(proxy.review.close,approve=env['close'])
def planlabels(key,ds,overrides):
    return [overrides.get(str(d[:7]),key)for d in ds]
def early(c,key,overrides,scale=None):
    if scale is None and key in ('B','D') and not overrides:
        return z.early(c,'07'if key=='B'else'10')
    inp=eng.early_bank(c,'live','price',False)('R',c)
    offset=j.start
    q=inp.ds[offset:-1]
    plan,first=calendar(inp.cl,q,offset,key,False,planlabels(key,q,overrides))
    selection=None
    def nominate(i,cap,last,old,held,core):
        nonlocal selection
        w,selection=at(plan[i-offset],first[i-offset],selection,cap)
        charge=proxy.guard.stress(proxy.guard.stack(held[:7],core*(1-sum(old))),sum(old))
        room=max(0.,(.8-charge)/(.45+1.05*.15*.55+.01))
        pace=.025 if last<=1.e-10 else .05
        goal=cap*w
        keep=np.minimum(old,goal);add=goal-keep
        if np.count_nonzero(w)==1:
            k=int(np.argmax(w))
            keep[k]=min(goal[k],old[k]+pace,old[k]+room)
        else:keep+=add*min(1.,min(room,pace)/max(sum(add),1.e-15))
        assert sum(keep)<=cap+1.e-10 and sum(np.maximum(keep-old,0.))<=min(pace,room)+1.e-10
        return keep
    src=inspect.getsource(proxy.simulate)
    token='        if winner>=0:'
    assert src.count(token)==1 and src.count('1.075')==3
    src=src.replace(token,'        if i>=offset:third=nominate(i,cap,last,old3,held,core)\n        elif winner>=0:')
    if scale is not None:src=src.replace('1.075','(ratio if i>=offset else 1.075)')
    # 'ratio' also denotes the settlement quote vector inside the archived routine.
    src=src.replace('(ratio if i>=offset else 1.075)','(alpha if i>=offset else 1.075)')
    env=dict(vars(proxy),bank=lambda *args:inp,review=NS(close=early_approval()),alpha=scale,nominate=nominate,offset=offset)
    exec(compile(src,'<research third vector>','exec'),env)
    return env['simulate']('R',c)
def replay(c,key,scene='normal',overrides=None,scale=None):
    eng.boot()
    if scene=='native':eng.native()
    alt=overrides or {}
    matrix,offset=panel()
    route=planlabels(key,rt.ds,alt)
    plan,first=calendar(matrix,rt.ds,offset,key,scene=='exOil',route)
    xlogs=[]
    def policy(labels,scenario,unused):
        class Select:
            leverage=1.5 if scenario=='single' else 1.
            def __init__(self,*args):self.slot=None
            def decide(self,i,old,cap,ceiling,bank,pnl,need,gross,profits):
                assert len(old)>=4 and min(old)>=-1.e-9 and cap<=ceiling+1.e-10
                w,self.slot=at(plan[i],first[i],self.slot,cap)
                request=np.zeros(len(old));request[:4]=cap*w
                assert sum(request)<=cap+1.e-10
                if scene=='exOil':assert request[3]==0
                winner=rt.assets[int(np.argmax(w))]if any(w)else 'CASH'
                self.info=dict(winner=winner,hot=False,cut=0.,pause=False,returning=0,refund=0.,growth=0.,rotation=0.,filled=0.,short=0.,bank=bank,profit=pnl)
                xlogs.append([i,cap,*w,*old[:4]])
                return request
        return Select
    u,brake,_=book.vectors(c,'02')
    run=m.d.locally(h.form(brake),policy=policy)
    sector=eng.leg(c,'live')
    shadow=None
    if scene!='native':
        shadow=run(c,scene,scale,eng.inp(c)['base'],sector,route,['base']*1301,None)
        xlogs.clear()
    v=run(c,scene,scale,u,sector,route,['clip']*1301,shadow)
    doc=np.asarray(xlogs)
    if scene=='native':
        assert len(v['nav'])==95
    else:
        assert doc.shape==(1300,10) and np.array_equal(doc[:,0],np.arange(1300))
        np.testing.assert_allclose(doc[:,6:].sum(1),v['prior'],atol=1.e-9)
        np.testing.assert_allclose(v['book'][:-1,5]/S,v['prior'][1:],atol=1.e-9)
        assert np.all(v['book'][:,4]/S+1.e-9>=v['prior'])
        assert np.all(v['decision'][:,22]+1.e-9>=np.maximum(v['third'],v['prior']))
        if scene!='single':assert max(v['third']-v['book'][:,4]/S)<1.e-9
    return v,doc

def water(v):
    b=v['book'];held=v['prior']*S
    net=held+b[:,3]+b[:,16]-b[:,5]
    turnover=b[:,13]*S
    sell=(turnover+net+b[:,17])/2
    buy=turnover-sell
    assert min(sell)>-1.e-6 and min(buy)>-1.e-6
    demand=np.maximum(0.,held-v['third']*S)
    return np.c_[held,demand,sell,buy,net,np.minimum(np.maximum(net,0.),demand),v['trace'][:,15],b[:,5]]
def crosscheck(v,doc):
    # Convert marked holdings back to opening execution amounts; no use of planned sells as fills.
    a=m.j.inputs();n=1299
    h0=doc[:-1,6:]*S;h1=doc[1:,6:]*S
    op=a.op[1:n+1,:4];cl=a.px[:n+1,:4]
    old_at_open=h0*op/cl[:-1]
    new_at_open=h1*op/cl[1:]
    gross=new_at_open-old_at_open
    sell=(-gross).clip(0.);buy=gross.clip(0.)
    flow=water(v)
    np.testing.assert_allclose(flow[:n,2],sell.sum(1),atol=1.e-6)
    np.testing.assert_allclose(flow[:n,3],buy.sum(1),atol=1.e-6)
    np.testing.assert_allclose(flow[:n,4],sell.sum(1)-buy.sum(1)-v['book'][:-1,17],atol=1.e-6)
    return float(np.max(abs(flow[:n,2]-sell.sum(1))))
def work(c):
    for key in ['D','B',*spec]:
        v,doc=replay(c,key)
        pre=early(c,key,{})
        x=eng.join(v,pre)
        err=crosscheck(v,doc)
        if key in ('D','B'):
            for new,old in [(v,prior.raw(c,key)),(x,prior.get(c,key))]:
                for k in new:np.testing.assert_array_equal(new[k],old[k],err_msg=k)
            # Verify the early vector callback itself on the original single-winner corner.
            check=early(c,key,{'1990-01':key})
            for name in pre:
                if pre[name].dtype.kind in 'f':np.testing.assert_allclose(check[name],pre[name],rtol=1.e-10,atol=1.e-9)
                else:np.testing.assert_array_equal(check[name],pre[name])
        h.store(P/f'{c}-{key}.npz',**x)
        h.store(P/f'late-{c}-{key}.npz',**v)
        h.store(P/f'doc-{c}-{key}.npz',inputs=doc,recovery=water(v))
        print(c,key,round(err,8),time.strftime('%H:%M:%S'),flush=True)
def run():
    verify_run(D)
    lock(P,'18-replay',[D,prior.P,ms.P,h.J,ms.D],dict(test='双核参考与真实模拟共用新排名，审批逐腿取严，余额按真实模拟持仓结算，首四标的合计不突破原许可。首109期研究副本仅将非零申请数上限1改为2，限额共享。原四格D及B必须逐值复现，开盘资金按下一收盘的数量差复核。'))
    with ProcessPoolExecutor(2)as pool:list(pool.map(work,COST))
    done(P,paths=(len(spec)+2)*2)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(P,e);raise
