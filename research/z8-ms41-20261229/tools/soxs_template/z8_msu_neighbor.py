"""MS52. Falsify an already observed neighbour; no additional parameter choice."""
from .z8_msu_audit_r2 import *
W=H/'07-neighbor'
key='46b'
def worker(c):
    k=key;anchor=get(c,'D')
    for s in ['half','single','half3','exOil','native']:
        m.d.locally(proof,E=W,late=shifted)(c,k,s)
        print(c,s,flush=True)
    eq=m.d.locally(counter.match,U=W)(c,k,'D','full')
    tab(W/f'match-{c}.csv',[eq])
    masks=counter.cuts(k);groups={};out=[]
    for label,segs in masks.items():
        token=tuple(segs)
        if token not in groups:
            route=[spec[k]]*N
            for l,r in segs:route[l:r]=[Policy()]*(r-l)
            x=full(c,k,route=route)[0]
            name=f'omit-{c}-{label}.npz'
            h.store(W/name,**x);groups[token]=(name,x)
        file,x=groups[token]
        out.append(dict(cost=c,key=k,case=label,file=file,**compare(x,anchor,'full')))
    tab(W/f'withdraw-{c}.csv',out)
def run52():
    valid(A);valid(F);valid(E2)
    lock(W,'52-neighbor',[A,F,P,E2],dict(key=key,events=counter.cuts(key),purpose='46b为事前95%邻档，主压回报均略高于MS02，已知入篮后落后。补齐其余执行验证，等平均敞口、最大与前三段切回。事后诊断不重选参数。'),versions)
    with ProcessPoolExecutor(2)as pool:list(pool.map(worker,COST))
    results=[];risk=[]
    for c in COST:
        for s in scenes:
            x=resolve(key,c,s)if s in ('normal','stuck')else eng.load(W/f'{s}-{c}-{key}.npz')
            y=data('D',c,s)
            results.append(dict(cost=c,case=s,key=key,**a.stressrow(x,y,s)))
            if s=='native':continue
            for mult in (1.1,1.3,1.5):
                v=sheet(y,mult)
                for stage,p in sheet(x,mult).items():
                    risk.append(dict(cost=c,case=s,key=key,stage=stage,stress=mult,**conditioned(p,v[stage])))
    tab(W/'performance.csv',results);tab(W/'risk.csv',risk)
    done(W,extra='46b')
if __name__=='__main__':
    try:run52()
    except Exception as e:fail(W,e);raise
