"""Follow-up pressure, region and withdrawal checks for SV34-noShallow. Keep the prior ID."""
import replay33_r3 as base
from replay33_r3 import *
inside=root33/'follow';portfolio=root33/'linked'
K=name('noShallow')
def ver(n):return version(36,n)
A=ver('trim');L=ver('lessMA');T=ver('release')
near=[ver('limit25'),ver('limit35')]
rules={ref:[],K:['noShallow'],A:['noShallow','noRegimeRestore'],
       L:['noShallow','noMetalMA'],T:['noShallow','noSahm','noRegimeRestore'],
       near[0]:['limit25'],near[1]:['limit35']}
keys=list(rules);poolkeys=keys
scenes=base.scenes+['confirm']
def protocol():
    p=load(base.inside/'protocol.json')
    p.update(strategy_id='Z8.SV36',variants=rules)
    p['data_visibility'].update(prior=hashes(base.inside),follow=digest(Path(__file__)))
    p['parameters'].update(primary=K,secondary=A,family=keys,selection=poolkeys,neighbors=near,cases=scenes,
        premise='已见SV34单删252日回撤复核结果，原ID补做反证。252日回撤只作方向深跌分支的附加复核，删除时保留其他日线、外层保护及模型。原门槛0.30，在25%/30%/35%有8/9/11个历史主窗触发日，邻域只作门槛脆弱性诊断。仅9个条件日分布于3个时期。',
        design='trim同时停用相对弱势结束后的专用恢复单，lessMA同时删除金的21期过滤，release在trim上移除Sahm。confirm只在深跌例外条件连续两个已完成收盘出现时才删去第二天的复核，保留当日硬保护。')
    p['scoring']='仅追加后验检验，主版SV34-noShallow不变，按主轮相同指标，加入6个完整年度、13段、前三与三个自然发生期分别撤回及联合撤回。其他候选只作对照，不自动晋升。'
    return p
def boot36():
    global runjob
    import types
    base.boot()
    source=inspect.getsource(core33.decisions)
    source=source.replace("r['dd252']<.30","r['dd252']<(.25 if 'limit25'in opts else .35 if 'limit35'in opts else .30)")
    env={}
    exec(compile(source,'<threshold sensitivity>','exec'),env)
    def decisions(symbol,signals,mode):
        if timing!='confirm':return env['decisions'](symbol,signals,mode)
        flags={};prev=False
        for d,data in signals.items():
            v=data[symbol];hit=not v['above200'] and v['dd']>=(.2 if v['bull'] else .4)and v['dd252']<.3
            flags[d]=mode(d)if prev and hit else ()
            prev=hit
        return env['decisions'](symbol,signals,flags.get)
    signals,targets,fields=base.compiled
    env0=dict(vars(base),rules=rules,core33=lean.select(core33,decisions=decisions),compiled=(signals,targets,fields+['limit25','limit35']))
    f=base.submit
    new=types.FunctionType(f.__code__,env0)
    runjob=types.FunctionType(base.safe.__code__,dict(vars(base),submit=new))
def apply(job):
    global timing
    timing=job[2]
    return runjob(job)
def run():
    freeze(inside,protocol());print('frozen',digest(inside/'protocol.json'),flush=True)
    arr={};data={};meta=[];folds=[];failure=[]
    def add(c,k,t,z,plan=None,source='new'):
        assert (c,k,t)not in data
        data[c,k,t]=z;meta.append(dict(i=len(meta),cost=c,key=k,case=t,schedule=plan or {},source=source))
    with np.load(base.inside/'paths.npz')as src:
        arr['dates']=src['dates'];ds=arr['dates'][-1301:].tolist()
        for q in load(base.inside/'index.json'):
            c,k,t,i=(q[a]for a in ('cost','key','case','i'))
            if k in controls or k==K and t=='normal':
                prefix=str(i)+'_'
                add(c,k,t,{n[len(prefix):]:src[n]for n in src.files if n.startswith(prefix)},source='SV33')
    for c in costs:add(c,ref,'confirm',data[c,ref,'normal'],source='same')
    def batch(jobs):
        for i,(job,z) in enumerate(zip(jobs,pool.map(apply,jobs))):
            c,k,t,p=job
            if 'failure'in z:
                failure.append(dict(cost=c,key=k,case=t,**z))
                continue
            if (c,k,t)in data:
                np.testing.assert_array_equal(data[c,k,t]['x'],z['x'])
            else:add(c,k,t,z,p)
            if i%8==0:print(i,k,t,flush=True)
    def nav(c,k):return data[c,k,'normal']['x'][-1301:,0]
    with ProcessPoolExecutor(int(os.environ.get('SV36_WORKERS','2')),initializer=boot36)as pool:
        batch([(c,k,'normal',None)for k in keys[1:]for c in costs])
        jobs=[(c,K,t,None)for t in scenes for c in costs]
        for c in costs:
            calls=set(json.loads(data[c,K,'normal']['goals'].item()))
            def withdraw(t,span):
                if calls.intersection(span):jobs.append((c,K,t,dict.fromkeys(span,ref)))
                else:add(c,K,t,data[c,K,'normal'],dict.fromkeys(span,ref),'no decision')
            for i,(l,h0)in enumerate(events):withdraw('omit'+str(i),ds[l:h0])
            for y in sorted({z[:4]for z in ds[:-1]}):withdraw('year'+y,[z for z in ds[:-1]if z[:4]==y])
            for month in ['2024-09','2025-03','2026-11']:
                withdraw('drop'+month,[d for d in ds[:-1]if d[:7]==month])
            withdraw('dropAll',[d for d in ds[:-1]if d[:7]in ('2024-09','2025-03','2026-11')])
            for cc in costs:
                v=np.log(nav(cc,K)/nav(cc,ref));inc=[v[j]-v[i]for i,j in events]
                best=sorted([i for i,u in enumerate(inc)if u>1.e-10],key=lambda i:-inc[i])[:3]
                withdraw('remove3_'+cc,[day for i in best for day in ds[events[i][0]:events[i][1]]])
        for size in (0,504):
            plan=dict.fromkeys(ds[:631],ref)
            for i in range(631,len(ds)-1,126):
                stop=min(i+126,len(ds)-1);l=max(126,i-1-size)if size else 126
                scores={k:min(gate.engine.nav_stats(nav(c,k)[l:i],ds[l:i])['calmar']for c in costs)for k in poolkeys}
                k=max(scores,key=scores.get);plan.update(dict.fromkeys(ds[i:stop],k))
                folds.append(dict(size=size,train_start=ds[l],train_end=ds[i-1],start=ds[i],end=ds[stop],key=k,score=scores[k]))
            for c in costs:jobs.append((c,K,'walk'+str(size),plan))
        print(len(jobs),'new',flush=True)
        batch(jobs)
    for q in meta:
        for n,z in data[q['cost'],q['key'],q['case']].items():arr[str(q['i'])+'_'+n]=z
    write_frozen(inside/'rejected.json',failure)
    npstore(inside,'paths',**arr);save(inside,'folds',folds);write_frozen(inside/'index.json',meta)
    seal_sv.finish(inside,dict(paths=len(meta),primary=K,orders=False,promotion=False,independent_forward=0))
if __name__=='__main__':
    try:run()
    except Exception as exc:
        if (inside/'protocol.json').exists()and not(inside/'failed_run.json').exists():
            write_frozen(inside/'failed_run.json',dict(protocol_sha256=digest(inside/'protocol.json'),error=str(exc)[:300]))
        raise
