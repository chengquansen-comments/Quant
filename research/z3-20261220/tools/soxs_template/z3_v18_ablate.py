"""Counterfactual event replay. Only disable entry waiting at the original signal births."""
from .z3_v18_replay import *
COMPARE={k:(k,A) for k in GROUPS}|{'wait':(V18,V17)}
def cohorts(ds,plans):
    ids=set()
    for c in COST:
        for k in (V18,V17):
            ids.update((t[2],t[1]) for t in load0(k,c)['stats']['entries'])
    groups=[]
    for i,j in sorted(ids):
        if not groups or i-groups[-1][-1][0]>5 or ds[groups[-1][-1][0]]<HYPE<=ds[i]:groups.append([])
        groups[-1].append((i,j))
    return groups
def tasks0(ds):
    events=read_json(ROOT18/'protocol.json')['parameters']['events']
    jobs=[];record={}
    for label,(k,ctrl) in COMPARE.items():
        v=record[label]=dict(challenger=k,base=ctrl)
        best=set();vals={}
        for c in COST:
            nav,b=[np.array(load0(u,c)['path']['nav']) for u in (k,ctrl)]
            ret=np.diff(np.log(nav/b))
            vals[c]={ds[i]:float(ret[i:j].sum()) for i,j in events}
            best.add(gate.concentration(vals[c])['best'])
        score=lambda pair:sum(vals[c][ds[pair[0]]] for c in COST)
        top=sorted([pair for pair in events if score(pair)>1e-10],key=score,reverse=True)[:3]
        v.update(events=vals,top=top,off=[ds[i] for i,j in events if ds[i] in best])
        pick=[]
        for stop in range(630,len(ds)-1,126):
            def quality(u):
                return min(p.engine.nav_stats(load0(u,c)['path']['nav'][126:stop+1],ds[126:stop+1])['calmar'] for c in COST)
            pick.append((stop+1,min(stop+127,len(ds)),max([ctrl,k,*NEIGH[k]],key=quality)))
        v['walk']=pick
        for c in COST:
            jobs.extend((k,c,'off'+label+ds[i],[(i,j,ctrl)]) for i,j in events if ds[i] in best)
            jobs.append((k,c,'top'+label,[(i,j,ctrl) for i,j in top]))
            jobs.append((k,c,'walk'+label,pick))
    return record,jobs
def run():
    ds,plans=paths()
    record,jobs=tasks0(ds)
    groups=cohorts(ds,plans)
    for i,group in enumerate(groups):
        for c in COST:jobs.append((V18,c,'drop'+str(i),[],group))
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        run_batch(jobs,pool)
        scores=[]
        for j,group in enumerate(groups):
            scores.append([float(load0(V18,c)['stats']['pnl']-load0(V18,c,'drop'+str(j))['stats']['pnl']) for c in COST])
        selections={};more=[]
        for lab in ('all','pre','post'):
            positive=[j for j,vals in enumerate(scores) if sum(vals)>1e-7 and (lab=='all' or (ds[groups[j][0][0]]<HYPE)==(lab=='pre'))]
            selections[lab]=sorted(positive,key=lambda j:sum(scores[j]),reverse=True)[:3]
            for c in COST:
                removed=[t for j in selections[lab] for t in groups[j]]
                more.append((V18,c,'joint'+lab,[],removed))
        run_batch(more,pool)
    atomic_write(ROOT18/'ablation.json',canonical(dict(record=record,groups=groups,scores=scores,selections=selections,code=digest(Path(__file__)))))
if __name__=='__main__':run()
