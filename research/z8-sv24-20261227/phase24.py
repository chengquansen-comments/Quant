"""Exploratory prequential diagnostics only, no trading or new score-based policy."""
from durability import *
from lens24 import primary,combo
def compare(events):
    out=defaultdict(list)
    with np.load(primary/'paths.npz')as z:ds=z['dates'].tolist()[-1301:]
    with np.load(events)as z:phase=z['phase'];r=np.diff(z['sector'])
    def energy(h,i):
        if i<h:return 'na'
        a=r[i-h:i]
        return '+'if (a*abs(a)).sum()>0 else '-'
    for c in ('main','stress'):
        done=sorted([q for q in label(c)if q['source']=='first'and q['complete']],key=lambda q:q['signal'])
        for q in done:
            i=ds.index(q['signal'])
            q['phase']=int(phase[i]);q['direction']=energy(5,i)+energy(21,i)
        for target in ('continuous','authorized','increased'):
            for feature in ('phase','direction'):
                values=[]
                for v in done:
                    prev=[x for x in done if x[target]!=None and (x['end_day'] if target=='increased' else x['end_signal'])<v['signal']]
                    if len(prev)<20 or v[target]==None:continue
                    part=[x for x in prev if x[feature]==v[feature]]
                    def prob(source):return (.5+sum(y[target]for y in source))/(1+len(source))
                    p=prob(part);p0=prob(prev)
                    values.append(dict(cost=c,target=target,feature=feature,signal=v['signal'],leg=v['leg'],week=v['week'],n=len(part),y=v[target],base=p0,p=p,error=(p-v[target])**2,delta=(p-v[target])**2-(p0-v[target])**2))
                w=defaultdict(list)
                for v in values:w[v['week']].append(v['delta'])
                out['extra_probabilities']+=values
                out['extra_scores'].append(dict(cost=c,target=target,feature=feature,n=len(values),weeks=len(w),thin=sum(v['n']<5 for v in values),brier=ap([v['error']for v in values]),difference=ap([v['delta']for v in values]),equal_week=ap([ap(u)for u in w.values()])))
    return out
if __name__=='__main__':
    f=combo/'events.npz'
    if not f.exists():f=combo.parents[1]/'z8-sv23_20261227/portfolio/events.npz'
    emit(compare(f),True)
