"""Post-hoc stress test of the existing SV18-wood diagnostic, without changing any parameter."""
from model import *
import cap_r2 as a
from concurrent.futures import ProcessPoolExecutor
from types import FunctionType,SimpleNamespace
from tools.market.jm8_v11 import write_frozen
import measure13 as m
import seal_sv
single=ROOT/'timing';combo=ROOT/'timing-link';W=a.W;K=a.K
cases=['lagwood','lag','lag2','delay','half','partial','stale','SOXX','SMH','inherited','early']
def protocol():
    p=load(a.single/'protocol.json')
    return dict(strategy_id='Z8.SV18-wood-stress',strategy_version='0.1.0',baseline=B,controls=[B,V,K],
        variants={q:a.rules[q]for q in (B,W,K)},capital=1.,costs=p['costs'],windows=p['windows'],
        data_visibility=dict(code=digest(Path(__file__)),source=hashes(a.single),clock=p['data_visibility']['source']),
        parameters=dict(primary=W,secondary=K,events=events,cases=cases),
        execution=p['execution']+' lagwood仅将新增木火判定输入滞后一日，土金时点、当日风控和授权不动。木单项另复算全部时点压力、撤回13段以及前三段，正常基线取已有逐日证据。',
        scoring='已见主窗后专门反证小幅双正的木单项。双成本净增量、集中度、去最好段、不同执行条件。不得作为事前独立胜出。')
def boot():
    global run
    a.boot()
    run=FunctionType(a.runner.__code__,dict(a.runner.__globals__,run5=single))
def trial(job):return run(job)
def inside():
    freeze(single,protocol())
    aux,prev=m.reader(a.single)
    ds=aux['dates'][-1301:].tolist()
    data=dict(dates=aux['dates']);meta=[];jobs=[]
    def add(z,plan,res):
        c,k,t=z
        i=len(meta)
        meta.append(dict(cost=c,key=k,case=t,i=i,schedule=plan or {}))
        for n,v in res.items():data[str(i)+'_'+n]=v
    for c in costs:
        for k in (B,V,K,W):add((c,k,'normal'),None,prev[c,k,'normal'])
        for t in cases:
            if t!='lagwood':add((c,B,t),None,prev[c,B,t])
            else:jobs.append((c,K,t,None))
            plan=None
            if t=='inherited':
                plan=next(q['schedule']for q in load(a.single/'index.json')if q['key']==B and q['cost']==c and q['case']==t)
                assert plan
            jobs.append((c,W,t,plan))
        v=lambda k:prev[c,k,'normal']['x'][-1301:,0]
        delta=np.log(v(W)/v(B))
        inc=[delta[h]-delta[l] for l,h in events]
        top=sorted([j for j,x in enumerate(inc) if x>0],key=lambda j:-inc[j])[:3]
        jobs.append((c,W,'remove3',dict.fromkeys([d for j in top for d in ds[events[j][0]:events[j][1]]],B)))
        for i,(l,h) in enumerate(events):jobs.append((c,W,'omit'+str(i),dict.fromkeys(ds[l:h],B)))
    with ProcessPoolExecutor(int(os.environ.get('SV_TIMING','2')),initializer=boot)as pool:
        for i,(job,result) in enumerate(zip(jobs,pool.map(trial,jobs))):
            add(job[:3],job[3],result)
            if i%10==0:print('timing',i,flush=True)
    npstore(single,'paths',**data);write_frozen(single/'index.json',meta)
    tables,_,_=m.single(single)
    for n,items in tables.items():save(single,n,items)
    seal_sv.finish(single,dict(paths=len(meta),primary=W,orders=False,promotion=False,independent_forward=0))
def rebind(fn,**kw):
    return FunctionType(fn.__code__,dict(fn.__globals__,**kw),fn.__name__,fn.__defaults__,fn.__closure__)
def prep(state,pack):
    import link
    link.boot(state,pack)
def account(job):
    import link
    return rebind(link.calc,targetdir=combo)(job)
def outside():
    import link as li,portfolio as pf
    base=li.BASE;wood=li.version(W)
    p=load(li.targetdir/'protocol.json')
    p.update(strategy_id='Z8.SV18-wood-stress-portfolio',controls=[base,li.J,li.A],variants={li.version(k):k for k in (B,V,W,K)})
    p['data_visibility'].update(timing=hashes(single),timing_code=digest(Path(__file__)))
    p['parameters']=dict(primary=wood,secondary=li.A,events=events,cases=cases,sequence=list(p['variants']))
    p['scoring']=protocol()['scoring']+'复用SV13-18组合传导，另将lagwood传播到木火联合。仅复利。'
    freeze(combo,p)
    holder={}
    adapter=SimpleNamespace(reader=lambda d:m.reader(d) if d==single else ({},{}))
    aux=rebind(li.prepare,targetdir=combo,source5=single,meas=adapter,pack=holder)()
    jobs=[(c,k,t,t)for c,k,t in holder]
    meta=[]
    with ProcessPoolExecutor(int(os.environ.get('SV_TIMING','2')),initializer=prep,initargs=(li.f.prepare(),holder))as pool:
        for i,(job,res) in enumerate(zip(jobs,pool.map(account,jobs))):
            c,k,t,_=job
            meta.append(dict(cost=c,key=k,case=t,i=i))
            for n,v in res.items():
                if n in ('nav','cal','legs','gross','turn'):aux[str(i)+'_'+n]=v
            if i%10==0:print('timing-link',i,flush=True)
    npstore(combo,'paths',**aux);write_frozen(combo/'index.json',meta)
    aux,paths=m.reader(combo);ds=aux['dates'].tolist();results=[]
    for (c,k,t),q in paths.items():
        ref=paths.get((c,base,t),paths[c,base,'normal'])
        z=pf.contributions(q)-pf.contributions(ref)
        stats=m.wealth(ds,q['nav'],ref['nav'],q['cal'])
        assert abs(np.expm1(z.sum())-stats['relative'])<1e-9
        results.append(dict(cost=c,key=k,case=t,**stats,crypto_log=z[:,0].sum(),v7_log=z[:,1].sum(),third_log=z[:,2].sum()))
    save(combo,'metrics',results)
    seal_sv.finish(combo,dict(paths=len(meta),primary=wood,orders=False,promotion=False,independent_forward=0))
if __name__=='__main__':
    folder,job={'inside':(single,inside),'outside':(combo,outside)}[sys.argv[1]]
    try:job()
    except Exception as exc:
        if (folder/'protocol.json').exists() and not(folder/'failed_run.json').exists():
            write_frozen(folder/'failed_run.json',dict(protocol_sha256=digest(folder/'protocol.json'),error=str(exc)[:340]))
        raise
