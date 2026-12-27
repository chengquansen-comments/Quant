"""JY06-10. Structural roles of the two cores, third sleeve, and the liquid reserve."""
from .z8_jy_cash import *
from . import z8_jy_r1 as prior
from .z8_jy_attribution import Q
G=dest('jy06-10');GS=dest('jy06-stress');GA=dest('jy06-audit');GR=dest('jy06-review')
new=['JY06','JY07','JY08','JY09','JY10'];alternate=['JY09-5','JY09-42','JY10-5','JY10-42']
mainkeys=['J01']+new
allplans=mainkeys+alternate
refs0=['X38','X40','JY01','JY02']
def spec6():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    p=read_json(P/'protocol.json')
    p.update(strategy_id='Z8.JY06-10-structure',strategy_version='0.1.0',variants={k:ids.get(k,'Z8.'+k+'@0.1.0')for k in allplans+refs0}|{'JV04':ids['JV04']}|{k+'-V':'Z8.'+k+'-V@0.1.0'for k in new},
     controls=[j1,ids['JV04'],*refs0],data_visibility=dict(source={s.name:verified(s)for s in [P,V,Z,study,Q]},script=digest(Path(__file__)),guard=digest(Path(jx.localguard.__file__)),runtime=digest(Path(d.du.__file__))))
    p['parameters']=dict(
     goal='以水木火土金为全组合职责。检验第三仓是否增值、闲置额度应随需求还是随周期回归、双核同步与错位怎样影响收益。先分本金权利与实仓、再分核心机会和第三仓自身，不能把预留减少视为利润。若交易增量被核心损失抵消或回归导致同向尾损恶化则不采纳。',
     support='原主成本前后有被动预留527/171期，73/26段。21/63下合成、加密、半导体在修复或扩张且有被动预留的连续段分别64/18、59/12、78/27。回归额度使用连续比例与既有分步，不从收益调阈值。',
     scope='JY06纯双核参考，从开账不设第三仓及其资金预留，保留原双核的增强申请与安全限制，不因取消第三仓额外增开倍率权限。原同预留现金另列。JY07至10均不动第三仓原选品、触发和退出顺序，仅归还未承诺预留，不触碰旧仓本金。恢复至各自允许目标。无第三仓仅为结构消融，不能用于实盘。',
     rules='令p为原预留中超过旧仓和本次需保留本金的余额。JY07可回流p，JY08按两个核心各自目标名义与资本份额取小后加总乘p。JY09用合成市场修复或扩张状态门控JY08，JY10改用两核心各自状态门控其需求，最终回流仍依原核心份额分配。周期均为共同收盘21/63均线，近邻5/21与42/126，不能解释成V7多空判断。回流首期上限为总权益2.5点，持续确认每期增加5点，条件撤销每期最多收回5点，原预留或空间消失优先重算。旧仓未退不解锁，资金仅记一次。两段各自核算，保留连续持仓。',
     scope2='按J01主线和JV04配额重放。主线双成本，正常全族、五主案延迟与第三仓半量、阻塞；附加双核心压力。净收益按原复合，日历回撤；同预留现金重放，等平均名义按净收益线性缩放作诊断。原13阶段集中度、逐年、PBO六八、DSR、126和252非重叠首尾，独立前瞻为零。',
     cycle='五责分列。水看被动预留和旧仓，木看修复期新增名义与净增，火看扩张期净增与上涨捕获，土看水下负担、回撤频率与恢复，金看尾损与新仓先成压力。对比各核心自有周期、相对过去63期波动尺度的已实现推进势能。按三仓归因，水转木、木转火是待检验的链条。')
    p['scoring']='双成本较低Calmar。先看生存约束，再看两段对同底座收益、风险与时序；跨底座、成本、周期不一致或事件集中则否决。不因单维度改进晋升。'
    return p
@lru_cache(None)
def phases():
    return dict(np.load(study/'clock.npz'))
def makeguard(s,mode,records):
    m=phases();name,_,b=mode.partition('-');band=b or '21'
    level=0.;last=False
    def receipt(i,carry,common,par,late,p,eq):
        nonlocal level,last
        at=max(0,i-int(late));share=np.array(par['shares'][at]);assert abs(share.sum()-1)<1.e-7
        g=np.array([abs(common[:4]).sum(),abs(common[4:]).sum()])
        demand=np.minimum(share,g)
        mask=np.array([m[x+band][at]<2 for x in ['crypto','semi']])
        target=0.
        if name=='JY07':target=p
        elif name=='JY08':target=p*demand.sum()
        elif name=='JY09':target=p*demand.sum()*(m['mix'+band][at]<2)
        elif name=='JY10':target=p*(demand@mask)
        level=min(p,max(0.,level+np.clip(target-level,-.05,.05 if last else .025)))
        last=target>1.e-10
        records[i]=np.r_[share,g,demand,p,target,level,abs(carry[:4]).sum()/eq,abs(carry[4:]).sum()/eq]
        return p-level
    src=inspect.getsource(jx.part.bind if s in ['half3','block3']else jx.localguard.bind)
    src=src.replace("rate=par['fin']","rate=0.").replace('        if switch and i in switch:',"        if rows:bank+=rows[-1].get('jy_adjust',0.)\n        if switch and i in switch:")
    assert src.count('        reserve+=passive')==1
    src=src.replace('        reserve+=passive','        passive=receipt(i,carry,common,par,late,passive,eq)\n        reserve+=passive')
    if name=='JY06':
        src=src.replace('cap=min(B*ceiling[i],ceiling_room)','cap=0.').replace('goal=np.asarray(raw,float)','goal=np.zeros(len(raw))')
    env=dict(vars(jx.localguard if s not in ('half3','block3')else jx.part),receipt=receipt,execution_case='half' if s=='half3'else'blocked')
    exec(compile(src,'<JY structure>','exec'),env)
    return SimpleNamespace(bind=env['bind'])
def run6(c,k,s='normal',base='J01'):
    a=np.zeros((1300,11));g=makeguard(s,k,a)
    source=inspect.getsource(d.du.budget_bind)
    before="assert (row['reserve']<=1.e-10)==free"
    assert source.count(before)==1
    source=source.replace(before,"assert not free or row['reserve']<=1.e-10")
    env=dict(vars(d.du));exec(compile(source,'<JY reserve>','exec'),env)
    mod=SimpleNamespace(**(vars(d.du)|dict(budget_bind=env['budget_bind'])))
    engine=SimpleNamespace(**(vars(d)|dict(du=mod)))
    x=d.locally(prior.replay,d=engine,guard=lambda _:g)(c,base,s)
    t=x['trace'];floor=np.maximum(t[:,1],np.minimum(t[:,2],t[:,3]))
    np.testing.assert_allclose(t[:,0],floor+a[:,6]-a[:,8],atol=1.e-8)
    assert (a[:,8]<=a[:,6]+1.e-10).all() and (t[:,0]>=t[:,1]-1.e-10).all()
    if k=='JY06':assert abs(x['book'][:,4:6]).max()<1.e-8
    if k=='J01'and s=='normal':
        b=loadp(c,base)
        for n in ['book','nav','trace','cal']:np.testing.assert_allclose(x[n],b[n],atol=1.e-7)
    return dict(x,capital=a)
def run():
    G.mkdir(exist_ok=True);freeze(G,spec6());print('sealed',flush=True);init();tab=[]
    for base in ['J01','JV04']:
        for k,c in product(allplans if base=='J01'else mainkeys,cost):
            x=run6(c,k,base=base);f=f'{base}-{k}-{c}.npz'
            store(G/f,**x);tab.append(dict(base=base,key=k,cost=c,file=f))
            print(base,k,c,flush=True)
    rowsave(G,'index.csv',tab);finish(G,dict(paths=len(tab),orders=False,forward=0));print(verified(G))
if __name__=='__main__':run()
