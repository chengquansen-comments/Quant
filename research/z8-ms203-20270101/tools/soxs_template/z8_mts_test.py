"""MS187. Paired replay, block withdrawal and chronological selection."""
import sys
sys.setrecursionlimit(4500)
from .z8_mts_risk import *
nearM=nears
mays=['2026-05-12','2026-05-15']
@lru_cache(None)
def routeM(method):
    keys=controls+variantsR()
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
def maskM(ref=B):
    out={f'187E{n+1:02}':[(i,j)]for n,(i,j)in enumerate(breaks)}
    for c in costs:
        diff=np.diff(np.log(pathM(c,subject())['nav']/pathM(c,ref)['nav']))
        best=sorted([(i,j)for i,j in breaks if i>=cut and diff[i:j].sum()>1.e-10],key=lambda p:-diff[slice(*p)].sum())
        for n in [1,3]:
            if len(best)>=n:out[c+str(n)]=sorted(best[:n])
    return out
def validation(c):
    key=subject();reg=spec(key)
    x=pathM(c,key);y=pathM(c,B)
    inner=officialM(c)
    reports=[];cache={(reg,)*1300:(x,key),(LimitS(),)*1300:(y,B)}
    def solve(label,typ,seq,reference=B):
        sig=tuple(seq)
        if sig not in cache:
            v=replayN(c,label,reg,inner,minute=False,route=seq)[0]
            ix=next((i for i,s0 in enumerate(seq)if s0!=reg),1300)
            np.testing.assert_allclose(v['nav'][:cut+ix+1],x['nav'][:cut+ix+1],rtol=1.e-10)
            storepath(checksN,c+'-'+label,v)
            cache[sig]=(v,label)
            print(c,label,flush=True)
        v,name=cache[sig]
        y=pathM(c,reference)
        mother=pathM(c,P)
        count=sum(z0!=reg for z0 in seq)
        for ph,(l,r)in segments.items():
            info=metric(v,y,l,r);other=metric(y,y,l,r)
            reports.append(dict(cost=c,case=label,typ=typ,path=name,ref=reference,vs168=(v["nav"][r]/v["nav"][l])/(mother["nav"][r]/mother["nav"][l])-1.,cm168=metric(mother,mother,l,r)["calmar"],phase=ph,steps=count,baseDD=other['dd'],refCM=other['calmar'],refCAGR=other['cagr'],**info))
    for label,w in nearM.items():solve(label,'neighbor',[replace(reg,cap=reg.cap+w)]*1300)
    solve('187May','may',[LimitS()if d in mays else reg for d in dates[cut:-1]])
    for method in ['expand','roll']:
        seq,_=routeM(method);models={k:spec(k)for k in set(seq)}
        solve(method,'walk',[models[k]for k in seq])
    for label,pairs in maskM().items():
        seq=[reg]*1300
        for i,j in pairs:
            l=max(i,cut);r=max(j,cut)
            seq[l-cut:r-cut]=[LimitS()]*(r-l)
        solve(label,'event' if label.startswith('187E')else 'best',seq)
    for label,pairs in maskM(P).items():
        if label.startswith('187E'):continue
        seq=[reg]*1300
        for i,j in pairs:
            l=max(i,cut);r=max(j,cut)
            seq[l-cut:r-cut]=[spec(P)]*(r-l)
        solve('parent-'+label,'parent',seq,P)
    for label,pairs in maskM(anchors[0]).items():
        if label.startswith('187E'):continue
        seq=[reg]*1300
        for i,j in pairs:
            l=max(i,cut);r=max(j,cut)
            seq[l-cut:r-cut]=[spec(anchors[0])]*(r-l)
        solve('same-'+label,'same',seq,anchors[0])
    save(checksN,'test-'+c,reports)
def run():
    if check(checksN):return
    assert all(check(d) for d in rounds)
    masks=maskM()
    freeze(checksN,'187-replay',[planN,*rounds],dict(selected=subject(),groups=masks,baseline25=maskM(anchors[0]),sameIds={k:diag('187-same-'+k) for k in maskM(anchors[0]) if not k.startswith('187E')},mother=maskM(P),parentIds={k:diag('187-parent-'+k) for k in maskM(P)if not k.startswith('187E')},dates=mays,walk=[routeM(n)[1]for n in ['expand','roll']],ids={k:diag(k) for k in masks},strength=nearM,notes='按原倍率逐组切回。187May 只在 2026 年 5 月 12、15 日恢复原增强预算。逐期保留真实库存约束和后续审批反馈。时序比较全部十项与五对照。窗口外不新增范围。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(validation,costs))
        save(checksN,'walk',[r for method in ['expand','roll'] for r in routeM(method)[1]])
        end(checksN,'依次撤回及重选，完全相同的申请配置序列复用原结果。',selected=subject())
    except Exception as e:failed(checksN,e);raise
if __name__=='__main__':run()