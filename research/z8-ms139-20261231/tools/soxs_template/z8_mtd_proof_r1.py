"""MS125 frozen stress, neighboring ceilings, historical event and walk-forward countertests."""
from .z8_mtd_run_r1 import *
from . import z8_mtd_run_r1 as original
failure=dd/'failed_run.json'
dd=home/'06-diagnostics-r1'
def simulate(c,k,model,scene='normal',scale=None,route=None,minute=False,omit=False,parking=None):
    if route is not None:
        # A mixed schedule needs the old instrument panel to be clocked every day.
        # The exact-lean path equals its original, including prices and approvals.
        route=[replace(v,lean=False)for v in route]
    return original.simulate(c,k,model,scene,scale,route,minute,omit,parking)
import os
def lead():return leaders()[-1]
def variants():
    return {'125L':replace(cfg(lead()),ceiling=.70),'125U':replace(cfg(lead()),ceiling=.80)}
def fullnames():return tags|{k:'Z8.MS'+k+'@0.1.0'for k in variants()}
def stresspath(c,k,s):
    if s=='normal':return data(c,k)
    return load(file(d5,c,k,s))
def mfile(c,k,s):
    path=(d1 if k=='39S'else paths[k])if s=='normal'else d5
    return path/f'{c}-{k}-{s}-minutes.npz'
def worker(c):
    for k,r in variants().items():
        out=simulate(c,k,r)
        persist(d5,c,k,'normal',*out)
    for k in ('39S',lead()):
        for case in ['single','half','half3','stuck','omit']:
            seq=cfg(k)
            out=simulate(c,k,seq,scene='normal'if case=='omit'else case,minute=case in ['half','half3','stuck'],omit=case=='omit')
            if k=='39S'and case!='half':compare_path(out[0],parent(c,k,case))
            persist(d5,c,k,case,*out)
    print(c,'independent stress',flush=True)
def cuts():
    masks={}
    for c in costs:
        diff=np.diff(np.log(data(c,lead())['nav']/parent(c)['nav']))
        for typ,regions in [('event',a.blocks),('fixed',[(l,min(N,l+63))for l in range(cut,N,63)])]:
            plus=sorted([(int(i),int(j)) for i,j in regions if diff[i:j].sum()>1.e-10],key=lambda r:-diff[r[0]:r[1]].sum())
            for n in (1,3):
                if len(plus)>=n:masks[c+typ+str(n)]=sorted(plus[:n])
    return masks
def decisions(mode):
    series=[cfg('39S')]*1300;segments=[]
    for i in range(505,N,126):
        l=0 if mode=='expand'else i-505
        end=min(N,i+126)
        def value(k):return min(a.z.metric(data(c,k),l,i-1)['calmar']for c in costs)
        selected=max(['39S',*new],key=value)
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
        high=simulate(c,tag,cfg(tag),scale=scale)[0]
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
    eq=match(c,k,'39S');save(dd,'match-'+c,eq)
    cache={};records=[]
    def run(route,tag):
        code=tuple(route)
        if code not in cache:
            if all(q==cfg(k)for q in code):v=x
            elif all(q==cfg('39S')for q in code):v=y
            else:v=simulate(c,k,cfg(k),route=route)[0]
            store_nav(dd,c,tag,v)
            cache[code]=v,tag
        return cache[code]
    for name,items in cuts().items():
        route=[cfg(k)]*1300
        for l,r in items:
            assert l>=cut
            route[l-cut:r-cut]=[cfg('39S')]*(r-l)
        v,tag=run(route,name)
        np.testing.assert_allclose(v['nav'][:items[0][0]+1],x['nav'][:items[0][0]+1],rtol=1.e-10)
        records.append(compare(c,k,'39S',name,v,y)|dict(file=tag))
    if records:save(dd,'restore-'+c,records)
    records=[]
    for rule in ('expand','roll'):
        route,parts=decisions(rule);v,tag=run(route,rule)
        np.testing.assert_allclose(v['nav'][:506],y['nav'][:506],rtol=1.e-10)
        for b in ('39S','31','E'):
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
                details=dict(selected=lead(),stresses=['single','half','half3','stuck','omit'],rule='同一策略与39S逐场重跑，对照原存档的延迟、半量、阻塞和去油路径。另重演加密半量。三项分钟核验和上限邻档保持原审批。')
                parents=[plan,*stages]
            else:
                details=dict(selected=lead(),masks=cuts(),walk={mode:decisions(mode)[1]for mode in ['expand','roll']},rule='仅在指定段恢复原39S申请，保留实际持仓、当前资金与在途。时序从第505个决策后每126日重选，隔一期；因为分组已有历史信息只能作诊断。配平全窗，保留两段剩余误差。')
                parents=[plan,*stages,d5]
            seal(d,'125-'+d.name,parents,details,variants()|{lead():cfg(lead())})
            try:
                list(pool.map(fn,costs))
                finish(d,selected=lead())
            except Exception as exc:failed(d,exc);raise
if __name__=='__main__':execute5()
