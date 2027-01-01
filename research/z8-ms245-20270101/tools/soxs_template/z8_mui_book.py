"""MS241–244. Original MS234A objectives, dynamic protection on the approval of filled alt inventory."""
from .z8_mui_base import *
from . import z8_mui_model as protect
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.fitC,priorC.familyC,priorC.pressC],dict(groups=groups,rules=labels,support=table(coverageC,'support'),
      hypothesis='已出现浮盈而短期效率下降的存量增强可能先于保证金警报回吐。分步限额可减少此类损失。若盈利延续受损、未平库存不降、收益集中或入篮后表现退步，则不支持。只在原MS234A审批后限制成分币，不新增资格。BTC和半导体与第三仓原信号、调拨和下单规则均保留，库存反馈重算。',
      stock='逐币同式。下限为当前批准与当期未增强基础申请较小者。在已持与已批准重合且高于下限、持有方向有效、曾获浮盈时才可启动。不按持仓倒推资格。增强为目标超过基础的可撤部分，含已持漂移，不将其宣称为具体加仓批次。开场按已持和批准较小量锁定参考数量，后续以现价重估。参考量之上暂停新增与剩余参考层内的保护共用步长。只减到基础，不抬高退出目标。',
      flow='各币按上一共同收盘的净减仓要求与两次收盘实际净减数量取小，用上期收盘价统一计量。5期合计未覆盖比例，零请求不加惩罚，跨期重复只反映每期库存缺口，不当成多次交易。部分卖出按数量折减历史浮盈峰值，清仓重置。日线计算，延迟版仅用前一决策时刻信号并核实当前库存。',
      first='241P 按已回吐的正浮盈除以剩余持仓历史浮盈峰值加一日下行风险。下行风险为名义乘63日负收益均方根。持仓转亏最多算已回吐全部原浮盈。保持首次最多账户2.5点，连续收缩5点，按各币需求比例分摊。回升且5日推进效率转正方可分步恢复，每次最多2.5点。上游清仓、基础资格消失或增强消失时保护不继承。',
      second='242F 将241P乘以237F原20和60日趋势与5日效率的转弱强度，检验正常回调和衰减。',
      third='243W 的要求为回吐额加尚存正浮盈乘此前5期减仓未覆盖比例，分母同241P。243J 再乘趋势转弱强度。退出困难时可提前保护尚未回吐的利润。所有方案只调目标且计入真实模拟成交，减仓委托未兑现不释放本金。',
      fourth='244L 从243J去掉63日下行矩和五期记忆，仅用最近一期间的净减差额比例与历史浮盈归一。相对243J和开发代表每档原年化降不超过0.5点、回撤加深不超0.1点、Calmar保留99.5%。',
      selection='2021-05-03至2026-12-10，1409期，109代理单列，去代理1300。纽约共同日、UTC20已完成日线与原短市时钟，分钟只执行。先按交接后813期开发检验超200%与波动匹配，再按原倍率对三对照六格年化回撤同时不退数、最差年化差、最差回撤改善和较低Calmar锁定代表。双档年化加20点或日历回撤少5点为实质。后487和有HYPE318期不调参。入篮后原及配平主压均须终值、共同Calmar不低且日历回撤不深于正式。另复核相对母版收益集中和共同回撤。',
      tests='75,000U固定规模指数复合，原1.075对正式开发期813收益年化波动，半导体固定仅调加密0.8至1.25最多6次，0.24%内停，0.5%容差。双成本八情景，1.3综合与1.5固定压力100%预警、200%上限。保护分数0.8/1.2，正式与母版各按主压选最佳和前三撤回，504和扩展隔21每126二选一。年度与事件、126/252、5000次同步抽块。家族1494加五版和十邻档，六八块PBO，DSR另计六次历史中断。无交易，无自动晋升。'))
    end(planC,models=variants)

@lru_cache(2)
def inputsD(c):
    return priorC.inputsD(c)
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return priorC.sim(c,k,scale,sc,minute)
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    clock=tuple(B if v==B else G for v in seq)
    f=inputsD(c)
    lag=int(sc=='single');n=N-cut;alloc=engine.a.F.Allocation
    original=alloc.permission;snap0=alloc.snapshot
    tape=np.zeros((n,8,7));before=np.zeros((n,7));outcome=before.copy();series=np.zeros((n,3,26))
    def observe(self,i,total,snap):
        tape[i]=snap
        if i==0:
            self.discount=np.zeros(3);self.lock=np.zeros(3)
        return snap0(self,i,total,snap)
    def permit(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
        regular,beta,info=original(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net)
        i=memory[0];t=max(0,i-lag);key=seq[cut+t]
        snap=tape[i,:,1:4]
        qty=snap[0];px=snap[1]/S;amt=qty*px;profit=snap[4]/S;high=snap[5]/S
        np.testing.assert_allclose(amt,held[1:4],rtol=0.,atol=1.e-9)
        before[i]=regular
        if i:
            prev=tape[i-1,:,1:4]
            need,sold=protect.receipts(prev[0],prev[1]/S,outcome[i-1,1:4],qty)
            rise=(px>prev[1]/S)&(prev[0]>1.e-10)
        else:need=sold=np.zeros(3);rise=np.zeros(3,bool)
        series[i,:,:2]=np.stack((need,sold),1)
        window=series[max(0,t-(0 if key=='244L'else 4)):t+1,:,:2].sum(0)
        look=tape[t,:,1:4]
        scores=protect.strength(key,look[0]*look[1]/S,look[5]/S,look[4]/S,f['sigma'][t],f['eff'][t],*window.T)
        repair=(f['eff'][t,:,0]>0.)&rise
        if lag:repair&=(t>0)&(look[1]>tape[max(0,t-1),1,1:4])
        ref=f['base'][cut+t,1:]*scale
        signal=scores[:,-1]
        upper=regular[1:4]
        if key not in variants or strength==0. or (lag and i==0):
            signal=np.zeros(3);self.discount[:]=0.;self.lock[:]=0.
        final,self.discount,self.lock,detail=protect.protect(ref,upper,amt,px,self.discount,self.lock,signal,repair,strength)
        if key in variants:
            regular=regular.copy();regular[1:4]=final
            self.water.prev=(*self.water.prev[:2],regular.copy())
        outcome[i]=regular
        series[i,:,2:]=np.column_stack([window,amt,profit,high,ref,upper,scores,repair,self.lock*px,detail,np.maximum(0.,np.minimum(amt,upper)-regular[1:4])])
        return regular,beta,info
    with patch.object(alloc,'snapshot',observe),patch.object(alloc,'permission',permit):
        x,m=priorC.priorC.sim(c,G,scale,sc,minute,route=clock)
    np.testing.assert_allclose(outcome[:,:4],x['goal'][:,:4],atol=1.e-8,rtol=1.e-10)
    np.testing.assert_allclose(before[:,0],outcome[:,0],atol=1.e-10)
    assert np.min(x['book'][:,4]/S-np.maximum(x['prior'],x['third']))>=-1.e-8
    x['stockTest']=series;x['preProtect']=before;x['inventoryTest']=tape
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
    with ProcessPoolExecutor(int(os.environ.get('MUI_N','8')))as pool:
        tasks=[]
        for d,g in zip(stages,groups):
            if sealed(d):continue
            freeze(d,[planC,coverageC],dict(group=g,source=[ids[T],ids[G]],description=[labels[k]for k in g]))
            tasks.append((d,g,[pool.submit(work,(c,k)) for k in g for c in costs]))
        for d,g,fs in tasks:
            try:csvout(d,'screen',[r.result()for r in fs]);end(d,group=g)
            except Exception:fail(d);raise
if __name__=='__main__':run()