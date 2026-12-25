"""Pathwise withdrawals, calendar walk-forward, same-reserve cash, basket and native tests."""
from .z8_j29_run_r3 import *
from . import z8_j29_run_r3 as model29,z8_jrob_audit as joined
def cached():
    state=baseline.prepare()
    for c in cost:
        with np.load(root/(c+'_targets.npz'))as f:
            assert f['dates'].tolist()==du.dates
            du.control[c]=dict(zip(f['keys'].tolist(),f['targets']))
    state['control']=du.control
    return state
def runjob(j):
    return locally(chk.checkjob,root=root,spec=spec,engine=engine,alt_run=locally(chk.alt_run,engine=engine))(j)
def tests():
    testdir.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J28-J29-counterfactual',data_visibility=dict(parent=verified(root),previous=verified(old24.testdir),code=digest(Path(__file__)),lib=digest(Path(chk.__file__)),alt=verify(transfers.out)))
    freeze(testdir,p)
    state=cached()
    jobs,plans,events=locally(chk.records,primary=primary,root=root,style=j1,j1=j25,refs=refs)()
    for k,ref in product(primary,refs):
        for idx,(l,r) in enumerate(groups()):
            tag=ref+'/'+str(idx)
            if k+'#'+tag not in plans:
                plan={l:ref,r:k};plans[k+'#'+tag]=plan
                jobs.extend((c,k,tag,plan)for c in cost)
    rowsave(testdir,'events.csv',events)
    atomic_write(testdir/'plans.json',canonical(plans))
    res=[]
    with ProcessPoolExecutor(5,initializer=boot,initargs=(state,))as pool:
        for j,t in enumerate(pool.map(runjob,jobs)):
            res.append(t)
            if j%20==0:print('checks',j+1,len(jobs),flush=True)
    with np.load(old24.testdir/'contrast.npz')as z:
        for i,row in enumerate(data(old24.testdir,'contrast')):
            if row['key'] in refs and (row['tag']=='cash' or row['tag'].startswith('basket')):
                res.append((row,z['nav'][i],z['cal'][i],z['gross'][i]))
    rowsave(testdir,'contrast.csv',[t[0] for t in res])
    store(testdir/'contrast.npz',dates=du.dates,nav=np.stack([v[1] for v in res]),cal=np.stack([v[2] for v in res]),gross=np.stack([v[3] for v in res]))
    finish(testdir,dict(total=len(res),forward=0));print(verified(testdir))
def native():
    native_dir.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J28-J29-native',capital=nt.sizes,windows=['2026-07-29','2026-12-10'],data_visibility=dict(parent=digest(root/'protocol.json'),code=digest(Path(__file__)),lib=digest(Path(short0.__file__)),source=verified(old24.testdir),tape=verified(du.panel.out)))
    freeze(native_dir,p)
    src=inspect.getsource(guard24.engine)
    needle='if prior_v is not None:shadow[4:]=prior_v'
    assert src.count(needle)==1
    env=dict(vars(guard24),spec=spec,cfg=cfg,realized_schedule=no_v)
    exec(src.replace(needle,'if False:shadow[4:]=prior_v'),env)
    locally(short0.native,short=probe,home=root,engine=env['engine'],refs=[j1],testdir=native_dir)()
    for q,r in zip([u for u in data(native_dir,'native')if u['key']==j25],[u for u in data(n24.second,'native')if u['key']==j25],strict=True):
        assert q['cost']==r['cost'] and q['seed']==r['seed']
        np.testing.assert_allclose([float(q['total']),float(q['dd'])],[float(r['total']),float(r['dd'])],rtol=1.e-10)
    finish(native_dir,dict(controls=refs,forward=0));print(verified(native_dir))
def audit_all():
    locally(joined.run,style=j1)(model29,SimpleNamespace(out=history))
if __name__=='__main__':
    import sys
    for arg in sys.argv[1:]:dict(tests=tests,native=native,audit=audit_all)[arg]()

