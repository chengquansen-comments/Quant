"""MS166. Paired replay, block withdrawal and chronological selection."""
from .z8_mtm_risk import *
nearM={'166L':.75,'166H':1.25}
mays=['2026-05-12','2026-05-15']
@lru_cache(None)
def routeM(method):
    keys=[B,*trials]
    nav={(c,k):pathM(c,k)['nav']for c in costs for k in keys}
    seq=[B]*1300;folds=[]
    for j in range(525,N,126):
        l=0 if method=='expand' else j-525
        stop=min(j+126,N)
        def score(k):
            def cm(x):
                y=x[l:j-20]
                return ((y[-1]/y[0])**(365.25/(days[j-21]-days[l]))-1)/max(1.e-12,max(1-y/np.maximum.accumulate(y)))
            return min(cm(nav[c,k])for c in costs)
        key=max(keys,key=score)
        seq[j-cut:stop-cut]=[key]*(stop-j)
        folds.append(dict(method=method,first=dates[j],last=dates[stop],train=dates[l],lock=dates[j-21],n=stop-j,choice=key,**{k:score(k)for k in keys}))
    return seq,folds
def maskM():
    out={f'166E{n+1:02}':[(i,j)]for n,(i,j)in enumerate(breaks)}
    for c in costs:
        diff=np.diff(np.log(pathM(c,subject())['nav']/pathM(c,B)['nav']))
        best=sorted([(i,j)for i,j in breaks if i>=cut and diff[i:j].sum()>1.e-10],key=lambda p:-diff[slice(*p)].sum())
        for n in [1,3]:
            if len(best)>=n:out[c+str(n)]=sorted(best[:n])
    return out
def validation(c):
    key=subject();reg=params(key)
    x=pathM(c,key);y=pathM(c,B)
    base=table(timing,c+'-normal-stages')[:-1]
    reports=[];cache={}
    def hashgear(a):return np.round(np.array(a),12).tobytes()
    cache[hashgear([float(t['used'])for t in base])]=(y,B)
    core=table(mpath(key),c+'-'+key+'-stages')[:-1]
    cache[hashgear([float(t['used'])for t in core])]=(x,key)
    def solve(label,typ,seq,force=False):
        apply=Overlay(seq)
        def actual(v,h,p):
            proposed=apply(v,h,p)
            return v['base'] if force and v['day']in mays else proposed
        # Equivalent daily gear paths keep all three books unchanged. Reuse only exact duplicates.
        obs=[];vec=[];prior=1.
        for row in base:
            q={n:float(row[n]) for n in ['base','prior','normal','mark','d1','d3','d5','d10','d20']}
            q.update(day=row['day'],i=len(obs))
            prior=actual(q,obs,prior);vec.append(prior);obs.append(q)
        sig=hashgear(vec)
        if sig not in cache:
            apply=Overlay(seq)
            u,notes=clock_pass(c,label,'normal',actual)
            np.testing.assert_allclose([r['used'] for r in notes[:-1]],vec,atol=1.e-12,rtol=0.)
            v=execute_book(c,label,single,u,1.075)[0]
            ix=next((i for i in range(1300)if abs(vec[i]-float(core[i]['used']))>1.e-12),1300)
            np.testing.assert_allclose(v['nav'][:cut+ix+1],x['nav'][:cut+ix+1],rtol=1.e-10)
            storepath(testsM,c+'-'+label,v)
            cache[sig]=(v,label)
            print(c,label,flush=True)
        v,name=cache[sig]
        ref=load(may/f'{c}-158D12-raw.npz') if force else y
        count=sum(abs(vec[i]-float(core[i]['used']))>1.e-10 for i in range(1300))
        for ph,(l,r)in segments.items():
            info=metric(v,ref,l,r)
            other=metric(ref,ref,l,r)
            reports.append(dict(cost=c,case=label,typ=typ,path=name,ref='158D12' if force else B,phase=ph,steps=count,baseDD=other['dd'],refCM=other['calmar'],refCAGR=other['cagr'],**info))
    for label,w in nearM.items():solve(label,'neighbor',[replace(reg,strength=w)]*1300)
    solve('166May','may',[Design()if r['day']in mays else reg for r in base])
    solve('166both','both',[reg]*1300,True)
    for method in ['expand','roll']:
        seq,folds=routeM(method)
        models={k:params(k)for k in set(seq)}
        solve(method,'walk',[models[k]for k in seq])
    for label,pairs in maskM().items():
        seq=[reg]*1300
        for i,j in pairs:
            l=max(i,cut);r=max(j,cut)
            seq[l-cut:r-cut]=[Design()]*(r-l)
        solve(label,'event' if label.startswith('166E')else 'best',seq)
    save(testsM,'test-'+c,reports)
def run():
    if check(testsM):return
    assert all(check(d) for d in rounds)
    masks=maskM()
    freeze(testsM,'166-replay',[planM,*rounds,timing,may],dict(selected=subject(),groups=masks,dates=mays,walk=[routeM(n)[1]for n in ['expand','roll']],ids={k:diag(k) for k in masks},strength=nearM,notes='按原倍率逐组切回。166May只撤新规则，166both两边在两次决策同时改回1.4。逐期保留真实库存约束和后续审批反馈。时序按历史六条和正式重选，六条使用首段所选母版，有条件历史检验。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(validation,costs))
        save(testsM,'walk',[r for method in ['expand','roll'] for r in routeM(method)[1]])
        end(testsM,'依次撤回及重选，未变化的档位序列复用原结果。',selected=subject())
    except Exception as e:failed(testsM,e);raise
if __name__=='__main__':run()
