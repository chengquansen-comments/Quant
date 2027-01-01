"""MS245–248. Original MS234A objectives, dynamic protection on the approval of filled alt inventory."""
from .z8_muj_base import *
from . import z8_mui_model as protect,z8_muj_model as policy
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.fitC,priorC.home/'21-expanded',priorC.home/'06b-pressure',priorC.home/'20-channels'],dict(groups=groups,rules=labels,support=table(coverageC,'support'),
      hypothesis='MS242F的回吐与衰减识别可暂停原MS234A的新增，但未必足以授权卖出。分别检验恢复加仓与额外减仓的边际效果。若收益不足以补偿错过反弹、压力升高或HYPE落后，则否决。观察和实仓资格独立，未确认成交不能释放本金。',
      structure='保留两母版基础信号与完整仓位时钟。原MS234A本账本批准U、实仓H、MS242F压力保护下限F。只暂停时目标P=max(F,min(H,U))，暂停的买量U−P和潜在额外卖量P−F独立。U大于H时不允许由加仓直接翻成减仓。基础硬退出不被覆盖。所有候选一币只生成一个目标。',
      flow='成分币逐币同式，BTC不动。额外许可首次合计最多账户2.5点，连续最多5点，恢复买与追加卖各自封顶。信号转弱、余额变小或换向不保留旧许可。MS242F原保护状态与步长连续运行，实际库存、订单及峰值逐日重算。',
      first='MS245P 是冻结对照 MS244-242F-pause 的标签，复算同经济路径，不重复计票。245R在暂停基础上，5日效率正和当期收盘回升各释放一半被暂停买量。最高不超过原批准。',
      second='246S 保留暂停、无提前恢复。只有原目标不高于持仓且5日效率已负，才可动用MS242F额外卖出额度。前次已负与20日效率为负各确认一半。历史不足不投票。',
      third='247J 合并245R与246S，继续、暂停与多卖互斥。只在真实已持的增强重合部分追加减仓。保留此前MS242F不卖过基础的下界。',
      fourth='248L只用5日带符号效率的绝对值分步放行，正向只恢复买入，负向仅对允许的卖出放行。删额外方向确认与前次信号。精简对247J和锁定优化代表两档原年化少不超0.5点、回撤深不超0.1点、Calmar保留99.5%。',
      selection='2021-05-03至2026-12-10共1409期，去除109期代理主窗1300期。75,000U固定执行，净指数复利。纽约日收盘与UTC20原可见日，11个短市按原时钟，分钟仅模拟执行。开发期813期先压力与匹配，再以原倍率对正式及两母版六格年化回撤同时不退数、最差年化差、最差回撤改善和较低Calmar锁定。实质要求两档年化增20点或回撤减5点。后487期与入篮后318期只检验不重选。有HYPE段原与等风险主压两档终值和共同Calmar不低、日历回撤不深于正式。',
      tests='原倍率1.075及等风险。正式开发波动标尺，半导体固定只调加密0.8至1.25最多6次，误差0.24%内停、容差0.5%。双成本八场景，1.3综合和1.5固定压力100%预警、超过200%否决，保护强度0.8和1.2，正式及两母版最佳和前三段撤回时重走账本。按年、504滚动与扩展隔21每126重选、126/252、5000同步抽块、对正式及母版事件与币种集中度。1511项含旧暂停路径，加四条新路径及十条邻档共1525条，DSR加历史六次中断。禁止自动晋升或真实委托。'))
    end(planC,models=variants)

@lru_cache(2)
def inputsD(c):
    return priorC.inputsD(c)
from .z8_mui_book_r1 import sim as parentSim
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return parentSim(c,k,scale,sc,minute)
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    clock=tuple(B if v==B else G for v in seq)
    f=inputsD(c)
    lag=int(sc=='single');n=N-cut;alloc=engine.a.F.Allocation
    original=alloc.permission;snap0=alloc.snapshot
    tape=np.zeros((n,8,7));before=np.zeros((n,7));outcome=before.copy();series=np.zeros((n,3,26));activity=np.zeros((n,3,13));stateLog=np.zeros((n,3,2))
    def observe(self,i,total,snap):
        tape[i]=snap
        if i==0:
            self.discount=np.zeros(3);self.lock=np.zeros(3);self.permission0=np.zeros(3)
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
        scores=protect.strength(T,look[0]*look[1]/S,look[5]/S,look[4]/S,f['sigma'][t],f['eff'][t],*window.T)
        repair=(f['eff'][t,:,0]>0.)&rise
        if lag:repair&=(t>0)&(look[1]>tape[max(0,t-1),1,1:4])
        ref=f['base'][cut+t,1:]*scale
        signal=scores[:,-1]
        upper=regular[1:4]
        if key not in variants+[T] or strength==0. or (lag and i==0):
            signal=np.zeros(3);self.discount[:]=0.;self.lock[:]=0.
        final,self.discount,self.lock,detail=protect.protect(ref,upper,amt,px,self.discount,self.lock,signal,repair,strength)
        stateLog[i]=detail[:,6:8]
        if key in variants+[T]:
            if key in variants:
                oldFast=f['eff'][t-1,:,0]if t else np.zeros(3)
                rising=(t>0)&(look[1]>tape[max(0,t-1),1,1:4])&(look[0]>1.e-10)
                final,self.permPrev,activity[i]=policy.permit(key,upper,amt,final,f['eff'][t,:,0],f['eff'][t,:,1],oldFast,rising,self.permission0)
                self.permission0=self.permPrev.copy()
            else:self.permission0[:]=0.
            detail[:,6]=np.maximum(0.,upper-final);detail[:,7]=final
            regular=regular.copy();regular[1:4]=final
            self.water.prev=(*self.water.prev[:2],regular.copy())
        outcome[i]=regular
        if key not in variants:self.permission0[:]=0.
        series[i,:,2:]=np.column_stack([window,amt,profit,high,ref,upper,scores,repair,self.lock*px,detail,np.maximum(0.,np.minimum(amt,upper)-regular[1:4])])
        return regular,beta,info
    with patch.object(alloc,'snapshot',observe),patch.object(alloc,'permission',permit):
        x,m=priorC.priorC.priorC.sim(c,G,scale,sc,minute,route=clock)
    np.testing.assert_allclose(outcome[:,:4],x['goal'][:,:4],atol=1.e-8,rtol=1.e-10)
    np.testing.assert_allclose(before[:,0],outcome[:,0],atol=1.e-10)
    assert np.min(x['book'][:,4]/S-x['prior'])>=-1.e-8
    assert np.min(x['decision'][:,22]-np.maximum(x['prior'],x['third']))>=-1.e-8
    if sc!='single':assert np.min(x['book'][:,4]/S-np.maximum(x['prior'],x['third']))>=-1.e-8
    x['stockTest']=series;x['preProtect']=before;x['inventoryTest']=tape;x['permits']=activity;x['safety']=stateLog
    return x,m
def evaluate(c,k,x,m,l=cut,r=train):
    res=a.metric(x,x,l,r)
    _,p,h=j.checks.stress(x,m);sl=slice(l-cut,r-cut)
    return dict(cost=c,key=k,cagr=res['cagr'],dd=res['dd'],cm=res['calmar'],sortino=res['sortino'],vol=vol(x,l,r),peak=max(p[sl]),heavy=max(h[sl]),alerts=sum(p[sl]>=alarm),over=sum(np.maximum(p[sl],h[sl])>limit200))
def work(job0):
    c,k=job0
    x,m=sim(c,k);j.checks.invariant(x)
    if k=='245P':
        q=load(fp(priorC.home/'20-channels',c,'pause'))
        for key in ('nav','cal','rows','turn','goal'):np.testing.assert_allclose(x[key],q[key],atol=1.e-8,rtol=1.e-10)
    storex(folder(k),c,k,x,m)
    q=evaluate(c,k,x,m);full=evaluate(c,k,x,m,cut,N)
    print(k,c,full['cagr'],full['dd'],flush=True)
    return dict(**q,**{'after_'+v:n for v,n in full.items()if v not in ('key','cost')})
def run():
    initial();assert sealed(planC)
    with ProcessPoolExecutor(int(os.environ.get('MUJ_N','8')))as pool:
        tasks=[]
        for d,g in zip(stages,groups):
            if sealed(d):continue
            freeze(d,[planC,coverageC],dict(group=g,source=[ids[T],ids[G]],description=[labels[k]for k in g]))
            tasks.append((d,g,[pool.submit(work,(c,k)) for k in g for c in costs]))
        for d,g,fs in tasks:
            try:csvout(d,'screen',[r.result()for r in fs]);end(d,group=g)
            except Exception:fail(d);raise
if __name__=='__main__':run()