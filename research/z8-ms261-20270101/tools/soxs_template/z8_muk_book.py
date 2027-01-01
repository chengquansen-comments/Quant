"""MS249–252: dynamic cross-core risk transfer, using the frozen MS246S approval and execution ledger."""
from .z8_muk_base import *
from . import z8_muk_model as model,z8_muf_model as inner
from types import SimpleNamespace
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.fitC,priorC.familyC,priorC.pressC],dict(groups=groups,roles=labels,support=table(coverageC,'support'),
      hypothesis='在加密已经成交净减量后、半导体自身21与63期趋势均正时才容许增加半导体原方向增强。双核恢复时第三仓先停止争用，再考虑退还其中的存量。若冲击压力恶化、回补挤压、错失趋势或HYPE退步则不支持。不新增方向、资产或买卖时钟。',
      source='逐币按上次收盘已持量与批准目标之差和实际净减数量取小，上次收盘价折算。用同一账户1.3倍压力函数度量减量，再扣除所有实际净买入的压力消耗。暂停的买量、待卖和市值下跌不直接产生额度。按先入先出维护最近五个完成区间，作为当期增强存量上限，不能逐日重复累加或变成可提现金。当前加密承诺和在途高于已持的压力优先扣回。',
      first='MS249R 只在同向原半导体申请非零、21和63期均强时追加申请。按冲击后义务最坏路径、当日上游目标、旧仓、在途、反向和第三仓义务，求不越85%且边际损失不超过剩余额度的上限。半导体倍率不超过原1.25+0.20×余量。首次追加名义不超账户2.5点，续步5点，原审批与退出时钟仍可缩量或延迟退出。只改变申请，不直接划钱。按实际成交和账本损益核对。',
      second='MS250W 只管流动性。以既有第三仓占用后的核心原始申请扣同向库存和在途，双核均有缺口时取两倍较小缺口，先抵已有第三仓净下降，再限制第三仓原有新增。原缓冲与软回收优先，不改变选标，不提前释放卖单。首次2.5点，续步5点。',
      third='MS251J 联用两种机制。MS251B 在需求持续且停加不足时，额外按剩余缺口分步降低第三仓目标，仍未成交的旧仓继续计入。未执行的名义降幅不计为实际可用现金。',
      fourth='MS252L 仅使用刚结束一期的已成交净减量，取消五期队列和第三仓主动回收，两个新增步长均固定不超过2.5点。对MS251J和锁定优化代表，双档年化少不超0.5点、回撤加深不超0.1点、Calmar保留99.5%。',
      selection='固定75000U，净收益指数逐日复合。2021-05-03至2026-12-10共1409期，前109期代理另列。纽约共同日与UTC20可见日，11个短市保持原时钟。先开发813期比200%风险线与匹配，再比原倍率六格年化回撤同时不退数、最差年化差、最差回撤改善、主压较低Calmar。双成本年化加20点或日历回撤减5点为实质。后487期及实际入篮后318期不重选。入篮后原与等风险主压四格终值和共同Calmar不低、日历回撤不深于正式。',
      tests='正式开发波动固定，原1.075只调加密0.8至1.25最多六次，0.24%内停、0.5%容差。双成本、同预留和等名义归因、八情景、1.3综合和1.5固定，100%预警超过200%否决。额外步长0.8与1.2，按正式及两母版最佳与前三撤回，按年、504滚动与扩展隔21每126重选，首尾126/252、5000次同步抽样、贡献集中。累计1525加五条十邻档，6/8分块PBO，DSR加历史六次中断。已见历史不自动晋升。'))
    end(planC,models=variants)
@lru_cache(2)
def inputsD(c):return priorC.inputsD(c)
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return priorC.sim(c,k,scale,sc,minute)
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    clock=tuple(G if item in variants else item for item in seq)
    lag=int(sc=='single')
    track=SimpleNamespace()
    actor=engine.a.F.Allocation;selector=engine.a.F.Combined;cls=engine.motor.Gate
    policy=engine.a.policy
    snap0=actor.snapshot;first=cls.start;decide0=selector.decide;room0=policy.room;pace0=inner.pace
    cash=engine.a.risk_fn(S)
    credit=np.zeros((N-cut,4));decisions=np.zeros((N-cut,11));boosts=np.zeros((N-cut,13))
    oldTarget=np.zeros((N-cut,4));calls=np.zeros((N-cut,4))
    def snapshot(self,i,total,snap):
        ans=snap0(self,i,total,snap)
        track.i=i;track.key=seq[cut+max(0,i-lag)] if i>=lag else B
        if i:
            assert self.water.prev is not None
            oldTarget[i]=self.water.prev[2][:4]
            credit[i]=model.evidence(track.snap,snap,oldTarget[i],cash)
        track.snap=snap.copy();calls[i,0]=1.
        return ans
    def start(self,i,total,snap,common):
        assert track.i==i
        track.common=common.copy();calls[i,1]=1.
        return first(self,i,total,snap,common)
    def decide(self,i,raw0,old,recipe,cap):
        v=decide0(self,i,raw0,old,recipe,cap)
        assert track.i==i
        pos=track.snap[0]*track.snap[1]/S;pend=abs(track.snap[7])/S
        before=sum(old)
        need=model.gap(track.common*(1.-before),pos,pend)
        cr=sum(need[:4]);semi=sum(need[4:])
        prev=sum(decisions[i-1,7:9])if i else 0.
        after,detail=model.third(track.key,v,old,cr,semi,prev,strength)
        decisions[i]=[before,cr,semi,sum(v),sum(after),cap,*detail,self.owner,max(0.,sum(v)-before)]
        if detail[1]+detail[2]>1.e-12:
            self.log[-1]['after']=sum(after);self.track[-1]['order']=sum(after)
        assert np.all(after<=np.asarray(v)+1.e-9) and np.all(after>=0.)
        calls[i,2]=1.
        return after
    def room(*args):
        track.args=args
        return room0(*args)
    def pace(key,base,granted,trend,available,profit,mult):
        native=pace0(key,base,granted,trend,available,profit,mult)
        i=track.i;tag=track.key
        length=1 if tag=='252L'else 5
        cap=model.pool(*credit[max(0,i-length+1):i+1,2:4].T)
        prev=boosts[i-1,9] if i else 0.
        new,boosts[i]=model.offer(tag,native,trend,available,cap,prev,strength,track.args)
        assert new[0]==native[0] and new[1]>=native[1]-1.e-10
        calls[i,3]=1.
        return new
    with patch.object(actor,'snapshot',snapshot),patch.object(cls,'start',start),patch.object(selector,'decide',decide),patch.object(policy,'room',room),patch.object(inner,'pace',pace):
        x,m=priorC.sim(c,G,scale,sc,minute,route=clock)
    assert np.all(calls[:,:3]==1.) and np.all(calls[lag:,3]==1.),calls.sum(0)
    np.testing.assert_allclose(oldTarget[1:],x['goal'][:-1,:4],atol=1.e-9,rtol=1.e-9)
    assert np.min(x['book'][:,4]/S-x['prior'])>=-1.e-8
    assert np.min(x['decision'][:,22]-np.maximum(x['prior'],x['third']))>=-1.e-8
    assert np.all(boosts[:,10]<=boosts[:,8]+1.e-9)
    x['releaseRisk']=credit;x['priority']=decisions;x['transfer']=boosts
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
    with ProcessPoolExecutor(int(os.environ.get('MUK_N','8')))as pool:
        tasks=[]
        for d,g in zip(stages,groups):
            if sealed(d):continue
            freeze(d,[planC,coverageC],dict(group=g,source=[ids[T],ids[G]],description=[labels[k]for k in g]))
            tasks.append((d,g,[pool.submit(work,(c,k)) for k in g for c in costs]))
        for d,g,fs in tasks:
            try:csvout(d,'screen',[r.result()for r in fs]);end(d,group=g)
            except Exception:fail(d);raise
if __name__=='__main__':run()