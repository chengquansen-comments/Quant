"""Available-credit rotations through the frozen MS185EM account."""
from .z8_mtz_base import *
from . import z8_jy_recombine_r3 as funds
from types import SimpleNamespace
from . import z8_mtz_model as policy
def initial():
    if sealed(plan):return
    assert sealed(coverage)
    from .z8_hype_floor import VERSION
    assert VERSION=='z8-hype-floor@1.0.0'
    freeze(plan,[coverage,studyY.audit,studyY.metrics,archive.audit,priorStudy.results,prior.raw],dict(groups=groups,rules=policy.rules,descriptions=policy.labels,standard=VERSION,parent=B,comparators=controls,
      hypothesis='顺势扩张若有跨币共振，可以增加盈利延续。独立修复可能先于总广度，分币比整体更快。假反弹、同步滞后、超限或后段失效推翻假设。HYPE只否决，不能据此重选。',support=table(coverage,'support'),
      model='获准成分独立使用已完成的5、20、60日日线。效率为累计对数收益除以逐日绝对对数收益之和。三周期正负构成8态。强度取各效率和其方向符号的平均。F按强度独立调总额。R只按强度分新增。B按各获准成分三个方向全正的比重减全负的比重调总额。D只用B的负部。C按强度减下行边际风险分新增，边际项为63日负收益二阶矩乘当前配比再除以组合二阶矩，沿用206C。G为B与C联合。L将强度改为三周期方向票均值，跨币均值调总额，各自票数分新增。S仅保留L的总额。所有币同一规则，开关不看币名与时间。BTC轮换不改。',
      limits='原申请为零时重置。预算倾斜为信号乘10%，首步2.5点，同向续步最多再5点，转向先退至零，信号中性每期靠近原额2.5点。硬限及原清仓优先。新增转配沿用206C，预算调整后配比乘分数指数再归一，目标差取四分之一，单币相对最多25%，首步占篮子2.5点，连续同向再加5点。出让只用较上一期增加的原申请且扣实仓和在途。供需按小侧同比配对，沿方向缩至不增加预算调整后下行二阶矩。先核预算再核配对。早109期代理同正式。强度邻档两项均乘0.8和1.2，倍率偏移上限12%。空篮不动，单币只有预算。',
      rank='按交接后813期训练净收益波动同成本最低值配平，基础1.075只向下调整高侧，最低0.80，最多4次。原与配平1.3缺口少、匹配合格、1.5较正式额外天数少，再依次较低配平Calmar、原Calmar、配平索提诺。相同安全条件下精简优先S后L，训练双倍率双成本Calmar至少99.5%，年化最多减0.5点和回撤最多深0.1点。开发排名仅锁定深入检验对象，后487和有HYPE段不用于改参。',
      check='有HYPE四格硬否决。无HYPE执行982期分别与正式、188D、189R及等额比。保留索提诺、年化及回撤不退，极端八情景无1.3缺口、1.5固定六项不多于正式和188D。锁定者做0.8/1.2强度、逐段撤销、主压最佳及前三、滚动504和扩展隔21每126期、含生存优先及实际切入。累计1340加八方案及两个邻档去重，六八块PBO、DSR、126及252首尾、分段贡献、63和126块同步抽5000次，按根约束判定。全为已见历史。'))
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
    from . import z8_mtz_book as own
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
            body=body.replace(tok,"        from tools.soxs_template.z8_mtz_book import adjust\n        adjust(i,total,common)\n"+tok)
        return body
    memory=SimpleNamespace()
    def callback(i,total,common):
        self=memory
        assert len(seen.buf)==i+1
        snap=seen.buf[i]
        if not i:
            self.tilt=np.zeros(3);self.bprev=np.zeros(3);self.last=np.zeros(3)
            self.qty=np.zeros(3);self.profit=np.zeros(3)
        t=max(0,i-lag);code=seq[cut+t]
        row=snap[:,1:4]
        pos=row[0]*row[1]/total;pl=row[4]/total
        sold=np.maximum(0.,self.qty-row[0])*row[1]/total
        pending=abs(row[7])/total
        gain=pl if not lag else np.minimum(pl,self.profit)
        raw0=common[1:4].copy()
        target,self.bprev,tilt,note=policy.step(code,raw0,f['ok'][t],f['cov'][t],f['eff'][t],pos,pending,self.last,self.bprev,self.tilt,strength)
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
    assert np.max(abs((x['allocationX'][:,:,4]-x['allocationX'][:,:,1]).sum(1)))<1.e-12
    storex(folder(k),c,k,x,m)
    q=evaluate(c,k,x,m);full=evaluate(c,k,x,m,cut,N)
    print(c,k,round(q['cm'],5),round(full['cm'],5),round(full['pressure'],5),flush=True)
    return dict(**q,**{'after_'+f:v for f,v in full.items()if f not in ('key','cost')})
def run():
    initial();assert sealed(plan)
    with ProcessPoolExecutor(int(os.environ.get('MTZ_N','4')))as pool:
        for n,(p,group)in enumerate(zip(stages,groups)):
            if sealed(p):continue
            freeze(p,[plan,*stages[:n]],dict(group=list(group),parent=ids[B],scope='仅按原批准方向调整三币申请。暂存开发原倍率与全窗诊断，统一配平后锁定。'))
            try:
                rows=list(pool.map(work,[(c,k)for k in group for c in costs]))
                csvout(p,'screen',rows)
                end(p,selected=None,group=list(group))
            except Exception:fail(p);raise
if __name__=='__main__':run()