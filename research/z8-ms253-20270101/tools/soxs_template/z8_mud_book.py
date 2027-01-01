"""Same MS185EM account, with two standalone mother requests and one final allocation."""
from .z8_mud_base_r1 import *
from . import z8_mud_model as policy,z8_jy_recombine_r3 as funds
from types import SimpleNamespace
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.fitC,priorC.familyC],dict(groups=groups,rules=labels,development=read(coverageC/'results.json')['results']['targets'],support=table(coverageC,'support'),
      hypothesis='MS188D的弱势防守、额度配比和提交缓冲可能减少MS195WF错误扩张。冲突会牺牲高收益趋势并增加换手。以完整账户净收益、回撤及执行失败为反证。固定BTC原轮换、上游持有资格和行业及第三仓原审批。成分币无特权。前109期与正式相同。', 
      r1='221B 保留195WF，只在新单审批附加188D的币价缓冲。221M 将W和D同币申请各取一半。B、D、W依次代表原基础、188D原请求、195WF按本版当前持仓与浮盈重算后的请求；非独立账户的事后均值。',
      r2='222T 总申请按W，在向D的币间配比移动时所有币用同一步幅，严格守住W总额。222P 取B与D中较低的基础量，加W超过B的正增量，不再附加D增强。',
      r3='223G 仅在D低于B时，限制W向D与当前实仓较高者靠拢，不以库存授予资格。223C 仅允许D、W共同支持的盈利增强，W的减仓照旧。第三轮只减少W的新增或增强。',
      r4='224L 删除W的趋势和独立时钟，采用D的增减方向，新增不超过连续有资格的浮盈除以52%、当前同向持仓与原申请较小值的25%，只用一个新状态。224S 在此基础恢复提交缓冲。D上游原状态保留。仅221B、224S叠加提交复核，所有版本保留原硬限制。',
      limits='相对W的额外调节，或精简版相对B的调节，单币偏移不超过B的25%，同向增加每期最多5点，减量10点。原许可失效或新额度回落时收回无依据的偏移，不保留失效增强。只操作ETH、SOL、HYPE当时已准入及获准的集合；空篮原样，单币无配比转移。保留真实库存、旧仓与在途，第三仓不预支。跨版本切入时继承成交、复核当前授权。', 
      rank='原倍率1.075年化和回撤优先。只按前813期考察200%超限、配平误差、对正式及两母版的原倍率年化与回撤双胜格数、最差年化差、最差回撤改善、低Calmar。锁定一个融合和一个精简作深入反证。精简相对融合在各成本年化降不超过0.5点、回撤深不超过0.1点、Calmar保留99.5%，且去掉至少一个额外时钟才计为保留。不得按留后重选。',
      match='以正式MS185EM前813期开发段净日收益年化波动固定，两档各校准，1.075起，区间0.80到1.25，最多五次，误差容限0.5%。校准只看开发波动，候选各自重算资金流。', 
      test='每版独立与正式和两母版同窗比较。HYPE后四格硬否决。八环境新方案全部常规与延迟，开发锁定两项和五个对照完整八环境；100%预警，超过200%超限。逐期年化回撤、双档Calmar与索提诺，原倍率年化至少加20点或回撤降低5点才算实质。各版0.8、1.2扰动融合强度，221B扰动额外缓冲，分别按两成本撤最佳、前三、分年、63组及原事件、5000次同步抽块，504及扩展滚动隔21每126期重选，按根约束PBO、DSR、126/252首尾。全部已见历史。'))
    end(planC,models=variants)
@lru_cache(2)
def inputsD(c):return load(coverageC/(c+'.npz'))
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return priorC.sim(c,k,scale,sc,minute)
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    f=inputsD(c);w=f['base'].copy()
    use=np.array([strength if tag=='221B'else 1. if tag=='224S' else 0. for tag in seq])
    use[:cut]=0.
    token='        room=sleeve.live_room(carry,prev_core,common,d.room[i])'
    orig=inspect.getsource
    cls=engine.motor.Gate;first=cls.start;ledger=funds.stock.Inventory;close=ledger.close
    from . import z8_mud_book as own
    lag=int(sc=='single');log=np.zeros((1300,3,10));btc=np.zeros((1300,2))
    track=SimpleNamespace(prev=np.zeros(3),pl=np.zeros(3),state=np.zeros(3),allowed=np.zeros(3,bool),mix=np.zeros(3))
    def capture(self,*args,**kw):
        ret=close(self,*args,**kw);track.snap=self.data
        return ret
    def hook(fn):
        body=orig(fn)
        if fn.__name__=='budget_bind'and token in body:
            assert body.count(token)==1
            body=body.replace(token,"        from tools.soxs_template.z8_mud_book import adjust\n        adjust(i,total,common)\n"+token)
        return body
    def callback(i,total,common):
        if not i:
            track.prev=np.zeros(3);track.pl=np.zeros(3);track.state=np.zeros(3);track.allowed=np.zeros(3,bool);track.mix=np.zeros(3)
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
            if key in ('224L','224S'):
                wood=base.copy();track.state[:]=0.
            else:
                wood,track.state,_=wf.model.step(W,f['panel'][t],base,f['ok'][t],h,p,track.allowed,track.state,1.)
            target,track.mix,wish=policy.step(key,base,d,wood,f['ok'][t],track.allowed,h,p,track.mix,strength)
        else:
            wood=target=wish=base.copy();d=base.copy()
            track.mix[:]=0.;track.state[:]=0.
        log[i]=np.column_stack((base,d,wood,wish,target,track.mix,h,p,abs(row[7])/total,track.allowed))
        track.allowed=base>1.e-10;track.prev=pos.copy();track.pl=pl.copy()
        common[1:4]=target;btc[i,1]=common[0]
    def checked(self,i,total,snap,common):
        np.testing.assert_array_equal(snap,track.snap[i])
        np.testing.assert_array_equal(common[1:4],log[i,:,4])
        return first(self,i,total,snap,common)
    with patch.object(ledger,'close',capture),patch.object(own,'adjust',callback,create=True),patch.object(inspect,'getsource',hook),patch.object(cls,'start',checked):
        x,m=engine.replay(c,w,scale,sc,minute,bool(use.any()),use)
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
    with ProcessPoolExecutor(int(os.environ.get('MUD_N','4')))as pool:
        for n,(p,g)in enumerate(zip(stages,groups)):
            if sealed(p):continue
            freeze(p,[planC,*stages[:n]],dict(group=g,source=[ids[D],ids[W]],description=[labels[k] for k in g]))
            try:
                rows=list(pool.map(work,[(c,k)for k in g for c in costs]))
                csvout(p,'screen',rows);end(p,group=g)
            except Exception:fail(p);raise
if __name__=='__main__':run()