"""MS237-240, full three-sleeve replay, without shadow BTC positions."""
from .z8_muh_base import *
from . import z8_muf_model as rules,z8_mug_model as joint,z8_muh_model as check,z8_mue_model as policy,z8_jy_recombine_r3 as funds,z8_msy_math as soft
from types import SimpleNamespace
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.fitC,priorC.home/'15-expanded',priorC.pressC],dict(groups=groups,rules=labels,support=table(coverageC,'support'),
      hypothesis='已形成趋势转弱时，保留基础需求，只按真实可见的尚未结清义务收回部分增强，可能减少集中损失并保留上涨。风险折扣可能与既有保护重复，导致错失反弹或贡献更集中。以正式MS185EM及MS231J、MS234A为对照。保持BTC申请、同类币相对比例和资格。',
      round1='MS237F 火：只在当期MS234A滚动调节为正时，最多撤回调整后总额超过原始基础和MS231J较小者的部分。逐币M为20和60日正向效率正部的平均，效率是对数净涨幅与绝对对数路径长度之比。衰减=min(1,2×min(M,max(M−5日效率,0)))，按原申请加权。',
      round2='MS238R 土金：同一可撤层。计入开场、结转、未成交、半导体净义务及上一期第三仓实际占用，不再加1.25倍假设。以1.3倍冲击估算基础P0与完整P1。P1不超原85%线则不收缩，否则取1减剩余空间正部除以新增压力，截在0至1。只估算增强支出，不替代原硬审批。',
      round3='MS239J 协调：仅在转弱与风险不足并存时按两者乘积收缩。MS239D先将名义权重改为按63个已完成加密自然日的负对数收益二阶矩计算的组合下行风险贡献占比，再乘余额不足比例。只调整整篮增强，不额外挑币。',
      round4='MS240L 精简：取消二阶矩和基础压力重估，用名义加权衰减乘min(1,P1/85%)。各版只对当前允许额度，首次收紧最多占申请2.5点，续步最多5点，放开每期2.5点。正增强消失或资格结束撤销附加状态，不提前释放库存。',
      selection='五项同时冻结。交接后813期开发，先200%与波动匹配，再按相对三对照六格中原倍率年化不降且回撤不深的格数、最差年化差、最差回撤改善、较低原与等风险Calmar锁定。后487期不选参，HYPE318期原与配平双成本终值、日历回撤、共同Calmar均不落后正式。精简对239D和开发代表两档原年化少不超0.5点、回撤加深不超0.1点且Calmar保留99.5%。双档年化提高20点或回撤降低5点才实质。相对234A还须全窗正贡献集中度不升、入篮后共同回撤不深、等风险终值与Calmar不退。',
      risk='2021-05-03至2026-12-10，1409期，109代理单列。纽约共同日与原UTC20日线及短市可见日前态，分钟仅成交压力。75,000U固定规模指数复合。双成本原1.075；同正式813期波动标尺，仅调加密0.8–1.25，至多6次，误差不超0.24%停、0.5%通过。'.replace('；','。'),
      tests='八环境两倍率双成本，1.3综合与1.5固定，100%预警和超过200%上限。扰动收缩强度0.8/1.2，按主压独立撤销对正式及母版最佳一段和前三段后重演、逐年、滚动504和扩展隔21每126切换，63/126同步抽样5000次，首尾126/252胜率，最大和前三正段、正向分币及分仓占比、剔除最大正贡献币的静态归因。历史1479加五版十邻档，八块及六块PBO，DSR加既有6次中断。原样保留失败，不自动晋升。'))
    end(planC,models=variants)
@lru_cache(2)
def inputsD(c):return load(coverageC/(c+'.npz'))
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return priorC.sim(c,k,scale,sc,minute)




    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    f=inputsD(c);w=f['base'].copy()
    w[cut:]*=scale/1.075
    note=np.zeros((1300,16))
    gateLog=np.zeros((1300,12));opening=np.zeros((1300,2,7));limitLog=[];pre=np.zeros((1300,3));charges=np.zeros((1300,16))
    use=np.zeros(N+1)
    use[:cut]=0.
    token='        room=sleeve.live_room(carry,prev_core,common,d.room[i])'
    orig=inspect.getsource
    cls=engine.motor.Gate;first=cls.start;ledger=funds.stock.Inventory;close=ledger.close
    from . import z8_muh_book as own
    lag=int(sc=='single');log=np.zeros((1300,3,16));trackFlow=np.zeros((1300,5));btc=np.zeros((1300,2))
    track=SimpleNamespace(prev=np.zeros(3),pl=np.zeros(3),state=np.zeros(3),allowed=np.zeros(3,bool),mix=np.zeros(3),nextmix=np.zeros(3),ready=False)
    def capture(self,*args,**kw):
        ret=close(self,*args,**kw);track.snap=self.data
        return ret
    def hook(fn):
        body=orig(fn)
        if fn.__name__=='budget_bind'and token in body:
            assert body.count(token)==1
            body=body.replace(token,"        from tools.soxs_template.z8_muh_book import adjust\n        adjust(i,total,common,carry)\n"+token)
        return body
    def callback(i,total,common,carry):
        if not i:
            track.prev=np.zeros(3);track.pl=np.zeros(3);track.state=np.zeros(3);track.allowed=np.zeros(3,bool);track.mix=np.zeros(3);track.nextmix=np.zeros(3);track.ready=False;track.states=[None,None];track.center=0.;track.gate=None;track.restriction=0.
        assert len(track.snap)==i+1
        snap=track.snap[i];t=max(0,i-lag)
        key=seq[cut+t]
        row=snap[:,1:4];pos=row[0]*row[1]/total;pl=row[4]/total
        h=np.minimum(pos,track.prev) if lag else pos
        p=np.minimum(pl,track.pl)if lag else pl
        base=common[1:4].copy();btc[i,0]=common[0]
        d=f['demand'][cut+t,1:]*scale
        if key in variants+[G] and not(lag and not i):
            ref0=f['base'][cut+t,1:]
            ratio=np.divide(d,ref0*scale,out=np.ones_like(d),where=ref0>1.e-10)
            d=base*ratio
            if key==B:
                wood=base.copy();track.state[:]=0.
            else:
                wood,track.state,_=wf.model.step(W,f['panel'][t],base,f['ok'][t],h,p,track.allowed,track.state,1.)
            target,track.mix,track.nextmix,extra0=policy.step('226W',base,d,wood,f['ok'][t],track.allowed,h,p,f['panel'][t],track.mix,track.nextmix,1.)
            wish=extra0[:,3]
        else:
            wood=target=wish=base.copy();d=base.copy()
            track.mix[:]=0.;track.state[:]=0.;track.nextmix[:]=0.;extra0=np.zeros((3,6))
        log[i]=np.column_stack((base,d,wood,wish,target,track.mix,h,p,abs(row[7])/total,track.allowed,extra0[:,[0,1,2,4,5]],track.nextmix))
        track.allowed=base>1.e-10;track.prev=pos.copy();track.pl=pl.copy()
        live=snap[0,:7]*snap[1,:7]/total;due=abs(snap[7,:7])/total
        opening[i]=np.stack((live,due));last=carry[:7]/total
        sector=getattr(track.gate,'net',last[4:]).copy()
        owed=float(track.gate.old[i-1][1]) if i else 0.
        pre[i]=target
        target,track.center,gateLog[i]=joint.modify(G if key in variants+[G] else B,common.copy(),target,f['vote'][t],f['mean'][t],live,last,due,sector,owed,engine.motor.guard.stress,track.center,1.)
        target,track.restriction,charges[i]=check.apply(key if key in variants else B,common.copy(),pre[i],target,gateLog[i,5],f['eff'][t],f['sigma'][t],live,last,due,sector,owed,engine.motor.guard.stress,track.restriction,strength)
        common[1:4]=target;btc[i,1]=common[0]
        track.i=i;track.key=T if key in variants+[G] else B;track.ready=True;track.wood=wood.copy()
        same=(common[4:]*snap[0,4:])>0.
        net=float(sum(snap[4,4:]))/total
        track.profitable=bool(same.any()and net>0.)
        note[i,0:2]=[net,track.profitable]
    oldclaim=soft.claim
    def claim(state,plan,held,pending,days=3):
        receipt,real=oldclaim(state,plan,held,pending,days)
        if not track.ready:return receipt,real
        track.ready=False;i=track.i
        assert np.allclose(plan[1:4],pre[i]*gateLog[i,11]*charges[i,14],atol=1.e-10)
        alt=plan.copy();alt[1:4]=track.wood
        if track.key=='232L' and strength>0:
            prior=real
        else:
            track.states[1],prior=oldclaim(track.states[1],alt,held,pending,days)
        effective=real if track.key==B else prior
        track.gap=rules.gap(plan,held,pending)
        trackFlow[i]=[real,track.gap,prior,effective,1.]
        return receipt,effective
    cls2=engine.a.F.Combined
    std=cls2.adjust;model=engine.a.policy;parentPermit=model.permit
    def release(self,i,prior0,deploy,eq,cap,reserve,passive):
        before=std(self,i,prior0,deploy,eq,cap,reserve,passive)
        assert i==track.i
        prev=note[i-1,5] if i else 0.
        back=rules.release(track.key,max(0.,before-.025),track.gap,prev,1.)
        free=before-back
        note[i,2:6]=[track.gap,before,free,back]
        assert free>=-1.e-9 and reserve+free>=max(prior0,min(cap,deploy/eq))-1.e-8
        if back>0.:self.track[-1].update(reserve=reserve+free,back=self.track[-1]['back']+back)
        return free
    def approve(spec,r,trend,baseline,room):
        y,info=parentPermit(spec,r,trend,baseline,room)
        i=track.i
        np.testing.assert_allclose(trend,f['signals'][max(0,i-lag)],atol=1.e-10)
        profit=track.profitable and (not lag or (i>0 and note[i-1,1]>0.))
        target=rules.pace(track.key,baseline,y,trend,room,profit,1.)
        note[i,6:]=[*baseline,*y,*target,room,*trend[0],1.]
        return target,info
    def checked(self,i,total,snap,common):
        np.testing.assert_array_equal(snap,track.snap[i])
        np.testing.assert_allclose(common[1:4],pre[i]*gateLog[i,11]*charges[i,14],atol=1.e-12)
        track.gate=self
        return first(self,i,total,snap,common)
    original_late=engine.late
    def preflight(*args,**kw):
        limit0=cls.limit
        def order(self,i,f0,held,add,eq):
            code=seq[cut+max(0,i-lag)]
            v,third=self.old[i]
            allowed=f0;low=high=after=0.
            final=limit0(self,i,allowed,held,add,eq)
            assert 0<=final<=allowed+1.e-12 and allowed<=f0+1.e-12
            limitLog.append([i,f0,allowed,final,low,high,after,sum(abs(add[:4]))*eq,third])
            return final
        with patch.object(cls,'limit',order):return original_late(*args,**kw)
    with patch.object(engine,'late',preflight),patch.object(cls2,'adjust',release),patch.object(model,'permit',approve),patch.object(soft,'claim',claim),patch.object(ledger,'close',capture),patch.object(own,'adjust',callback,create=True),patch.object(inspect,'getsource',hook),patch.object(cls,'start',checked):
        x,m=engine.replay(c,w,1.075,sc,minute,bool(use.any()),use)
    assert np.min(trackFlow[:,4])==1.,np.flatnonzero(trackFlow[:,4]==0.)[:10]
    x['restriction']=charges;x['overlay']=gateLog;x['submission']=np.array(limitLog)
    assert len(limitLog)>=1300
    assert np.max(abs(log[:,:,4].sum(1)*gateLog[:,11]-gateLog[:,10]))<1.e-10
    x['capitalTest']=note
    x['softflow']=trackFlow
    x['mixture']=log;x['nativeBTC']=btc
    np.testing.assert_array_equal(btc[:,0],btc[:,1])
    np.testing.assert_allclose(log[lag:,:,0],w[cut:N-lag,1:]*1.075,rtol=1.e-10,atol=1.e-9)
    np.testing.assert_allclose(btc[lag:,0],w[cut:N-lag,0]*1.075,rtol=1.e-10,atol=1.e-9)
    assert not (log[:982,2,4]>0.).any()
    np.testing.assert_array_equal(log[:,:,0]>1.e-10,log[:,:,4]>1.e-10)
    assert np.max(abs(x['goal'])-abs(x['rights'][:,7:14]))<1.e-8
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
    with ProcessPoolExecutor(int(os.environ.get('MUH_N','8')))as pool:
        tasks=[]
        for d,g in zip(stages,groups):
            if sealed(d):continue
            freeze(d,[planC,coverageC],dict(group=g,source=[ids[T],ids[G]],description=[labels[k]for k in g]))
            tasks.append((d,g,[pool.submit(work,(c,k)) for k in g for c in costs]))
        for d,g,fs in tasks:
            try:csvout(d,'screen',[r.result()for r in fs]);end(d,group=g)
            except Exception:fail(d);raise
if __name__=='__main__':run()