"""Run and retain all frozen interventions, including the negative cases."""
from share23 import *
from tools.market.jm8_v11 import write_frozen
def boot():
    global runner
    parent.initialize()
    src=inspect.getsource(a.trial)
    src=src.replace('engine=eng.frequency.with_globals(eng.replay,planned_retry=patch.make)','engine=patch.build()')
    src=src.replace("k.split('-')[1].split('@')[0]","k.split('@')[0]")
    src=src.replace("result=dict(x=x,", "result=dict(journal=json.dumps(patch.links,default=float),switches=json.dumps(patch.clock,default=float),x=x,")
    src=src.replace('json.dumps(patch.audit,default=float)','json.dumps(patch.lines,default=float)')
    assert 'patch.lines'in src
    env=dict(vars(a),Size=Shared,run5=single)
    exec(compile(src,'<paired long adjustments>','exec'),env)
    runner=env['trial']
def task(job):
    c,k,t,s=job
    v=runner(job)
    if t=='normal'and k==B:
        with np.load(old.single/'parts'/(c+'_earthMetal_normal.npz'))as z:
            for n in ('x','exposure','execution'):np.testing.assert_allclose(v[n],z[n],rtol=1.e-11,atol=1.e-11)
        assert v['log']=='[]' and v['switches']=='[]'
    return v
def run():
    ROOT.mkdir(exist_ok=True)
    freeze(single,protocol())
    print('frozen',digest(single/'protocol.json'),flush=True)
    aux,archive0=mm.reader(g.single);_,arch22=mm.reader(r22.single);archive0.update({q:z for q,z in arch22.items() if q not in archive0});arch22.clear();ds=aux['dates'].tolist();d=ds[-1301:]
    assert d[0]==main_day
    paths={};meta=[];start=time.time();folds=[]
    def add(job,z,source='computed'):
        c,k,t,plan=job;i=len(meta)
        assert (c,k,t) not in paths
        meta.append(dict(i=i,cost=c,key=k,case=t,schedule=plan or {},source=source))
        paths[c,k,t]=z
        if (i%10==0 or i<9):print(i,k,t,source,round(time.time()-start),flush=True)
    def batch(jobs):
        for job,z in zip(jobs,pool.map(task,jobs)):add(job,z)
    def nav(c,k):return paths[c,k,'normal']['x'][-1301:,0]
    with ProcessPoolExecutor(int(os.environ.get('SV_WORKERS','3')),initializer=boot)as pool:
        batch([(c,k,'normal',None)for k in [B,K,A,L,T]+keys[5:]for c in costs])
        for k in family:
            if k in rules:continue
            for c in costs:
                add((c,k,'normal',None),{j:archive0[c,k,'normal'][j]for j in ('x','exposure','execution','outer')},'SV19-22')
        archive0.clear()
        further=[]
        for t in cases:
            for k in (B,*mains):
                for c in costs:
                    job=(c,k,t,None)
                    if k==B and t not in ('half','partial','stale'):add(job,paths[c,k,'normal'],'identity')
                    else:further.append(job)
        for c in costs:
            for k in mains:
                signals={q['signal']for q in json.loads(paths[c,k,'normal']['journal'])}
                def withdraw(t,span):
                    job=(c,k,t,dict.fromkeys(span,B))
                    if not signals.intersection(span):add(job,paths[c,k,'normal'],'no intervention')
                    else:further.append(job)
                for i,(l,h)in enumerate(events):withdraw('omit'+str(i),d[l:h])
                if k!=K:continue
                for y in sorted(set(t[:4]for t in d[:-1])):withdraw('year'+y,[t for t in d[:-1] if t[:4]==y])
                for c0 in costs:
                    rel=np.log(nav(c0,k)/nav(c0,B));part=[rel[h]-rel[l]for l,h in events]
                    top=sorted([i for i,u in enumerate(part)if u>1.e-10],key=lambda i:-part[i])[:3]
                    withdraw('remove3_'+c0,[t for i in top for t in d[events[i][0]:events[i][1]]])
        for length in (0,504):
            plan=dict.fromkeys(d[:631],B)
            for i in range(631,len(d)-1,126):
                stop=min(i+126,len(d)-1);l=max(126,i-1-length)if length else 126
                ranking={k:min(gate.engine.nav_stats(nav(c,k)[l:i],d[l:i])['calmar']for c in costs)for k in keys}
                winner=max(keys,key=ranking.get)
                plan.update(dict.fromkeys(d[i:stop],winner))
                folds.append(dict(length=length,start=d[i],end=d[stop],train_start=d[l],train_end=d[i-1],choice=winner,rating=ranking[winner]))
            for c in costs:further.append((c,K,'walk'+str(length),plan))
        print('further',len(further),flush=True)
        batch(further)
    data=dict(dates=ds)
    for item in meta:
        for name,vec in paths[item['cost'],item['key'],item['case']].items():
            data[str(item['i'])+'_'+name]=vec
    npstore(single,'paths',**data)
    save(single,'folds',folds);write_frozen(single/'index.json',meta)
    print('completed',len(meta),flush=True)
if __name__=='__main__':
    try:run()
    except Exception as e:
        if (single/'protocol.json').exists() and not (single/'failed_run.json').exists():
            write_frozen(single/'failed_run.json',dict(protocol_sha256=digest(single/'protocol.json'),error=str(e)[:400]))
        raise
