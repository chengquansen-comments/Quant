"""Available-credit rotations through the frozen MS185EM account."""
from .z8_mua_base import *
from . import z8_jy_recombine_r3 as funds
from types import SimpleNamespace
from . import z8_mua_model as policy
def initial():
    if sealed(plan):return
    assert sealed(coverage)
    from .z8_hype_floor import VERSION
    assert VERSION=='z8-hype-floor@1.0.0'
    freeze(plan,[coverage,studyY.audit,studyY.metrics,archive.audit,priorStudy.results,prior.raw],dict(groups=groups,rules=policy.rules,descriptions=policy.labels,standard=VERSION,parent=D,comparators=controls,
      hypothesis='同币上行扩张的有利漂移只有在可承担强制退出和日内换仓时才可用。旧仓未退期间不能用计划卖单抵销已成交和新增。价格跳变、共同额度挤占、加密趋势收益在等风险后消失是反证。MS210S原申请为母版，MS185EM唯一正式。',support=table(coverage,'support'),
      model='沿用MS210S。已准入且日线已就绪成员5、20、60日三方向票先逐币再跨币平均。总额相对原额最多10%，首次2.5点，续步5点，信号中性每期退2.5点。BTC不参加增强。只约束正向增量，信号退出重置。旧义务先满足，审批后的真实资格、仓龄和在途仍由原模型独立管理。H正增强乘max(0,1-P/0.85)。U二分只截超0.80部分。O只做下单前复核。Q联用H和O。P在Q上为行业基础预留1.25倍的申请空间。A在P上用此前最多63期原申请加权平均票抵扣当期票，限制单向累积。L在P上删额外提交复核。S用单一0.80风险线同时限制P中的正增强和同额新买。均保留原有全部风控。行业预留只限制加密可用空间，不能授予额外行业仓位。',
      limits='收盘P基于已知持有、在途、上一期义务、当前基础额以及第三仓上一期已保留义务，冲突方向合计，允许新仓先成。前置估算不提前读最终批准额、下一期行情。提交复核取开场库存加当时在途与当前持有两者较大者，加当前新增，不信用待卖。实时报价前的已批准行业净义务与第三仓占用按原引擎。采用原1.3倍分档保证金压力模型。上限只减少周期增强或新买，不阻止原减仓，不能保证日内价格冲击后仍合规。日级信号时钟及执行层不变。前置与提交控制的交叉证据按各自独立路径报告。',
      rank='按交接后813期训练净收益波动同成本最低值配平，基础1.075只向下调整高侧，最低0.80，最多4次。原与配平1.3缺口少、匹配合格、1.5较正式额外天数少，再依次较低配平Calmar、原Calmar、配平索提诺。相同安全条件下精简优先L后S，训练双倍率双成本Calmar至少99.5%，年化最多减0.5点和回撤最多深0.1点。开发排名仅锁定深入检验对象，后487和有HYPE段不用于改参。',
      check='有HYPE四格硬否决。无HYPE执行982期分别与正式、210S、189R及等额比。保留索提诺、年化及回撤不退，极端八情景无1.3缺口、1.5固定六项不多于正式和210S。锁定者做0.8/1.2强度、逐段撤销、主压最佳及前三、滚动504和扩展隔21每126期、含生存优先及实际切入。累计1350加八方案及两个邻档去重，六八块PBO、DSR、126及252首尾、分段贡献、63和126块同步抽5000次，按根约束判定。全为已见历史。'))
    end(plan)
@lru_cache(2)
def features(c):return load(coverage/(c+'.npz'))
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    seq=tuple(route)if route is not None else (k,)*(N+1)
    if k in (B,J) and route is None:return engine.replay(c,j.intent(c,k),scale,sc,minute,k!=B)
    use=np.array([q in (J,)for q in seq])
    w=j.intent(c,B).copy()
    for tag in (J,):
        mask=np.array([q==tag for q in seq])
        if mask.any():w[mask]=j.intent(c,tag)[mask]
    eq=np.array([q==E for q in seq]);eq[:cut]=False
    if eq.any():
        v=w[eq,1:];sel=v>0.
        w[eq,1:]=sel*(v.sum(1)/np.maximum(sel.sum(1),1))[:,None]
    log=np.zeros((1300,3,16));f=features(c);lag=int(sc=='single')
    cls=engine.motor.Gate;oldstart=cls.start
    from . import z8_mua_book as own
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
            body=body.replace(tok,"        from tools.soxs_template.z8_mua_book import adjust\n        adjust(i,total,common,carry)\n"+tok)
        return body
    memory=SimpleNamespace();diagnostics=np.zeros((1300,13));opening=np.zeros((1300,2,7));limits0=[];last0=np.zeros((1300,2))
    context=SimpleNamespace()
    def callback(i,total,common,carry):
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
        live=snap[0,:7]*snap[1,:7]/total;due=abs(snap[7,:7])/total
        opening[i]=np.stack((live,due))
        last=carry[:7]/total
        oldgate=getattr(context,'gate',None)
        net=(getattr(oldgate,'net',last[4:])if i else last[4:]).copy()
        owed=float(oldgate.old[i-1][1]) if i else 0.
        weights=last0[max(0,i-63):i].sum(0)
        mean=weights[1]/max(1.e-12,weights[0])
        last0[i]=[sum(raw0),sum(raw0)*f['vote'][t]]
        target,self.bprev,tilt,note,stats=policy.calculate(code,common.copy(),f['ok'][t],f['cov'][t],f['eff'][t],live,due,self.last,self.bprev,self.tilt,strength,last,net,owed,engine.motor.guard.stress,mean)
        diagnostics[i]=stats
        self.last=raw0;self.tilt=tilt
        self.qty=row[0].copy();self.profit=pl.copy()
        log[i]=np.column_stack((note,pos,gain,pending,sold,self.qty,row[1]))
        priorBTC=common[0]
        common[1:4]=target
        assert common[0]==priorBTC
    def check_hook(self,i,total,snap,common):
        np.testing.assert_array_equal(snap,seen.buf[i])
        np.testing.assert_array_equal(common[1:4],log[i,:,1])
        context.gate=self
        return oldstart(self,i,total,snap,common)
    original_late=engine.late
    def preflight(*args,**kwargs):
        limit0=cls.limit
        def order(self,i,f0,held,add,eq):
            code=seq[cut+max(0,i-lag)]
            v,third=self.old[i]
            if code in policy.queue:
                allowed,low,high,after=policy.submit(f0,held,add,eq,S,*opening[i],v,third,self.risk)
                assert 0<=allowed<=f0+1.e-12
            else:allowed=f0;low=high=after=0.
            final=limit0(self,i,allowed,held,add,eq)
            assert 0<=final<=allowed+1.e-12
            limits0.append([i,f0,allowed,final,low,high,after,sum(abs(add[:4]))*eq,third])
            return final
        with patch.object(cls,'limit',order):return original_late(*args,**kwargs)
    with patch.object(engine,'late',preflight),patch.object(ledger,'close',record),patch.object(own,'adjust',callback,create=True),patch.object(inspect,'getsource',hook),patch.object(cls,'start',check_hook):
        x,m=engine.replay(c,w,scale,sc,minute,bool(use.any()),use.astype(float))
    x['allocationX']=log;x['reviewA']=diagnostics;x['preA']=np.array(limits0)
    assert len(limits0)>=1300,len(limits0)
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
    with ProcessPoolExecutor(int(os.environ.get('MUA_N','4')))as pool:
        for n,(p,group)in enumerate(zip(stages,groups)):
            if sealed(p):continue
            freeze(p,[plan,*stages[:n]],dict(group=list(group),parent=ids[D],scope='仅按原批准方向调整三币申请。暂存开发原倍率与全窗诊断，统一配平后锁定。'))
            try:
                rows=list(pool.map(work,[(c,k)for k in group for c in costs]))
                csvout(p,'screen',rows)
                end(p,selected=None,group=list(group))
            except Exception:fail(p);raise
if __name__=='__main__':run()