"""SV33–35. Signal reduction only. All treatments use the same SV31-three layout."""
from pathlib import Path
import sys
H33=Path(__file__).resolve().parent
P31=H33.with_name('z8-sv31-20261227')
sys.path.insert(0,str(P31))
from replay31 import *
import replay31 as old
import core33,seal_sv
from tools.soxs_template import breadth_controls,ml_policy,market_controls,weather_long_audit
from tools.market.jm8_v11 import write_frozen
root33=R/'z8-sv33_20261228'
failed=root33/'inside';failed2=root33/'inside-r2';inside=root33/'inside-r3';portfolio=root33/'portfolio'
ref=old.names[O];earth=old.names[B];v7=old.names[V]
def name(n):return version(34,n)
E=version(33,'compact')
K=name('gainOnly');A=name('noML');L=version(35,'joint');T=version(35,'price')
near=[name('floor'+n)for n in ('02','04','07','13')]
flags0=['noTop','noShallow','noAbove20','noWeak','noSlope','noAge','noSahm','noBubble','noRegimeRestore','immediate','gainOnly','noML','noExtend','noLow','noMetalMA']
rules={ref:[],K:['gainOnly'],A:['noML'],L:['gainOnly','noAge','noSahm'],T:['noML','noAge','noSahm'],
       E:[],**{name(k):[k] for k in flags0},**{k:[k.split('-')[1].split('@')[0]]for k in near},
       version(35,'clean'):['noSahm','noRegimeRestore'],version(35,'trend'):['noAge','noShallow','noWeak'],
       version(35,'lite'):['noSahm','noRegimeRestore','noAge','gainOnly','noMetalMA','noExtend']}
keys=[k for k in rules if k!=E]
poolkeys=[ref,K,A,*near]
controls=[ref,earth,v7]
scenes=['delay','partial','stale','half','feedLag','early','SOXX','SMH']
def protocol():
    assert digest(failed/'protocol.json')==load(failed/'failed_run.json')['protocol_sha256']
    assert digest(failed2/'protocol.json')==load(failed2/'failed_run.json')['protocol_sha256']
    p=load(old.run/'protocol.json')
    assert digest(mod.cache/'receipt.json')==p['data_visibility']['cache']
    refs={q.name:hashes(q)for q in (old.run,old.home/'combined')}
    assert refs=={'exact':'6becb17125975519554582cd5fce56952fa214407b254588bda8476cc3e332d9','combined':'26ca0230808c536b1263cd70d123eba3f190d26985362ef82763a8b3e0da9e86'}
    files=[Path(__file__),Path(core33.__file__),H33/'support.py',P31/'core31.py',P31/'replay31.py',P25/'lean.py',P25/'alt28.py',
       Path(eng.v5.limit.short_leg.prior.model.v2.__file__),Path(eng.v5.limit.long_leg.prior.__file__),
       Path(ml_policy.__file__),Path(breadth_controls.__file__),Path(market_controls.__file__),Path(weather_long_audit.__file__)]
    return dict(strategy_id='Z8.SV33-35',strategy_version='0.1.0',baseline=ref,controls=controls,variants=rules,
        parameters=dict(primary=K,secondary=A,family=keys,selection=poolkeys,neighbors=near,events=events,cases=scenes,
          premise='保持SOXX短、SMH短、SMH方向三个独立账户及30/30/40。先做信号语义等价压缩，再逐项去掉技术、宏观、模型与恢复条件并联合检验。减少输入必须在双成本独立仓与三仓保持净终值且最大回撤不加深，浮点容差1e-9。删去历史未触发保护只算观察。',
          support='预先逐日保持原状态只改当前输入。SMH主窗冷却时长单独改目标1日，均线斜率95日，252日浅深判据9日，top 3日，相对弱势130日，泡沫93日，Sahm 0日。全样本Sahm有693日缺值。ML周末增益过门槛20次，加尾损条件后16次，20期保护与再武装后仅5次进入。门槛附近0.07与0.13原始触发17与15次，直接删除尾部作为主版，低门槛及原位邻域均列示，不选最优。',
          design='SV33仅针对已选relative70和cut25路径，保持原供数验证，删无关攻击状态与净值全历史，持有期等待只记0/1/2，风险预测只传触发和复位。SV34各项为消融，SV35为组合。noML不再发新模型干预。immediate只删除相对弱势退出后的附加等待，不提前释放原未成交。所有原硬风险约束和旧仓原则保留。'),
        capital=p['capital'],costs=p['costs'],windows=p['windows'],
        data_visibility=dict(retry=digest(failed2/'protocol.json'),retry_error=digest(failed2/'failed_run.json'),second_repair='改正场景列表引用，按冻结的滚动日期重算训练前缀，所有训练截止早于失败时点，失败不补值。',first=digest(failed/'protocol.json'),error=digest(failed/'failed_run.json'),repair='旧引擎权益断言逐例捕获并保留失败，阈值和交易逻辑不变，不给失败补净值。重选只用每期已完整可见的历史，缺失路径则不宣称完整验收。',parent='f57f3f4a48ce2d6f416d04b5bbbb654a211adbe8',refs=refs,code={q.name:digest(q)for q in files},cache=p['data_visibility']['cache']),
        execution='从2017年起复核等价，除early自2017启用，其余新信号从2021-10-06完成收盘启用。限原日级时钟。delay推迟附加土金调整，feedLag让每个周末仅见前一次周末预测。partial、stale、half同SV31。SOXX和SMH只替换金的观测尺。上游冻结，工具支持缺口不外推，单列无法完整映射者。',
        scoring='SV33对母版复核所有收盘及订单、费用、持仓。SV34-gainOnly为预定主检，另对照去ML和联合版。13段及逐年、前三交叉撤回、631期起扩展/504滚动按双成本低Calmar重选ML子族。PBO6/8块≤20%，DSR≥95%，126/252期≥60%，正段30%/60%，邻域≥70%，双成本净复利、Calmar、等名义、延迟、撤最强与独立前瞻。历史已见，不自动晋升。')

def bind(fn,**kw):return eng.frequency.with_globals(fn,**kw)
def change_short(fn,policy,trace):
    model=fn.__globals__['model']
    def foundation(config,signals,calendar,ends):
        return core33.relative_gate(config,signals,ends,policy)
    def risk(*args):
        return core33.risk_adapter(breadth_controls.controller,*args,policy,trace)
    w=NS(foundation_controller=foundation,ml_controller=risk)
    v2=lean.select(model.v2,weather_policy=w)
    return bind(fn,model=NS(v2=v2,short_replay=model.short_replay))
def compile_engine():
    src=inspect.getsource(old.simple)
    assert "short=short_run(b,c,exchange)"in src
    src=src.replace("short=short_run(b,c,exchange)","short=change_short(short_run,shared['mode'],shared['trace'])(b,c,exchange)")
    src=src.replace("{'weekly_sleeve':sleeve,'champion':","{'weekly_sleeve':sleeve,'decisions':shared['decision'],'champion':")
    env=dict(old.simple.__globals__,change_short=change_short)
    exec(compile(src,'<SV33 fixed accounts>','exec'),env)
    return env['simple']
def boot():
    global shared,execute,compiled,cache
    parent.initialize();cache={}
    execute=compile_engine()
    b=a.bundle
    shared=dict(overlays=old.overlays(b),exchange=eng.v6.tail.build_replay(b['v6_estimates'],eng.v6.POLICY,b['v6_calendar']).__globals__['ContinuousQuoteExchange'])
    signals={d:b['signals'][d]for d in b['sample']}
    targets=eng.v5.limit.long_leg.prior.decisions('SMH',signals)
    assert core33.decisions('SMH',signals,lambda d:())==targets
    flags=[k for k in flags0 if k in ('noTop','noShallow','noAbove20','noWeak','noSlope','noAge','noSahm','noBubble')]
    compiled=(signals,targets,flags)
    for d,v in b['forecasts'].items():
        for n in ('gate_gain','cut_gain','tail_loss'):assert not isinstance(v[n],bool)and math.isfinite(v[n])
        assert v.get('fit_before',d)<=d and (v.get('threshold')is None or v['threshold']>=0 and math.isfinite(v['threshold']))
    assert ml_policy.RISK_FLOOR==.10
def actions(sample,layout):
    orders=sample[3];result=[]
    for q in orders:
        result.append([q['signal_date'],q['date'],q['leg'],q['gauge'],q['asset'],q['reason'],
            q['quantity'] if q['leg']=='short'else q['signed_quantity'],q['filled_quantity'],q['fee'],q['status']])
    return result
def submit(job):
    c,k,t,custom=job
    plan=custom or {}
    start='2017-01-03' if t=='early'else main_day
    def mode(d):return rules[plan.get(d,k)] if d>=start else ()
    b=a.bundle
    if t=='feedLag':
        delayed={};last=None
        for d in [x['date']for x in b['bars']]:
            if d not in b['ends']:continue
            row=b['forecasts'].get(d)
            if last is not None:delayed[d]=last
            if row is not None:last=row
        b=dict(b,forecasts=delayed)
    signals,targets,fields=compiled
    desired=core33.decisions('SMH',signals,mode)if any(f in rules[k]for f in fields)else targets
    if t=='training':
        span=a.history[:-40]
        b=dict(b,bars=[x for x in b['bars'] if x['date']<=span[-1]],sample=span,end=span[-1],v6_next_session=a.history[-40])
        desired={d:desired[d]for d in span}
    trace=[]
    def policy(cost,orig,case):
        obj=old.policy(cost,orig,case)
        if 'noMetalMA'in rules[k]:
            raw=obj.short
            fast=h.clone(Lean.short,rules={**h.rules,O:lean.spec(lg='SMH',metal='fast')})
            def short(g,d,*args,**kw):
                return fast(obj,g,d,*args,**kw) if 'noMetalMA'in mode(d)else raw(g,d,*args,**kw)
            obj.short=short
        return obj
    config=dict(shared,mode=mode,trace=trace,decision=lambda symbol,sigs:desired)
    if 'noExtend' in rules[k]or 'noLow'in rules[k]:
        cut,loans=shared['overlays']
        shorter={}
        if 'noExtend'in rules[k]:
            v=eng.original
            alt=bind(old.overlays,eng=lean.select(eng,original=lean.select(v,EXIT_RULE=v.study.Exit(5,None,0.))))
            shorter=alt(b)[1]
        config['overlays']=(cut,{d:n for d,n in loans.items() if 'noLow'not in mode(d) and ('noExtend'not in mode(d)or d in shorter)})
    case=t if t in ('half','delay','partial','stale','SMH','SOXX')else 'normal'
    sample,layout=bind(execute,a=NS(bundle=b),policy=policy)(c,O,case,config,None)
    if t=='training':return np.array([q['nav']for q in sample[0]['ledger']])[-1261:]
    result=old.extract(sample,layout)
    result['balances']=np.array([[sample[2][d][key][j]for j in range(3)for key in ('units','reserves')]for d in a.history])
    result['log']=json.dumps(trace,default=float)
    if t=='normal':
        result['orders']=json.dumps(actions(sample,layout),default=float)
        result['goals']=json.dumps([d for d in desired if desired[d]!=targets[d]])
        if k==E:
            prior,pl=old.simple(c,O,'normal',shared,None)
            for n in [0,1,2,3,4]:
                assert old.hashobj(sample[n])==old.hashobj(prior[n]),n
            result['identity']=json.dumps([old.hashobj(sample[n])for n in range(5)])
    return result
def safe(job):
    try:return submit(job)
    except AssertionError as error:
        trace=error.__traceback__
        info={}
        while trace is not None:
            loc=trace.tb_frame.f_locals
            if 'low' in loc and 'shares'in loc and 'day'in loc:
                info={k:loc.get(k)for k in ('gauge','day','nav','before_open','low','shares','close','opening')}
            trace=trace.tb_next
        if 'LIMIT_SHORT_' not in str(error) or not info:raise
        return dict(failure=str(error),**info)
def runinside():
    root33.mkdir(exist_ok=True)
    freeze(inside,protocol())
    print('frozen',digest(inside/'protocol.json'),flush=True)
    losses=[];data={};meta=[];folds=[];arr={}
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
            if k in (v7,earth,ref):add((c,k,t,None),q,'SV31')
    ds=arr['dates'][-1301:].tolist();assert ds[0]==main_day
    def batch(jobs):
        for z,job in zip(pool.map(safe,jobs),jobs):
            c,k,t,_=job
            if 'failure'in z:
                assert k!=E
                losses.append(dict(cost=c,key=k,case=t,**z))
                print('FAILED',losses[-1],flush=True)
                continue
            if k==E:
                for n in saved[c,ref,t]:np.testing.assert_allclose(z[n],saved[c,ref,t][n],atol=1e-11,rtol=1e-10)
            if (c,k,t)in saved:
                for n in saved[c,k,t]:np.testing.assert_allclose(z[n],saved[c,k,t][n],atol=1e-11,rtol=1e-10)
            add(job,z)
    with ProcessPoolExecutor(int(os.environ.get('SV33_WORKERS','3')),initializer=boot)as pool:
        batch([(c,k,t,None)for t in old.scenarios for k in (E,) for c in costs])
        batch([(c,k,'normal',None)for k in keys[1:]for c in costs])
        further=[(c,k,t,None)for k in (K,A,L,T)for t in scenes for c in costs]
        for c in costs:
            for t in ('early','feedLag'):
                further.append((c,ref,t,None))
        def nav(c,k):return data[c,k,'normal']['x'][-1301:,0]
        for c in costs:
            if any((cc,K,'normal')not in data for cc in costs):continue
            for i,(l,h0)in enumerate(events):further.append((c,K,'omit'+str(i),dict.fromkeys(ds[l:h0],ref)))
            for y in sorted({d[:4]for d in ds[:-1]}):further.append((c,K,'year'+y,dict.fromkeys([d for d in ds[:-1]if d[:4]==y],ref)))
            for cc in costs:
                v=np.log(nav(cc,K)/nav(cc,ref));inc=[v[j]-v[i]for i,j in events]
                best=sorted([i for i,u in enumerate(inc)if u>1.e-10],key=lambda i:-inc[i])[:3]
                further.append((c,K,'remove3_'+cc,dict.fromkeys([day for i in best for day in ds[events[i][0]:events[i][1]]],ref)))
        train={}
        jobs=[(cc,k,'training',None)for cc in costs for k in poolkeys if (cc,k,'normal')not in data or k==K]
        for job,z in zip(jobs,pool.map(submit,jobs)):
            cc,k,_,_=job
            assert len(z)==1261
            if (cc,k,'normal')in data:np.testing.assert_allclose(z,nav(cc,k)[:1261],rtol=1e-10)
            train[cc,k]=z;arr['train_'+cc+'_'+k]=z
        def history_only(c,k):return train[c,k] if (c,k)in train else nav(c,k)
        for size in (0,504):
            plan=dict.fromkeys(ds[:631],ref)
            for i in range(631,len(ds)-1,126):
                stop=min(i+126,len(ds)-1);l=max(126,i-1-size)if size else 126
                scores={k:min(gate.engine.nav_stats(history_only(c,k)[l:i],ds[l:i])['calmar']for c in costs)for k in poolkeys}
                k=max(scores,key=scores.get);plan.update(dict.fromkeys(ds[i:stop],k))
                folds.append(dict(size=size,train_start=ds[l],train_end=ds[i-1],start=ds[i],end=ds[stop],key=k,score=scores[k]))
            for c in costs:further.append((c,K,'walk'+str(size),plan))
        batch(further)
    write_frozen(inside/'rejected.json',losses)
    for q in meta:
        for n,z in data[q['cost'],q['key'],q['case']].items():arr[str(q['i'])+'_'+n]=z
    npstore(inside,'paths',**arr);write_frozen(inside/'index.json',meta);save(inside,'folds',folds) if folds else None
    print('done',len(meta))
if __name__=='__main__':
    try:runinside()
    except Exception as exc:
        if (inside/'protocol.json').exists()and not(inside/'failed_run.json').exists():
            write_frozen(inside/'failed_run.json',dict(protocol_sha256=digest(inside/'protocol.json'),error=str(exc)[:300]))
        raise
