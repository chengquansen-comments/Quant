"""SV29. Final simplification challenge. Recheck SV28-solo and independently remove 2x reversal."""
import alt28 as firstpass
import lean_r2 as core
from lean_r2 import *
from types import FunctionType
import trial25 as runner
single=ROOT/'last';combo=ROOT/'last-linked'
anchor=collapse('onlySMH')
def code(name):return version(29,name)
def smh(**kw):return spec(sh='SMH',lg='SMH',**kw)
K=firstpass.T;A=code('compact');F=code('plain');T=code('bare')
near=[code(t)for t in ('q70','q80','small','large')]
def reduced(**kw):return smh(metal='fast',**kw)
rules={anchor:core.rules[anchor],K:reduced(),A:reduced(outer='noReversal'),
       F:smh(earth='all',metal='all',outer='noReversal'),T:smh(earth='all',metal='all',outer='noReversal',repeat=False),
       code('opposite'):spec(sh='SOXX',lg='SOXX',metal='fast',outer='noReversal'),
       near[0]:reduced(limit=.70),near[1]:reduced(limit=.80),near[2]:reduced(size=.75),near[3]:reduced(size=1.25)}
keys=list(rules)
poolkeys=[anchor,K,*near]
family=list(dict.fromkeys(keys+firstpass.family))
def protocol():
    p=load(firstpass.single/'protocol.json')
    p.update(strategy_id='Z8.SV29',baseline=anchor,variants=rules,controls=[V,B,anchor,K,collapse('onlySOXX')])
    p['parameters'].update(primary=K,secondary=A,neighbors=near,sequence=[K,A,T],family=family,
        followup='已见SV28正常独立结果。沿用SV28-solo原ID复算全部撤回、时点压力和邻域，条件基线仍为同结构无土金SV27-onlySMH。新增SV29-compact在此基础上删低位2倍和RSI续持，保留日线减仓和1.25档。plain取消土金触发过滤，bare再取消重复加倍。opposite用SOXX作反向诊断。完整历史已见，无独立前瞻，禁止按样本内最佳晋级。')
    p['data_visibility'].update(recheck=digest(firstpass.single/'protocol.json'),source28=digest(Path(firstpass.__file__)),trial29=digest(Path(__file__)),
       selected={c:digest(firstpass.single/'parts'/(c+'_Z8.SV28-solo_normal.npz'))for c in costs})
    return p
def clone(fn,**kw):return FunctionType(fn.__code__,dict(fn.__globals__,**kw),fn.__name__,fn.__defaults__,fn.__closure__)
class Study(Lean):
    __init__=clone(Lean.__init__,rules=rules)
    def short(self,*args,**kw):
        current=self.route.get(args[1],self.k)
        mode='SMH' if current in (K,A,*near) and self.case not in ('SOXX','SMH') else ('SOXX' if current==code('opposite')else None)
        def view(source):return flags(mode or source)
        return clone(Lean.short,rules=rules,flags=view)(self,*args,**kw)
def boot28():
    global runjob
    runner.boot()
    runjob=clone(runner.runner,Size=Study,run5=single)
def calc28(job):return runjob(job)
def run():
    freeze(single,protocol());print('SV29 frozen',digest(single/'protocol.json'),flush=True)
    paths={};meta=[];folds=[]
    with np.load((old/'inside')/'paths.npz')as z:ds=z['dates'].tolist();d=ds[-1301:]
    def add(job,z,src):
        c,k,t,plan=job
        assert (c,k,t)not in paths
        meta.append(dict(i=len(meta),cost=c,key=k,case=t,schedule=plan or {},source=src))
        paths[c,k,t]=z
    for c in costs:
        for k in (V,B,anchor,collapse('onlySOXX')):
            f=failed/'parts'/(c+'_'+('base' if k==V else k.split('@')[0])+'_normal.npz')
            assert digest(f)==load(single/'protocol.json')['data_visibility']['normal'][f.name]
            with np.load(f)as z:add((c,k,'normal',None),{i:z[i]for i in z.files if i!='stamp'},'SV25-27')
    def batch(jobs):
        for i,(job,v)in enumerate(zip(jobs,pool.map(calc28,jobs))):
            if job[1:3]==(K,'normal'):
                with np.load(firstpass.single/'parts'/(job[0]+'_Z8.SV28-solo_normal.npz'))as z:
                    for col in ('x','exposure','execution','outer'):np.testing.assert_array_equal(v[col],z[col])
            add(job,v,'new')
            if i%10==0:print(i,job[1],job[2],flush=True)
    def nav(c,k):return paths[c,k,'normal']['x'][-1301:,0]
    with ProcessPoolExecutor(int(os.environ.get('SV_EX','2')),initializer=boot28)as pool:
        batch([(c,k,'normal',None)for k in keys[1:]for c in costs])
        jobs=[]
        for c in costs:
            for t in cases:
                for k in (K,A,anchor):
                    if k==anchor and t not in ('half','partial','stale'):
                        add((c,k,t,None),paths[c,k,'normal'],'identity')
                    else:jobs.append((c,k,t,None))
            def withdraw(t,dates):
                jobs.append((c,K,t,dict.fromkeys(dates,anchor)))
            for i,(l,h)in enumerate(events):withdraw('omit'+str(i),d[l:h])
            for y in sorted(set(t[:4]for t in d[:-1])):withdraw('year'+y,[t for t in d[:-1] if t[:4]==y])
            for source in costs:
                rel=np.log(nav(source,K)/nav(source,anchor));delta=[rel[h]-rel[l]for l,h in events]
                top=sorted([i for i,v in enumerate(delta)if v>1.e-10],key=lambda i:-delta[i])[:3]
                withdraw('remove3_'+source,[t for i in top for t in d[events[i][0]:events[i][1]]])
        for length in (0,504):
            plan=dict.fromkeys(d[:631],anchor)
            for i in range(631,len(d)-1,126):
                stop=min(i+126,len(d)-1);l=max(126,i-1-length)if length else 126
                scores={k:min(gate.engine.nav_stats(nav(c,k)[l:i],d[l:i])['calmar']for c in costs)for k in poolkeys}
                winner=max(scores,key=scores.get);plan.update(dict.fromkeys(d[i:stop],winner))
                folds.append(dict(length=length,start=d[i],end=d[stop],train_start=d[l],train_end=d[i-1],choice=winner,rating=scores[winner]))
            for c in costs:jobs.append((c,K,'walk'+str(length),plan))
        batch(jobs)
    data=dict(dates=ds)
    for item in meta:
        for name,vec in paths[item['cost'],item['key'],item['case']].items():data[str(item['i'])+'_'+name]=vec
    npstore(single,'paths',**data);save(single,'folds',folds);write_frozen(single/'index.json',meta)
    print('completed',len(meta),flush=True)
if __name__=='__main__':
    try:run()
    except Exception as exc:
        if (single/'protocol.json').exists()and not (single/'failed_run.json').exists():
            write_frozen(single/'failed_run.json',dict(protocol_sha256=digest(single/'protocol.json'),error=str(exc)[:300]))
        raise
