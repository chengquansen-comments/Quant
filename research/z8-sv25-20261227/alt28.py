"""SV28. Ex-post structural test after the single-gauge comparisons. Not eligible for automatic promotion."""
import lean_r2 as core
from lean_r2 import *
from types import FunctionType
import trial25 as runner
single=ROOT/'follow';combo=ROOT/'linked'
anchor=collapse('onlySMH')
def code(name):return version(28,name)
def smh(**kw):return spec(sh='SMH',lg='SMH',**kw)
K=code('local');A=code('fast');T=code('solo');F=code('noReversal')
near=[code(t)for t in ('q70','q80','small','large')]
rules={anchor:core.rules[anchor],K:smh(),A:smh(metal='fast'),T:smh(metal='fast'),F:smh(outer='noReversal'),
       code('noExtension'):smh(outer='noExtension'),code('once'):smh(repeat=False),code('shortSMH'):spec(sh='SMH'),
       code('longSMH'):spec(lg='SMH'),code('cross'):spec(sh='SOXX',lg='SMH'),code('soloSOXX'):spec(sh='SOXX',lg='SOXX',metal='fast'),
       code('plain'):smh(earth='all',metal='all'),code('earth'):smh(metal='off'),
       near[0]:smh(limit=.7),near[1]:smh(limit=.8),near[2]:smh(size=.75),near[3]:smh(size=1.25)}
keys=list(rules)
poolkeys=[anchor,K,A,T,code('once'),code('plain'),code('earth'),*near]
family=list(dict.fromkeys(keys+core.family))
def protocol():
    p=load(core.single/'protocol.json')
    p.update(strategy_id='Z8.SV28',baseline=anchor,variants=rules,controls=[V,B,anchor,collapse('onlySOXX')])
    p['parameters'].update(primary=K,secondary=A,neighbors=near,sequence=[K,A,T],family=family,
        followup='观察主轮单尺结果后增加。双SMH决策与本腿土金联合，以SV27-onlySMH为同结构撤回基线，另列对SV12、V7。试验中两短分账共用一个决策、两长分账同理，外层SOXX信号与风险约束不变。solo仅金改为只看SMH五期，soloSOXX对称。对比更少的长短信号和删低反档。两种单尺从2017年初始化，原土金变更均从主窗开始。SMH本腿可见超0.70/0.75/0.80各69/56/39个普通补空日。临近档、成交延迟、部分成交、单尺替换、逐年及13组、前三撤回、历史重选对预定local执行。拒绝把结果追认为盲测。')
    p['data_visibility'].update(predecessor=digest(core.single/'protocol.json'),normal={f.name:digest(f)for f in sorted((failed/'parts').glob('*normal.npz'))},
        script=digest(Path(__file__)),base=digest(Path(initial.__file__)))
    return p
def clone(fn,**kw):return FunctionType(fn.__code__,dict(fn.__globals__,**kw),fn.__name__,fn.__defaults__,fn.__closure__)
class Study(Lean):
    __init__=clone(Lean.__init__,rules=rules)
    def short(self,*args,**kw):
        current=self.route.get(args[1],self.k)
        mode='SMH' if current==T else ('SOXX' if current==code('soloSOXX')else None)
        def view(source):return flags(mode or source)
        return clone(Lean.short,rules=rules,flags=view)(self,*args,**kw)
def boot28():
    global runjob
    runner.boot()
    runjob=clone(runner.runner,Size=Study,run5=single)
def calc28(job):return runjob(job)
def run():
    freeze(single,protocol());print('SV28 frozen',digest(single/'protocol.json'),flush=True)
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
            add(job,v,'new')
            if i%10==0:print(i,job[1],job[2],flush=True)
    def nav(c,k):return paths[c,k,'normal']['x'][-1301:,0]
    with ProcessPoolExecutor(int(os.environ.get('SV_EX','2')),initializer=boot28)as pool:
        batch([(c,k,'normal',None)for k in keys[1:]for c in costs])
        jobs=[]
        for c in costs:
            for t in cases:
                for k in (K,anchor):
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
