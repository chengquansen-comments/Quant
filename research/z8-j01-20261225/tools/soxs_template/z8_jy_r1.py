"""JY01-05 frozen combinations. Research only."""
from .z8_wx38_challenge import *
from . import z8_jx41_fixed as jx
from .z8_wx42_validate import contrib
import time
P=dest('jy01-05-r1');T=dest('jy-stress');U=dest('jy-proof');V=dest('jy-review')
H,K=[jx.near[jx.main[i]][1]for i in [2,4]]
roots={'J01':('J',None),'JV04':('V',None),'VE':('VE',None),'WF':('W',None),'WFE':('WD',None),'X38':('J',H),'X40':('J',K)}
pairs0={'JY01':('JV04','X38'),'JY02':('JV04','X40'),'JY03':('VE','X40'),'JY04':('WF','X40'),'JY05':('WFE','X40')}
focal=['JY02','JY03']
sets=roots|{k:(roots[a][0],roots[b][1])for k,(a,b)in pairs0.items()}
ids=dict(J01=j1,JV04=old.V,VE=old.trials['VE'],WF=active.trials['WF'],WFE=active.trials['WFE'],X38=H,X40=K)|{k:'Z8.'+k+'@0.1.0'for k in pairs0}
modes=['normal','delay','half3','block3','half','stuck']
focusKeys=['J01','JV04','VE','X40',*focal]
def rootproto():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    assert jx.m.groups()==old.blocks
    return dict(strategy_id='Z8.JY01-05',strategy_version='0.1.1',baseline=j1,capital=size,costs=d.du.u.COST,controls=list(roots),variants=ids,
      windows=['2021-10-06','2025-09-05','2026-12-10'],execution='纽约共同日线和已完成UTC20日线。加密北京时间08时345报价，WF与WFE用换仓卖单D25。分钟只估成交。V7日损益与目标代理，第三仓195次开代理，旧仓未退不复用。主压10/30基点及资金费，固定75000U执行、权益指数复合。无委托。',
      data_visibility=dict(seals={s.name:verified(s)for s in [A,old.P,jx.out,jx.family.out,jx.cy.out,jx.cy.wx,jx.panel.out,study]},code={Path(s.__file__).name:digest(Path(s.__file__))for s in [d,old,active,quote,jx,jx.family,jx.localguard,jx.part,d.prior44,d.du,d.simulator30,rb]},script=digest(Path(__file__))),
      parameters=dict(pairs=pairs0,blocks=old.blocks,cases=modes,
        plan='先双成本逐日复现七条基线和独立模块。JY01为JV04与JX38慢回收，02到05分别是JV04、WX24-VE、WX38-WF、WX38-WFE与JX40慢联合。VE是V7新高利润保护，WFE含JD03。沿用JX慢42/126双核和资产状态、原盈利仓与修复回收、已实现利润正额一半约束、旧仓首步2.5点。只复用冻结规则不优化。预期释放预留提高核心可用份额，若削弱第三仓或重复释放抵消净增则不成立。',
        account='V7缩放费按最终倍率结算一次，修正同步传入下一期利润约束。按固定资金净现金与净对数交互分别核对。现金对照保持每条路径的预留和两核心决策，第三仓用现金代替，保留V7调拨费。全期、无HYPE和有HYPE分段。',
        robust='联合族12路径加重点两项各4邻域。正常及延迟全员，半量第三仓、旧仓阻塞、加密半量和换仓阻塞重点六条；JY02/03各自慢窗34/50和已实现利润约束0.25/0.75；不择优。原13段、年度、首尾126和252、PBO6/8、DSR、滚动扩窗、等平均名义调整。重点以原13段中相对核心两成本较低对数增量最大1/3段及2024-05-20起那一段撤回第三仓重放。已见历史，禁止晋升。'),
      scoring='双成本较低Calmar，收益回撤分别对正式和两个单项。协同为四格对数差，双成本前后均正且去最佳后保持才支持稳定协同。净增量、深回撤、上行捕获、等敞口、延迟与抗过拟合按原门槛。')
def init():
    d.boot(d.state());x=jx.family.inputs()
    assert list(x.dates)==d.du.dates
    for c in cost:
        for j,n in enumerate(jx.names[6:],6):
            t=d.du.ctx[c,'funded'];t.cl[n]=np.nan_to_num(x.px[:,j],nan=1.);t.op[n]=np.nan_to_num(x.op[:,j],nan=1.)
@lru_cache(None)
def guard(case):
    module=jx.part if case in ('half3','block3')else jx.localguard
    src=inspect.getsource(module.bind)
    src=src.replace("rate=par['fin']","rate=0.")
    src=src.replace('        if switch and i in switch:',"        if rows:bank+=rows[-1].get('jy_adjust',0.)\n        if switch and i in switch:")
    env=dict(vars(module),execution_case='half'if case=='half3'else 'blocked')
    exec(compile(src,'<JY third ledger>','exec'),env)
    return SimpleNamespace(bind=env['bind'])
def binder():
    src=d.prior44.bind_engine()
    needle="            net+=total*(row['resize']-turn)*ctx.fee"
    assert src.count(needle)==1
    return src.replace(needle,"            row['jy_adjust']=total*(row['resize']-turn)*ctx.fee\n"+needle)
fields='reserve prior budget goal actual_usd returning bank profit extra cratio vratio resize fee third turn confirmed room'.split()
def replay(c,k,s='normal',omit=(),params=None,route=None):
    core,third=sets[k]
    bank=old.arrays(c)
    def get(a):return bank[{'W':'V','WD':'VD'}.get(a,a)]
    src=get(core)
    if route is not None:
        src={n:np.asarray([get(sets[r][0])[n][i]for i,r in enumerate(route[:len(q)])])for n,q in src.items()}
    def recipe(name):
        if params is None or name!=K:return jx.family.Recipe(s,None,name)
        class Adj(jx.family.Recipe):
            __init__=d.locally(jx.family.Recipe.__init__,spec=jx.family.spec|{name:jx.family.spec[name]|params})
        return Adj(s,None,name)
    names=jx.names
    activeKeys=[(sets[route[i]][1]if route is not None else third)or jx.original for i in range(1301)]
    for l,h in omit:activeKeys[l:h]=[jx.original]*(h-l)
    recipes={n:recipe(n)for n in sorted(set(activeKeys))}
    plans={n:jx.family.Switch(n,list(recipes),recipes)for n in recipes}if len(recipes)>1 else recipes
    alt=(names,[('JX',plans[n])for n in activeKeys],[1.]*1301,'lgs',[(1.,)*len(names)]*1301,True,.5)
    def move(i,j,limit,opening,tick,first,flat,rotate):
        w=sets[route[i]][0]if route is not None else core
        return quote.shift(limit,opening,tick,25)if rotate and w.startswith('W')else limit
    def sim(amt,fix):return d.locally(quote.custom(amt,fix),wxquote=move)
    engine=SimpleNamespace(**(vars(d.simulator30)|dict(simulator=sim)))if core.startswith('W')or route is not None else d.simulator30
    proxy=SimpleNamespace(**(vars(d.du)|dict(budget_bind=d.locally(d.du.budget_bind,guard=guard(s)))))
    fn=d.locally(d.engine,du=proxy,arrays=lambda _: {n:v[None]for n,v in src.items()},allkeys=[j1],attr=[],prior44=SimpleNamespace(bind_engine=binder),simulator30=engine)
    y=fn(c,j1,'normal'if s in ['half3','block3']else s,alt=alt)
    z=quote.observe(y,c);tr=y.trace
    assert len(tr)==1300 and all(t['prior']<=t['reserve']+1e-9 and t['goal']<=t['ceiling_trade']+1.e-9 and t['slots']<=3 for t in tr)
    b=np.array([[t[n]for n in fields]for t in tr])
    np.testing.assert_allclose((b[:,6]+b[:,7])*size,np.r_[0,b[:-1,13].cumsum()],atol=1.e-5)
    np.testing.assert_allclose(b[:,0]*size,z['book'][:,4],atol=1e-6)
    return {q:z[q]for q in ['nav','cal','book','order','flow','inv']}|dict(trace=b,peak=quote.flowdetail(y)[1],state=np.array([[t['core'],t['asset'],t['winner']]for t in tr],dtype='U32'))
def ref(c,k):
    if k in ['X38','X40']:
        i=next(i for i,r in enumerate(data(jx.out,'metrics'))if r['key']==ids[k] and r['scenario']=='normal'and r['cost']==c)
        with np.load(jx.out/'paths.npz')as f:return {q:f[q][i]for q in ['nav','cal','book']}
    if k=='VE':return dict(np.load(old.P/f'{c}-normal-VE.npz'))
    return read(c,dict(J01=0,JV04=4,WF=5,WFE=21)[k])
def run():
    P.mkdir(exist_ok=True);freeze(P,rootproto());print('sealed',flush=True);init()
    tab=[]
    for k,c in product(sets,cost):
        x=replay(c,k);gap=''
        if k in roots:
            b=ref(c,k);gap=np.max(np.abs(x['nav']/b['nav']-1))
            for n in ['nav','cal','book']:np.testing.assert_allclose(x[n],b[n],rtol=1.e-9,atol=1.e-6)
        name=c+'-'+k+'.npz';store(P/name,**x)
        tab.append(dict(key=k,cost=c,file=name,sha=digest(P/name),error=gap));print(k,c,gap,flush=True)
    rowsave(P,'index.csv',tab);finish(P,dict(paths=len(tab),forward=0,orders=False));print(verified(P))
if __name__=='__main__':run()
