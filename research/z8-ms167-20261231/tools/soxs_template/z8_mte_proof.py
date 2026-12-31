"""MS130 fixed validation: independent scenarios, capital matching and episode replays."""
from .z8_mte_run import *
def lead():return leaders()[-1]
def variants():
    return {'130L':replace(cfg(lead()),credit=.5),'130H':replace(cfg(lead()),credit=1.5)}
def fullnames():return tags|{k:'Z8.MS'+k+'@0.1.0'for k in variants()}
def stresspath(c,k,s):
    if s=='normal':return data(c,k)
    if k in ('124E','39S'):return parent(c,k,s)
    if k=='E':
        u=a.eng.load(z.engine9.n.W1/(('exOil' if s=='omit'else s)+'-'+c+'.npz'))
        return {**u,**z.engine9.splice(u,c)}
    if s=='half':return source(c,k,s)
    return load(file(d5,c,k,s))
def mfile(c,k,s):
    if k in ('124E','39S'):return baseProof.mfile(c,k,s)
    if k=='E':return z.engine9.n.W1/f'intra-{c}-{s}.npz'
    path=paths[k] if s in ('normal','half')else d5
    return path/f'{c}-{k}-{s}-minutes.npz'
def worker(c):
    for k,r in variants().items():
        out=simulate(c,k,r,minute=True)
        persist(d5,c,k,'normal',*out)
    k=lead()
    for case in ['single','half3','stuck','omit']:
        out=simulate(c,k,cfg(k),scene='normal' if case=='omit'else case,minute=case in ('half3','stuck'),omit=case=='omit')
        persist(d5,c,k,case,*out)
    print(c,'stress',flush=True)
def cuts():
    masks={}
    for c in costs:
        diff=np.diff(np.log(data(c,lead())['nav']/parent(c)['nav']))
        for typ,regions in [('event',a.blocks),('fixed',[(l,min(N,l+63))for l in range(cut,N,63)])]:
            plus=sorted([(int(i),int(j)) for i,j in regions if diff[i:j].sum()>1.e-10],key=lambda r:-diff[r[0]:r[1]].sum())
            for n in (1,3):
                if len(plus)>=n:masks[c+typ+str(n)]=sorted(plus[:n])
    masks['known']=[(dates.index(l),dates.index(r))for l,r in [('2021-11-01','2021-12-01'),('2024-02-01','2024-03-01'),('2025-05-01','2025-06-02')]]
    return masks
def decisions(mode):
    series=[cfg('124E')]*1300;segments=[]
    for i in range(505,N,126):
        l=0 if mode=='expand'else i-505
        end=min(N,i+126)
        def value(k):return min(a.z.metric(data(c,k),l,i-1)['calmar']for c in costs)
        selected=max(['124E',*new],key=value)
        series[i-cut:end-cut]=[cfg(selected)]*(end-i)
        segments.append(dict(method=mode,first=dates[i],end=dates[end],train=dates[l],until=dates[i-1],selection=selected,score=value(selected)))
    return series,segments
def store_nav(dest,c,label,x):
    z.store(dest/f'{c}-{label}.npz',**{name:x[name]for name in ['nav','cal','rows','turn']})
def compare(c,key,ref,case,x,y,ph='full'):
    l,r=spans[ph]
    left,right=[oldb.a.stat(o,y,l,r)for o in (x,y)]
    return dict(cost=c,key=key,ref=ref,case=case,phase=ph,relative=left['relative'],cm=left['calmar'],otherCM=right['calmar'],cagr=left['cagr'],otherCAGR=right['cagr'],dd=left['dd'],baseDD=right['dd'],gross=left['gross'],otherGross=right['gross'])
def match(c,k,b):
    def gross(x):return x['rows'][:,3].mean()
    v,w=data(c,k),data(c,b)
    high,low,tag=(v,w,k)if gross(v)>=gross(w)else(w,v,b)
    scale=1.075;best=(abs(gross(v)-gross(w)),scale,high);steps=[]
    for _ in range(4):
        if best[0]<=.001:break
        # Early proxy is frozen, only effective exposure days may be resized.
        amount=high['rows'][109:,4:6].sum()/N
        scale=min(1.075,float(scale*(1-(gross(high)-gross(low))/amount)))
        assert scale>0
        if tag=='E':
            late=a.entry(a.settings())[1](c,'109b','normal',scale=scale)[0]
            high=z.engine9.splice(late,c)
        elif tag=='39S':high=base124.simulate(c,tag,base124.cfg(tag),scale=scale)[0]
        else:high=simulate(c,tag,cfg(tag),scale=scale)[0]
        diff=abs(gross(high)-gross(low))
        steps.append([scale,diff])
        if diff<best[0]:best=(diff,scale,high)
    gap,sz,high=best
    left,right=(high,low)if tag==k else(low,high)
    store_nav(dd,c,'matched-'+b,high)
    return [compare(c,k,b,'match',left,right,ph)|dict(scale=sz,side=tag,attempts=steps,gap=gap,matched=int(gap<=.001))for ph in ['full','pre','post']]
def counterworker(c):
    k=lead();y=parent(c);x=data(c,k)
    rebuilt=simulate(c,k,cfg(k),route=[cfg(k)]*1300)[0]
    compare_path(rebuilt,x)
    eq=[r for b in ['124E','39S','E']for r in match(c,k,b)];save(dd,'match-'+c,eq)
    cache={};records=[]
    def run(route,tag):
        code=tuple(route)
        if code not in cache:
            if all(q==cfg(k)for q in code):v=x
            elif all(q==cfg('124E')for q in code):v=y
            else:v=simulate(c,k,cfg(k),route=route)[0]
            store_nav(dd,c,tag,v)
            cache[code]=v,tag
        return cache[code]
    for name,items in cuts().items():
        route=[cfg(k)]*1300
        for l,r in items:
            assert l>=cut
            route[l-cut:r-cut]=[cfg('124E')]*(r-l)
        v,tag=run(route,name)
        np.testing.assert_allclose(v['nav'][:items[0][0]+1],x['nav'][:items[0][0]+1],rtol=1.e-10)
        records.append(compare(c,k,'124E',name,v,y)|dict(file=tag))
    if records:save(dd,'restore-'+c,records)
    records=[]
    for rule in ('expand','roll'):
        route,parts=decisions(rule);v,tag=run(route,rule)
        np.testing.assert_allclose(v['nav'][:506],y['nav'][:506],rtol=1.e-10)
        for b in ('124E','39S','E'):
            old=parent(c,b)
            met=oldb.a.stat(v,old,505,N)
            records.append(dict(cost=c,case=rule,ref=b,start=dates[505],file=tag,refCM=a.z.metric(old,505,N)['calmar'],**met))
    save(dd,'walk-'+c,records)
    print(c,'replay complete',flush=True)
def execute5():
    assert all(check(p)for p in [plan,*stages])
    with ProcessPoolExecutor(2)as pool:
        for d,fn in [(d5,worker),(dd,counterworker)]:
            if check(d):continue
            if d==d5:
                details=dict(selected=lead(),stresses=['single','half','half3','stuck','omit'],rule='锁定第四轮结果，按原时钟复验延迟、半量、阻塞及去油。正常与加密半量来自筛选轮。预留强度0.5与1.5，不据此改选。')
                parents=[plan,*stages]
            else:
                details=dict(selected=lead(),masks=cuts(),walk={mode:decisions(mode)[1]for mode in ['expand','roll']},rule='仅在指定段恢复原124E申请，保留实际持仓、当前资金与在途。时序从第505个决策后每126日重选，隔一期；因为分组已有历史信息只能作诊断。配平全窗，保留两段剩余误差。')
                parents=[plan,*stages,d5]
            seal(d,'130-'+d.name,parents,details,variants()|{lead():cfg(lead())})
            try:
                list(pool.map(fn,costs))
                finish(d,selected=lead())
            except Exception as exc:failed(d,exc);raise
if __name__=='__main__':execute5()
