"""MS229-232, full three-sleeve replay, without shadow BTC positions."""
from .z8_muf_base import *
from . import z8_muf_model as rules,z8_mue_model as policy,z8_jy_recombine_r3 as funds,z8_msy_math as soft
from types import SimpleNamespace
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.fitC,priorC.familyC,priorC.home/'16-all'],dict(groups=groups,rules=labels,development=read(coverageC/'results.json')['results']['targets'],support=table(coverageC,'support'),
      hypothesis='配平时仅调加密仓可保住半导体的原趋势红利。双核心分别约束逆势增强、提高资金回收效率和保护盈利半导体仓能改善后段。若后段倒退或阻塞风险恶化则反证。所有新版从MS226W出发，使用相同成分币、BTC轮换与仓龄及上层硬约束。',
      round1='229D只改可选增强。各核心用已完成的21与63期上游核心权益对数增量除以各自平方和开方，二者均负时以较弱负幅限原倍率超过1的部分，列为土，每次最多扣5点。原增强恢复时钟及硬审批不放松。',
      round2='230R只用已授权单向申请扣同向已持、在途后的正缺口总和，在MS226W后额外收回未承诺被动预留。第一期上限2.5点，连续有效后5点。无缺口复位。只释放真实可用资金，旧仓和在途继续占用。',
      round3='231F仅在半导体同向持有且合计浮盈、两期趋势为正且原已有增强时，按两周期最弱正值截到1，从原申请至本次衰减前授权及原压力上限较低者间的缺口恢复，每次最多2.5点。231J将229D、230R、231F联合，各单独对照。',
      round4='232L在231J上将三期回收估计直接合并到最终批准前的逐腿申请，不再读取W限制前的另一路需求，额外回收每期统一2.5点，删连续释放标记。对照231J和开发期锁定的优化代表。双成本年化降幅不超0.5点、日历回撤加深不超0.1点、Calmar至少保留99.5%。',
      match='固定正式主压开发波动，前813期净收益。原1.075。所有对照和新方案统一仅调加密基础倍率0.80至1.25，半导体固定1.075，至多6次，误差0.5%。另对MS226W与MS222T复用上轮双核同调结果作归因。首次109期保持原代理，主评去代理1300期，后487不拟合。原倍率BTC不变。',
      rank='开发期优先查200%与配平，再按原倍率对正式与两母版主压年化回撤同时胜出格数、最差年化差、最差回撤改善、原与配平较低Calmar锁定一项及精简版。不据后段重选。实质要求两档年化增20点或回撤减5点。HYPE原与等风险主压四格均不落后。',
      tests='八环境、双成本、1.3综合与1.5固定、100%预警与200%上限。强度0.8和1.2只扰动外层增减步长及比例，切回正式最佳及前三贡献段，扩展和滚动504隔21每126二选一。母族1446加5项、10邻档，DSR另加3历史中断。六八块PBO、首尾126和252、集中度、分年、5千次同步循环抽样。已见历史，禁止晋升交易。'))
    end(planC,models=variants)
@lru_cache(2)
def inputsD(c):return load(coverageC/(c+'.npz'))
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k==B:return priorC.sim(c,k,scale,sc,minute)
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    f=inputsD(c);w=f['base'].copy()
    w[cut:]*=scale/1.075
    note=np.zeros((1300,16))
    use=np.zeros(N+1)
    use[:cut]=0.
    token='        room=sleeve.live_room(carry,prev_core,common,d.room[i])'
    orig=inspect.getsource
    cls=engine.motor.Gate;first=cls.start;ledger=funds.stock.Inventory;close=ledger.close
    from . import z8_muf_book as own
    lag=int(sc=='single');log=np.zeros((1300,3,16));trackFlow=np.zeros((1300,5));btc=np.zeros((1300,2))
    track=SimpleNamespace(prev=np.zeros(3),pl=np.zeros(3),state=np.zeros(3),allowed=np.zeros(3,bool),mix=np.zeros(3),nextmix=np.zeros(3),ready=False)
    def capture(self,*args,**kw):
        ret=close(self,*args,**kw);track.snap=self.data
        return ret
    def hook(fn):
        body=orig(fn)
        if fn.__name__=='budget_bind'and token in body:
            assert body.count(token)==1
            body=body.replace(token,"        from tools.soxs_template.z8_muf_book import adjust\n        adjust(i,total,common)\n"+token)
        return body
    def callback(i,total,common):
        if not i:
            track.prev=np.zeros(3);track.pl=np.zeros(3);track.state=np.zeros(3);track.allowed=np.zeros(3,bool);track.mix=np.zeros(3);track.nextmix=np.zeros(3);track.ready=False;track.states=[None,None];track.priorMix=np.zeros(3)
        assert len(track.snap)==i+1
        snap=track.snap[i];t=max(0,i-lag)
        key=seq[cut+t]
        row=snap[:,1:4];pos=row[0]*row[1]/total;pl=row[4]/total
        h=np.minimum(pos,track.prev) if lag else pos
        p=np.minimum(pl,track.pl)if lag else pl
        base=common[1:4].copy();btc[i,0]=common[0]
        d=f['demand'][cut+t,1:]*scale
        if key in variants+[T,G] and not(lag and not i):
            ref0=f['base'][cut+t,1:]
            ratio=np.divide(d,ref0*scale,out=np.ones_like(d),where=ref0>1.e-10)
            d=base*ratio
            if key==B:
                wood=base.copy();track.state[:]=0.
            else:
                wood,track.state,_=wf.model.step(W,f['panel'][t],base,f['ok'][t],h,p,track.allowed,track.state,1.)
            target,track.mix,track.nextmix,extra0=policy.step(G,base,d,wood,f['ok'][t],track.allowed,h,p,f['panel'][t],track.mix,track.nextmix,1.)
            if key==T:
                target,track.mix,_=original.step(T,base,d,wood,f['ok'][t],track.allowed,h,p,track.priorMix,1.)
                track.priorMix=track.mix
            wish=extra0[:,3]
        else:
            wood=target=wish=base.copy();d=base.copy()
            track.mix[:]=0.;track.state[:]=0.;track.nextmix[:]=0.;extra0=np.zeros((3,6))
        log[i]=np.column_stack((base,d,wood,wish,target,track.mix,h,p,abs(row[7])/total,track.allowed,extra0[:,[0,1,2,4,5]],track.nextmix))
        track.allowed=base>1.e-10;track.prev=pos.copy();track.pl=pl.copy()
        common[1:4]=target;btc[i,1]=common[0]
        track.i=i;track.key=key;track.ready=True;track.wood=wood.copy()
        same=(common[4:]*snap[0,4:])>0.
        net=float(sum(snap[4,4:]))/total
        track.profitable=bool(same.any()and net>0.)
        note[i,0:2]=[net,track.profitable]
    oldclaim=soft.claim
    def claim(state,plan,held,pending,days=3):
        receipt,real=oldclaim(state,plan,held,pending,days)
        if not track.ready:return receipt,real
        track.ready=False;i=track.i
        assert np.allclose(plan[1:4],log[i,:,4],atol=1.e-10)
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
        back=rules.release(track.key,before,track.gap,prev,strength)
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
        target=rules.pace(track.key,baseline,y,trend,room,profit,strength)
        note[i,6:]=[*baseline,*y,*target,room,*trend[0],1.]
        return target,info
    def checked(self,i,total,snap,common):
        np.testing.assert_array_equal(snap,track.snap[i])
        np.testing.assert_array_equal(common[1:4],log[i,:,4])
        return first(self,i,total,snap,common)
    with patch.object(cls2,'adjust',release),patch.object(model,'permit',approve),patch.object(soft,'claim',claim),patch.object(ledger,'close',capture),patch.object(own,'adjust',callback,create=True),patch.object(inspect,'getsource',hook),patch.object(cls,'start',checked):
        x,m=engine.replay(c,w,1.075,sc,minute,bool(use.any()),use)
    assert np.min(trackFlow[:,4])==1.,np.flatnonzero(trackFlow[:,4]==0.)[:10]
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
    with ProcessPoolExecutor(int(os.environ.get('MUF_N','4')))as pool:
        for n,(p,g)in enumerate(zip(stages,groups)):
            if sealed(p):continue
            freeze(p,[planC,*stages[:n]],dict(group=g,source=[ids[G],ids[T]],description=[labels[k] for k in g]))
            try:
                rows=list(pool.map(work,[(c,k)for k in g for c in costs]))
                csvout(p,'screen',rows);end(p,group=g)
            except Exception:fail(p);raise
if __name__=='__main__':run()