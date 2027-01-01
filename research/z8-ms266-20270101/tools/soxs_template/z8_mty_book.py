"""Available-credit rotations through the frozen MS185EM account."""
from .z8_mty_base import *
from . import z8_jy_recombine_r3 as funds
from types import SimpleNamespace
from . import z8_mty_model as policy
def initial():
    if sealed(plan):return
    assert sealed(coverage)
    from .z8_hype_floor import VERSION
    assert VERSION=='z8-hype-floor@1.0.0'
    freeze(plan,[coverage,archive.audit,priorStudy.results,prior.raw],dict(groups=groups,rules=policy.rules,descriptions=policy.labels,standard=VERSION,parent=B,comparators=controls,
      hypothesis='上轮未能转出的额度闲置，若获准需求之间仅调节真实可用的未承诺申请，不增加风险，可能保住趋势并降低集中度。急反转、旧库存或历史协方差漂移会使转配失效。原倍率和配平任一有HYPE落后即否决，历史全部已见。',support=table(coverage,'support'),
      model='同MS199–202冻结日线输入，原准入、63日日负收益二阶矩、20日剔除BTC线性敏感度的残差势能。203X下行贡献平价，203R按势能指数倾斜。204P从R增加收方原申请连续、实际持有且浮盈能覆盖52%冲击、势能为正。204F再加出方已净卖出上限。205N在F上要求原申请自然下降与自然上升，双方限于各自变动额。205G在P上仅出让新增原申请。206L从G删收方盈利要求和正势能门槛。206C在L上替换为负下行边际贡献除以组合二阶矩，不用残差。各币统一，BTC不参与转配。',
      limits='目标偏离的四分之一，单腿相对最多25%，首次2.5点，连续同向每次最多多5点，信号消失重置。每腿转出仅取原申请扣库存和在途后的正余额。供需各按比例缩至较少的一侧。由原配比沿等额转移方向求不增加负收益二阶矩的最大可行步长，无解原样保留。逐日核对审批前总额、BTC原申请、资格、可用额和风控，无未平预支。账本审批和执行可另生差异，持仓只限制转配。另做八项全体常规及延迟。前109期原样保留代理。',
      rank='按交接后813期训练净收益波动同成本最低值配平，基础1.075只向下调整高侧，最低0.80，最多4次。原与配平1.3缺口少、匹配合格、1.5较正式额外天数少，再依次较低配平Calmar、原Calmar、配平索提诺。相同安全条件下精简优先C后L，训练双倍率双成本Calmar至少99.5%，年化最多减0.5点和回撤最多深0.1点。开发排名仅锁定深入检验对象，后487和有HYPE段不用于改参。',
      check='有HYPE四格硬否决。无HYPE执行982期分别与正式、188D、189R及等额比。保留索提诺、年化及回撤不退，极端八情景无1.3缺口、1.5固定六项不多于正式和188D。锁定者做0.8/1.2强度、逐段撤销、主压最佳及前三、滚动504和扩展隔21每126期、含生存优先及实际切入。累计1330加八方案及两个邻档去重，六八块PBO、DSR、126及252首尾、分段贡献、63和126块同步抽5000次，按根约束判定。全为已见历史。'))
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
    from . import z8_mty_book as own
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
            body=body.replace(tok,"        from tools.soxs_template.z8_mty_book import adjust\n        adjust(i,total,common)\n"+tok)
        return body
    memory=SimpleNamespace()
    def callback(i,total,common):
        self=memory
        assert len(seen.buf)==i+1
        snap=seen.buf[i]
        if not i:
            self.tilt=np.zeros(3);self.last=np.zeros(3)
            self.qty=np.zeros(3);self.profit=np.zeros(3)
        t=max(0,i-lag);code=seq[cut+t]
        row=snap[:,1:4]
        pos=row[0]*row[1]/total;pl=row[4]/total
        sold=np.maximum(0.,self.qty-row[0])*row[1]/total
        pending=abs(row[7])/total
        gain=pl if not lag else np.minimum(pl,self.profit)
        raw0=common[1:4].copy()
        target,tilt,note=policy.step(code,raw0,f['ok'][t],f['cov'][t],f['rho'][t],f['pulse'][t],pos,gain,pending,sold,self.tilt,self.last,strength)
        self.last=raw0;self.tilt=tilt
        self.qty=row[0].copy();self.profit=pl.copy()
        log[i]=np.column_stack((note,pos,gain,pending,sold,self.qty,row[1]))
        priorBTC=common[0]
        common[1:4]=target
        assert common[0]==priorBTC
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
    assert np.max(abs((x['allocationX'][:,:,0]-x['allocationX'][:,:,1]).sum(1)))<1.e-12
    storex(folder(k),c,k,x,m)
    q=evaluate(c,k,x,m);full=evaluate(c,k,x,m,cut,N)
    print(c,k,round(q['cm'],5),round(full['cm'],5),round(full['pressure'],5),flush=True)
    return dict(**q,**{'after_'+f:v for f,v in full.items()if f not in ('key','cost')})
def run():
    initial();assert sealed(plan)
    with ProcessPoolExecutor(int(os.environ.get('MTY_N','4')))as pool:
        for n,(p,group)in enumerate(zip(stages,groups)):
            if sealed(p):continue
            freeze(p,[plan,*stages[:n]],dict(group=list(group),parent=ids[B],scope='仅按原批准方向调整三币申请。暂存开发原倍率与全窗诊断，统一配平后锁定。'))
            try:
                rows=list(pool.map(work,[(c,k)for k in group for c in costs]))
                csvout(p,'screen',rows)
                end(p,selected=None,group=list(group))
            except Exception:fail(p);raise
if __name__=='__main__':run()