"""New, isolated allocation study for J01. Reuse the immutable parent clock and ledger."""
from .z8_jmix_run import *
from . import z8_jmix as parent,z8_jmix_run as original_run,z8_jmix_audit as original_audit
from .z8_jmix_audit import verified,cat
import os
home=parent.root
root=home.with_name('z8-jrob07-11_20261225')
audit=root.with_name('z8-jrob07-11-audit_20261225')
testdir=root.with_name('z8-jrob07-11-check_20261225')
refs=[style,j1]
settings={}
for n,way,lock in [(7,'equal',False),(8,'blend',False),(9,'continuous',False),(10,'vote',True),(11,'equal',True)]:
    for high in (12,15,18):
        key=f'Z8.J{n:02d}-{way}{"-guard" if lock else ""}-{high}@0.1.0'
        settings[key]=dict(mode=way,cap=high,inventory=lock,n=n)
primary=[k for k,p in settings.items()if p['cap']==15]
family=list(settings)
neighbors={k:[v for v in family if v!=k and settings[v]['n']==settings[k]['n']] for k in primary}
probe=refs+primary
controls=[base,*refs]
spec={k:parent.spec[k]for k in controls}|{k:('dyn25',p['cap'])for k,p in settings.items()}
cfg={k:dict(du.cfg[vote],cap=cap/100.)for k,(_,cap)in spec.items()}
def split(rule,ratios,carry,target,eq):
    frac=np.mean((ratios>.5)+.5*(ratios==.5))
    pars=settings.get(rule,{})
    mode=pars.get('mode','vote')
    if mode=='equal':frac=.5
    if mode=='blend':frac=.5*frac+.25
    if mode=='continuous':frac=ratios.mean()
    # No same-side successor on that leg. Absolute inventory cannot be netted away.
    unclosed=np.sum(np.where(carry*target<=0,abs(carry),0.))/eq
    multiplier=.05/(.05+unclosed) if pars.get('inventory') else 1.
    return cfg[rule]['cap']*np.array([frac,1.-frac])*multiplier
@lru_cache(None)
def factory():
    body=inspect.getsource(du.budget_bind)
    a=body.index("                if p['vote']")
    b=body.index("        if j in cfg or j in",a)
    body=body[:a]+"""                inc=split(j,r,carry,common,total)
"""+body[b:]
    body=body.replace('        values=cb(i,total,carry,prev_core,common)','''        overlap0=float(sum(np.where(carry*common<=0,abs(carry),0.))/total)
        values=cb(i,total,carry,prev_core,common)''').replace('row.update(clear=', 'row.update(unclosed=overlap0,clear=')
    env=dict(vars(du),cfg=cfg,split=split)
    exec(compile(body,'<J07-J11 research only>','exec'),env)
    proxy=SimpleNamespace(**(vars(du)|dict(budget_bind=env['budget_bind'])))
    bind=locally(parent.setup,cfg=cfg)
    return locally(parent.engine,du=proxy,cfg=cfg,spec=spec,setup=bind)
def engine(*a,**kw):return factory()(*a,**kw)
def prepare():
    du.prepare()
    with np.load(home/'paths.npz') as z:assert z['dates'].tolist()==du.dates
    for c in cost:
        with np.load(home/f'{c}_targets.npz')as z:
            du.control[c]=dict(zip(z['keys'].tolist(),z['targets']))
            np.testing.assert_array_equal(du.clock[c][0],du.control[c]['plain'])
    return {k:getattr(du,k)for k in ('dates','ds','ctx','clock','turn7','books','riskbook','volumes','control')}
def reference(k,c,scenario='normal'):
    idx=next(i for i,q in enumerate(data(home,'metrics'))if(q['key'],q['cost'],q['scenario'])==(k,c,scenario))
    with np.load(home/'paths.npz')as z:return z['nav'][idx],z['cal'][idx]
def sample():
    state=prepare();boot(state)
    out=[]
    for c in cost:
        y=engine(c,j1)
        np.testing.assert_array_equal(y.nav,reference(j1,c)[0])
        for label,val in [('old',[r['unclosed']for r in y.trace]),('vote',[r['requestC']-r['requestV']for r in y.trace])]:
            for side in (True,False):
                idx=np.array([i for i,r in enumerate(y.trace)if r['clear']and (val[i]>0)==side],int)
                out.append(dict(cost=c,kind=label,positive=side,days=len(idx),episodes=int(sum(np.diff(np.r_[-3,idx])>1)),years=dict(Counter(du.dates[i][:4] for i in idx))))
    return out
def protocol(support):
    p=read_json(home/'protocol.json')
    parents={a.name:verified(a) for a in (home,original_audit.audit,original_audit.testdir,original_audit.history.out,du.root,st.out)}
    for f,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    p.update(strategy_id='Z8.J07-J11',baseline=style,controls=controls,variants=settings,
        data_visibility=dict(parent=parents,script=digest(Path(__file__)),engine=digest(Path(du.settled.__file__)),guard=digest(Path(du.guard.__file__))),
        scoring='固定检验五主规格，不事后改参数。先看同步冲击、旧仓滞留回撤与深回撤次数，再看对355的126期胜率和13段集中度。对355、J01分别审计，按主压较低共同Calmar选，年化提高20点且自然日回撤不升或年化不降且回撤减5点为原门槛。邻域、延迟、等敞口、按时间扩展及504期滚动每126期选型并隔一决策、交叉撤回最佳和前三段、逐年、5组换篮子、同预留现金、94期原生重开、累计族6/8块PBO和DSR。追加诊断不替代独立前瞻。')
    p['parameters']=dict(support=support,prior_support=p['parameters']['existing_support'],primary=primary,neighbors=neighbors,events=groups(),scenarios=conditions,
       hypothesis='硬排名可能放大微弱波动差异，把增强集中到少数加密上涨阶段。固定平分、半收缩或平滑份额应减少集中；代价可能是高波动仓增加。旧仓换向而未退出时暂缓增强可能控制极端回撤，但若压制正常换仓、等敞口收益下降或双成本窗口失效，否决替换。只使用第三仓351投票与加密355中心25日，不使用同号加密351。',
       logic='J07等分；J08原351与等分各半；J09按63/126/252日逆波动的连续份额平均；J10在J01、J11在J07上加旧仓限制。每腿收盘库存与当前目标异号或目标为零时，取其绝对名义占权益之和U；当期申请乘5%/(5%+U)，5%沿用每轮新增名义限额。无仓不转投，仍受每日升5降10、总倍率15点、单轮新增名义5点、旧仓占用与分档压力保护。12/18仅敏感性。所有主规格无额外本金。')
    return p
def job(t):
    c,k,s=t
    row,paths,trace=locally(original_run.worker,engine=engine,probe=probe,controls=[],reference=reference)(t)
    if k in controls:
        nav,cal=reference(k,c,s)
        np.testing.assert_array_equal(paths[0],nav)
        np.testing.assert_array_equal(paths[1],cal)
    if trace:
        assert all(max(o['cratio']+o['vratio']-2.,0.)<=cfg[k]['cap']+1.e-8 for o in trace)
        assert all(o['reserve']<=1.e-10 or o['requestC']+o['requestV']<1.e-10 for o in trace)
    return row,paths,trace
def run():
    root.mkdir(exist_ok=True)
    support=sample();print(support,flush=True)
    with du.u.r.catalog_lock(root):
        freeze(root,protocol(support))
        state=prepare()
        tasks=[(c,k,t)for k in spec for t in (conditions if k in probe else ['normal'])for c in cost]
        rr=[]
        with ProcessPoolExecutor(5,initializer=boot,initargs=(state,))as pool:
            for i,v in enumerate(pool.map(job,tasks)):
                rr.append(v)
                if i%10==0:print(i,len(tasks),v[0]['key'],flush=True)
        rowsave(root,'metrics.csv',[r[0]for r in rr])
        rowsave(root,'ledger.csv',[q for r in rr for q in r[2]])
        store(root/'paths.npz',dates=du.dates,**{n:np.stack([q[1][i]for q in rr])for i,n in enumerate(['nav','cal','gross','legs','reserve','exp','turn'])})
        finish(root,dict(controls=controls,paths=len(rr),forward=0));print(verified(root))
if __name__=='__main__':run()
