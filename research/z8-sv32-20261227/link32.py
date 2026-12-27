"""Propagate only new paths through the J01 engine. Reuse hash-verified SV31 controls."""
from replay32_r2 import *
import carry25 as link
from tools.soxs_template import z3_short_lots as tier
def protocol32():
    p=load(old.home/'combined/protocol.json')
    assert link.wx.registration.configuration()['strategy']==link.J and not link.wx.registration.configuration()['orders_enabled']
    return dict(strategy_id='Z8.SV32-J01',strategy_version='0.1.0',baseline=paired(ref),controls=list(map(paired,controls)),
        variants={paired(k):k for k in dict.fromkeys(controls+keys)},capital=p['capital'],costs=p['costs'],windows=p['windows'],
        parameters=dict(primary=paired(K),secondary=paired(A),family=list(map(paired,keys)),neighbors=list(map(paired,near)),events=events),
        data_visibility=dict(inside=hashes(inside),prior=hashes(old.home/'combined'),code=digest(Path(__file__)),engine=digest(Path(link.__file__))),
        execution=p['execution'],scoring=load(inside/'protocol.json')['scoring'])
def prepare(_):
    z,raw=mm.reader(inside)
    original={v:k for k,v in old.names.items()}
    return z,{(c,original.get(k,k),t):dict(x=x['x'],exposure=x['exp'])for (c,k,t),x in raw.items()}
def calc(job):
    c,k,t,kind=job
    row=h.clone(link.calc,targetdir=portfolio)(job)
    capital=np.full(len(row['held']),75000.)if t in ('fixed','native')else row['nav'][:-1]
    row['pressure']=tier.g.stress(row['held'],tier.g.SEVERE,capital,tier.TABLE)
    return row
def account():
    freeze(portfolio,protocol32())
    print('portfolio frozen',digest(portfolio/'protocol.json'),flush=True)
    rec={}
    remap={link.version(k):paired(n)for k,n in old.names.items()}
    out=h.clone(link.prepare,targetdir=portfolio,included=[*remap,*map(paired,keys)],meas=NS(reader=prepare),pack=rec)()
    plans={(c,remap.get(k,k),t):v for (c,k,t),v in rec.items()}
    tasks=[];rows=[];aliases=[];seen={}
    def add(c,k,t,z,src):
        i=len(rows)
        rows.append(dict(i=i,cost=c,key=k,case=t,src=src))
        for f,y in z.items():
            if not t.startswith(('year','omit','remove3','walk')) or f in ('nav','legs','cal','gross','turn'):
                out[str(i)+'_'+f]=y
    with np.load(old.home/'combined/paths.npz')as z:
        for q in load(old.home/'combined/index.json'):
            c,k,t,i=(q[n]for n in ('cost','key','case','i'))
            add(c,k,t,{f:z[str(i)+'_'+f] for f in ('nav','cal','legs','gross','turn','book','held','target','fees','filled','pressure')},'SV31')
            if t=='normal':
                w,u=plans[c,k,t];v=out[str(len(rows)-1)+'_book']
                mult=(1-v[:,0])*v[:,11]
                np.testing.assert_allclose(out[str(len(rows)-1)+'_target'][:,4:],w[:-1,4:]*mult[:,None],atol=1.e-10)
                np.testing.assert_allclose(out[str(len(rows)-1)+'_legs'][:,1],u*mult,atol=1.e-10)
    for (c,k,t),(w,u) in plans.items():
        if k in remap.values() or t=='early':continue
        signature=(c,hashlib.sha256(w.tobytes()+u.tobytes()).digest())
        if signature in seen:aliases.append(((c,k,t),seen[signature]))
        else:
            seen[signature]=(c,k,t);tasks.append((c,k,t,t))
    for c in costs:
        for t in ['fixed','native','stuck','thin','cross5','overlap']:
            for k in (K,A,L):tasks.append((c,paired(k),t,'normal'))
    print('jobs',len(tasks),'identical',len(aliases),flush=True)
    loc={}
    with ProcessPoolExecutor(int(os.environ.get('SV32_WORKERS','3')),initializer=link.boot,initargs=(link.f.prepare(),plans))as pool:
        for i,(job,v) in enumerate(zip(tasks,pool.map(calc,tasks))):
            c,k,t,_=job;loc[c,k,t]=len(rows)
            add(c,k,t,v,'fresh')
            if i%10==0:print(i,k,t,flush=True)
    for (c,k,t),source in aliases:
        prefix=str(loc[source])+'_'
        add(c,k,t,{n[len(prefix):]:z for n,z in out.items() if n.startswith(prefix)},prefix)
    assert len({(x['cost'],x['key'],x['case'])for x in rows})==len(rows)
    npstore(portfolio,'paths',**out);write_frozen(portfolio/'index.json',rows)
    print('done',len(rows),flush=True)
if __name__=='__main__':
    try:account()
    except Exception as exc:
        if (portfolio/'protocol.json').exists()and not (portfolio/'failed_run.json').exists():
            write_frozen(portfolio/'failed_run.json',dict(protocol_sha256=digest(portfolio/'protocol.json'),error=str(exc)[:300]))
        raise
