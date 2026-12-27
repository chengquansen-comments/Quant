"""SV18: ex-post test of a no-higher-capital-permission rule, leaving the inner replays intact."""
from model import *
from concurrent.futures import ProcessPoolExecutor
import model as init
from types import FunctionType
ROOT=init.ROOT
failed=ROOT/'cap'
single=ROOT/'cap-r2'
def ident(name):return version(18,name)
K=ident('guarded')
W=ident('wood');F=ident('fire');WF=init.WF
S=ident('voted');SC=ident('steady');C=ident('balanced')
near=[ident(t)for t in ['h3','h8','q15','q35']]
additions={K:(3,5,1,.25),W:(1,5,1,.25),F:(2,5,1,.25),C:(15,5,3,.25),S:(7,5,3,.25),SC:(11,5,1,.25),
           near[0]:(3,3,1,.25),near[1]:(3,8,1,.25),near[2]:(3,5,1,.15),near[3]:(3,5,1,.35)}
rules={**init.rules,**additions}
keys=[B,K,*[j for j in init.keys if j!=B],*[j for j in additions if j!=K]]
family=keys+parent.keys
def protocol():
    p=init.protocol()
    p.update(strategy_id='Z8.SV18',variants=rules,controls=[B,V,WF,W,F,C])
    p['parameters'].update(primary=K,secondary=WF,neighbors=near,family=family,
       sequel='观察首轮2023年7月资金档跳变后形成的独立后验假设。外层同时重算同情景SV12和候选的当日资金计划，仅取较小值，再走原调整门槛、170%上限、借款和成本。以未改变内层计划的木火联合为直接比较。不得追认盲测。新规则无投票或重复抑制，二者另作诊断。')
    p['data_visibility'].update(failed=digest(failed/'failed_run.json'),prior_protocol=digest(failed/'protocol.json'),repair='首轮启动器缺少执行池导入，未回放即停止。仅补全导入。',followup=digest(Path(__file__)),previous=digest(init.single/'protocol.json'),
      decisions={f.name:digest(f) for f in sorted((init.single/'parts').glob('*_normal.npz'))})
    return p
class Bounded(Candidate):
    short=FunctionType(Candidate.short.__code__,dict(Candidate.short.__globals__,rules=rules),Candidate.short.__name__,Candidate.short.__defaults__,Candidate.short.__closure__)
    def build(self):
        play=super().build()
        def capped(bundle,inputs):
            res,red,overlay=play(bundle,inputs)
            if self.k not in additions:return res,red,overlay
            base=guard_path(self.c,self.case)
            b,ref,market,orders,plans,short,long=res
            use={}
            for d,value in plans.items():
                use[d]=min(value,base[d])if self.route.get(d,self.k)in additions else value
            terms=eng.v5.v4.PARAMETERS['costs'][self.c]
            result=eng.frequency.outer_path(eng.RULE)(bundle['sample'],market,use,gross_cap=1.7,
                 trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
            self.bindings=[(d,plans[d],base[d],use[d])for d in use if plans[d]!=base[d]]
            return (result,ref,market,orders,use,short,long),red,overlay
        return capped
@lru_cache(None)
def guard_path(c,case):
    if case not in ('lag','lag2','half','partial','stale','early','delay','SOXX','SMH'):case='normal'
    obj=Candidate(c,B,case,None)
    res,_,_=obj.build()(a.bundle,a.inputs[c])
    if case=='normal':
        with np.load(init.single/'parts'/(c+'_earthMetal_normal.npz')) as z:
            np.testing.assert_allclose(z['x'][:,0],[x['nav']for x in res[0]['ledger']][-len(z['x']):],rtol=1.e-11)
    return res[4]
from tools.market.jm8_v11 import write_frozen
def boot():
    global runner
    parent.initialize()
    src=inspect.getsource(a.trial)
    src=src.replace('engine=eng.frequency.with_globals(eng.replay,planned_retry=patch.make)','engine=patch.build()')
    src=src.replace("result=dict(x=x,", """records=[(q['date'],q['signal_date'],q['gauge'],q['reason'],q['quantity'],q['filled_quantity'],q['status'])for q in orders if q['leg']=='short' and q['reason']=='SV_REPAIR']
    result=dict(bindings=json.dumps(getattr(patch,'bindings',[])),wood_orders=json.dumps(records,default=float),x=x,""")
    env=dict(vars(a),Size=Bounded,run5=single)
    exec(compile(src,'<V7 restoration test>','exec'),env)
    runner=env['trial']
def task(job):
    c,k,t,plan=job
    if t=='normal' and k in init.keys+[V]:
        p=init.single/'parts'/(c+'_'+('base'if k==V else k.split('-')[1].split('@')[0])+'_normal.npz')
        assert digest(p)==load(single/'protocol.json')['data_visibility']['decisions'][p.name]
        with np.load(p)as z:return {n:z[n]for n in z.files if n!='stamp'}
    val=runner(job)
    if t=='normal'and k in (B,V):
        file=parent.file_for(c,k) if k==V else parent.single/'parts'/f'{c}_earthMetal_normal.npz'
        with np.load(file)as z:
            for n in ['x','exposure','execution']:np.testing.assert_allclose(val[n],z[n],rtol=1.e-10,atol=1.e-11)
    return val
def run():
    ROOT.mkdir(exist_ok=True)
    freeze(single,protocol())
    print('frozen',digest(single/'protocol.json'),flush=True)
    ds=parent.mod_source()[0];d=ds[ds.index(main_day):]
    paths={};meta=[];start=time.time()
    def add(job,z):
        c,k,t,plan=job;i=len(meta)
        assert (c,k,t) not in paths
        meta.append(dict(i=i,cost=c,key=k,case=t,schedule=plan or {}))
        paths[c,k,t]=z
        if i%10==0 or i<6:print(i,k,t,round(time.time()-start),flush=True)
    def batch(jobs):
        for job,z in zip(jobs,pool.map(task,jobs)):add(job,z)
    def nav(c,k):return paths[c,k,'normal']['x'][-1301:,0]
    folds=[]
    with ProcessPoolExecutor(int(os.environ.get('SV_WORKERS','3')),initializer=boot)as pool:
        batch([(c,k,'normal',None)for k in [B,V]for c in costs])
        batch([(c,k,'normal',None)for k in keys if k!=B for c in costs])
        for c in costs:
            for k in parent.keys:
                if k in (V,B):continue
                p=parent.file_for(c,k) if k in parent.parent.keys else parent.single/'parts'/(c+'_'+k.split('-')[1].split('@')[0]+'_normal.npz')
                with np.load(p)as z:
                    row={n:z[n]for n in ('x','exposure','execution','outer')}
                    row.update(log='[]',wood_orders='[]')
                    add((c,k,'normal',None),row)
        further=[(c,k,t,None)for t in ['lag','lag2','delay','half','partial','stale','early','SOXX','SMH']
                 for k in [B,K]for c in costs]
        for c in costs:
            for i,(l,h) in enumerate(events):further.append((c,K,'omit'+str(i),dict.fromkeys(d[l:h],B)))
            for y in sorted(set(t[:4]for t in d[:-1])):
                further.append((c,K,'year'+y,dict.fromkeys([t for t in d[:-1] if t[:4]==y],B)))
        for c0 in costs:
            for base,prefix in [(B,'remove3_'),(V,'orig3_')]:
                delta=np.log(nav(c0,K)/nav(c0,base));part=[delta[h]-delta[l]for l,h in events]
                top=sorted([i for i,val in enumerate(part)if val>0],key=lambda i:-part[i])[:3]
                sched={t:base for j in top for t in d[events[j][0]:events[j][1]]}
                for c in costs:further.append((c,K,prefix+c0,sched))
        for c in costs:
            # The largest inherited positive event is withdrawn from both paths.
            delta=np.log(nav(c,B)/nav(c,V));part=[delta[h]-delta[l]for l,h in events]
            chosen=int(np.argmax(part));l,h=events[chosen]
            for k in [B,K]:further.append((c,k,'inherited',dict.fromkeys(d[l:h],V)))
        for length in (0,504):
            plan=dict.fromkeys(d[:631],B)
            for i in range(631,len(d)-1,126):
                stop=min(i+126,len(d)-1);l=max(126,i-1-length)if length else 126
                ranking={k:min(gate.engine.nav_stats(nav(c,k)[l:i],d[l:i])['calmar']for c in costs)for k in keys}
                winner=max(keys,key=ranking.get)
                plan.update(dict.fromkeys(d[i:stop],winner))
                folds.append(dict(length=length,start=d[i],end=d[stop],train_start=d[l],train_end=d[i-1],choice=winner,rating=ranking[winner]))
            for c in costs:further.append((c,K,'walk'+str(length),plan))
        batch(further)
    data=dict(dates=ds)
    for item in meta:
        for name,vec in paths[item['cost'],item['key'],item['case']].items():
            if name!='log' or item['case']=='normal':data[str(item['i'])+'_'+name]=vec
    npstore(single,'paths',**data)
    save(single,'folds',folds)
    write_frozen(single/'index.json',meta)
    print('completed',len(meta))
if __name__=='__main__':
    try:run()
    except Exception as e:
        if (single/'protocol.json').exists() and not (single/'failed_run.json').exists():
            write_frozen(single/'failed_run.json',dict(protocol_sha256=digest(single/'protocol.json'),error=str(e)[:400]))
        raise

