"""Frozen-event and walk-forward replays. Switch only the overlays, carry real simulated inventory."""
from .z8_wx07_monotone import *
def path(k,c,s='normal'):
    return out/'parts'/f'{c}-{k}-{s}.npz'
def check_paths():
    for r in data(out,'index'):
        assert digest(out/'parts'/r['file'])==r['sha256']
def compute(task):
    c,k,tag,sch=task
    y=execute(c,k,sch=sch)
    return y.nav,y.calendar
def run():
    test.mkdir(exist_ok=True);check_paths()
    ds=read_json(du.signal.sleeves/'ledger.json')['main']['dates']
    values={(k,c):np.load(path(k,c))['nav']for k,c in product(names,cost)}
    tasks=[];events=[];walk=[]
    def add(k,tag,sch):
        for c in cost:tasks.append((c,k,tag,sch))
    for k in center:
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
    for n in (0,504):
        sch={}
        for i in range(631,1300,126):
            left=max(126,i-1-n)if n else 126
            score=lambda k:min(gate.engine.nav_stats(values[k,c][left:i],ds[left:i])['calmar'] for c in cost)
            k=max(main,key=score);sch[i]=k
            walk.append(dict(window=n,first=ds[left],last=ds[i-1],start=ds[i],end=ds[min(i+126,1300)],key=k))
        add('J01','walk'+str(n),sch)
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX08-monotone-check',data_visibility=dict(parent=verified(out),script=digest(Path(__file__))))
    p['parameters'].update(tasks=tasks,walk=walk)
    freeze(test,p);rowsave(test,'walk.csv',walk);rowsave(test,'events.csv',events)
    print('replays',len(tasks),flush=True)
    nav=[];cal=[];table=[]
    with ProcessPoolExecutor(4,initializer=base.boot,initargs=(base.prepare(),))as pool:
        for i,(v,d) in enumerate(pool.map(compute,tasks)):
            c,k,tag,sch=tasks[i];b=values['J01',c]
            start=631 if tag.startswith('walk')else 0
            va,vb=[gate.engine.nav_stats(x[start:],ds[start:])for x in (v,b)]
            table.append(dict(i=i,cost=c,key=k,tag=tag,rel=(1.+va['total'])/(1.+vb['total'])-1,dcal=va['calmar']-vb['calmar'],dd=max(1-d/np.maximum.accumulate(d))))
            nav.append(v);cal.append(d)
            if i%32==0:print('step',i,flush=True)
    store(test/'paths.npz',dates=ds,nav=np.stack(nav),cal=np.stack(cal))
    rowsave(test,'replays.csv',table)
    finish(test,dict(paths=len(table),forward=0));print(verified(test))
if __name__=='__main__':run()
