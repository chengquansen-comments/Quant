"""WX34. Candidate-local profit accounting in the J01 historical replay."""
from .z8_wx33_growth import *
from types import SimpleNamespace
from . import z8_wx33_growth as stage
centers=['J','T','N','G']
keys=centers+['C','V','Tlo','Thi','Nlo','Nhi','Glo','Ghi','N5','N63','G5','G63']
cases=['normal','delay','half','stuck','vhalf','vstale']
ids={k:('Z8.WX34-'+k+'@1.0.0' if k!='J'else j)for k in keys}
fields='eligible locked budget original prior adjusted share leverage together'.split()
def protocol34():
    p=protocol()
    p.update(strategy_id='Z8.WX34-retain',variants=ids,data_visibility=dict(inputs={q.name:w.verified(q)for q in [A,orig.P,d.inp,prior.run29]},code={Path(x.__file__).name:w.digest(Path(x.__file__))for x in [stage,orig,d,d.simulator30,d.prior44,core,rb]},script=w.digest(Path(__file__))))
    p['parameters']=dict(centers=centers,keys=keys,cases=cases,events=blocks,trace=fields,
      idea='同步扩张既扩大下探也扩大获利空间。若仅放慢近期盈利的再部署比等额全面减仓保留更多向上收益，且双成本改善原组合，才值得推进。21期账户盈利归属按各候选自身已结算收益，不借未来或J01未来路径。第三仓不分新资金。',
      money='用累计复利指数为单位，按当期组合期初指数乘各仓已扣费损益率，逐日链接。近期可留利润取窗口组合净新增和两个核心正贡献之和的较小值，不低于零；按核心正贡献比例分，除当前账户权益。两仓合计不超过新增利润，旧本金不入池。未实现持仓估值在内，非提款或可用现金。固定尺度中表现为少用名义，无利息。第三仓、旧仓和既有风险限制优先。每个窗口须有足量历史。',
      rules='窗口21期，拿可留利润的50%除以各仓资本预算作为折扣，上限20%，每日升降不超过5个百分点。T同比缩放原允许目标；N仅限制新增，加密逐币按上一共同收盘已持有名义为下限，原目标更低照减；V7按上一已模拟总名义为下限，只限制全仓净扩张，工具替换按原配比，不声称逐腿不卖。G只在自身净贡献、参考资本份额、未折扣目标杠杆比21期前同时上升时建立和增加折扣，其余逐步解除，执行同N。C/V为N只作用加密/V7。lo/hi为25%和75%留存率，5/63为窗口替换。解除时只恢复当日许可目标。仓位数量与净值内生迭代。延迟场景仅用前一决策时已经可见的利润和状态。V7半成交和受阻以限制层代理，不能加过J01原目标。',
      audit='主张N和G，T为全面缩放对照。主压较低共同Calmar。全族16项、6/8块PBO、DSR及100次敏感性。13个冻结阶段分摊，主规格逐段交叉撤销最大1与前三段，年度归因，首尾126/252，扩窗631期后每126期择优动态切换重放。以分别匹配两核心平均名义的J01常数比例重跑，核对第三仓预留差异、主动损益及反弹代价。换仓受阻、半成交、延迟、前后982/318期单列。')
    p['execution']='沿用原共同日线决策、加密UTC20、345挂法和分钟成交回放，V7原日收益代理计缩放费用，第三仓原有预留与开盘模拟。V7使用历史日名义，无完整实际持股价格漂移。固定7.5万U执行，组合收益连续复合。'
    p['scoring']='z2-robustness@1.0.0。双成本终值不低、日历回撤下降、Calmar提升，邻域至少70%同时改善。失败保留，前瞻不足不晋级。'
    return p
class Savings:
    def __init__(self,c,route,case,fixed=None):
        self.route=route;self.case=case;self.fixed=fixed
        self.nav=np.ones(1301);self.credit=np.zeros((1301,3))
        self.tr=np.zeros((1300,2,len(fields)));self.rates=np.ones((1300,2))
        self.lock=np.zeros(2);self.scale=1.;self.wait=0
        self.share=source34(c)['share']
    def record(self,i,total,part):
        self.credit[i+1]=self.credit[i]+self.nav[i]*part/total
        self.nav[i+1]=self.nav[i]*(1+part.sum()/total)
    def step(self,i,total,carry,reserve,common):
        t=max(0,i-int(self.case=='delay'));k=self.route[i]
        h=63 if k.endswith('63')else 5 if k.endswith('5')else 21
        weight=.25 if k.endswith('lo')else .75 if k.endswith('hi')else .5
        initial=total-reserve;cap=self.share[t]*(initial/total)
        a=common.copy()*initial;g=np.array([abs(a[:4]).sum(),abs(a[4:]).sum()])/total
        held=np.array([abs(carry[:4]).sum(),abs(carry[4:]).sum()])/total
        v=g/cap
        assert min(cap)>0
        self.tr[i,:,2]=cap;self.tr[i,:,3]=g;self.tr[i,:,4]=held
        self.tr[i,:,6]=self.share[t];self.tr[i,:,7]=v
        p=np.zeros(2);sim=np.zeros(2,bool)
        if t>=h:
            b=(self.credit[t,:2]-self.credit[t-h,:2]).clip(min=0)
            pool=min(b.sum(),max(0.,self.nav[t]-self.nav[t-h]))
            if b.sum()>0:p=pool/self.nav[t]*b/b.sum()
            assert p.sum()<=pool/self.nav[t]+1.e-10
            sim=(b>0)&(self.share[t]>self.share[t-h])&(v>self.tr[i-h,:,7])
        allowed=np.minimum(.20,p*weight/cap)
        if k.startswith('G'):allowed*=sim
        if k=='C':allowed[1]=0
        if k=='V':allowed[0]=0
        if k=='J':self.lock[:]=0;allowed[:]=0
        self.lock+=np.clip(allowed-self.lock,-.05,.05)
        self.tr[i,:,0]=p;self.tr[i,:,1]=self.lock;self.tr[i,:,8]=sim
        f=1-self.lock
        if self.fixed is not None:f=self.fixed.copy()
        elif not k.startswith('T')and k!='J':
            # Preserve inventory up to the original desired quantity. Never create extra cuts on shrinking legs.
            ceiling=np.minimum(a[:4],np.maximum(a[:4]*f[0],np.maximum(0.,carry[:4])))
            assert np.all(ceiling>=np.minimum(a[:4],carry[:4])-1.e-7)
            if g[1]>1.e-12:f[1]=min(1.,max(f[1],held[1]/g[1]))
            if g[0]>1.e-12:f[0]=ceiling.sum()/(g[0]*total)
            common[:4]=ceiling/initial
        if self.fixed is not None or k.startswith('T')or k=='J':common[:4]*=f[0]
        goal=f[1]
        if self.case=='vhalf':goal=(self.scale+goal)*.5
        if self.case=='vstale':
            if goal<self.scale and self.wait<2:goal=self.scale;self.wait+=1
            else:self.wait=0
        if self.fixed is None and not k.startswith('T')and g[1]>0:goal=max(goal,min(1.,held[1]/g[1]))
        self.scale=goal;f[1]=goal
        self.rates[i]=f;self.tr[i,:,5]=g*f
        assert (f>=-1.e-9).all()and(f<=1+1.e-9).all()
        return float(goal)
@lru_cache(None)
def source34(c):
    a=d.arrays(c)
    return {n:v[d.allkeys.index(j)]for n,v in a.items()}
def init():d.boot(d.state())
def replay(c,k,s='normal',route=None,fixed=None):
    x=source34(c);state=Savings(c,route if route is not None else [k]*1301,s,fixed)
    def bind():
        code=d.prior44.bind_engine()
        def change(a,b):
            nonlocal code
            assert code.count(a)==1
            code=code.replace(a,b)
        change("r=mult[at];fv=", """unscaled=common[:4].copy()
            r=control34.step(i,total,carry,reserve,common)
            prior_sol=np.where(unscaled>common[:4]+1.e-12,unscaled*(total-reserve),prior_sol)
            fv=""")
        change('alloc.observe=original.observe', """def observe(i,total,end,part):
            control34.record(i,total,part)
            original.observe(i,total,end,part)
        alloc.observe=observe""")
        return code
    env=SimpleNamespace(**(vars(d.guard24)|dict(control34=state)))
    fn=d.locally(d.engine,arrays=lambda _: {n:t[None]for n,t in x.items()},allkeys=[j],attr=[],guard24=env,prior44=SimpleNamespace(bind_engine=bind))
    y=fn(c,j,'normal'if s in ['vhalf','vstale']else s)
    m=d.diagnostics(y,c,N)
    np.testing.assert_allclose(state.nav,y.nav/N,atol=1.e-9)
    np.testing.assert_allclose(state.credit.sum(1),state.nav-1,atol=1.e-8)
    np.testing.assert_allclose(state.tr[:,:,5],np.stack([abs(y.source['chosen'][:,:4]).sum(1),abs(y.source['chosen'][:,4:]).sum(1)],1)/N,atol=1.e-9)
    return dict(nav=y.nav,cal=y.calendar,book=m['book'],turn=y.turn,trace=state.tr,credit=state.credit,rate=state.rates)
def run():
    B.mkdir(exist_ok=True);w.freeze(B,protocol34());print('sealed',flush=True)
    init()
    for s in cases:
        for c in w.cost:
            for k in (keys if s=='normal'else centers if s in orig.cases else centers[1:]):
                a=replay(c,k,s)
                if k=='J':
                    for n in ['nav','cal','book']:np.testing.assert_allclose(a[n],core.load(c,'J',s)[n],atol=1.e-9)
                w.store(B/f'{c}-{s}-{k}.npz',**a)
                print(c,s,k,round(a['nav'][-1]/N,2),flush=True)
    w.finish(B,dict(forward=0));print(w.verified(B))
if __name__=='__main__':run()
