"""Full MS220 portfolio adapter, retaining the original frozen execution engine."""
from .z8_muc_base import *
from . import z8_muc_model as policy,z8_jy_recombine_r3 as funds
from types import SimpleNamespace
initialRound=stages[0]
stages=[home/'01c-independent',home/'02b-replace',home/'03b-competition',home/'04b-lean']
fitC=home/'05b-match'
ids=ids|{k:'Z8.MS'+k+'@0.1.1'for k in variants}
extra={v:n.replace('@0.1.0','@0.1.1')for v,n in extra.items()}
import types
# The module that owns freeze retains the original registry; bind this revision separately.
freeze=types.FunctionType(freeze.__code__,dict(freeze.__globals__,ids=ids,extra=extra))
def folder(k):
    return (wf.folder(k) if k==W else lateZ.lean if k==L else dcore.raw) if k in anchors else stages[int(k[:3])-216]
def raw(c,k,mm=False):return load(fp(folder(k),c,k,'normal-mm' if mm else 'normal'))
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,ua.prior.raw,wf.metal,lateZ.lean],dict(family=groups,mechanism=labels,parents={k:parent(k)for k in variants},development=read(coverageC/'results.json')['results']['targets'],hypothesis='BTC可能比高波动成分币更早启动、在分化时独立延续。空置资金应优先使用，原生轮换可能与独立信号重复。若新增敞口只在放大风险、代理期或少数反弹获益，或损害两个篮子阶段，否决。BTC是独立虚拟风险单元，交易库存与母版只净记一次，成分币对称。',
      rule='按已完成BTC日线20及63日累计对数回报均为正才新建，短期转弱而中期上行只可保留既有许可一半以内，中期非正退出。每个共同日增最多八分之一档、退四分之一档。已有压力1.25至3倍限制，原硬保护或无上游份额立即归零。满档不超过上游受保护加密单位的三分之一，乘min(1,252日下行均方根/63日下行均方根)，零均方根分母下限1e-12。独立风险额不以是否成交决定，持有资格和库存分别记录。原BTC对上游周期与方向的作用不变。',
      paired='216、218保留母版原BTC请求，取原与独立较大值，不相加。217、219撤销原BTC名义，完全按独立请求。216、217只用同一加密份额内余量，218、219允许为独立腿同比压缩现有成分申请，最多原成分名义25%。资金未退出仍计入，旧库存和在途不预支，未落实的配额停留在待审批状态。由原三仓审批、在途和分档压力取严。D保留D06加密缓冲，W保留盈利扩张，行业和第三仓不独占额外本金。代理期维持各母版，交接后启用新腿。BTC独立头寸和轮换共用一份净库存。',
      selection='主比较固定双核心1.075的各成本净年化、日历最大回撤，补充次数、持续、尾部、换手。对每个母版按开发段安全优先、原倍率两成本同时年化不降且回撤不深的格数、最差回撤改善、最差年化改善、原倍率低Calmar、配平低Calmar的顺序锁定一个挑战者。全体均按单独门槛比较，不按留后段改选。',
      match='等风险固定正式MS185EM原倍率在2021-10-06至2024-12-31的813个共同净收益样本年化波动，不因参试组变化。两成本分开，用训练误差最小的双核倍率，1.075起允许双向0.80至1.25，最多5次，目标误差0.5%，后487期不调。不得用等名义否决。',
      test='逐版本对正式及各自母版，主窗去代理1300期、无HYPE982期、有HYPE318期、后487、原生94及含代理1409。原及配平主压均看终值、年化、Calmar、日历回撤与索提诺。HYPE后四格硬否决。原倍率主压年化至少多20点或回撤降5点才算实质。100%及以上预警，超过200%否决，1.3综合及1.5固定本金。全体常规和延迟；锁定两版与正式和四个对照补齐八环境。每版0.8和1.2倍预算扰动，主压各选最佳及前三切回正式重放，固定事件和63期组、126及252期不重叠按首尾、PBO/DSR、5000次同步抽块、隔21期滚动504及扩展每126期重选。门槛按根约束。已见历史，无独立前瞻否决或自动晋升。'))
    end(planC,models=variants)
@lru_cache(2)
def panel(c):
    x=load(coverageC/(c+'.npz'))
    x['state']=policy.trend(x['panel'])
    return x
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:
        if k==W:return wf.sim(c,k,scale,sc,minute)
        if k==L:return lateZ.sim(c,k,scale,sc,minute)
        return engine.replay(c,j.intent(c,k),scale,sc,minute,k!=B)
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    p0=parent(k);q=panel(c);base=q['panel'];trend=q['state']
    branch=np.array([parent(tag)==D for tag in seq])
    w=j.intent(c,B).copy()
    if branch.any():w[branch]=j.intent(c,D)[branch]
    native=w[cut:,0].copy()
    for tag in variants:
        select=np.array([x==tag for x in seq[cut:]])
        if select.any():w[cut:,0][select]=policy.request(native[select],trend[select,2]*strength,tag[:3] in ('217','219'))
    token='        room=sleeve.live_room(carry,prev_core,common,d.room[i])'
    orig=inspect.getsource
    cls=engine.motor.Gate;first=cls.start;ledger=funds.stock.Inventory;close=ledger.close
    from . import z8_muc_book_r2 as own
    f=wf.features(c);lag=int(sc=='single')
    recordC=np.zeros((1300,23));components=np.zeros((1300,3,4))
    track=SimpleNamespace(prev=np.zeros(3),pl=np.zeros(3),state=np.zeros(3),allowed=np.zeros(3,bool))
    def capture(self,*args,**kw):
        ret=close(self,*args,**kw);track.snap=self.data
        return ret
    checked_cap=np.zeros(1300)
    def constrain(i,common,share):
        key=seq[cut+max(0,i-lag)]
        if key not in variants or (lag and not i):return
        if key[:3] in ('217','219') or recordC[i,7]>recordC[i,6]+1.e-12:
            checked_cap[i]+=1.
            common[0]=min(common[0],recordC[i,19]/share)
    def hook(fn):
        body=orig(fn)
        targetline='            return super().apply(i,raw,share,r,common,fv)'
        if fn.__name__=='engine' and 'class Prefix('in body and targetline in body:
            assert body.count(targetline)==1
            body=body.replace(targetline,'            from tools.soxs_template.z8_muc_book_r2 import btc_cap\n            btc_cap(i,common,share)\n'+targetline)
        if fn.__name__=='budget_bind'and token in body:
            assert body.count(token)==1
            body=body.replace(token,"        from tools.soxs_template.z8_muc_book_r2 import adjust\n        adjust(i,total,common)\n"+token)
        return body
    def callback(i,total,common):
        assert len(track.snap)==i+1
        snap=track.snap[i];t=max(0,i-lag)
        key=seq[cut+t]
        pos=snap[0,:4]*snap[1,:4]/total;pending=abs(snap[7,:4])/total;gain=snap[4,1:4]/total
        rawAlt=common[1:4].copy()
        if parent(key)==W:
            h=np.minimum(pos[1:],track.prev) if lag else pos[1:]
            p=np.minimum(gain,track.pl)if lag else gain
            alts,track.state,_=wf.model.step(W,f['panel'][t],rawAlt,f['admitted'][t],h,p,track.allowed,track.state,1.)
        else:alts=rawAlt;track.state=np.zeros(3)
        track.allowed=rawAlt>1.e-10;track.prev=pos[1:].copy();track.pl=gain.copy()
        unit=base[t,8]*scale;nat=native[t]*scale
        req=trend[t,2]*strength*scale
        if key in variants and not(lag and i==0):
            repl=key[:3]in ('217','219');prio=key[:3]in ('218','219')
            btc,target,info=policy.fund(nat,req,unit,alts,pos,pending,repl,prio)
            assert abs(common[0]-info[1])<1.e-8,(i,common[0],info[1])
        else:btc=common[0];target=alts.copy();info=[btc,btc,0.,0.,0.,0.,pos[0]+pending[0],btc]
        recordC[i]=[*trend[t],unit,nat,req,pos[0],pending[0],sum(alts),sum(target),*info,snap[0,0],snap[1,0],snap[4,0]]
        components[i]=np.column_stack((alts,target,pos[1:],pending[1:]))
        common[0]=btc;common[1:4]=target
    def checked(self,i,total,snap,common):
        np.testing.assert_array_equal(snap,track.snap[i]);assert common[0]==recordC[i,19]
        np.testing.assert_array_equal(common[1:4],components[i,:,1])
        return first(self,i,total,snap,common)
    inp0=engine.a.a.eng.inp
    def proxy(cc):
        old=inp0(cc)
        assert c==cc
        col=old['base'].copy()
        assert col.shape[0]==N-cut+1
        col[982:,0]=w[cut+982:,0]
        return dict(old,base=col)
    with patch.object(own,'btc_cap',constrain,create=True),patch.object(engine.a.a.eng,'inp',proxy),patch.object(ledger,'close',capture),patch.object(own,'adjust',callback,create=True),patch.object(inspect,'getsource',hook),patch.object(cls,'start',checked):
        x,m=engine.replay(c,w,scale,sc,minute,bool(branch.any()),branch.astype(float))
    if k in variants:
        sel=np.array([(seq[cut+max(0,i-lag)]in variants and (seq[cut+max(0,i-lag)][:3]in ('217','219') or recordC[i,7]>recordC[i,6]+1.e-12)and not(lag and not i))for i in range(1300)])
        assert np.all(checked_cap[sel]>0.),('no-final-check',checked_cap.sum(),sel.sum())
        excess=x['goal'][:,0]-recordC[:,19]
        assert np.max(excess[sel],initial=0.)<1.e-9,('cash exceeded',np.where(sel&(excess>1.e-9))[0][:10])
    x['capCalls']=checked_cap
    x['btcUnit']=recordC;x['altUnit']=components
    assert np.max(abs(recordC[:,8]-x['approval'][:,31]))<1.e-8
    assert np.all(components[:982,2,1]==0)
    assert np.all((components[:,:,0]>0)==(components[:,:,1]>0))
    assert np.max(abs(x['goal'])-abs(x['rights'][:,7:14]))<1.e-8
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
    with ProcessPoolExecutor(int(os.environ.get('MUC_N','4')))as pool:
        for n,(p,g)in enumerate(zip(stages,groups)):
            if sealed(p):continue
            freeze(p,[planC,*stages[:n]],dict(revision='0.1.1。原0.1.0在入篮前部分预演目标覆盖当日资金审批。对替代和独立额高于原额的日期，在参考路径处理后、三仓审批前再用当日真实可用额封顶，禁止放大独立金额。各日检查最终目标不超过扣实仓与在途后的核准额。历史结果留作诊断，不参与新排名。',firstFailure=digest(initialRound/'failed_run.json'),change='首版在入篮交接处发现预演账本仍保留旧BTC输入。让同一日期预演和主账本都读取独立BTC申请，原规则参数与时钟不变。',group=g,source={k:ids[parent(k)]for k in g},description=labels[g[0][:3]]))
            try:
                rows=list(pool.map(work,[(c,k)for k in g for c in costs]))
                csvout(p,'screen',rows);end(p,group=g)
            except Exception:fail(p);raise
if __name__=='__main__':run()