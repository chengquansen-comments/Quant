"""One transfer controller. R1 uses frozen MS246S; later rounds use the reduced permit on MS234A."""
from .z8_mup_base import *
from . import z8_mup_model as slim,z8_muk_model as gate,z8_muf_model as inner,z8_mui_model as floor,z8_jy_recombine_r3 as funds
from types import SimpleNamespace
from contextlib import ExitStack
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.fitC,priorC.pressC,lastRun.familyC],dict(
      roles=labels,groups=groups,reference=ids[G],support=table(coverageC,'support'),
      aim='三轮精简只改研究入口。MS254C为精简母版，MS185EM为正式版。先求可验证的等价简化，再删状态或交易判断。对等价代码不另记独立收益支持。禁止补选或按后段选参。',
      first='MS270E 把MS251B和MS254C两层风险转移合并到同一次审批。删除逐笔盈利/非正/保护性卖出归因、保护标记和四币分类队列，因254C不读它们。只按实际净减和前期批准意图计算信用，逐笔承诺不提前释放。最近五期的先进先出只算一次，分前四期和本期，原21期波动、五期半导体走弱、同步压力衰减、上期增强风险及第三仓均保留。目标等价。',
      second='MS271L 在270E上把三币保护与额外卖出合并。242F不用等待率，去掉各币五期应减/实减窗口，仅取原下行矩阵对角。原246S的主动恢复额度恒为零，删去该通道与昨日额外卖出向量。保留原回吐、疲劳、折扣、数量锚、修复保护和快慢判断。额外卖出从有记忆步速改为单期合计最多账户2.5点。极端状态可能不等价，必须合成反证。',
      third='MS272C 不再检查上一日短效率，只在当期短、中效率均负时按同一上限放行主动卖出。MS272W 保留271L的减仓票，第三仓只停新增，按原有回收净额先抵缺口，单期最多2.5点，不再主动收回存量，不读取上次干预。MS272J 联用两项。均不改变双核优先、原有上游审批、第三仓可用额度和清仓规则。',
      lock='按前813期双成本实质保留原年化和回撤、Calmar，配平误差与200%压力线；在通过保留线的方案中优先删除的有效判断多者。并列先比较较低原倍率Calmar，再比较换手。精简允许年化少至多0.5个百分点，日历回撤加深至多0.1点，Calmar至少99.5%，另列严格不退。两档分别核对，后487和入篮后318不重选。原倍率与等风险下，入篮后不得落后正式，单列对254C变化。',
      tests='主窗1300，原倍率1.075，等风险以正式前813期同成本净收益波动为准，只调整加密倍率0.8到1.25最多六步，0.24%停、0.5%验收。执行8情景、主压、原与配平，1.3倍压力与1.5倍固定冲击，100%预警超过200%否决。额外步长0.8与1.2，按正式撤最佳和前三、隔21滚动504与扩展每126重选。累计1605加本轮5条及10邻档共1620，按净路径去重统计6与8块PBO，DSR加6。首尾126和252、事件及63分块、5000次同步抽块。仅历史研究，不自动晋升或下单。'))
    end(planC,models=variants)
@lru_cache(2)
def features(c):
    f=alt.inputsD(c)
    return f['base'][:,1:],f['eff'],np.diagonal(f['sigma'],axis1=1,axis2=2)
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return priorC.sim(c,k,scale,sc,minute)
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1 and set(seq)<=set([B,k])
    originalPermit=k==E
    clock=tuple(('246S' if originalPermit else '234A') if t!=B else B for t in seq)
    lag=int(sc=='single');n=N-cut
    ctx=SimpleNamespace()
    actor=engine.a.F.Allocation;sel=engine.a.F.Combined;cls=engine.motor.Gate
    policy=engine.a.policy;ledger=funds.stock.Inventory
    snapshot0=actor.snapshot;start0=cls.start;decide0=sel.decide;room0=policy.room;pace0=inner.pace
    close0=ledger.close;permit0=actor.permission;price=engine.a.risk_fn(S)
    credit=np.zeros((n,4));relief=np.zeros((n,11));offers=np.zeros((n,13))
    trace=np.zeros((n,6));pnl=np.zeros((n,2));co=np.zeros(n)
    before=np.zeros((n,7));sell=np.zeros((n,3));tape=np.zeros((n,8,7))
    baseSeries,eff,diag=features(c)
    def close(self,*args,**kw):
        r=close0(self,*args,**kw);ctx.stock=self
        return r
    def snapshot(self,i,total,snap):
        ans=snapshot0(self,i,total,snap)
        ctx.i=i;ctx.active=i>=lag and seq[cut+i-lag]!=B
        assert len(ctx.stock.pnls)==i
        if not i:
            self.discount=np.zeros(3);self.lock=np.zeros(3)
            co.fill(0.);pnl.fill(0.);offers.fill(0.);relief.fill(0.)
        else:
            credit[i]=gate.evidence(ctx.snap,snap,self.water.prev[2][:4],price)
            pnl[i]=ctx.stock.pnls[-1]
        weak,co[i]=slim.cycle(pnl,i)
        sync=max(co[j0]*(1.-(i-j0)/5.)for j0 in range(max(0,i-4),i+1))
        ctx.snap=snap.copy();tape[i]=snap;trace[i,:3]=[weak,sync,co[i]]
        return ans
    def start(self,i,total,snap,common):
        assert ctx.i==i
        ctx.common=common.copy()
        return start0(self,i,total,snap,common)
    def decision(self,i,raw0,old,recipe,cap):
        v=decide0(self,i,raw0,old,recipe,cap)
        pos=ctx.snap[0]*ctx.snap[1]/S;pend=abs(ctx.snap[7])/S
        need=gate.gap(ctx.common*(1.-sum(old)),pos,pend)
        cr=sum(need[:4]);semi=sum(need[4:])
        if not ctx.active:target,detail=v,np.zeros(3)
        elif k in (W3,J3):target,detail=slim.park(v,old,cr,semi,strength)
        else:target,detail=gate.third('251B',v,old,cr,semi,sum(relief[i-1,7:9])if i else 0.,strength)
        relief[i]=[sum(old),cr,semi,sum(v),sum(target),cap,*detail,self.owner,max(0.,sum(v)-sum(old))]
        if detail[1]+detail[2]>1.e-12:
            self.log[-1]['after']=sum(target);self.track[-1]['order']=sum(target)
        assert np.all(np.asarray(target)<=np.asarray(v)+1.e-9)
        return target
    def room(*args):
        ctx.args=args;return room0(*args)
    def pace(key,base,grant,trend,space,profit,mult):
        native=pace0(key,base,grant,trend,space,profit,mult)
        i=ctx.i
        if not ctx.active:return native
        used=offers[i-1,10] if i else 0.
        cap=slim.transmission(credit[max(0,i-4):i+1,2:4],trace[i,0],trace[i,1],used)
        new,offers[i]=gate.offer('251B',native,trend,space,cap,offers[i-1,9]if i else 0.,strength,ctx.args)
        trace[i,3:]=[used,cap,offers[i,10]]
        return new
    def permit(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
        regular,beta,info=permit0(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net)
        i=memory[0];t=max(0,i-lag);before[i]=regular
        if not ctx.active:
            self.discount[:]=0.;self.lock[:]=0.;sell[i]=0.
            return regular,beta,info
        snap=tape[i,:,1:4];look=tape[t,:,1:4]
        px=snap[1]/S;amt=snap[0]*px;upper=regular[1:4]
        assert np.max(abs(amt-held[1:4]))<1e-9
        sig=slim.score(look[0]*look[1]/S,look[5]/S,look[4]/S,diag[t],eff[t])
        repair=(eff[t,:,0]>0.)&(px>tape[i-1,1,1:4]/S)&(tape[i-1,0,1:4]>1.e-10) if i else np.zeros(len(upper),bool)
        if lag:repair&=(t>0)&(look[1]>tape[max(0,t-1),1,1:4])
        protected,self.discount,self.lock,_=floor.protect(baseSeries[cut+t]*scale,upper,amt,px,self.discount,self.lock,sig,repair,1.)
        last=None if k in (C,J3) else eff[t-1,:,0] if t else np.zeros(len(upper))
        final,sell[i]=slim.sell(upper,amt,protected,eff[t,:,0],eff[t,:,1],last,strength)
        assert np.all(final>=protected-1e-10) and np.all(final<=upper+1e-10)
        regular=regular.copy();regular[1:4]=final;self.water.prev=(*self.water.prev[:2],regular.copy())
        return regular,beta,info
    with ExitStack()as stack:
        for obj,name,fn in [(ledger,'close',close),(actor,'snapshot',snapshot),(cls,'start',start),(sel,'decide',decision),(policy,'room',room),(inner,'pace',pace)]:
            stack.enter_context(patch.object(obj,name,fn))
        if not originalPermit:stack.enter_context(patch.object(actor,'permission',permit))
        mother=alt if originalPermit else core
        x,m=mother.sim(c,clock[cut],scale,sc,minute,route=clock)
    if originalPermit:
        before=x['preProtect'];sell=x['permits'][:,:,11]
        for f0 in ('stockTest','permits','safety'):x.pop(f0,None)
    assert np.min(x['book'][:,4]/S-x['prior'])>=-1e-8
    assert np.min(x['decision'][:,22]-np.maximum(x['prior'],x['third']))>=-1e-8
    assert np.all(offers[:,10]<=offers[:,8]+1e-9)
    np.testing.assert_allclose(pnl[1:],x['book'][:-1,1:3]/S,atol=1e-9)
    np.testing.assert_array_equal(x['nativeBTC'][:,0],x['nativeBTC'][:,1])
    x.update(releaseRisk=credit,priority=relief,transfer=offers,compact=trace,sales=sell,preProtect=before,inventoryTest=tape)
    return x,m
def evaluate(c,k,x,m,l=cut,r=train):
    res=a.metric(x,x,l,r)
    _,p,h=j.checks.stress(x,m);sl=slice(l-cut,r-cut)
    return dict(cost=c,key=k,cagr=res['cagr'],dd=res['dd'],cm=res['calmar'],sortino=res['sortino'],vol=vol(x,l,r),peak=max(p[sl]),heavy=max(h[sl]),alerts=sum(p[sl]>=alarm),over=sum(np.maximum(p[sl],h[sl])>limit200))
def work(job0):
    c,k=job0
    x,m=sim(c,k);j.checks.invariant(x)
    storex(folder(k),c,k,x,m)
    q=evaluate(c,k,x,m);full=evaluate(c,k,x,m,cut,N)
    print(k,c,full['cagr'],full['dd'],flush=True)
    return dict(**q,**{'after_'+v:n for v,n in full.items()if v not in ('key','cost')})
def run():
    initial();assert sealed(planC)
    for d,g in zip(stages,groups):
        if sealed(d):continue
        freeze(d,[planC,coverageC],dict(group=g,source=[ids[B],ids[G]],description=[labels[k]for k in g]))
        try:
            csvout(d,'screen',list(serial(work,[(c,k)for k in g for c in costs])))
            end(d,group=g)
        except Exception:fail(d);raise
if __name__=='__main__':run()
