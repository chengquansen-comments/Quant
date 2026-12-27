"""Descriptive cycle and direction splits, never passed to the replay."""
from durability import *
from lens24 import primary,combo
def calculate(events):
    tab=defaultdict(list)
    with np.load(primary/'paths.npz')as z:ds=z['dates'].tolist()[-1301:]
    ix={d:i for i,d in enumerate(ds)}
    with np.load(events)as z:sector=z['sector'];phase=z['phase']
    assert len(phase)==1300
    r=np.diff(sector)
    for c in ['main','stress']:
        done=sorted([q for q in label(c)if q['source']=='first'and q['complete']],key=lambda v:v['signal'])
        for v in done:
            i=ix[v['signal']]
            v['cycle']=['修复','扩张','转弱','收缩'][phase[i]]
            if i<21:
                v['potential']='预热不足'
                continue
            def balance(h):
                a=r[i-h:i]
                return np.sqrt(np.mean(a.clip(min=0)**2))-np.sqrt(np.mean(a.clip(max=0)**2))
            v['potential']=('上' if balance(5)>0 else '下')+('上'if balance(21)>0 else '下')
        for kind in ['cycle','potential']:
            for name in sorted(set(x[kind]for x in done)):
                q=[x for x in done if x[kind]==name]
                tab['states'].append(dict(cost=c,dimension=kind,category=name,**quality(q)))
        for target in ['continuous','authorized','increased']:
            for key in ['base','deep','clock','clock_depth']:
                def bucket(x):
                    d=date.fromisoformat(x['day']).weekday()
                    return {'base':(), 'deep':(x['deep'],), 'clock':(d,), 'clock_depth':(d,x['deep'])}[key]
                samples=[]
                for v in done:
                    if v[target] is None:continue
                    known=[x for x in done if x[target] is not None and (x['end_day'] if target=='increased'else x['end_signal'])<v['signal']]
                    if len(known)<20:continue
                    prev=[x for x in known if bucket(x)==bucket(v)]
                    pred=(.5+sum(o[target]for o in prev))/(len(prev)+1)
                    samples.append(dict(cost=c,target=target,method=key,week=v['week'],leg=v['leg'],d=v['signal'],
                      n=len(prev),p=pred,y=v[target],squared_error=(v[target]-pred)**2))
                tab['prior_scores']+=samples
                week=defaultdict(list)
                for x in samples:week[x['week']].append(x['squared_error'])
                tab['forecast'].append(dict(cost=c,target=target,method=key,n=len(samples),thin=sum(x['n']<5 for x in samples),
                    brier=ap([x['squared_error']for x in samples]),equal_week=ap([ap(y)for y in week.values()])))
    return tab
if __name__=='__main__':
    path=combo/'events.npz'
    if not path.is_file():path=combo.parents[1]/'z8-sv23_20261227/portfolio/events.npz'
    emit(calculate(path),True)
