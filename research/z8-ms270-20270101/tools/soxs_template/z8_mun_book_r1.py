"""Finite five-element capacity diagnostics on the prior independent uniform portfolio ledger."""
from .z8_mun_base import *
from . import z8_mun_model as rule,z8_muf_model as lower,z8_muk_model as old
import inspect
from contextlib import ExitStack
from types import SimpleNamespace
parityC=home/'00b-check';rawC=home/'01b-probes'
def initial():
    if sealed(planC):return
    assert sealed(coverageC)
    freeze(planC,[coverageC,priorC.metricsC,priorC.pressC],dict(
        aim='用五种独立权限的两档固定干预估计空间。对正式185EM和研究254C独立重演。对照沿用原版，不做策略选优、晋升和下单。先看各自职责，再以双成本、双母体、阶段、费用与风险找反证。按方向选择最值得查证的一项，若一致性差则选择风险病因，不把理论上限当收益预测。',
        water='同一加密减仓或清仓卖单的原阶段与数量，分别将限价向该阶段起始价上方一跳靠近剩余整跳的25%或100%，不改其他腿报价、时钟、买入和成交规则。100%作为原被动报价范围的边界，非保证成交。考察成交率、已释放旧仓、净收益和压力。',
        wood='WX02已完成双核等权市场指数，收盘高于21均线但21不高于63时为修复。仅在原有非零方向内增加两核心可选额度。观察期内的参与改善与全程净代价同时记录。',
        fire='指数收盘高于21均线、21高于63时为扩张。使用与木完全相同的放行上限与审批。另列5/21、42/126阶段归因，不试选时钟。',
        earth='原版影子在当时共同收盘回撤达到5%时，减少两核心可撤回的增强。以回撤均方根、20%天数和恢复为目标。观察中不使用任何未来回撤作触发。',
        metal='原版影子在该收盘的批准目标及第三仓义务按1.3倍模型计价达到85%时，减少可撤回增强。参照最差5%损失、共同极端日和分钟压力。金与土重叠单列，风险门槛及回撤门槛均沿用已有刻度。',
        constraints='木火土金只动原有方向的双核心倍率，按可用名义余量比例分配。轻档首次1.25点，连续最多2.5点。边界档首次2.5点，连续最多5点。均相对于母版本期原申请，逐日有条件生效，不累计、不改变持有资格。木火不超过加密1.25和半导体1.25加0.20乘余量，新增先按未退出、反向、在途和第三仓义务检查85%压力，保留原后续硬保护及审批。土金不降基础倍率1以下。BTC不另立方向。第三仓按实际义务回流。07时或小时行情不发信号。',
        family=ids,scope='先逐期复现母体并校验库存、净值、订单和压力。固定75000U，主压双成本。每个开关和两档完全独立重跑。按正式开发期813收益波动重新匹配，仅调加密0.8至1.25，最多6次，误差0.24%停、0.5%有效。主窗1300、无HYPE982、有HYPE318、后487、原生94及全窗1409分别核查。原生非共同全时段覆盖。正式与研究分开。',
        ceiling='目标有限，不存在不受约束的普适上限。每个母体成本口径，按完整固定版本净终值选关、轻或边界的最好结果作常开上沿。另对固定连续账本的分段相对净对数收益，每段在关、轻、边界中先知取优，63期为主，21、126、原13段和逐日作敏感性。为分段静态归因的乐观上界，切换不计交接与库存差，不是可成交策略或真实全局界。各成本分别先知与同一动作双成本都增益的保守交集另列。只用共同收盘区间，不加总五行。',
        counter='归因以主窗及后487固定动作、主压共同前沿、无币及有币、撤前三正贡献段、首尾126和252、相同风险与极端压力、土金重叠、原始未成交为准。先验轻档作可行方向检验，重档仅上界敏感性。只研究空间，不对新策略做资格评定，不用本组代替累计PBO、全情景或正式晋升。'))
    end(planC,study='room')
@lru_cache(4)
def shadow(c,b):return load(coverageC/(c+'-'+b+'.npz'))
def sim(c,b,k,scale=1.075,minute=True):
    mode=k[:-1];layer=(int(k[-1]) if k!='off'else 0)
    state=shadow(c,b);mark=SimpleNamespace()
    log=np.zeros((1300,12));quotes=np.zeros((1300,3))
    ledger=led.funds.stock.Inventory;close=ledger.close
    policy=engine.a.policy;room0=policy.room;oldpace=lower.pace
    read0=inspect.getsource
    def closing(self,*args,**kw):
        ret=close(self,*args,**kw);mark.i=len(self.data)-1
        if 0<=mark.i<1300:quotes[mark.i]=0.
        return ret
    def observe(*args):
        mark.room=args
        return room0(*args)
    def pace(key,base,granted,trend,room,profit,mult):
        native=oldpace(key,base,granted,trend,room,profit,mult)
        i=mark.i
        ph=state['cycle'][i,1];d=state['dd'][i];s=state['stress'][i]
        yes=rule.permission(mode,layer,ph,d,s)
        v=layer*.0125*(2. if i and log[i-1,3] and abs(log[i-1,5])>1.e-10 else 1.)
        if yes:res,record=rule.resize(mode,native,room,mark.room,v,old.envelope)
        else:res=native;record=[0.]*5
        log[i]=[ph,d,s,float(yes),v,*record,*native]
        return res
    def price(i,j,limit,opening,tick):
        p=rule.near(limit,opening,tick,[0,25,100][layer] if mode=='261W' else 0)
        assert p<=limit+1e-9 and (p==limit or p>opening)
        quotes[i]+=[1,int(p!=limit),(limit-p)/limit]
        return p
    def code(fn):
        s=read0(fn)
        if fn.__name__=='replay' and "category='sell' if not buy" in s:
            token='                    assert limit>0'
            assert s.count(token)==1,s.count(token)
            s=s.replace(token,"                    if j<4 and reduce[j] and not buy:\n                        from tools.soxs_template.z8_mun_book_r1 import livequote\n                        limit=livequote(i,j,limit,a[begin,j,0],tick[j])\n"+token)
        return s
    from . import z8_mun_book_r1 as own
    with ExitStack()as stack:
        for obj,name,fn in [(ledger,'close',closing),(policy,'room',observe),(lower,'pace',pace)]:
            stack.enter_context(patch.object(obj,name,fn))
        stack.enter_context(patch.object(own,'livequote',price,create=True))
        stack.enter_context(patch.object(inspect,'getsource',code))
        x,m=led.sim(c,b,scale,minute=minute,route=[b]*(N+1))
    assert np.min(log[:,10:])>=1.-1e-9
    if mode=='261W' or k=='off':assert quotes[:,0].sum()>0,'quote hook'
    if mode=='261W':assert quotes[:,1].sum()>0
    else:assert not quotes[:,1].any()
    if mode in elements[1:]:assert abs(log[:,5]).max()>0.
    assert np.max(abs(x['rows'][:,:3].sum(1)-np.diff(x['nav'])/x['nav'][:-1]))<1.e-9
    np.testing.assert_allclose(x['cal'][days],x['nav'],atol=1e-8)
    j.checks.invariant(x)
    x['act']=log;x['quoted']=quotes
    return x,m
def control(job):
    b,c=job
    x,m=sim(c,b,'off');y=ref(c,b);p=ref(c,b,mm=True)
    for field in ('goal','nav','cal','book','order','rows','turn','core','third','prior'):
        np.testing.assert_allclose(x[field],y[field],rtol=1.e-10,atol=1.e-8,err_msg=field+' '+b)
    for field in p:np.testing.assert_allclose(m[field],p[field],rtol=1.e-10,atol=1.e-8,err_msg=field)
    return dict(ref=b,cost=c,navError=max(abs(x['nav']-y['nav'])),orderError=abs(x['order']-y['order']).max(),quoteAttempts=x['quoted'][:,0].sum(),minutes=m['minutes'].sum())
def run():
    initial()
    if sealed(parityC):return
    assert sealed(planC)
    freeze(parityC,[planC],dict(goal='保留01-probes中断记录。统一缓存回调，非水不动价格。关闭所有增量，必须复现正式和观察母版的两档订单、账本和分钟压力。'))
    try:
        rows=list(serial(control,[(b,c)for b in anchors for c in costs]))
        csvout(parityC,'proof',rows);end(parityC,tested=len(rows))
    except Exception:fail(parityC);raise
if __name__=='__main__':run()
