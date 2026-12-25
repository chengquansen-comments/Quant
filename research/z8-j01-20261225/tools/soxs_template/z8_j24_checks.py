"""Pathwise withdrawals, calendar walk-forward, same-reserve cash, basket and native tests."""
from .z8_j24_run import *
from . import z8_j24_run as model24,z8_jrob_audit as joined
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
    p.update(strategy_id='Z8.J22-J25-counterfactual',data_visibility=dict(parent=verified(root),previous=verified(original_audit.testdir),code=digest(Path(__file__)),lib=digest(Path(chk.__file__)),alt=verify(transfers.out)))
    freeze(testdir,p)
    state=cached()
    jobs,plans,events=locally(chk.records,primary=primary,root=root,style=j1,refs=refs)()
    for k in primary:
        for idx,(l,r) in enumerate(groups()):
            tag=j1+'/'+str(idx)
            if k+'#'+tag not in plans:
                plan={l:j1,r:k};plans[k+'#'+tag]=plan
                jobs.extend((c,k,tag,plan)for c in cost)
    rowsave(testdir,'events.csv',events)
    atomic_write(testdir/'plans.json',canonical(plans))
    res=[]
    with ProcessPoolExecutor(5,initializer=boot,initargs=(state,))as pool:
        for j,t in enumerate(pool.map(runjob,jobs)):
            res.append(t)
            if j%20==0:print('checks',j+1,len(jobs),flush=True)
    with np.load(original_audit.testdir/'contrast.npz')as z:
        for i,row in enumerate(data(original_audit.testdir,'contrast')):
            if row['key']==j1 and (row['tag']=='cash' or row['tag'].startswith('basket')):
                res.append((row,z['nav'][i],z['cal'][i],z['gross'][i]))
    rowsave(testdir,'contrast.csv',[t[0] for t in res])
    store(testdir/'contrast.npz',dates=du.dates,nav=np.stack([v[1] for v in res]),cal=np.stack([v[2] for v in res]),gross=np.stack([v[3] for v in res]))
    finish(testdir,dict(total=len(res),forward=0));print(verified(testdir))
def native():
    native_dir.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J22-J25-native',capital=nt.sizes,windows=['2026-07-29','2026-12-10'],data_visibility=dict(parent=digest(root/'protocol.json'),code=digest(Path(__file__)),lib=digest(Path(short0.__file__)),source=verified(original_audit.testdir),tape=verified(du.panel.out)))
    freeze(native_dir,p)
    locally(short0.native,short=probe,home=root,engine=engine,refs=refs,testdir=native_dir)()
    finish(native_dir,dict(controls=refs,forward=0));print(verified(native_dir))
def audit_all():
    locally(joined.run,style=j1)(model24,SimpleNamespace(out=history))
if __name__=='__main__':
    import sys
    for arg in sys.argv[1:]:dict(tests=tests,native=native,audit=audit_all)[arg]()
