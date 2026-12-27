"""Research-only SV32 reductions. Use the SV31 account engine, with the original two sleeves or one shared short state."""
from pathlib import Path
import sys
H32=Path(__file__).resolve().parent
P31=H32.with_name('z8-sv31-20261227')
sys.path.insert(0,str(P31))
from replay31 import *
import replay31 as old
import core32,seal_sv,robust
from tools.market.jm8_v11 import write_frozen
root32=R/'z8-sv32_20261227'
failed=root32/'inside';inside=root32/'inside-r2';portfolio=root32/'portfolio'
ref=old.names[X];three=old.names[O];earth=old.names[B];v7=old.names[V]
def label(n):return version(32,n)
K=label('events');A=label('level');L=label('base');T=label('max');S=label('second');D=label('display')
near=[label('w40'),label('w60')]
rules={ref:('first',1.),K:('events',.50),A:('level',.50),L:('events',.5),T:('max',1.),S:('second',0.),near[0]:('events',.4),near[1]:('events',.6)}
keys=list(rules)
poolkeys=[k for k in keys if k!=L]
controls=[ref,three,earth,v7]
modes=['normal','delay','partial','stale','half','signalLag','early']
def protocol():
    assert digest(failed/'protocol.json')==load(failed/'failed_run.json')['protocol_sha256']
    p=load(old.run/'protocol.json')
    refs={q.name:hashes(q)for q in (old.run,old.home/'combined')}
    assert refs=={'exact':'6becb17125975519554582cd5fce56952fa214407b254588bda8476cc3e332d9','combined':'26ca0230808c536b1263cd70d123eba3f190d26985362ef82763a8b3e0da9e86'}
    sources=[Path(__file__),H32/'support32.py',Path(core32.__file__),P31/'core31.py',P31/'replay31.py',P25/'lean.py',P25/'alt28.py',Path(eng.v5.limit.short_leg.prior.model.v2.__file__)]
    return dict(strategy_id='Z8.SV32',strategy_version='0.1.0',baseline=ref,controls=controls,variants=rules,
        parameters=dict(primary=K,secondary=A,display=D,neighbors=near,events=events,family=keys,selection=poolkeys,scenarios=modes,
           support='主窗两短路径的天气等级在1300个决策日中1220日一致，80日不一致，升级日期不同仅9日。0.25与0.75沿用原值，不优化。等权为主，40/60与60/40扰动。不得把重复日或双成本当独立证据。',
           premise='一份短仓按两尺当日新增防守量的加权平均生成一次意图，减少一套库存、反馈、现金和周末状态。分批防守不重复执行，任一有警报时不新补空。独立方向模块仍由SMH决定。另验只合并同日同向同理由的新短仓记录、保留三个账户的等价方法。',
           definitions='first为原SV31-two；events按各自升档的当日等级加权，level按平均等级升高时采用完整平均值，max按较高等级，second只用SMH。base在events基础上不再执行额外土金修正。display仅为三账户只读合并检阅，分配与成交反馈保留独立。'),
        capital=p['capital'],costs=p['costs'],windows=p['windows'],
        data_visibility=dict(repair='校验前补齐母版balances分账字段，经济规则不变。',attempt=digest(failed/'protocol.json'),error=digest(failed/'failed_run.json'),parent='451059a7a2992ffcfecaaf3904494bb054c99a16',refs=refs,code={q.name:digest(q)for q in sources},cache=p['data_visibility']['cache']),
        execution='从2021-10-06已完成收盘切入两账户既有状态，early另从2017年初启用，日线决策，原窗口撮合。延迟额外修正、首窗部分成交、未成、半量同SV31。signalLag只将合成天气输入延后一日，原硬风控和当日许可不延迟。禁止改变实盘。',
        scoring='主版events相对同结构SV31-two执行13段及逐年、双成本前三撤回、邻域、累计族与本族、631期起扩展/504期滚动较低Calmar重选。PBO≤20%、DSR≥95%、126/252期首尾≥60%、最大正段及前三≤30/60%、邻域≥70%、等名义延迟去最好均须改善。另对三账户SV31-three、SV12及正式版本比较。严格保留要求两成本独立仓和三仓增长倍数不低且最大回撤不加深，容差1e-9。旧三账户展示层核对原成交金额与费用，不推断可合并实单。无前瞻，无自动晋升。')
def bind(fn,**kw):return eng.frequency.with_globals(fn,**kw)
def schedule(bundle,k,t,plan):
    a0,b0=[bundle['schedules'][s][1]for s in ('SOXX','SMH')]
    days=[q['date']for q in bundle['bars']]
    level={};cuts={}
    d0=first if t=='early' else main_day
    if t=='early':d0='2017-01-03'
    for i,d in enumerate(days):
        key=(plan or {}).get(d,k) if d>=d0 else ref
        j=max(i-int(t=='signalLag' and d>=main_day),0)
        u=days[j];p=days[j-1]if j else None
        x,y=core32.weather((a0[u],b0[u]),(a0.get(p,0.),b0.get(p,0.)),*rules[key])
        level[d]=x
        if y:cuts[d]=y
    return level,cuts
def replace_events(fn,events0):
    model=fn.__globals__['model']
    old_fn=model.v2.short_replay
    source=inspect.getsource(old_fn)
    i=source.index('    entries = ');j=source.index('    gated = ',i)
    scope=dict(old_fn.__globals__,precomputed=events0)
    exec(compile(source[:i]+'    entries = precomputed\n'+source[j:],'<SV32 daily events>','exec'),scope)
    m=NS(short_replay=model.short_replay,v2=lean.select(model.v2,short_replay=scope['short_replay']))
    return bind(fn,model=m)
def controller(c,k,t,variant):
    obj=old.policy(c,X,t)
    if variant==L:
        previous=obj.short
        off=Lean(c,V,t,None)
        def short(g,d,*args,**kw):
            return (previous if d<main_day else off.short)(g,d,*args,**kw)
        obj.short=short
    return obj
def compile_replay():
    src=inspect.getsource(old.simple)
    src=src.replace('opts=policy(c,k,t)',"opts=policy(c,k,t,shared['variant'])")
    src=src.replace("short=short_run(b,c,exchange)","short=replace_events(short_run,shared['entries'])(b,c,exchange)")
    src=src.replace("if k==B:\n        long=shared['shadow']","if 'direction' in shared:\n        long=shared['direction']")
    src=src.replace("if k==V and t=='normal':shared['shadow']=long","shared['direction']=long")
    assert 'replace_events' in src and "shared['direction']=long" in src
    env=dict(old.simple.__globals__,replace_events=replace_events,policy=controller)
    exec(compile(src,'<SV32 funded two accounts>','exec'),env)
    return env['simple']
def inputs():
    return dict(overlays=old.overlays(a.bundle),exchange=eng.v6.tail.build_replay(a.bundle['v6_estimates'],eng.v6.POLICY,a.bundle['v6_calendar']).__globals__['ContinuousQuoteExchange'])
def boot():
    global shared,execute
    parent.initialize()
    execute=compile_replay()
    shared={c:inputs()for c in costs}
def display(sample,layout,c,t):
    book,_,market,orders,_,short,_=sample
    ix=a.ids;children=[]
    for i,o in enumerate(orders):
        d=o['date'];j=layout.index((o['leg'],o['gauge']));item=market[d]
        seed=short['seeds'][o['gauge']] if o['leg']=='short'else 1.
        amt=fee=0.
        for u in o['fills']:
            pre=u['phase']=='pre'
            scale=item['prior_units'if pre else 'units'][j]*book['ledger'][max(0,ix[d]-int(pre))]['units']/seed
            amt+=abs(u['signed_quantity']*u['price'])*scale
            fee+=u['fee']*scale
        qty=o['quantity'] if o['leg']=='short' else o['signed_quantity']
        children.append(dict(index=i,signal=o['signal_date'],day=d,first=o.get('first_signal',o['signal_date']),
            leg=o['leg'],asset=o['asset'],gauge=o['gauge'],reason=o['reason'],side='buy'if qty>0 else 'sell',
            status=o['status'],filled=amt,fee=fee))
    lines=core32.groups(children)
    for key in ('filled','fee'):
        assert math.isclose(math.fsum(q[key]for q in lines),math.fsum(q[key]for q in children),rel_tol=1e-13,abs_tol=1e-12)
    return json.dumps(children,default=float)
def submit(job):
    c,k,t,plan=job
    if k==three:
        sample,layout=old.simple(c,O,t,shared[c],None)
    else:
        levels,entries=schedule(a.bundle,k,t,plan)
        table=dict(a.bundle['schedules']);slot=list(table['SOXX']);slot[1]=levels;table['SOXX']=tuple(slot)
        b=dict(a.bundle,schedules=table)
        shared[c]['entries']=entries;shared[c]['variant']=k
        use=bind(execute,a=NS(bundle=b))
        sample,layout=use(c,X,t,shared[c],None)
    result=old.extract(sample,layout)
    market=sample[2]
    result['balances']=np.array([[market[z][key][j]for j in range(len(layout))for key in ('units','reserves')]for z in a.history])
    if k==three:result['children']=display(sample,layout,c,t)
    if t=='normal':
        result['orders']=len(sample[3])
        result['transfers']=len(sample[1]['transfers'])
    return result
def runinside():
    root32.mkdir(exist_ok=True)
    freeze(inside,protocol())
    print('frozen',digest(inside/'protocol.json'),flush=True)
    data={};meta=[];folds=[];arr={}
    def add(job,z,source='new'):
        c,k,t,plan=job
        assert (c,k,t)not in data
        i=len(meta);meta.append(dict(i=i,cost=c,key=k,case=t,schedule=plan or {},source=source))
        data[c,k,t]=z
        if i%10==0:print(i,k,t,flush=True)
    saved={}
    idx=load(old.run/'index.json')
    with np.load(old.run/'paths.npz')as src:
        arr['dates']=src['dates']
        for v in idx:
            c,k,t,i=(v[q]for q in ('cost','key','case','i'))
            q={f:src[str(i)+'_'+f] for f in ['x','exp','levels','flow','balances']}
            saved[c,k,t]=q
            if k in (v7,earth):add((c,k,t,None),q,'SV31')
    ds=arr['dates'][-1301:].tolist();assert ds[0]==main_day
    def batch(jobs):
        for z,job in zip(pool.map(submit,jobs),jobs):
            c,k,t,_=job
            if (c,k,t)in saved:
                for n in saved[c,k,t]:np.testing.assert_allclose(z[n],saved[c,k,t][n],atol=1e-11,rtol=1e-10)
            add(job,z)
    with ProcessPoolExecutor(int(os.environ.get('SV32_WORKERS','3')),initializer=boot)as pool:
        batch([(c,k,t,None)for t in old.scenarios for k in (three,ref) for c in costs])
        batch([(c,k,'normal',None)for k in keys[1:]for c in costs])
        further=[(c,k,t,None)for k in (K,A,L)for t in modes[1:]for c in costs]
        for c in costs:
            for t in ('early','signalLag'):
                further.append((c,ref,t,None))
        def nav(c,k):return data[c,k,'normal']['x'][-1301:,0]
        for c in costs:
            for i,(l,h0)in enumerate(events):further.append((c,K,'omit'+str(i),dict.fromkeys(ds[l:h0],ref)))
            for y in sorted({d[:4]for d in ds[:-1]}):further.append((c,K,'year'+y,dict.fromkeys([d for d in ds[:-1]if d[:4]==y],ref)))
            for cc in costs:
                v=np.log(nav(cc,K)/nav(cc,ref));inc=[v[j]-v[i]for i,j in events]
                best=sorted([i for i,u in enumerate(inc)if u>1.e-10],key=lambda i:-inc[i])[:3]
                further.append((c,K,'remove3_'+cc,dict.fromkeys([day for i in best for day in ds[events[i][0]:events[i][1]]],ref)))
        for size in (0,504):
            plan=dict.fromkeys(ds[:631],ref)
            for i in range(631,len(ds)-1,126):
                stop=min(i+126,len(ds)-1);l=max(126,i-1-size)if size else 126
                scores={k:min(gate.engine.nav_stats(nav(c,k)[l:i],ds[l:i])['calmar']for c in costs)for k in poolkeys}
                k=max(scores,key=scores.get);plan.update(dict.fromkeys(ds[i:stop],k))
                folds.append(dict(size=size,train_start=ds[l],train_end=ds[i-1],start=ds[i],end=ds[stop],key=k,score=scores[k]))
            for c in costs:further.append((c,K,'walk'+str(size),plan))
        batch(further)
    for q in meta:
        for n,z in data[q['cost'],q['key'],q['case']].items():arr[str(q['i'])+'_'+n]=z
    npstore(inside,'paths',**arr);write_frozen(inside/'index.json',meta);save(inside,'folds',folds)
    print('done',len(meta))
if __name__=='__main__':
    try:runinside()
    except Exception as exc:
        if (inside/'protocol.json').exists()and not(inside/'failed_run.json').exists():
            write_frozen(inside/'failed_run.json',dict(protocol_sha256=digest(inside/'protocol.json'),error=str(exc)[:300]))
        raise
