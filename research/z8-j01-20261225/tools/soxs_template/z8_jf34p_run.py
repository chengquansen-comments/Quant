"""J01 single-channel and joint semi-volatility comparison."""
import sys
sys.setrecursionlimit(max(5000,sys.getrecursionlimit()))
from .z8_jf34p_inputs_r2 import *
from . import z8_j30_engine as simulator30
@lru_cache(None)
def arrays(c):
    with np.load(inp/(c+'.npz'))as z:
        assert z['dates'].tolist()==du.dates and z['keys'].tolist()==allkeys+attr
        return {n:z[n]for n in z.files if n not in ('dates','keys')}
def state():return prepare()
def engine(c,k,case='normal',schedule=None,native=None,alt=None,amount=size,fixed=True):
    a=arrays(c);ix=(allkeys+attr).index(k)
    if schedule:
        route=np.full(len(du.dates),ix)
        for t,v in sorted(schedule.items()):route[t:]=allkeys.index(v)
        src={n:x[route[:x.shape[1]],np.arange(x.shape[1])]for n,x in a.items()}
    else:src={n:x[ix]for n,x in a.items()}
    du.control[c]={'dyn25':src['dyn25']}
    du.clock[c]=(src['dyn25'],src['semi']);du.turn7[c]=src['turn']
    d=du.ctx[c,'funded'];d.room=src['room'];d.nav=src['reference']
    if native is not None:native[3].room=src['room'][native[0]]
    for q in du.riskbook[c].values():q.update(inv=src['inv'],votes=src['votes'],shares=src['share'])
    v=src['v7']
    if case=='delay':v=np.r_[v[0],v[:-1]]
    fn=simulator30.simulator(amount,fixed)
    facade=SimpleNamespace(observed=lambda:locally(parent.engine,du=SimpleNamespace(settled=SimpleNamespace(replay=fn))))
    env=dict(vars(guard24),du=du,cfg=simulator30.cfg,spec=simulator30.spec,realized_schedule=lambda *a:v,m20=facade,limits=src['lim'],holds=src['pending'])
    code=prior44.bind_engine().replace('if prior_v is not None:',"if prior_v is not None and (native is None or mult[at-1]<1.):")
    needle="common[:4]=old[:4]*row['cratio']"
    assert code.count(needle)==1
    code=code.replace(needle,needle+"""
            fac=limits[src]
            want=common[:4].copy()
            held=np.maximum(0.,carry[:4])/(total-reserve)
            gap=np.maximum(want-held,0.)
            target=np.minimum(want*fac,want-gap*holds[src])
            assert np.all(target>=-1.e-10) and np.all(target<=want+1.e-10)
            prior_sol=np.where(target<want-1.e-12,want*(total-reserve),0.)
            row['f33']=np.stack([want,held,target,gap,np.maximum(target-held,0.),np.maximum(np.minimum(held,want)-target,0.)],axis=1)*(total-reserve)
            common[:4]=target""")
    exec(compile(code,'<JF33 risk limit>','exec'),env)
    return env['engine'](c,j1,case,None,native,alt)
def protocol(idx):
    p=read_json(inp/'protocol.json')
    p.update(strategy_id='Z8.JF34P-replay',data_visibility=dict(signals=verified(inp),baseline=verified(root),engine=digest(Path(simulator30.__file__)),overlay=digest(Path(prior44.__file__)),code=digest(Path(__file__))))
    return p
def task_vol(task):
    c,k,t=task
    compound=t=='compound'
    n=100000 if compound else size
    y=engine(c,k,'normal' if compound else t,amount=n,fixed=not compound)
    if k==j1:
        if compound:
            ix=next(i for i,r in enumerate(data(prev29.root,'metrics'))if(r['key'],r['cost'],r['scenario'])==(k,c,'normal'))
            with np.load(prev29.root/'paths.npz')as z:expect=(z['nav'][ix],z['cal'][ix])
        else:
            idx=next(int(q['i'])for q in data(root,'paths')if(int(q['size']),q['cost'],q['key'],q['scenario'])==(size,c,k,t))
            with np.load(path_no(idx))as z:expect=z['nav'],z['cal']
        for a,b in zip((y.nav,y.calendar),expect):np.testing.assert_array_equal(a,b)
    if k==up:
        u=next(i for i,r in enumerate(data(earlier.runpath,'metrics'))if(r['cost'],r['key'],r['scenario'])==(c,k,t))
        with np.load(earlier.runpath/'paths.npz')as z:
            np.testing.assert_array_equal(y.nav,z['nav'][u]);np.testing.assert_array_equal(y.calendar,z['cal'][u])
    if compound:return y.nav,y.calendar,y.gross,None
    v=diagnostics(y,c,n)
    return y.nav,y.calendar,v['book'][:,8]/size,(v['book'],v['order'].sum((1,2)),v['hold'][:,:,0],v['hold'][:,:,11],np.stack([a['f33'] for a in y.trace]))
def run():
    runpath.mkdir(exist_ok=True);idx=inputs()
    freeze(runpath,protocol(idx))
    ds=panel0()[0]
    tasks=[(c,k,t)for t in [*cases34,'compound']for k in (allkeys+attr if t=='normal' else probe)for c in cost]
    rr=[];curves=[];cal=[];gross=[];tr=[]
    print('frozen',len(tasks),flush=True)
    with ProcessPoolExecutor(3,initializer=boot,initargs=(state(),))as pool:
        for ix0,(task,(v,d,g,aux))in enumerate(zip(tasks,pool.map(task_vol,tasks))):
            c,k,t=task;meta=gate.engine.nav_stats(v,ds)
            rr.append(dict(cost=c,key=k,scenario=t,dd=max(1.-d/np.maximum.accumulate(d)),**meta))
            curves.append(v);cal.append(d)
            if aux is not None:tr.append(aux);gross.append(g)
            if ix0%12==0:print(ix0+1,len(tasks),flush=True)
    rowsave(runpath,'metrics.csv',rr)
    store(runpath/'paths.npz',dates=ds,nav=np.stack(curves),cal=np.stack(cal),gross=np.stack(gross),**{n:np.stack([v[j]for v in tr])for j,n in enumerate(['book','order','hold','coinp','actions'])})
    finish(runpath,dict(count=len(rr),forward=0));print(verified(runpath))
if __name__=='__main__':run()
