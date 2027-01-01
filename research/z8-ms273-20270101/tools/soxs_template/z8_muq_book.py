"""One three-sleeve research controller. Assets, funding, orders, daily close and hard approvals stay upstream."""
from .z8_muq_base import *
from . import z8_muq_model as rule
from contextlib import ExitStack
from types import SimpleNamespace
import inspect
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.fitC,priorC.pressC,priorC.familyC],dict(
      source=ids[P],groups=groups,roles=labels,support=table(coverageC,'support'),
      fixed='原 MS271E 减仓保护、数量锚和逐币既有卖出许可保留。新卖出成分出现时按 2.5 点，续步按 5 点增量分配，禁止固定 2.5 点替代。第三仓原 195 排名及审批、双核同时有缺口先暂停新增、持续时主动收回均保留。旧仓未平不释放。保留 BTC 独立轮换与成分币对称。无生产变更。',
      first='MS273E 将 MS234A、MS246S 的 MS271E 等价许可与三仓转移并入同一日级适配器。第三仓软回收只计算生效的木火申请需求窗口，实际申请仍逐腿核对并进入硬审批。去掉本版不使用的假设预留压力及只记录不限制的提交转接。上游硬约束、真实库存与费用原样。',
      second='MS274E 在第一轮上移除未使用的第二次币间调配和状态，第一组只保留非正退让。上一期资格取上游已授权请求，持仓盈亏直接读取前态，不能反推资格。第三仓被动让位与主动回收各只需上一期是否生效。风险状态只读最近 22 期损益、5 期信用及同步压力。审计仍单列全部路径。',
      third='MS275E 专用化 MS195WF 和滚动投票。仅需原特征面板四列，不计算未启用的提前反转、替代轮换及放行信号。交易效率正负符号共用，原保护保留。MS275F 试用已有快效率替代另一快确认强度。MS275U 再共用中效率，检验不同幅度是否可互换。保留原有卖出步速、原压力上限及第三仓主动回收。各版独立从当时状态回放。',
      exact='前两轮及275E以逐值对齐为目标，常规四条完整路径和八环境的目标、已持、订单、净损益与压力都核对。对等价实现不重复计经济支持。主窗同成本对254C两档分别满足年化不降且日历最大回撤不增加，等风险也须满足，不沿用宽松容差。另对正式版独立验收，报告对两者比较。主窗首813期锁定，按硬上限、等风险匹配、双档严格达标、删减量、较低Calmar、换手依次选择。后487期与实际入篮后318期只检验，不补选。',
      checks='双成本原倍率1.075，正式813期波动为标尺，只调加密系数0.8至1.25六步，0.24%停0.5%容差。原倍率与匹配双档入篮后净终值及共同Calmar不低于正式，日历回撤不高。另逐格检查母版。保留八个场景，1.3倍综合及1.5倍固定冲击，100%预警超200%否决。原与等风险、年度、13事件与固定63期、5000次配对抽样、撤最佳与前三、126及252首尾、滚动504及扩展隔21期每126重选。邻档0.8与1.2仅扰动可选半导体增强申请，不改变减仓及第三仓步长。1620加5及10邻档，6/8块PBO，DSR加既往六次中断。只读研究。'))
    end(planC,models=variants)
@lru_cache(2)
def features(c):return load(coverageC/(c+'.npz'))
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return priorC.sim(c,k,scale,sc,minute)
    seq=tuple(route) if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    n=N-cut;lag=int(sc=='single')
    f=features(c);w=f['base'].copy();w[cut:]*=scale/1.075
    stateful=k!=A;signals=k in (X,V,Y)
    actor=engine.a.F.Allocation;selector=engine.a.F.Combined;cls=engine.motor.Gate
    policy=engine.a.policy;ledger=funds.stock.Inventory
    close0=ledger.close;start0=cls.start;plan0=actor.permission;source=inspect.getsource
    choose0=selector.decide;return0=selector.adjust
    claim0=soft.claim;approve0=policy.permit;room0=policy.room
    snapshot0=actor.snapshot;price=engine.a.risk_fn(S)
    ctx=SimpleNamespace()
    # Append-only outputs are not read to reconstruct qualification, clocks or state.
    poslog=np.zeros((n,8,7));credits=np.zeros((n,4));sales=np.zeros((n,3))
    flows=np.zeros((n,11));offers=np.zeros((n,13));premix=np.zeros((n,3,4))
    capital=np.zeros((n,16));proof=np.zeros((n,7));btc=np.zeros((n,2));presence=np.zeros((n,6))
    effective=np.zeros((n,2));risklog=np.zeros((n,6))
    def close(self,*a0,**kw):
        v=close0(self,*a0,**kw);ctx.stock=self
        if len(self.data)==1:
            ctx.m=rule.Memory(3);ctx.ready=False
            ctx.prev=np.zeros(3);ctx.pl=np.zeros(3);ctx.profit=False
            if not stateful:
                ctx.old=np.zeros(3,bool);ctx.spare=np.zeros(3)
            for q in (poslog,credits,sales,flows,offers,capital,proof,presence,btc,premix,effective,risklog):q.fill(0.)
        return v
    def hook(fn):
        text=source(fn)
        token='        room=sleeve.live_room(carry,prev_core,common,d.room[i])'
        if fn.__name__=='budget_bind'and token in text:
            assert text.count(token)==1
            text=text.replace(token,"        from tools.soxs_template.z8_muq_book import adjust\n        adjust(i,total,common,carry)\n"+token)
        return text
    def adjust0(i,total,common,carry):
        m=ctx.m;assert len(ctx.stock.data)==i+1
        t=max(0,i-lag);ctx.i=i;ctx.t=t;ctx.on=i>=lag and seq[cut+t]!=B
        snap=ctx.stock.data[i];row=snap[:,1:4];pos=row[0]*row[1]/total;pl=row[4]/total
        b=common[1:4].copy();btc[i,0]=common[0]
        old=(w[cut+max(0,t-1),1:]*1.075>1.e-10)if i else np.zeros(3,bool)
        if not stateful:old=ctx.old
        if lag and i:
            prev=ctx.stock.data[i-1][:,1:4]
            h=np.minimum(pos,prev[0]*prev[1]/total if stateful else ctx.prev)
            pnl0=np.minimum(pl,prev[4]/total if stateful else ctx.pl)
        else:h=pos;pnl0=pl
        if not stateful:ctx.prev=pos;ctx.pl=pl;ctx.old=b>1.e-10
        ctx.ready=True;ctx.oldprofit=ctx.profit
        ctx.profit=bool(np.any(common[4:]*snap[0,4:]>0.)and float(sum(snap[4,4:]))/total>0.)
        if ctx.on:
            ref=f['base'][cut+t,1:];d=b*np.divide(f['demand'][cut+t,1:]*scale,ref*scale,out=np.ones_like(b),where=ref>1.e-10)
            z0=f['panel'][t];ok=f['ok'][t];eff=f['eff'][t]
            if signals:
                ctx.signs,ctx.fade=rule.factors(eff)
                wood,m.trend=rule.allocation(b,ok,old,h,pnl0,m.trend,rule.features(k,z0,eff))
            else:
                wood,m.trend,_=wf.model.step('195WF',z0,b,ok,h,pnl0,old,m.trend,1.)
            if stateful:pre,m.concede=rule.concede(b,d,wood,ok,h,m.concede)
            else:pre,m.concede,ctx.spare,_=blend.step('226W',b,d,wood,ok,old,h,pnl0,z0,m.concede,ctx.spare,1.)
            vote=np.mean(ctx.signs[ok].mean(1)) if signals and np.any(ok) else f['vote'][t]
            assert vote==f['vote'][t]
            target,m.tilt=rule.tilt(pre,b,vote,f['mean'][t],m.tilt)
        else:
            wood=pre=target=b.copy();m.trend.fill(0.);m.concede.fill(0.);m.tilt=0.
        common[1:4]=target;btc[i,1]=common[0]
        ctx.wood=wood;ctx.common=common.copy()
        premix[i]=np.column_stack((b,wood,pre,target))
        presence[i,0]=1.
    def claim(state,plan,held,pending,days=3):
        if not ctx.ready:return claim0(state,plan,held,pending,days)
        ctx.ready=False;real=plan.copy()
        if ctx.on:real[1:4]=ctx.wood
        receipt,need=claim0(state,real,held,pending,days)
        ctx.gap=paceRule.gap(plan,held,pending)
        effective[ctx.i]=[ctx.gap,need];presence[ctx.i,1]=1.
        return receipt,need
    def snapshot(self,i,total,snap):
        ans=snapshot0(self,i,total,snap)
        assert i==ctx.i and len(ctx.stock.pnls)==i
        m=ctx.m
        if i:
            credits[i]=gate.evidence(ctx.stock.data[i-1],snap,self.water.prev[2][:4],price)
            m.pnl.append(ctx.stock.pnls[-1])
        else:m.pnl.append(np.zeros(2))
        m.credit.append(credits[i,2:4].copy())
        if i>=22:
            z0=np.asarray(m.pnl)
            rms=np.maximum(1.e-12,np.mean(z0[:-1]**2,axis=0)**.5)
            now=min(1.,max(0.,min(-z0[-1]/rms)))
            weak=min(1.,max(0.,-z0[-5:,1].sum()/(rms[1]*5**.5)))
        else:weak=now=0.
        m.down.append(now);sync=max(u*(1.-j0/5.)for j0,u in enumerate(reversed(m.down)))
        ctx.cap= riskRule.transmission(m.credit,weak,sync,m.used)
        risklog[i,:5]=weak,sync,now,m.used,ctx.cap
        poslog[i]=snap;ctx.snap=snap;presence[i,2]=1.
        return ans
    def start(self,i,total,snap,common):
        assert i==ctx.i
        np.testing.assert_array_equal(common,ctx.common)
        return start0(self,i,total,snap,common)
    def decision(self,i,raw0,old,recipe,cap):
        originalTarget=choose0(self,i,raw0,old,recipe,cap)
        a=ctx.snap;pos=a[0]*a[1]/S;pend=abs(a[7])/S;m=ctx.m
        needs=gate.gap(ctx.common*(1.-sum(old)),pos,pend)
        cr=sum(needs[:4]);semi=sum(needs[4:])
        if ctx.on:
            target,detail=gate.third('251B',originalTarget,old,cr,semi,float(m.recalled),1.)
        else:target,detail=originalTarget,np.zeros(3)
        amt=sum(detail[1:])
        m.recalled=bool(amt>1e-10) if stateful else amt
        if amt>1.e-12:
            self.log[-1]['after']=sum(target);self.track[-1]['order']=sum(target)
        assert np.all(np.asarray(target)<=np.asarray(originalTarget)+1.e-9)
        flows[i]=[sum(old),cr,semi,sum(originalTarget),sum(target),cap,*detail,self.owner,max(0.,sum(originalTarget)-sum(old))]
        presence[i,3]=1.
        return target
    def release(self,i,prior0,deploy,eq,cap,reserve,passive):
        before=return0(self,i,prior0,deploy,eq,cap,reserve,passive)
        m=ctx.m
        back=paceRule.release('231J'if ctx.on else B,max(0.,before-.025),ctx.gap,float(m.returned),1.)
        m.returned=bool(back>1.e-10) if stateful else back
        free=before-back
        capital[i,2:6]=[ctx.gap,before,free,back]
        assert free>=-1.e-9 and reserve+free>=max(prior0,min(cap,deploy/eq))-1.e-8
        if back>0.:self.track[-1].update(reserve=reserve+free,back=self.track[-1]['back']+back)
        return free
    def room(*args):
        ctx.args=args
        return room0(*args)
    def approve(spec,r,trend,baseline,space):
        grant,info=approve0(spec,r,trend,baseline,space)
        i=ctx.i;m=ctx.m
        profit=ctx.profit and (not lag or (i>0 and ctx.oldprofit))
        native=paceRule.pace('231J'if ctx.on else B,baseline,grant,trend,space,profit,1.)
        if ctx.on:
            new,offers[i]=gate.offer('251B',native,trend,space,ctx.cap,m.boost,strength,ctx.args)
            m.boost=offers[i,9];m.used=offers[i,10]
        else:new=native;m.boost=0.;m.used=0.
        risklog[i,5]=m.used;capital[i,6:]=[*baseline,*grant,*new,space,*trend[0],1.]
        presence[i,4]=1.
        return new,info
    def permit(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
        regular,beta,info=plan0(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net)
        m=ctx.m;i=ctx.i;t=ctx.t;proof[i]=regular;presence[i,5]=1.
        assert i==memory[0]
        if not ctx.on:
            m.discount.fill(0.);m.lock.fill(0.);m.sold.fill(0.)
            return regular,beta,info
        tape=ctx.stock.data
        snap=tape[i][:,1:4];look=tape[t][:,1:4]
        px=snap[1]/S;amt=snap[0]*px;upper=regular[1:4]
        assert np.max(abs(amt-held[1:4]))<1e-9
        eff=f['eff'][t]
        args=look[0]*look[1]/S,look[5]/S,look[4]/S,f['diag'][t]
        sig=rule.retreat(*args,ctx.fade)if signals else riskRule.score(*args,eff)
        signed=ctx.signs if signals else eff
        repair=(signed[:,0]>0.)&(px>tape[i-1][1,1:4]/S)&(tape[i-1][0,1:4]>1.e-10) if i else np.zeros(len(upper),bool)
        if lag:repair&=(t>0)&(look[1]>tape[max(0,t-1)][1,1:4])
        protected,m.discount,m.lock,_=floor.protect(f['base'][cut+t,1:]*scale,upper,amt,px,m.discount,m.lock,sig,repair,1.)
        last=f['eff'][t-1,:,0]if t else np.zeros(len(upper))
        final,m.sold=saleRule.release(upper,amt,protected,signed[:,0],signed[:,1],last,m.sold)
        sales[i]=m.sold
        assert np.all(final>=protected-1.e-10)and np.all(final<=upper+1.e-10)
        regular=regular.copy();regular[1:4]=final;self.water.prev=(*self.water.prev[:2],regular.copy())
        return regular,beta,info
    from . import z8_muq_book as own
    with ExitStack()as stack:
        stack.enter_context(patch.object(own,'adjust',adjust0,create=True))
        for obj,name,fn in [(ledger,'close',close),(actor,'snapshot',snapshot),(cls,'start',start),(selector,'decide',decision),(policy,'room',room),(policy,'permit',approve),(actor,'permission',permit),(selector,'adjust',release),(soft,'claim',claim),(inspect,'getsource',hook)]:
            stack.enter_context(patch.object(obj,name,fn))
        x,mm=engine.replay(c,w,1.075,sc,minute,False,np.zeros(N+1))
    assert presence[:,:4].min()==1. and presence[lag:,4:].min()==1.,presence.sum(0)
    assert np.min(x['book'][:,4]/S-x['prior'])>=-1e-8
    assert np.min(x['decision'][:,22]-np.maximum(x['prior'],x['third']))>=-1e-8
    assert np.all(offers[:,10]<=offers[:,8]+1.e-9)
    np.testing.assert_array_equal(btc[:,0],btc[:,1])
    np.testing.assert_allclose(premix[lag:,:,0],w[cut:N-lag,1:]*1.075,atol=1.e-10)
    assert not x['goal'][:982,3].any()
    assert np.max(abs(x['goal'])-abs(x['rights'][:,7:14]))<1e-8
    x.update(releaseRisk=credits,priority=flows,transfer=offers,compact=risklog,sales=sales,preProtect=proof,inventoryTest=poslog,mix=premix,nativeBTC=btc,capitalTest=capital,effective=effective)
    return x,mm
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
        freeze(d,[planC,coverageC],dict(group=g,source=[ids[P],ids[B],ids[G]],description=[labels[k]for k in g]))
        try:
            csvout(d,'screen',list(serial(work,[(c,k)for k in g for c in costs])))
            end(d,group=g)
        except Exception:fail(d);raise
if __name__=='__main__':run()
