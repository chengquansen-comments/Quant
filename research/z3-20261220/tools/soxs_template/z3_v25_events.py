"""Recovery-cohort reversions and realized rebound diagnostics. Conditions never enter quote paths."""
from .z3_v25_replay import *
from . import z3_v25_replay as study
def run():
    ds,plans=paths();split0=ds.index(HYPE)
    rows=read_json(EPI)['episodes']
    starts=sorted({r['resume_index'] for x0 in rows.values() for r in x0})
    spans=[]
    for i in starts:
        if not spans or i-spans[-1][-1]>5 or spans[-1][-1]<split0<=i:spans.append([])
        spans[-1].append(i)
    pairs={k:(GROUPS[0] if k!=GROUPS[0] else V17) for k in GROUPS}
    jobs=[(k,c,'undo'+str(j),[],[(i,control) for i in group]) for k,control in pairs.items() for c in COST for j,group in enumerate(spans)]
    out={}
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        run_batch(jobs,pool)
        more=[]
        for k,control in pairs.items():
            q0=out[k]=dict(reference=control)
            gain=lambda t,c:load0(k,c)['stats']['pnl']-load0(k,c,'undo'+str(t))['stats']['pnl']
            table=q0['effects']=[[gain(j,c) for c in COST] for j in range(len(spans))]
            for lab in ['full','pre','post']:
                good=[i for i,s0 in enumerate(spans) if sum(table[i])>1e-6 and (lab=='full' or (lab=='pre')==(s0[0]<split0))]
                best=q0[lab]=sorted(good,key=lambda t:sum(table[t]),reverse=True)[:3]
                for n in (1,3):
                    for c in COST:
                        more.append((k,c,lab+str(n),[],[(i,control) for j in best for i in spans[j]]))
        run_batch(more,pool)
    def cash(k,c,tag='fixed'):
        a0=np.array(load0(k,c,tag)['path']['nav'])
        return SIZE*np.diff(a0)/a0[:-1]
    for k,v in out.items():
        for c in COST:
            ctrl=cash(v['reference'],c)
            v[c]={}
            for lab,l,r in [('full',0,len(ds)-1),('pre',0,split0),('post',split0,len(ds)-1)]:
                v[c][lab]=[float((cash(k,c,t)-ctrl)[l:r].sum()) for t in ['fixed',lab+'1',lab+'3']]
    mkt=tape();prices,_,terms=mkt[:3]
    diag={}
    for c,(w,y) in plans.items():
        events=rows[c];diag[c]=[]
        collection={k:cash(k,c) for k in [A,V17,V18,*GROUPS,variant('26-price')]}
        for j,item in enumerate(events):
            i=item['resume_index'];start=terms[i][1]
            q=w[i,:4]/w[i,:4].sum()
            # Outcome-only grouping: never select or cancel any order from this return.
            stop=min(i+3,events[j+1]['resume_index'] if j+1<len(events) else len(ds)-1)
            for l in range(i+1,stop):
                if w[l,:4].sum()<1e-12:stop=l;break
            gains={}
            for h,end in [('one',i+1),('three',stop)]:
                mark=terms[end-1][3]
                move=float(q@(prices[mark-1,:4,3]/prices[start,:4,0]-1))
                gains[h]=dict(move=move,stop=ds[end],profits={k:float(a[i:end].sum()) for k,a in collection.items()})
            diag[c].append(dict(**item,windows=gains))
    atomic_write(ROOT18/'episodes.json',canonical(dict(groups=spans,tests=out,rebounds=diag,code=digest(Path(__file__)))))
    print([(k,v['main']['full']) for k,v in out.items()])
if __name__=='__main__':run()
