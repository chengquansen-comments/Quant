"""MS233-236, full three-sleeve replay, without shadow BTC positions."""
from .z8_mug_base_r1 import *
from . import z8_muf_model as rules,z8_mug_model as joint,z8_mue_model as policy,z8_jy_recombine_r3 as funds,z8_msy_math as soft
from types import SimpleNamespace
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.fitC,priorC.home/'09b-family',ua.stress,priorC.pressC],dict(groups=groups,roles=labels,support=table(coverageC,'support'),
      hypothesis='半导体风险预留可能减少恢复期争用。用滚动票抵扣持续亢奋可降低重复放大。若破坏趋势盈利或入篮后弱于正式则反证。固定MS231J的方向、资格、BTC轮换、成分币内部比例以及第三仓原回收时钟，只在申请后加总额约束。既有仓位、未平和在途继续占用。权重与实仓独立，资格不能由库存产生。',
      round1='MS233P：按MS213A留出半导体基础额的1.25倍。对成分币以MS231J比例、未增强基础总额估算原1.3倍压力P。计入前期义务、同向取大、反向叠加及在途。总额超过原生基础部分只放行max(0,1−P/0.85)，不授予半导体新增。',
      round2='MS234A：只用MS213A已准入成分币的5、20、60日方向票，减此前最多63个共同决策的基础申请加权均票，截到正负1。相对MS231J总额目标正负10%，首步2.5点、同向续步5点，反转不沿用旧增强。统一额度状态代替逐币增减，原生比例不变。空篮清零。时钟与原短市记录一致。',
      round3='MS235C：先以234A调整，再按233P限制合计超过基础的部分。MS235J在此基础上加入MS213A原80%买单提交约束，开场库存加在途与现有取严，不预支卖出。保留全部原审批。BTC原申请不变，最终获批会受组合风险影响。',
      round4='MS236L：不另建方向状态和提交复核，保留预留。只对231J已有正增强，按剩余空间乘1+clip(当前票与滚动均票差,−1,0)，不另加仓，延用231J原加减时钟。与开发锁定版和235J比较，每档原年化下降不超0.5点，日历回撤加深不超0.1点且保留99.5% Calmar。',
      selection='三轮按事先固定的独立机制、联合与消融并行模拟。前813收益至2024-12-31，先超200%与匹配，再按原倍率对三对照双档年化回撤同时不退格数、最差年化差、最差回撤改善、原与配平较低Calmar锁定代表。相对正式年化至少增20点或回撤至少减5点。后487期、入篮后318期只检验不重选，HYPE两种倍率双档须终值和共同Calmar不低且日历回撤不深。已见历史。',
      risk='沿用MS229–232统一风险配平。原倍率1.075，正式开发波动为标尺，固定半导体只调加密0.80到1.25，6次，误差0.24%停、0.5%验收。213A开发波动已在免调区间。按完整三仓重演。日线，NY收盘和可见加密日，分钟只模拟执行与压力。',
      tests='8场景，1.3综合和1.5固定，100%预警、超过200%否决。0.8/1.2扰动预留折扣强度或滚动幅度。联合同时受原上限。撤最佳及前三按主压独立选段重放，隔21期滚动504和扩展每126期重选，年度、14段、63期、126和252首尾、5000次同步抽块。1461条加5条新路径及10条邻档，6/8分块PBO，DSR加历史5次中断。无自动晋升。'))
    end(planC,models=variants)
@lru_cache(2)
def inputsD(c):return load(coverageC/(c+'.npz'))
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:
        if k==T:
            assert scale==1.075
            return ua.sim(c,T,scale,sc,minute)
        return priorC.sim(c,k,scale,sc,minute)
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    f=inputsD(c);w=f['base'].copy()
    w[cut:]*=scale/1.075
    note=np.zeros((1300,16))
    gateLog=np.zeros((1300,12));opening=np.zeros((1300,2,7));limitLog=[];pre=np.zeros((1300,3))
    use=np.zeros(N+1)
    use[:cut]=0.
    token='        room=sleeve.live_room(carry,prev_core,common,d.room[i])'
    orig=inspect.getsource
    cls=engine.motor.Gate;first=cls.start;ledger=funds.stock.Inventory;close=ledger.close
    from . import z8_mug_book as own
    lag=int(sc=='single');log=np.zeros((1300,3,16));trackFlow=np.zeros((1300,5));btc=np.zeros((1300,2))
    track=SimpleNamespace(prev=np.zeros(3),pl=np.zeros(3),state=np.zeros(3),allowed=np.zeros(3,bool),mix=np.zeros(3),nextmix=np.zeros(3),ready=False)
    def capture(self,*args,**kw):
        ret=close(self,*args,**kw);track.snap=self.data
        return ret
    def hook(fn):
        body=orig(fn)
        if fn.__name__=='budget_bind'and token in body:
            assert body.count(token)==1
            body=body.replace(token,"        from tools.soxs_template.z8_mug_book import adjust\n        adjust(i,total,common,carry)\n"+token)
        return body
    def callback(i,total,common,carry):
        if not i:
            track.prev=np.zeros(3);track.pl=np.zeros(3);track.state=np.zeros(3);track.allowed=np.zeros(3,bool);track.mix=np.zeros(3);track.nextmix=np.zeros(3);track.ready=False;track.states=[None,None];track.center=0.;track.gate=None
        assert len(track.snap)==i+1
        snap=track.snap[i];t=max(0,i-lag)
        key=seq[cut+t]
        row=snap[:,1:4];pos=row[0]*row[1]/total;pl=row[4]/total
        h=np.minimum(pos,track.prev) if lag else pos
        p=np.minimum(pl,track.pl)if lag else pl
        base=common[1:4].copy();btc[i,0]=common[0]
        d=f['demand'][cut+t,1:]*scale
        if key in variants and not(lag and not i):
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
        target,track.center,gateLog[i]=joint.modify(key,common.copy(),target,f['vote'][t],f['mean'][t],live,last,due,sector,owed,engine.motor.guard.stress,track.center,strength)
        common[1:4]=target;btc[i,1]=common[0]
        track.i=i;track.key=G if key in variants else B;track.ready=True;track.wood=wood.copy()
        same=(common[4:]*snap[0,4:])>0.
        net=float(sum(snap[4,4:]))/total
        track.profitable=bool(same.any()and net>0.)
        note[i,0:2]=[net,track.profitable]
    oldclaim=soft.claim
    def claim(state,plan,held,pending,days=3):
        receipt,real=oldclaim(state,plan,held,pending,days)
        if not track.ready:return receipt,real
        track.ready=False;i=track.i
        assert np.allclose(plan[1:4],pre[i]*gateLog[i,11],atol=1.e-10)
        alt=plan.copy();alt[1:4]=track.wood
        if track.key=='232L' and strength>0:
            prior=real
        else:
            track.states[1],prior=oldclaim(track.states[1],alt,held,pending,days)
        effective=real if track.key in (T,B)else prior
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
        np.testing.assert_allclose(common[1:4],pre[i]*gateLog[i,11],atol=1.e-12)
        track.gate=self
        return first(self,i,total,snap,common)
    original_late=engine.late
    def preflight(*args,**kw):
        limit0=cls.limit
        def order(self,i,f0,held,add,eq):
            code=seq[cut+max(0,i-lag)]
            v,third=self.old[i]
            if code=='235J'and strength>0:
                allowed,low,high,after=joint.sector.submit(f0,held,add,eq,S,*opening[i],v,third,self.risk)
            else:allowed=f0;low=high=after=0.
            final=limit0(self,i,allowed,held,add,eq)
            assert 0<=final<=allowed+1.e-12 and allowed<=f0+1.e-12
            limitLog.append([i,f0,allowed,final,low,high,after,sum(abs(add[:4]))*eq,third])
            return final
        with patch.object(cls,'limit',order):return original_late(*args,**kw)
    with patch.object(engine,'late',preflight),patch.object(cls2,'adjust',release),patch.object(model,'permit',approve),patch.object(soft,'claim',claim),patch.object(ledger,'close',capture),patch.object(own,'adjust',callback,create=True),patch.object(inspect,'getsource',hook),patch.object(cls,'start',checked):
        x,m=engine.replay(c,w,1.075,sc,minute,bool(use.any()),use)
    assert np.min(trackFlow[:,4])==1.,np.flatnonzero(trackFlow[:,4]==0.)[:10]
    x['overlay']=gateLog;x['submission']=np.array(limitLog)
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
    with ProcessPoolExecutor(int(os.environ.get('MUG_N','8')))as pool:
        tasks=[]
        for d,g in zip(stages,groups):
            if sealed(d):continue
            freeze(d,[planC,coverageC],dict(group=g,source=[ids[T],ids[G]],description=[labels[k]for k in g]))
            tasks.append((d,g,[pool.submit(work,(c,k)) for k in g for c in costs]))
        for d,g,fs in tasks:
            try:csvout(d,'screen',[r.result()for r in fs]);end(d,group=g)
            except Exception:fail(d);raise
if __name__=='__main__':run()