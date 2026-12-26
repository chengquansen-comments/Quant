"""Confirm the 95th percentile time and fixed controls as explicitly post-hoc checks. No new parameters."""
from .z8_wx12_check import *
from . import z8_wx12_baskets as nb,z8_wx12_calendar as caltest,z8_j31_verify as raw31
from .z8_wx03_review_r2 import risk
added=['K95','T95']
addendum=R/'z8-wx12-neighbors_20261226'
def late_path(k,c,s='normal'):
    return addendum/'parts'/f'{c}-{k}-{s}.npz' if k in added and s!='normal'else path(k,c,s)
def job(task):
    c,k,tag,sch=task
    if tag in cases:
        row=fixed.locally(full,out=addendum,path=late_path)((c,k,tag))
        return row
    if tag.startswith('calendar'):
        return caltest.rerun((c,k,tag.split('-')[1]))
    if tag.startswith('basket'):
        return nb.alt((c,k,sch))
    return compute(task)
def run():
    (addendum/'parts').mkdir(parents=True,exist_ok=True)
    check_paths()
    ds=read_json(du.signal.sleeves/'ledger.json')['main']['dates']
    values={(k,c):np.load(path(k,c))['nav']for k,c in product(names,cost)}
    tasks=[];events=[];walk=[]
    def add(k,tag,sch):
        for c in cost:tasks.append((c,k,tag,sch))
    for k in added:
        masks={(i,)for i in range(len(regions))}
        for c in cost:
            x=np.log(values[k,c]/values['J01',c])
            scores=[float(x[r]-x[l])for l,r in regions]
            win=[idx for idx in sorted(range(len(scores)),key=lambda i:-scores[i])if scores[idx]>1.e-12]
            if win:masks.add(tuple(sorted(win[:3])))
            for i,(l,r) in enumerate(regions):
                events.append(dict(key=k,cost=c,i=i,start=ds[l],end=ds[r],credit=scores[i],rank=win.index(i)+1 if i in win else 0))
        for mask in sorted(masks):
            sch={}
            for m in mask:
                l,r=regions[m];sch[l]='J01';sch[r]=k
            add(k,'omit-'+'-'.join(map(str,mask)),sch)
        for yr in sorted(set(s[:4]for s in ds[:-1])):
            ts=[i for i,d in enumerate(ds[:-1])if d.startswith(yr)]
            add(k,'year-'+yr,{min(ts):'J01',max(ts)+1:k})
        # Ex-post calendar days supplement pre-specified crisis groups. Same days withdrawn under both costs.
        drop=set()
        for c in cost:
            contrib=np.diff(np.log(values[k,c]/values['J01',c]))
            hh=[int(a)for a in np.argsort(-contrib)if contrib[a]>1.e-10][:3]
            if len(hh)==3:drop.add(tuple(sorted(hh)))
        for idx in sorted(drop):
            sch={i:'J01' for i in idx}
            sch.update({i+1:k for i in idx if i+1 not in idx})
            add(k,'dates-'+'-'.join(map(str,idx)),sch)
    for c,k in product(cost,added):
        tasks.extend((c,k,s,{})for s in cases[1:])
        tasks.extend((c,k,'calendar-'+h,{})for h in ['J01','B50'])
        tasks.extend((c,k,'basket'+'+'.join(base.chk.cross.repl[i]for i in idx),idx)for idx in [(0,),(1,),(2,),(3,),(0,1,2,3)])
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX12-neighbors',data_visibility=dict(source=verified(out),script=digest(Path(__file__)),calendar=verified(clocktest.challenge)))
    p['parameters'].update(tasks=tasks,posthoc=added,reason='观察到K95和T95的双成本相对终值及极端冲击表现后，对这两个原邻档补做同标准撤回、延迟、部分成交、受阻、原生与虚拟篮子。不得改写初始选择族及走步选择。')
    freeze(addendum,p);print('extra',len(tasks),flush=True)
    parts=[];events0=[];natives=[];prices=[];equity=[];dates0=[];calendars=[]
    def save(c,k,t,v,q,l=0,d=0):
        natives.append(dict(i=len(prices),cost=c,key=k,group=t,total=v[-1]/v[l]-1,dd=risk(q[d:])['dd'],start=l))
        prices.append(v);equity.append(q)
    with ProcessPoolExecutor(3,initializer=base.boot,initargs=(base.prepare(),))as pool:
        for i,(task,returned)in enumerate(zip(tasks,pool.map(job,tasks))):
            c,k,tag,sch=task
            if i%30==0:print('neighbors',i,flush=True)
            if tag in cases:
                parts.append(returned);continue
            if tag.startswith('calendar'):
                rec=dict(cost=c,key=k,anchor=tag.split('-')[1])
                calfile='calendar'+str(len(dates0))
                store(addendum/(calfile+'.npz'),**returned)
                dates0.append(dict(**rec,path=calfile+'.npz'))
                continue
            v,d=returned
            if tag.startswith('basket'):save(c,k,tag,v,d);continue
            b=values['J01',c]
            va,vb=[gate.engine.nav_stats(z,ds)for z in (v,b)]
            events0.append(dict(i=len(calendars),cost=c,key=k,tag=tag,rel=v[-1]/b[-1]-1,dcal=va['calmar']-vb['calmar'],dd=risk(d)['dd']))
            calendars.append((v,d))
    base.boot(base.prepare(two=True))
    for c,k in product(cost,added):
        y=execute(c,k)
        assert not any(t[2]==3 for t in y.source['requests'])
        save(c,k,'two',y.nav,y.calendar,982,1430)
    raw31.prepare_native()
    for c,k,ledger in product(cost,added,[False,True]):
        f,fees=nt.exec_fn('liquid');fees[0]=nt.ctx[c].fee
        a,t=execute(c,k,native=(nt.sl,nt.dates,nt.tape,nt.ctx[c],f,size),continuous=ledger)
        save(c,k,'compound' if ledger else 'fixed',a['nav'],a['calendar'])
    rowsave(addendum,'index.csv',parts);rowsave(addendum,'replays.csv',events0);rowsave(addendum,'compare.csv',natives)
    rowsave(addendum,'calendar.csv',dates0)
    store(addendum/'paths.npz',nav=np.stack([v for v,d in calendars]),cal=np.stack([d for v,d in calendars]))
    store(addendum/'baskets.npz',**{'nav'+str(i):v for i,v in enumerate(prices)},**{'cal'+str(i):v for i,v in enumerate(equity)})
    finish(addendum,dict(paths=len(tasks)+12,forward=0));print(verified(addendum))
if __name__=='__main__':run()
