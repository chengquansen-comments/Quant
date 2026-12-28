"""JLS. Retain JLR96 direction and jointly constrain third-sleeve usage and repeat losses."""
from .z8_jlr_audit import *
from . import z8_jlr_audit as priorlab
parent='JLR96'
bench=[base,anchor,parent]
def place(t):return R/('z8-jls-'+t+'_20261228')
stage0=place('inputs')
def spec0(pool=.60,brake=0.,side='V',start=.05,width=.10,vote=False,kind='boost',age=12,shield=True):
    return dict(pool=pool,brake=brake,side=side,start=start,width=width,vote=vote,kind=kind,age=age,shield=shield)
items={
 'JLS00':spec0(1.,vote=True),
 'JLS01':spec0(vote=True),'JLS02':spec0(.55,vote=True),'JLS03':spec0(.65,vote=True),
 'JLS04':spec0(1.,vote=True,kind='park'),'JLS05':spec0(),
 'JLS06':spec0(brake=.25),'JLS07':spec0(brake=.25,side='CV'),
 'JLS08':spec0(brake=.125),'JLS09':spec0(brake=.375),
 'JLS10':spec0(.55,.25),'JLS11':spec0(.65,.25),
 'JLS12':spec0(brake=.25,start=.10),'JLS13':spec0(brake=.25,width=.15),
 'JLS14':spec0(brake=.25,shield=False),'JLS15':spec0(1.,.25),
 'JLS16':spec0(brake=.25,side='C'),'JLS17':spec0(1.),
 'JLS18':spec0(brake=.25,age=10),'JLS19':spec0(brake=.25,age=14)}
neigh={'JLS06':['JLS'+str(n).zfill(2)for n in (8,9,10,11,12,13,18,19)],'JLS01':['JLS02','JLS03']}
def cfg(a):return change(netset[parent],vote=a['vote'],age=a['age'],t=a['kind'])
def units0(a):
    z=complexity(cfg(a));b=int(a['brake']>0)
    g=z['groups']+b;s=z['signals']+b*(1+int(a['shield']and 'V'in a['side']))+int(a['pool']!=1)
    return dict(groups=g,signals=s,inside=int(g<=20 and s<=35))
def seal(f,tag,models,details,links):
    official.identity()
    f.mkdir(exist_ok=True)
    p=read_json(D5/'protocol.json')
    for loc in [engine.L,engine.X,SV/'inside',JM/'02-targets']:
        assert verify(loc)==p['data_visibility']['sources'][str(loc.relative_to(R))]
    p.update(strategy_id='Z8.JLS-'+tag,strategy_version='0.1.0',variants={k:version(k)for k in [*bench,*models]},
       controls={k:version(k)for k in bench},baseline=version(parent),
       parameters=dict(models=models,windows=spans,events=old.blocks,details=details,principles=principles,
       counts={k:units0(a)for k,a in models.items()},clocks=p['parameters']['clocks'],scope=p['parameters']['rules']),
       scoring='双成本较低共同Calmar。先检查生存、占用、深回撤和年化，三基线全列。无独立前瞻不晋级。')
    p['data_visibility'].update(sourcesJLS={j.name:verified(j)for j in links},scriptsJLS={j.name:digest(j)for j in Path(__file__).parent.glob('z8_jls*.py')})
    freeze(f,p);print(f.name,flush=True)
principles=dict(goal='JLR96的第三仓持仓名义与预留本金分别看全窗均值10%至12%，不使用全期均值作当日目标。优先减少超过20%独立水下段次数，日历最大回撤不增加，成本两档全期及前段年化不降，后段单列。四段原DEEP期间V7净现金不减，广义ATTACK另计。不能用别的仓补足。三对照独立判定。',
 thesis='第三仓只接核心释放额度的一部分，避免在余量充足的日子持续重仓。预留和下单用同一上限，先处理旧义务。用账户已实现的复合曲线回撤限制普通V7风险，另测是否也约束加密。原DEEP方向不变，检验整理期反复亏损和强反弹冲突。若缩量后核心恶化，优势集中，或丢掉反弹则反证。',
 rule='先把第三仓新增可用上限乘pool，再按原2.5和5点节奏，旧仓未卖不释放。boost原1.5，park为1。无投票时原增强平分。回撤取上期结算后共同收盘净值相对历史峰值，目标折扣=brake×clip((回撤-start)/width,0,1)。状态改变首步6.25点，同方向续步12.5点，恢复同节奏。和仓龄折扣取严，不连乘。V作用全V7，C全加密。shield消除DEEP时的额外V约束，仍分步解锁。硬性压力规则始终优先，额外折扣不释放旧风险。沿用JLR96时钟、费用、第三仓次开、逐日结算及周末估值，固定75000 U主压，原生94期另起。',
 family='JLS00须逐项复现原版。01只缩额度，06主方案，07双核，05关闭折扣，14关闭DEEP豁免，15只约束，16只加密，17只平分。主邻域及01窄邻域另列。盲区包括同上游历史、代理合约、评估过的结构及滞后风险。全部已见历史。',
 robustness='不减z2-robustness@1.0.0。6/8块PBO≤20%，DSR≥95%，126/252正反向Calmar胜率均≥60%，最大正段≤30%，前三≤60%，邻域≥70%，撤最佳、整体延迟一期、等实际敞口均须双成本占优。504期后每126期隔离一期滚动。单移、阻塞、核心和第三仓半量、去油及原生。全族含失败路径和旧版，匹配另列，历史不记前瞻。')
def facts():
    from .z8_jlr_bear import sv,schemes,bearspec,vector,rule
    sv.boot37();schemes.update(bearspec)
    res=sv.bind(vector,direction=rule)(lambda t:dict(mode='guarded'))('SMH',sv.prev.compiled[0],lambda t:{})
    return np.array([res[t][0] for t in d34[:-1]])
def prepare():
    seal(stage0,'inputs',items,dict(neighbors=neigh,step='原母版共同日风险与行业状态支持度。后段样本稀缺不新增行业信号。'),[D5,AU,ZV,G])
    states=facts();store(stage0/'regime.npz',state=states,dates=np.asarray(d34[:-1]))
    rows=[]
    for c in cost:
        x=ledger(c,parent);dd=1-x['nav'][:-1]/np.maximum.accumulate(x['nav'][:-1])
        for ph,l,h in spans:
            for tag,w in [('dd'+str(n),dd>=n/100)for n in [5,10,15,20]]+[('third'+str(n),x['book'][:,5]/size>=n/100)for n in [20,25,30]]+[(s,states==s)for s in ['DEEP','ATTACK']]:
                rows.append(dict(cost=c,phase=ph,signal=tag,**count(w[l:h])))
    rowsave(stage0,'support.csv',rows);finish(stage0,dict(orders=False,forward=0));print(verified(stage0))
def fail(f,e):
    if (f/'protocol.json').exists()and not(f/'results.json').exists():
        writer.write_frozen(f/'failed_run.json',dict(className=type(e).__name__,reason=str(e)[:550],sha=digest(f/'protocol.json')))
if __name__=='__main__':
    try:prepare()
    except Exception as exc:fail(stage0,exc);raise

