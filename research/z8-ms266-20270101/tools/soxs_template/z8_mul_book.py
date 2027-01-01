"""Independent full portfolio replay. Derive each reduction and its cause from this run's own ledger."""
from .z8_mul_base import *
from . import z8_muk_model as model
from .z8_mul_serial import serial
import sys
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    assert read(Path('runbooks/official-portfolio-review.json'))['strategy']==ids[B]
    freeze(planC,[coverageC,priorC.fitC,priorC.home/'20-expanded',priorC.pressC],dict(groups=groups,roles=labels,support=table(coverageC,'support'),
      supersedes='依用户指示撤销未跑候选的00d-plan与00e-daily。MS253至256全程独立三仓成交回放。单进程低优先级数值单线程，保留MS249至252测法。日线决定意图，不以分钟生成信号。',
      hypothesis='顺势获利减仓释放的额度可能比防守减仓适合半导体接替。当双核同步下跌且半导体趋势衰退，存量增强也应减少。若动用额度过早或错失反弹，则收益、回撤和窗口反证可推翻。仅影响额外增强，原底仓、资格、BTC轮换和风险审批保留。',
      source='各候选独立记录成交价、旧成本、已成交净减数量和上次减仓意图。保护性按原MS246S许可单列，常规卖出按扣两边费用盈利的成交数量占比分配，不摊资金费。非正收益只代表避险代理。逐币确认名义分摊实际新增压力释放量，当前购买消耗按时间先后抵减，旧仓在途继续占用。',
      first='MS253P 以251B为母版，常规获利释放可用最近五期，非盈利只允许最新一期，明确保护部分留现，按来源分摊后仍扣上游承诺。',
      second='MS254C 在251B上不区分来源，半导体近五期累计亏损除以此前21期损益均方根乘根号五，限0至1为走弱度。五期旧额度按走弱度折减。双核刚完成期各自亏损除以其此前21期均方根取小并截断到0至1，五期按1至0.2线性衰减取最大为同步度。同步仅限制超出上期实际批准边际风险的新增。先积累21个已完成期。',
      third='MS255J 联合来源与传导，MS255R 另按走弱与同步度的乘积收回合格范围内的存量增强风险，最多退到原半导体目标。四项均沿用251B第三仓回收。调整上限后仍按原步长和原退出限制执行。',
      fourth='MS256L 只按252L的一期额度与第三仓让位机制。只承认当期获利份额，按一期同步亏损限制转移。删除五期旧账、趋势衰退和主动撤回额外状态。对优化代表双档年化少不超0.5点、回撤加深不超0.1点、Calmar保留99.5%。',
      selection='仍按原1.075、双成本。训练813期，先风险上限和匹配，再比同正式、246S、251B及252L的八格原倍率年化回撤同时不退数、最差年化差、最差回撤改善、双成本较低Calmar。双档年化加20点或回撤减5点。后487与有HYPE318不参与选择。原及等风险四格净终值、共同Calmar不低且日历回撤不深于正式。',
      tests='等风险按正式训练波动固定，仅调加密0.8至1.25最多六次，0.24%内停、0.5%容差。双成本、同预留和等名义归因、八情景、1.3综合和1.5固定，100%预警超过200%否决。步长0.8与1.2，按正式和双母版撤最佳及前三，按年、滚动504与扩展隔21每126重选，首尾126/252、5000次同步抽样、集中度。累计1542加五项十邻档，6/8分块PBO，DSR加历史六次中断。历史已见，无自动晋升或委托。'))
    end(planC,models=variants)
def budget(tag,old,new,profitOld,profitNew,redNew,weak,sync,day,prev):
    if tag=='253P':return profitOld+profitNew+redNew
    if tag=='256L':return profitNew*(1.-day)
    if tag=='254C':cap=old*(1.-weak)+new
    else:cap=profitOld*(1.-weak)+profitNew+redNew
    cap-=max(0.,cap-prev)*sync
    if tag=='255R':cap-=min(cap,prev)*weak*sync
    return max(0.,cap)
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return priorC.sim(c,k,scale,sc,minute)
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    clock=tuple((T if v=='256L'else G)if v in variants else v for v in seq)
    lag=int(sc=='single')
    obs=Observation(c);actor=engine.a.F.Allocation
    snap0=actor.snapshot;give0=model.offer;price=engine.a.risk_fn(S)
    evidence=np.zeros((1300,4,5));credit=np.zeros((1300,4));log=np.zeros((1300,14));co=np.zeros(1300)
    def snapshot(self,i,total,snap):
        ans=snap0(self,i,total,snap)
        prior=self.water.prev[2][:4] if i else np.zeros(4)
        if i:credit[i]=model.evidence(obs.last,snap,prior,price)
        evidence[i]=obs.step(i,snap,prior)
        if i>=22:
            rms=np.maximum(1.e-12,np.mean(obs.pnl[i-21:i]**2,axis=0)**.5)
            co[i]=min(1.,max(0.,min(-obs.pnl[i]/rms)))
            log[i,5]=min(1.,max(0.,-obs.pnl[i-4:i+1,1].sum()/(rms[1]*5**.5)))
        log[i,6]=max(co[j0]*(1.-(i-j0)/5.)for j0 in range(max(0,i-4),i+1))
        log[i,7]=co[i]
        return ans
    def give(tag,grant,trend,room,cap,previous,amp,args):
        i=obs.index;which=seq[cut+max(0,i-lag)]if i>=lag else B
        if which not in variants:
            v,r=give0(tag,grant,trend,room,cap,previous,amp,args)
            log[i,9:12]=cap,cap,r[10]
            return v,r
        assert tag==clock[cut+i-lag]
        start=max(0,i-(0 if which=='256L'else 4))
        lots=[]
        for plus,minus in credit[start:i+1,2:4]:
            lots.append(max(0.,plus))
            for j0,d in enumerate(lots):
                paid=min(d,minus);lots[j0]-=paid;minus-=paid
        assert abs(sum(lots)-cap)<1.e-9
        raw0=evidence[start:i+1,:,1:4].sum(1)
        shares=raw0/np.maximum(1e-20,raw0.sum(1))[:,None]
        profits=shares[:,0]*lots
        old,new=sum(lots[:-1]),lots[-1]
        now=profits[-1];red=new*shares[-1,1]
        prev=log[i-1,11]if i else 0.
        vals=(old,new,sum(profits[:-1]),now,red)
        allowed=budget(which,*vals,*log[i,5:8],prev)
        assert -.00000001<=allowed<=cap+1e-9
        allowed=min(cap,max(0.,allowed))
        v,r=give0(tag,grant,trend,room,allowed,previous,amp,args)
        log[i,:5]=vals;log[i,8:]=prev,cap,allowed,r[10],sum(shares[:,2]*lots),1.
        return v,r
    with obs.active(),patch.object(actor,'snapshot',snapshot),patch.object(model,'offer',give):
        x,m=priorC.sim(c,clock[cut],scale,sc,minute,route=clock,strength=strength)
    np.testing.assert_allclose(evidence[:,:,0].sum(1),credit[:,0],atol=1e-9)
    np.testing.assert_allclose(credit,x['releaseRisk'],atol=1e-9)
    np.testing.assert_allclose(obs.pnl[1:],x['book'][:-1,1:3]/S,atol=1e-9)
    np.testing.assert_allclose(log[:,11],x['transfer'][:,10],atol=1e-9)
    assert np.all(log[:,11]<=log[:,10]+1e-9)
    x['transmission']=log;x['exitEvidence']=evidence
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
        freeze(d,[planC,coverageC],dict(group=g,source=[ids[T],ids[G]],description=[labels[k]for k in g]))
        try:
            csvout(d,'screen',list(serial(work,[(c,k)for k in g for c in costs])))
            end(d,group=g)
        except Exception:fail(d);raise
if __name__=='__main__':run()