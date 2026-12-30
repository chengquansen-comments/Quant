"""Post-selection falsification of the best full-window score. No new policy."""
from .z8_msz_controls import *
W=H/'07-vote'
tag='80'
def work(c):
    k=tag;results=[];pressures=[];withdraw=[]
    for s in ['stuck','half','half3','exOil','native']:
        x,t=late(c,k,s)
        h.store(W/f'{s}-{c}-{k}.npz',**x,**t)
        for b in ['63L','63J']:
            y=raw(c,b,s)
            results.append(dict(cost=c,case=s,ref=b,key=k,**a.stressrow(x,y,s)))
            if s=='native':continue
            for mult in (1.1,1.3,1.5):
                old0=sheet(y,mult)
                for name,vals in sheet(x,mult).items():
                    pressures.append(dict(cost=c,case=s,key=k,ref=b,power=mult,stage=name,**conditioned(vals,old0[name])))
        print(c,k,s,flush=True)
    match=m.d.locally(counter.match,U=W,get=get,resized=scaled)
    eq=[match(c,k,b,'full')for b in ('63L','63J')]
    cache={}
    for label,sp in masks(k).items():
        sig=tuple(map(tuple,sp))
        if sig not in cache:
            path=[models[k]]*N
            for i,t in sig:path[i:t]=[models['69L']]*(t-i)
            x=full(c,k,route=path)[0]
            np.testing.assert_allclose(x['nav'][:sig[0][0]+1],get(c,k)['nav'][:sig[0][0]+1],rtol=1.e-10)
            name=f'omit-{c}-{label}.npz';h.store(W/name,**x);cache[sig]=name,x
        name,x=cache[sig]
        withdraw.append(dict(cost=c,key=k,case=label,file=name,**compare(x,get(c,'63L'),'full')))
    for name,values in [('execution',results),('risk',pressures),('equal',eq),('restore',withdraw)]:tab(W/f'{name}-{c}.csv',values)
def runpost():
    valid(E);valid(K)
    lock(W,'MS80-check',[E,K],dict(events=masks(tag),method='MS80全窗分数最高但压力成本回撤已加深，独立补齐执行、匹配、撤最佳、前三与危机期；不参与主档事前入选或改变结论。'),names)
    with ProcessPoolExecutor(2)as ex:list(ex.map(work,COST))
    done(W,diagnostic=tag)
if __name__=='__main__':
    try:runpost()
    except Exception as e:fail(W,e);raise
