"""Seal the inside account pairs and transmit recomputed inputs to the J01 conditional ledger."""
import replay31 as study
from replay31 import *
import carry25 as link
import seal_sv
from types import SimpleNamespace as Box
from tools.soxs_template import z3_short_lots as tier
from pathlib import Path
acct=home/'combined'
modes=scenarios+['fixed','native','stuck','thin','cross5','overlap']
def seal():
    freeze(run,protocol())
    stamp=digest(run/'protocol.json')
    summary=[];arrays={}
    for c in costs:
        for k in specs:
            label=names[k].split('-')[-1].split('@')[0]
            for t in scenarios:
                with np.load(run/'parts'/(c+'_'+label+'_'+t+'.npz'))as z:
                    assert z['stamp'].item()==stamp
                    record=json.loads(z['meta'].item())
                    assert (record['cost'],record['baseline'],record['case'])==(c,k,t)
                    if 'dates'not in arrays:arrays['dates']=z['dates']
                    np.testing.assert_array_equal(z['dates'],arrays['dates'])
                    i=len(summary);summary.append(dict(i=i,**record))
                    for n in z.files:
                        if n not in ('stamp','dates','meta'):arrays[str(i)+'_'+n]=z[n]
    write_frozen(run/'index.json',summary)
    npstore(run,'paths',**arrays)
    save(run,'checks',summary)
    seal_sv.finish(run,dict(pairs=len(summary),matches=sum(bool(t['match'])for t in summary),orders=False,promotion=False,
                            finalizer=digest(Path(__file__))))
def policy_port():
    old=load(lean.ROOT/'portfolio/protocol.json')
    reg=link.wx.registration.configuration()
    assert reg['strategy']==link.J and not reg['orders_enabled']
    return dict(strategy_id='Z8.SV31-J01',strategy_version='0.1.0',baseline=link.J,controls=list(map(link.version,specs)),
        variants={paired(n):link.version(k)for k,n in names.items()},parameters=dict(scenarios=modes),
        capital=old['capital'],costs=old['costs'],windows=old['windows'],
        execution=old['execution'],data_visibility=dict(previous=hashes(run),refs={n:hashes(lean.ROOT/n)for n in ['portfolio','check-linked']},
         scripts={p.name:digest(p)for p in (Path(__file__),Path(link.__file__),Path(link.s.__file__),Path(link.sv.__file__))}),
        scoring='固定旧J01上游，使用新重放的独立仓输入重新跑三仓，逐日比较净值、日历路径、目标、实仓、成交、毛敞口、成本与三仓净贡献。经济路径复核，不做选版。')
def read_inner(_):
    v,data=mm.reader(run)
    keep={}
    for (c,k,t),row in data.items():
        record=next(q for q in load(run/'index.json')if q['cost']==c and q['key']==k and q['case']==t)
        keep[c,record['baseline'],t]=dict(x=row['x'],exposure=row['exp'])
    return v,keep
def calc(job):
    c,k,t,kind=job
    new=paired(names[k])
    row=h.clone(link.calc,targetdir=acct)((c,new,t,kind))
    capital=np.full(len(row['held']),75000.) if t in ('fixed','native')else row['nav'][:-1]
    row['pressure']=tier.g.stress(row['held'],tier.g.SEVERE,capital,tier.TABLE)
    return row
def account():
    freeze(acct,policy_port())
    print('portfolio frozen',digest(acct/'protocol.json'),flush=True)
    rec={};out=h.clone(link.prepare,targetdir=acct,included=list(map(link.version,specs)),meas=Box(reader=read_inner),pack=rec)()
    remap={link.version(k):paired(n)for k,n in names.items()}
    plans={(c,remap[k],t):v for (c,k,t),v in rec.items()}
    assert len(plans)==len(specs)*len(costs)*len(scenarios)
    tasks=[(c,k,t,t if t in scenarios else 'normal')for t in modes for k in specs for c in costs]
    rows=[]
    archive={};handles={}
    for tag in ('portfolio','check-linked'):
        src=lean.ROOT/tag
        handles[tag]=np.load(src/'paths.npz')
        archive[tag]={(q['cost'],q['key'],q['case']):q['i']for q in load(src/'index.json')}
    with ProcessPoolExecutor(int(os.environ.get('SV31_WORKERS','2')),initializer=link.boot,initargs=(link.f.prepare(),plans))as pool:
        for i,(job,val)in enumerate(zip(tasks,pool.map(calc,tasks))):
            c,k,t,kind=job
            tag='portfolio' if k in (V,B)else 'check-linked'
            old=link.version(k);num=str(archive[tag][c,old,t])+'_'
            ref={f:handles[tag][num+f]for f in val if f!='pressure'}
            cap=np.full(len(ref['held']),75000.)if t in ('fixed','native')else ref['nav'][:-1]
            ref['pressure']=tier.g.stress(ref['held'],tier.g.SEVERE,cap,tier.TABLE)
            errs={};same=True
            for f in val:
                assert np.all(np.isfinite(val[f]))and np.all(np.isfinite(ref[f]))
                errs['max_'+f]=float(np.max(np.abs(val[f]-ref[f])))
                if not np.allclose(val[f],ref[f],rtol=1.e-10,atol=1.e-10):same=False
                out[str(i)+'_'+f]=val[f];out[str(i)+'_ref_'+f]=ref[f]
            rows.append(dict(i=i,key=paired(names[k]),baseline=old,cost=c,case=t,match=same,**errs))
            if i%10==0:print(i,c,k,t,same,flush=True)
    for w in handles.values():w.close()
    npstore(acct,'paths',**out)
    write_frozen(acct/'index.json',rows);save(acct,'checks',rows)
    seal_sv.finish(acct,dict(pairs=len(rows),matches=sum(q['match']for q in rows),orders=False,promotion=False))
if __name__=='__main__':
    directory,fn={'seal':(run,seal),'account':(acct,account)}[sys.argv[1]]
    try:fn()
    except Exception as e:
        if (directory/'protocol.json').exists()and not (directory/'failed_run.json').exists()and not(directory/'results.json').exists():
            write_frozen(directory/'failed_run.json',dict(protocol_sha256=digest(directory/'protocol.json'),error=str(e)[:360]))
        raise
