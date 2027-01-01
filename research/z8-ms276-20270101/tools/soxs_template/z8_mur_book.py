"""One three-sleeve research controller. Assets, funding, orders, daily close and hard approvals stay upstream."""
from .z8_mur_base import *
from . import z8_mur_model as offset
from . import z8_muq_model as rule
from contextlib import ExitStack
from types import SimpleNamespace
import inspect
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.familyC,priorC.fitC,sourcePressure.pressC],dict(groups=groups,roles=labels,support=table(coverageC,'support'),mother=ids[G],
     intent='以修正交接的MS275E为母版。若单币、篮子、总倍率同向反复扩大或削减风险，会错过修复、过度放大或造成资金阻塞。反证包括少数事件驱动、延迟失效、总回撤恶化、有HYPE落后、等风险收益落后。只改三项软申请，不撤销真实义务，不变更时钟或方向、BTC轮换权、原减仓速度或第三仓主动回收。两条成本路径分别重建。',
     first='MS276D 逐币取原生至单币调整后的降幅，与随后篮子降幅的较小者，按比例返还该重合量。返还后不得高于篮子折扣前请求。下游保护仍有效。只有软目标变化，不把它当成成交。',
     second='MS277R 仅在非BTC轮换的成分币申请与加密总倍率都放大时，扣掉两者重复扩大的名义中较小者。只收回高于1的可选倍率，随后按原规则核对半导体与旧仓压力。未使用的额度不自动加给其他仓。',
     third='MS278W 仅把第三仓软回收的参考需求从木火原请求向同日真实的调配后、最终审批前请求移动。用两者的逐币差控制幅度，只维护一个窗口，不预借未成交卖出。MS278P 仅合并两端抵扣。MS278J 再加资金回收。能分开计量资金动作与双端交互。',
     fourth='MS279L 在联合版中用成分币净合计变化同时替代逐币正负重合。负向返还仍按各腿篮子降幅比例进行。资金回收和后续硬审批完全一致。对联合版及训练入选代表按年化不降、回撤不增和Calmar不退分别检查。',
     pace='三项每项相对当日母版的软调整首次最多账户2.5点，连续最多5点，不叠加到昨日仓位。未预留前按总账户估算，正向倍率抵扣按扣除既有预留后的实际份额。邻档只改三个新增上限至0.8或1.2倍。原增减仓、第三仓主动回收与85%审批不修改。日级决策，延迟时只平移一次，首日仍按原交接调整。',
     selection='前813期锁定。先排除200%模型超限与波动匹配失效，原倍率同成本对母版以及正式版的年化不低与日历回撤不高同时满足格数优先，依次比较最差年化差、最差回撤改善、较低等风险共同收盘Calmar、原倍率较低Calmar。含母版保留选择，后487及入篮后318只否决。不按整段或入篮后结果重选。相对正式双档年化至少增20点或回撤减5点为实质改善线。',
     checks='从2021年5月起。主窗去109代理，1300期。原1.075和按正式开发波动只调加密0.8至1.25，六次内，0.24%停、0.5%容差。主压、同预留与同名义归因、真实合约94、前后段、年度及5000次配对抽样。8环境及双压力，100%预警，超过200%否决。入篮后原及配平双成本终值、共同Calmar不低和日历回撤不高于正式，另对母版检查。首尾126/252，隔21期504滚动及扩展126期重选；主压分别撤最佳与前三对正式及母版。累计1635加6项12邻档，去重6/8块PBO，DSR加六次旧中断。'.replace('；','。')))
    end(planC,models=variants)
@lru_cache(2)
def features(c):return load(coverageC/(c+'.npz'))
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return sourceBook.sim(c,k,scale,sc,minute)
    seq=tuple(route) if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    n=N-cut;lag=int(sc=='single')
    f=features(c);w=f['base'].copy();w[cut:]*=scale/1.075
    stateful=True;signals=True
    adjustLog=np.zeros((n,15))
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
            for q in (adjustLog,poslog,credits,sales,flows,offers,capital,proof,presence,btc,premix,effective,risklog):q.fill(0.)
        return v
    def hook(fn):
        text=source(fn)
        token='        room=sleeve.live_room(carry,prev_core,common,d.room[i])'
        if fn.__name__=='budget_bind'and token in text:
            assert text.count(token)==1
            text=text.replace(token,"        from tools.soxs_template.z8_mur_book import adjust\n        adjust(i,total,common,carry)\n"+token)
        return text
    def adjust0(i,total,common,carry):
        m=ctx.m;assert len(ctx.stock.data)==i+1
        t=max(0,i-lag);ctx.i=i;ctx.t=t;ctx.tag=seq[cut+t];ctx.route=ctx.tag!=B;ctx.on=i>=lag and ctx.route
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
                wood,m.trend=rule.allocation(b,ok,old,h,pnl0,m.trend,rule.features(G,z0,eff))
            else:
                wood,m.trend,_=wf.model.step('195WF',z0,b,ok,h,pnl0,old,m.trend,1.)
            if stateful:pre,m.concede=rule.concede(b,d,wood,ok,h,m.concede)
            else:pre,m.concede,ctx.spare,_=blend.step('226W',b,d,wood,ok,old,h,pnl0,z0,m.concede,ctx.spare,1.)
            vote=np.mean(ctx.signs[ok].mean(1)) if signals and np.any(ok) else f['vote'][t]
            assert vote==f['vote'][t]
            target,m.tilt=rule.tilt(pre,b,vote,f['mean'][t],m.tilt)
        else:
            wood=pre=target=b.copy();m.trend.fill(0.);m.concede.fill(0.);m.tilt=0.
            # The frozen warm handoff applies the basket tilt, even before delayed stock permission.
            if ctx.route:target,m.tilt=rule.tilt(pre,b,f['vote'][t],f['mean'][t],0.)
        adjustLog[i,:3]=sum(b),sum(pre),sum(target)
        ctx.base=b
        if ctx.on and ctx.tag in (A,H,F,L0):
            limit=offset.step(adjustLog[i-1,3]if i else 0.,strength)
            target,adjustLog[i,3]=offset.down(b,pre,target,limit,ctx.tag==L0)
        common[1:4]=target;btc[i,1]=common[0]
        ctx.wood=wood;ctx.common=common.copy()
        premix[i]=np.column_stack((b,wood,pre,target))
        presence[i,0]=1.
    def claim(state,plan,held,pending,days=3):
        if not ctx.ready:return claim0(state,plan,held,pending,days)
        ctx.ready=False;real=plan.copy()
        if ctx.route:real[1:4]=ctx.wood
        i=ctx.i
        if ctx.on and ctx.tag in (C,F,L0):
            limit=offset.step(adjustLog[i-1,4]if i else 0.,strength)
            real[1:4],adjustLog[i,4]=offset.claim(ctx.wood,plan[1:4],limit)
        adjustLog[i,5:7]=sum(abs(real[1:4])),sum(abs(plan[1:4]))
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
        back=paceRule.release('231J'if ctx.route else B,max(0.,before-.025),ctx.gap,float(m.returned),1.)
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
        native=paceRule.pace('231J'if ctx.route else B,baseline,grant,trend,space,profit,1.)
        adjustLog[i,7]=native[0]
        if ctx.on and ctx.tag in (U,H,F,L0) and abs(ctx.common[0])<=1.e-10:
            limit=offset.step(adjustLog[i-1,8]if i else 0.,strength)
            native[0],adjustLog[i,8]=offset.growth(ctx.base,ctx.common[1:4],native[0],1.-ctx.args[6],limit,ctx.tag==L0)
        adjustLog[i,9:12]=native[0],native[1],1.-ctx.args[6]
        if ctx.on:
            new,offers[i]=gate.offer('251B',native,trend,space,ctx.cap,m.boost,1.,ctx.args)
            m.boost=offers[i,9];m.used=offers[i,10]
        else:new=native;m.boost=0.;m.used=0.
        risklog[i,5]=m.used;capital[i,6:]=[*baseline,*grant,*new,space,*trend[0],1.]
        adjustLog[i,12:]=new[1],ctx.common[0],int(ctx.tag in variants)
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
    from . import z8_mur_book as own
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
    assert np.max(adjustLog[:,[3,4,8]])<=.05*strength+1.e-8
    assert not np.any((abs(adjustLog[:,13])>1e-10)&(adjustLog[:,8]>0))
    x.update(intervention=adjustLog,releaseRisk=credits,priority=flows,transfer=offers,compact=risklog,sales=sales,preProtect=proof,inventoryTest=poslog,mix=premix,nativeBTC=btc,capitalTest=capital,effective=effective)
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
        freeze(d,[planC,coverageC],dict(group=g,source=[ids[B],ids[G]],description=[labels[k]for k in g]))
        try:
            csvout(d,'screen',list(serial(work,[(c,k)for k in g for c in costs])))
            end(d,group=g)
        except Exception:fail(d);raise
if __name__=='__main__':run()
