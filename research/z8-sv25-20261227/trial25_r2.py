"""Run and retain all frozen interventions, including the negative cases."""
from lean_r2 import *
from tools.market.jm8_v11 import write_frozen
def boot():
    global runner
    parent.initialize()
    src=inspect.getsource(a.trial)
    src=src.replace('engine=eng.frequency.with_globals(eng.replay,planned_retry=patch.make)','engine=patch.build()')
    src=src.replace("k.split('-')[1].split('@')[0]","k.split('@')[0]")
    src=src.replace("result=dict(x=x,", """snapshot={}
    if case=='normal':
        for n,u in [('book',rows),('orders',orders),('market',market),('plans',res[4])]:
            snapshot[n]=hashlib.sha256(json.dumps(mod.clean(u),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    result=dict(snapshot=json.dumps(snapshot),counts=json.dumps(patch.counts),x=x,""")
    env=dict(vars(a),Size=Lean,run5=single,hashlib=hashlib)
    exec(compile(src,'<paired long adjustments>','exec'),env)
    runner=env['trial']
def task(job):
    c,k,t,s=job
    if t=='normal':
        file=failed/'parts'/(c+'_'+('base'if k==V else k.split('@')[0])+'_normal.npz')
        source=load(single/'protocol.json')['data_visibility']
        assert digest(file)==source['files'][file.name]
        with np.load(file)as z:
            assert z['stamp'].item()==source['original']
            v={n:z[n]for n in z.files if n!='stamp'}
    else:v=runner(job)
    if t=='normal'and k not in (V,B):
        n=json.loads(v['counts'].item()if hasattr(v['counts'],'item')else v['counts'])
        assert all(n[z]==(1 if rules[k][z] else 2)for z in ('short','long')),n
    return v
def run():
    ROOT.mkdir(exist_ok=True)
    freeze(single,protocol())
    print('frozen',digest(single/'protocol.json'),flush=True)
    with np.load((old/'inside')/'paths.npz')as z:aux={'dates':z['dates']}
    ds=aux['dates'].tolist();d=ds[-1301:]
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
        batch([(c,k,'normal',None)for k in [V,B,E,D]for c in costs])
        for c in costs:
            for orig,lean in ((V,E),(B,D)):
                x,y=[paths[c,k,'normal']for k in (orig,lean)]
                assert json.loads(str(x['snapshot']))==json.loads(str(y['snapshot'])),(c,lean)
                for f in ('x','exposure','execution','outer'):np.testing.assert_array_equal(x[f],y[f])
        print('exact replay OK',flush=True)
        batch([(c,k,'normal',None)for k in keys[1:]for c in costs])
        with np.load((old/'inside')/'paths.npz')as z:
            for record in load((old/'inside')/'index.json'):
                c,k,t,i=(record[u]for u in ['cost','key','case','i'])
                if t!='normal':continue
                if t=='normal'and k in (B,V):
                    for fld in ('x','exposure','execution'):np.testing.assert_allclose(paths[c,k,t][fld],z[str(i)+'_'+fld],rtol=1e-11,atol=1e-11)
                    continue
                if k in (B,V)and t=='normal':continue
                add((c,k,t,None),{f:z[str(i)+'_'+f] for f in ('x','exposure','execution','outer')},'SV24')
        further=[]
        for t in cases:
            for k in [B,V,*mains]:
                for c in costs:
                    job=(c,k,t,None)
                    if k==V and t not in ('half','partial','stale'):add(job,paths[c,k,'normal'],'identity')
                    else:further.append(job)
        for c in costs:
            for k in mains:
                # Even a missing signal can be a policy difference.
                def withdraw(t,span):
                    job=(c,k,t,dict.fromkeys(span,B))
                    further.append(job)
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
                ranking={k:min(gate.engine.nav_stats(nav(c,k)[l:i],d[l:i])['calmar']for c in costs)for k in keys if not k.startswith('Z8.SV27-')}
                winner=max(ranking,key=ranking.get)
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
