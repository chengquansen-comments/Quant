"""Available-credit rotations through the frozen MS185EM account."""
from .z8_mtx_base import *
from . import z8_jy_recombine_r3 as funds
from types import SimpleNamespace
def initial():
    if sealed(plan):return
    assert sealed(coverage)
    from .z8_hype_floor import VERSION
    assert VERSION=='z8-hype-floor@1.0.0'
    freeze(plan,[coverage,archive.audit,priorStudy.results,prior.raw],dict(groups=groups,rules=policy.rules,descriptions=policy.labels,standard=VERSION,parent=B,comparators=controls,
      hypothesis='相关性高的三币可能重复占风险，控制共同下跌后，把一部分风险给有BTC之外独立收益且持有盈利的同向资产。若只在后段有效或原倍率与配平任一退步则不晋升。纯相关版两币时互为对称，因此只作结构诊断，不授予开发排名。所有版本均重放，分组固定。等额对照从同一2021年10月6日开始。',support=table(coverage,'support'),
      model='近63个已完成日线对数负收益相关及二阶矩。同期BTC线性beta，用20日对冲残差收益和除以平方和开根后取tanh。D按与其他币正下行相关均值折扣，C按当前下行贡献占比折扣，R按独立势能，DR两者叠加。P要求净卖出及盈利后才接替，X迭代等下行贡献，A叠加X、R与P。S用风险贡献替代迭代，L再去盈利条件，仅允许未承诺部分转配。未平部分留现。无币名和日期开关。',
      limits='向模型目标只偏移四分之一，单腿相对原额最多上下四分之一。首次最多占篮子2.5点、同向续步5点，减弱或失效即时收敛。弱腿不预支未成交卖出，已持和在途覆盖的额度不转借。P类还需要上一收盘以来该腿净卖出量和承接腿正浮盈覆盖52%压力。成分币总申请、63日下行二阶矩风险均不高于母版当日基础申请，BTC申请不变，保留原账户审批。另核最终获批、实际和极端压力，二阶矩约束不保证成交风险。等额、D06与R010仅为对照。',
      rank='按交接后813期训练净收益波动同成本最低值配平，基础1.075只向下调整高侧，最低0.80，最多4次。原与配平1.3缺口少、匹配合格、1.5较正式额外天数少，再依次较低配平Calmar、原Calmar、配平索提诺。相同安全条件下精简优先L后S，训练双倍率双成本Calmar至少99.5%，年化最多减0.5点和回撤最多深0.1点。开发排名仅锁定深入检验对象，后487和有HYPE段不用于改参。',
      check='有HYPE四格硬否决。无HYPE执行982期分别与正式、188D、189R及等额比。保留索提诺、年化及回撤不退，极端八情景无1.3缺口、1.5固定六项不多于正式和188D。锁定者做0.8/1.2强度、逐段撤销、主压最佳及前三、滚动504和扩展隔21每126期、含生存优先及实际切入。累计1318加等额、九方案及两个邻档去重，六八块PBO、DSR、126及252首尾、分段贡献、63和126块同步抽5000次，按根约束判定。全为已见历史。'))
    end(plan)
@lru_cache(2)
def features(c):return load(coverage/(c+'.npz'))
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    seq=tuple(route)if route is not None else (k,)*(N+1)
    if k in (B,D,J) and route is None:return engine.replay(c,j.intent(c,k),scale,sc,minute,k!=B)
    use=np.array([q in (D,J)for q in seq])
    w=j.intent(c,B).copy()
    for tag in (D,J):
        mask=np.array([q==tag for q in seq])
        if mask.any():w[mask]=j.intent(c,tag)[mask]
    eq=np.array([q==E for q in seq]);eq[:cut]=False
    if eq.any():
        v=w[eq,1:];sel=v>0.
        w[eq,1:]=sel*(v.sum(1)/np.maximum(sel.sum(1),1))[:,None]
    log=np.zeros((1300,3,16));f=features(c);lag=int(sc=='single')
    cls=engine.motor.Gate;oldstart=cls.start
    from . import z8_mtx_book as own
    ledger=funds.stock.Inventory
    close=ledger.close
    seen=SimpleNamespace()
    def record(self,*args,**kw):
        result=close(self,*args,**kw)
        seen.buf=self.data
        return result
    orig=inspect.getsource
    def hook(fn):
        body=orig(fn)
        tok='        room=sleeve.live_room(carry,prev_core,common,d.room[i])'
        if fn.__name__=='budget_bind' and tok in body:
            assert body.count(tok)==1
            body=body.replace(tok,"        from tools.soxs_template.z8_mtx_book import adjust\n        adjust(i,total,common)\n"+tok)
        return body
    memory=SimpleNamespace()
    def callback(i,total,common):
        self=memory
        assert len(seen.buf)==i+1
        snap=seen.buf[i]
        if not i:
            self.tilt=np.zeros(3);self.eligible=np.zeros(3,bool)
            self.qty=np.zeros(3);self.profit=np.zeros(3)
        t=max(0,i-lag);code=seq[cut+t]
        row=snap[:,1:4]
        pos=row[0]*row[1]/total;pl=row[4]/total
        sold=np.maximum(0.,self.qty-row[0])*row[1]/total
        pending=abs(row[7])/total
        gain=pl if not lag else np.minimum(pl,self.profit)
        raw0=common[1:4].copy()
        if code=='199D' and sum((raw0>1.e-10)&f['ok'][t])<=2:code=B
        target,tilt,note=policy.step(code,raw0,f['ok'][t],f['cov'][t],f['rho'][t],f['pulse'][t],pos,gain,pending,sold,self.tilt,self.eligible,strength)
        self.eligible=raw0>1.e-10;self.tilt=tilt
        self.qty=row[0].copy();self.profit=pl.copy()
        log[i]=np.column_stack((note,pos,gain,pending,sold,self.qty,row[1]))
        common[1:4]=target
    def check_hook(self,i,total,snap,common):
        np.testing.assert_array_equal(snap,seen.buf[i])
        np.testing.assert_array_equal(common[1:4],log[i,:,1])
        return oldstart(self,i,total,snap,common)
    with patch.object(ledger,'close',record),patch.object(own,'adjust',callback,create=True),patch.object(inspect,'getsource',hook),patch.object(cls,'start',check_hook):
        x,m=engine.replay(c,w,scale,sc,minute,bool(use.any()),use.astype(float))
    x['allocationX']=log
    assert np.max(abs(log[:,:,10]-x['approval'][:,32:35]))<1.e-8
    assert np.all(log[:982,2,1]==0.)
    assert np.max(abs(x['goal'])-abs(x['rights'][:,7:14]))<1.e-8
    return x,m
def evaluate(c,k,x,m,l=cut,r=train):
    primary=a.metric(x,x,l,r)
    risk=j.checks.stress(x,m)
    sl=slice(l-cut,r-cut)
    return dict(cost=c,key=k,cagr=primary['cagr'],cm=primary['calmar'],dd=primary['dd'],sortino=primary['sortino'],vol=vol(x,l,r),pressure=max(risk[1][sl]),hits=int(sum(risk[1][sl]>=1.)),heavy=int(sum(risk[2][sl]>=1.)))
def work(task):
    c,k=task
    x,m=sim(c,k)
    j.checks.invariant(x)
    if k=='199D':
        for tag in ('goal','core','book','order'):
            np.testing.assert_allclose(x[tag][:982],path(c,B)[tag][:982],atol=1.e-8,rtol=1.e-10)
    storex(folder(k),c,k,x,m)
    q=evaluate(c,k,x,m);full=evaluate(c,k,x,m,cut,N)
    print(c,k,round(q['cm'],5),round(full['cm'],5),round(full['pressure'],5),flush=True)
    return dict(**q,**{'after_'+f:v for f,v in full.items()if f not in ('key','cost')})
def run():
    initial();assert sealed(plan)
    with ProcessPoolExecutor(int(os.environ.get('MTX_N','4')))as pool:
        for n,(p,group)in enumerate(zip(stages,groups)):
            if n==0:group=[E,*group]
            if sealed(p):continue
            freeze(p,[plan,*stages[:n]],dict(group=list(group),parent=ids[B],scope='仅按原批准方向调整三币申请。暂存开发原倍率与全窗诊断，统一配平后锁定。'))
            try:
                rows=list(pool.map(work,[(c,k)for k in group for c in costs]))
                csvout(p,'screen',rows)
                end(p,selected=None,group=list(group))
            except Exception:fail(p);raise
if __name__=='__main__':run()