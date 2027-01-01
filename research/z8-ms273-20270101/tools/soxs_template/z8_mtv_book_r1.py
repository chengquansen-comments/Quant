"""MS194-197. Frozen integration point upstream of the unchanged allocation and approval chain."""
from .z8_mtv_base import *
from . import z8_jy_recombine_r3 as funds
from types import SimpleNamespace
wtr=home/'01b-wood'
stages=[wtr,metal,fire,lean]
def folder(k):return prior.raw if k in controls else next(p for p,g in zip(stages,groups)if k in g)
def path(c,k,mm=False):return load(fp(folder(k),c,k,'normal-mm' if mm else 'normal'))
from . import z8_mtv_model as model
def initial():
    if sealed(plan):return
    assert sealed(coverage)
    from .z8_hype_floor import VERSION
    assert VERSION=='z8-hype-floor@1.0.0'
    freeze(plan,[coverage,archive.audit,prior.raw],dict(parent=B,controls=controls,groups=groups,methods=model.rules,labels=model.labels,standard=VERSION,
     hypothesis='从正式MS185EM现有合格三币出发，形成期少承担弱势，盈利有确认时扩张，反弹只恢复本版许可。不依赖币名、入篮或日期。若有HYPE段退步、无HYPE优势丢失、额外压力缺口或收益集中则反证。主窗执行段1300期，预热及前109代理用各自原版本。',support=table(coverage,'counts'),
     factors='同币5、20、63日对数收益和除以相应平方和开根并取双曲正切，20日对BTC相对强度同标尺。木为中、长及相对均值。确认取正的中短较小者，反弹取负中势绝对值与正短势较小者。W减木弱度四分之一，T只在原申请间中心化调配。F新增不超中短确认乘原同向申请与已持有较小者的四分之一，且不超过实际正浮盈除以52%。前后都获准，实际成交均价计浮盈。R单独申请最多八分之一，联合只回补W扣留。S/L用中势替代木，L再去盈利扩张。新增每期最多5点，收缩10点，失去许可或浮盈不足立即限额。后续统一过原调拨、仓龄、审批和执行，全组不叠加D06波动缓冲。', 
     selection='先按813期开发段锁定。对12个版本按各成本开发共同日净收益波动最低值，双核心1.075起只缩高侧，最多4步下限.8，匹配正式及D06差距0.5%以内。排名先看1.3常规缺口、配平、1.5比正式多出的日期，再看较低配平及原倍率Calmar、配平索提诺。精简保持同安全排序，两种倍率两成本训练Calmar至少99.5%、年化少不超过0.5点、日历回撤最多增加0.1点才优先L后S。全部新版本逐项HYPE否决，后段不再重选。',
     checks='HYPE 318期四格按正式独立门槛，不足不得通过。无HYPE执行982期原及配平分别对正式、188D、189R比较两成本收益、Calmar、日历回撤及索提诺。另列含代理段。后487期不得退。锁定挑战者逐日14组相对正式及188D切回，最佳与前三交叉、0.8和1.2强度、2026五月两日、去油、切入及稳定性。扩展及504期滚动隔21期每126期重选，生存优先另列。1.3倍八情景无缺口，1.5固定六项不多于正式和D06。去代理原年化双档加20点或回撤降5点，原Z2门槛保留。既有1307列加9项与2邻档，六八块PBO、DSR、126/252首尾、5000次同步抽块。无自动晋升。'))
    end(plan)
@lru_cache(2)
def features(c):
    return load(coverage/(c+'.npz'))
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    if k in controls and route is None:
        return engine.replay(c,j.intent(c,k),scale,sc,minute,k!=B)
    use=np.array([q in (D,J)for q in seq])
    w=j.intent(c,B).copy()
    for tag in (D,J):
        mask=np.array([q==tag for q in seq])
        if mask.any():w[mask]=j.intent(c,tag)[mask]
    log=np.zeros((1300,3,14));f=features(c);lag=int(sc=='single')
    cls=engine.motor.Gate;oldstart=cls.start
    from . import z8_mtv_book_r1 as own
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
            body=body.replace(tok,"        from tools.soxs_template.z8_mtv_book_r1 import adjust\n        adjust(i,total,common)\n"+tok)
        return body
    memory=SimpleNamespace()
    def callback(i,total,common):
        self=memory
        assert len(seen.buf)==i+1
        snap=seen.buf[i]
        if not i:
            self.momentum=np.zeros(3);self.authorized=np.zeros(3,bool)
            self.prior_qty=np.zeros(3);self.prior_pl=np.zeros(3)
        t=max(0,i-lag);key=seq[cut+t]
        row=snap[:,1:4];pos=row[0]*row[1]/total;pl=row[4]/total
        money=pos if not lag else np.minimum(pos,self.prior_qty)
        gain=pl if not lag else np.minimum(pl,self.prior_pl)
        raw0=common[1:4].copy()
        target,state,v=model.step(key,f['panel'][t],raw0,f['admitted'][t],money,gain,self.authorized,self.momentum,strength)
        self.authorized=raw0>1.e-10;self.momentum=state
        self.prior_qty=pos.copy();self.prior_pl=pl.copy()
        log[i]=np.column_stack((raw0,target,pos,pl,row[2],row[1],v))
        common[1:4]=target
    def check_hook(self,i,total,snap,common):
        np.testing.assert_array_equal(snap,seen.buf[i])
        np.testing.assert_array_equal(common[1:4],log[i,:,1])
        return oldstart(self,i,total,snap,common)
    with patch.object(ledger,'close',record),patch.object(own,'adjust',callback,create=True),patch.object(inspect,'getsource',hook),patch.object(cls,'start',check_hook):
        x,m=engine.replay(c,w,scale,sc,minute,bool(use.any()),use.astype(float))
    x['formation']=log
    assert np.max(abs(log[:,:,2]-x['approval'][:,32:35]))<1.e-8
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
    storex(folder(k),c,k,x,m)
    q=evaluate(c,k,x,m);full=evaluate(c,k,x,m,cut,N)
    print(c,k,round(q['cm'],5),round(full['cm'],5),round(full['pressure'],5),flush=True)
    return dict(**q,**{'after_'+f:v for f,v in full.items()if f not in ('key','cost')})
def run():
    initial();assert sealed(plan)
    with ProcessPoolExecutor(int(os.environ.get('MTV_N','4')))as pool:
        for n,(p,group)in enumerate(zip(stages,groups)):
            if sealed(p):continue
            freeze(p,[plan,*stages[:n]],dict(retry='第一版在闲置额度判断后才更新申请。修正为当前库存形成后、同日资金判断前更新，并逐日核对两处看到相同申请与库存。保留01-wood失败。',failed=digest(home/'01-wood/failed_run.json'),group=list(group),parent=ids[B],scope='仅按原批准方向调整三币申请。暂存开发原倍率与全窗诊断，统一配平后锁定。'))
            try:
                rows=list(pool.map(work,[(c,k)for k in group for c in costs]))
                csvout(p,'screen',rows)
                end(p,selected=None,group=list(group))
            except Exception:fail(p);raise
if __name__=='__main__':run()