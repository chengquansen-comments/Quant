"""MS225-228, full three-sleeve replay, without shadow BTC positions."""
from .z8_mue_base import *
from . import z8_mue_model as policy,z8_jy_recombine_r3 as funds,z8_msy_math as soft
from types import SimpleNamespace
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.fitC,priorC.familyC,priorC.integrated if hasattr(priorC,'integrated')else priorC.pressC],dict(groups=groups,rules=labels,development=read(coverageC/'results.json')['results']['targets'],support=table(coverageC,'support'),
      hypothesis='在增长币间转配时避免追买弱币，避免把内部重配误认成双核资金净增加。仅对长中势仍强的回调少拦新增。假回调、低频换仓损失和错失上涨都可能推翻。保留原生 BTC 轮换，其他币规则相同。前109期用正式版代理，真实库存与在途仅影响执行和允许额度，不能赋予资格。',
      round1='225TG先以MS222T保留W总额向D构成靠拢，再以MS223G限制弱腿超过库存的新增。225GT先按G限新增，再按T转配。后者遇弱腿不能超过已许可的新增时，全篮移动步幅同步缩小，总额仍取G。W为MS195WF在当前库存和浮盈下的申请，D为MS188D，基础为MS185EM。',
      round2='只变第三仓软回收需求，原硬性资金和风险审批不动。两版加密控制都为G。226N把同向成分币合计后，以原需求窗口计算回收，BTC与半导体仍单计。226W按本版G限制前的W申请估计软回收。旧库存和待卖不释放，实际组合仍按最终申请逐腿审批。两版均与原G独立对照。',
      round3='227P在G的限制上按正长期与中期势能的较弱者乘中短回落幅度，连续返还部分被扣留的新增量，不超过W。227F保留G，同时对D未判弱但中短势均为负的腿，按两者中绝对值较小者限制超过同向持仓的新增。长中短分数均复用冻结W日线特征。',
      round4='228L把同币配比目标与弱势新增限制先合并，再共用一个偏移状态，W本身仍保留。228S省掉W，按D构成分配基础总量，上调不得超过浮盈覆盖52%及原持有和基础额较小者的25%。不叠加额外波动订单缓冲。',
      limits='T和G每个操作各用原来以基础腿为单位的偏移限制，幅度最多25%，单期增加5点、减量10点。单状态版只计算一次。信号失效收回额外许可，强制清仓及母版保护优先。两条顺序方案不额外扩张整体预算。原日级时钟，分钟仅用于模拟执行。',
      rank='开发期仅813期。先200%极端资金线与固定标尺匹配，再按原倍率相对正式、MS222T、MS223G双成本年化不降且回撤不深的格数，最差年化差、最差回撤改善、较低原倍率Calmar和等风险Calmar。锁定一个融合和一个精简，精简相对锁定融合须每档原倍率年化少不超0.5点、回撤深不超0.1点且Calmar保留99.5%。后段不参与选择。',
      match='固定正式MS185EM原倍率开发期组合净日收益年化波动，主、压单独校准，双核倍率从1.075起区间0.80至1.25，至多5次，误差上限0.5%，只看开发期。原倍率年化与回撤优先。',
      test='对正式及T、G同窗原与配平各自决策。HYPE入篮后四格不落后，主窗原年化双赢至少20点或回撤降5点才算实质。所有新版和对照八种环境，1.3综合和1.5固定冲击，100%预警、超过200%否决。各版0.8、1.2扰动融合幅度，226仅改软回收差异强度，按主压各自撤最大和前三、逐年、63期组、原事件、5000次同步抽块，504和扩展隔21每126期。执行PBO、DSR、126和252首尾不重叠、集中度等根约束。全部历史已见，不晋升、不委托。'))
    end(planC,models=variants)
@lru_cache(2)
def inputsD(c):return load(coverageC/(c+'.npz'))
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return priorC.sim(c,k,scale,sc,minute)
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    f=inputsD(c);w=f['base'].copy()
    use=np.zeros(N+1)
    use[:cut]=0.
    token='        room=sleeve.live_room(carry,prev_core,common,d.room[i])'
    orig=inspect.getsource
    cls=engine.motor.Gate;first=cls.start;ledger=funds.stock.Inventory;close=ledger.close
    from . import z8_mue_book as own
    lag=int(sc=='single');log=np.zeros((1300,3,16));trackFlow=np.zeros((1300,5));btc=np.zeros((1300,2))
    track=SimpleNamespace(prev=np.zeros(3),pl=np.zeros(3),state=np.zeros(3),allowed=np.zeros(3,bool),mix=np.zeros(3),nextmix=np.zeros(3),ready=False)
    def capture(self,*args,**kw):
        ret=close(self,*args,**kw);track.snap=self.data
        return ret
    def hook(fn):
        body=orig(fn)
        if fn.__name__=='budget_bind'and token in body:
            assert body.count(token)==1
            body=body.replace(token,"        from tools.soxs_template.z8_mue_book import adjust\n        adjust(i,total,common)\n"+token)
        return body
    def callback(i,total,common):
        if not i:
            track.prev=np.zeros(3);track.pl=np.zeros(3);track.state=np.zeros(3);track.allowed=np.zeros(3,bool);track.mix=np.zeros(3);track.nextmix=np.zeros(3);track.ready=False;track.states=[None,None]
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
            if key=='228S':
                wood=base.copy();track.state[:]=0.
            else:
                wood,track.state,_=wf.model.step(W,f['panel'][t],base,f['ok'][t],h,p,track.allowed,track.state,1.)
            target,track.mix,track.nextmix,extra0=policy.step(key,base,d,wood,f['ok'][t],track.allowed,h,p,f['panel'][t],track.mix,track.nextmix,strength)
            wish=extra0[:,3]
        else:
            wood=target=wish=base.copy();d=base.copy()
            track.mix[:]=0.;track.state[:]=0.;track.nextmix[:]=0.;extra0=np.zeros((3,6))
        log[i]=np.column_stack((base,d,wood,wish,target,track.mix,h,p,abs(row[7])/total,track.allowed,extra0[:,[0,1,2,4,5]],track.nextmix))
        track.allowed=base>1.e-10;track.prev=pos.copy();track.pl=pl.copy()
        common[1:4]=target;btc[i,1]=common[0]
        track.i=i;track.key=key;track.ready=True;track.wood=wood.copy()
    oldclaim=soft.claim
    def claim(state,plan,held,pending,days=3):
        receipt,real=oldclaim(state,plan,held,pending,days)
        if not track.ready:return receipt,real
        track.ready=False;i=track.i
        assert np.allclose(plan[1:4],log[i,:,4],atol=1.e-10)
        coarse=policy.rollup(plan,held,pending)
        alt=plan.copy();alt[1:4]=track.wood
        track.states[0],net=oldclaim(track.states[0],*coarse,days)
        track.states[1],prior=oldclaim(track.states[1],alt,held,pending,days)
        chosen={'226N':net,'226W':prior}.get(track.key,real)
        effective=max(0.,real+strength*(chosen-real))
        trackFlow[i]=[real,net,prior,effective,1.]
        return receipt,effective
    def checked(self,i,total,snap,common):
        np.testing.assert_array_equal(snap,track.snap[i])
        np.testing.assert_array_equal(common[1:4],log[i,:,4])
        return first(self,i,total,snap,common)
    with patch.object(soft,'claim',claim),patch.object(ledger,'close',capture),patch.object(own,'adjust',callback,create=True),patch.object(inspect,'getsource',hook),patch.object(cls,'start',checked):
        x,m=engine.replay(c,w,scale,sc,minute,bool(use.any()),use)
    assert np.min(trackFlow[:,4])==1.,np.flatnonzero(trackFlow[:,4]==0.)[:10]
    x['softflow']=trackFlow
    x['mixture']=log;x['nativeBTC']=btc
    np.testing.assert_array_equal(btc[:,0],btc[:,1])
    np.testing.assert_allclose(log[lag:,:,0],w[cut:N-lag,1:]*scale,rtol=1.e-10,atol=1.e-9)
    np.testing.assert_allclose(btc[lag:,0],w[cut:N-lag,0]*scale,rtol=1.e-10,atol=1.e-9)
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
    with ProcessPoolExecutor(int(os.environ.get('MUE_N','4')))as pool:
        for n,(p,g)in enumerate(zip(stages,groups)):
            if sealed(p):continue
            freeze(p,[planC,*stages[:n]],dict(group=g,source=[ids[T],ids[G]],description=[labels[k] for k in g]))
            try:
                rows=list(pool.map(work,[(c,k)for k in g for c in costs]))
                csvout(p,'screen',rows);end(p,group=g)
            except Exception:fail(p);raise
if __name__=='__main__':run()