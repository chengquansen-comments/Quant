"""Fixed weekly populations, live-path selection and retrospective uncertainty checks."""
from durability import *
from lens24 import primary,m
def match(e):
    return (e['week'],int(e['leg']),e['asset'])
def kweek(day):return '%04d-%02d'%iso(day)
def diff(q,y):
    a=[t[y] for t in q if t['deep']]
    b=[t[y] for t in q if not t['deep']]
    return ap(a)-ap(b) if a and b else None
def intervals(done,c,source,tab):
    # Preserve complete calendar weeks, simultaneous legs and short clusters. Descriptive only.
    rng=np.random.default_rng(2401)
    weeks=sorted(set(kweek(q['day'])for q in read(H/'base_demand.csv')if q['cost']==c))
    ix={w:i for i,w in enumerate(weeks)};n=len(weeks)
    draws=(rng.integers(0,n,(3000,(n+3)//4,1))+np.arange(4))%n
    draws=draws.reshape(3000,-1)[:,:n]
    for target in ('continuous','authorized','increased'):
        all0=[q for q in done if q[target] is not None]
        matrix=np.zeros((len(weeks),4))
        for q in all0:
            a=2*q['deep'];matrix[ix[q['week']],a]+=1;matrix[ix[q['week']],a+1]+=q[target]
        sims=matrix[draws].sum(1)
        ok=(sims[:,0]>0)&(sims[:,2]>0)
        samples=sims[ok]
        d=samples[:,3]/samples[:,2]-samples[:,1]/samples[:,0]
        by_lead=[([q for q in all0 if q['lead']==l],l)for l in sorted(set(q['lead'] for q in all0))]
        adjusted=[(len(qq),diff(qq,target))for qq,l in by_lead if diff(qq,target)is not None]
        tab['intervals'].append(dict(cost=c,population=source,outcome=target,n=len(all0),weeks=len(set(q['week']for q in all0)),gap=diff(all0,target),
           lower=np.quantile(d,.025),upper=np.quantile(d,.975),valid=len(samples),matched_n=sum(n for n,_ in adjusted),
           by_lead=div(sum(n*v for n,v in adjusted),sum(n for n,_ in adjusted))))
        for y in sorted(set(q['year']for q in all0)):
            sample=[q for q in all0 if q['year']!=y]
            tab['drop_year'].append(dict(cost=c,population=source,outcome=target,year=y,n=len(sample),gap=diff(sample,target)))
def analyze():
    tab=defaultdict(list)
    observed=read(H/'episodes.csv')
    cfg=m.read(primary/'protocol.json')
    keys=[k for k in cfg['variants']if k.startswith(('Z8.SV23','Z8.SV24'))]
    aux,paths=m.reader(primary)
    dates=aux['dates'][-1301:].tolist()
    for c in ('main','stress'):
        series=label(c)
        for pop in ('first','first_attempt'):
            fixed=[x for x in series if x['source']==pop and x['complete']]
            intervals(fixed,c,pop,tab)
        fixed=[x for x in series if x['source']=='first_attempt'and x['complete']]
        origin={match(x):x for x in fixed}
        assert len(origin)==len(fixed)
        restored={(x['leg'],x['signal']):x for x in read(H/'attempts.csv')if x['cost']==c}
        for x in series:
            if x['source']=='attempt':
                y=restored[str(x['leg']),x['signal']]
                tab['baseline_bridge'].append(dict(cost=c,signal=x['signal'],day=x['day'],leg=x['leg'],asset=x['asset'],complete=x['complete'],
                     authorized=x['authorized'],advanced=x['advanced'],increased=x['increased'],outcome=y['outcome']))
        for key in keys:
            case=paths[c,key,'normal'];demand=json.loads(case['probes'].item())
            for x in demand:
                assert x['signal']<x['day'] and x['streak']>=1 and x['seen']>=1-1e-8
                assert x['depth']==x['seen'] and x['streak']==x['today']
                tab['decisions'].append(dict(cost=c,**x))
            p=[q for q in observed if q['cost']==c and q['key']==key and q['case']=='normal']
            byweek=defaultdict(list)
            for q in p:byweek[kweek(q['day']),int(q['leg']),q['asset']].append(q)
            # No dropping the unselected weeks. A later retry in the same leg and week still counts.
            counts=Counter();true_n=sum(q['authorized']for q in fixed)
            for group,z in sorted(origin.items()):
                curr=sorted(byweek.get(group,[]),key=lambda t:t['signal'])
                sent=bool(curr)
                fill=any(float(q['early_total'])>0 for q in curr)
                actual=any(float(q['cap']or 0)>0 for q in curr)
                y=z['authorized']
                tag='none'if not sent else ('earlier'if curr[0]['signal']<z['signal']else 'same'if curr[0]['signal']==z['signal']else 'later')
                counts['sent']+=sent;counts['qualified']+=y and sent;counts['filled']+=fill;counts['active']+=actual
                counts['late']+=tag=='later';counts['late_good']+=y and tag=='later'
                counts['paid_good']+=y and fill;counts['opposed']+=fill and not y
                tab['fixed_pool'].append(dict(cost=c,key=key,week=z['week'],leg=z['leg'],asset=z['asset'],sv23_signal=z['signal'],
                   lead=z['lead'],reference_authorized=y,reference_increase=z['increased'],signal=curr[0]['signal']if curr else '',
                   timing=tag,sent=int(sent),filled=int(fill),credited=int(actual)))
            tab['coverage'].append(dict(cost=c,key=key,total=len(fixed),positive=true_n,requests=counts['sent'],matched=counts['qualified'],
                missed=true_n-counts['qualified'],unneeded=counts['sent']-counts['qualified'],precision=div(counts['qualified'],counts['sent']),
                recall=div(counts['qualified'],true_n),later=counts['late'],later_positive=counts['late_good'],early=counts['filled'],
                early_positive=counts['paid_good'],early_negative=counts['opposed'],attached=counts['active'],
                new_weeks=sum(k not in origin and k[0]!=kweek(dates[-1])for k in byweek)))
            # Module-level early notional in units of the local tolerance, without adding capital across legs.
            audit=json.loads(case['journal'].item())
            scale={(a['leg'],a['signal']):a['threshold']for a in audit if a['role']=='pilot'}
            for bucket in ('all','authorized','not_attached'):
                stats=[]
                for q in p:
                    if not float(q['early_total']) or q['outcome']=='incomplete':continue
                    ok=float(q['cap'] or 0)>0
                    if bucket!='all'and ((bucket=='authorized')!=ok):continue
                    f=float(q['early_total'])/scale[int(q['leg']),q['signal']]
                    j=dates.index(q['day']);i=j+1
                    while i<len(dates)and iso(dates[i])==iso(dates[j]):i+=1
                    stats.append((f,min(i,len(dates)-1)-j))
                tab['reserve_use'].append(dict(cost=c,key=key,group=bucket,n=len(stats),mean_size=ap([q for q,s in stats]),
                   mean_lead=ap([s for q,s in stats]),total_unit_sessions=sum(q*s for q,s in stats)))
    return tab
if __name__=='__main__':emit(analyze(),True)
