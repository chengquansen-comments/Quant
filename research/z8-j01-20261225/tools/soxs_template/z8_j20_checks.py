"""Pathwise withdrawals, calendar walk-forward, same-reserve cash, basket and native tests."""
from .z8_j20_run import *
from . import z8_j20_run as model20,z8_jrob_audit as joined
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
    p.update(strategy_id='Z8.J18-J20-counterfactual',data_visibility=dict(parent=verified(root),previous=verified(original_audit.testdir),code=digest(Path(__file__)),lib=digest(Path(chk.__file__)),alt=verify(transfers.out)))
    freeze(testdir,p)
    state=cached()
    jobs,plans,events=locally(chk.records,primary=primary,root=root,style=j1,refs=refs)()
    for k in primary:
        for idx,(l,r) in enumerate(groups()):
            tag=j1+'/'+str(idx)
            if k+'#'+tag not in plans:
                plan={l:j1,r:k};plans[k+'#'+tag]=plan
                jobs.extend((c,k,tag,plan)for c in cost)
    for k in (j17,cash0):
        jobs.extend((c,k,'cash',None)for c in cost)
        for js in [(0,),(1,),(2,),(3,),(0,1,2,3)]:
            jobs.extend((c,k,'basket'+'+'.join(chk.cross.repl[j]for j in js),js)for c in cost)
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
    p.update(strategy_id='Z8.J18-J20-native',capital=nt.sizes,windows=['2026-07-29','2026-12-10'],data_visibility=dict(parent=digest(root/'protocol.json'),code=digest(Path(__file__)),lib=digest(Path(short0.__file__)),source=verified(original_audit.testdir),tape=verified(du.panel.out)))
    freeze(native_dir,p)
    locally(short0.native,short=probe,home=root,engine=engine,refs=refs,testdir=native_dir)()
    finish(native_dir,dict(controls=refs,forward=0));print(verified(native_dir))
def adjust():
    # Extend the exact historical family, retaining every unselected and failed variant.
    src=inspect.getsource(prev.run)
    anchor='    focus=primary'
    assert src.count(anchor)==1
    src=src.replace(anchor,"""    assert verified(prev.root) and verified(prev.out)
    for c in cost:store0[c].append(get(prev.root,prev.family,c)[start:])
    prior+=prev.family
    assert verified(prior17.root) and verified(prior17.history)
    for c in cost:store0[c].append(get(prior17.root,prior17.family,c)[start:])
    prior+=prior17.family
    assert prior==[r['key'] for r in data(prior17.history,'history')]
    assert prior==[v['key']for v in data(prev.out,'history')]
    focus=primary""").replace("Z8.J12-14-history","Z8.J15-17-history").replace("dict(source=verified(root)","dict(source=verified(root),prior17=verified(prior17.history),lib=digest(Path(prev.__file__))")
    ns=dict(vars(prev),root=root,out=history,primary=primary,family=family,prev=prev,prior17=prior17,__file__=__file__)
    exec(compile(src,'<J15-J17 cumulative>','exec'),ns)
    ns['run']()
def audit_all():
    locally(joined.run,style=j1)(model20,SimpleNamespace(out=history))
if __name__=='__main__':
    import sys
    for arg in sys.argv[1:]:dict(tests=tests,native=native,adjust=adjust,audit=audit_all)[arg]()
