"""MS135 fixed validation: independent scenarios, capital matching and episode replays."""
from .z8_mtf_run import *
def lead():return leaders()[-1]
def variants():
    return {'135L':replace(cfg(lead()),fraction=.125),'135H':replace(cfg(lead()),fraction=.375)}
def fullnames():return tags|{k:'Z8.MS'+k+'@0.1.0'for k in variants()}
def stresspath(c,k,s):
    if s=='normal':return data(c,k)
    if k in ('129E','124E','39S'):return parent(c,k,s)
    if k=='E':
        u=a.eng.load(z.engine9.n.W1/(('exOil' if s=='omit'else s)+'-'+c+'.npz'))
        return {**u,**z.engine9.splice(u,c)}
    if s=='half':return source(c,k,s)
    return load(file(d5,c,k,s))
def mfile(c,k,s):
    if k in ('129E','124E','39S'):return parentProof.mfile(c,k,s)
    if k=='E':return z.engine9.n.W1/f'intra-{c}-{s}.npz'
    path=paths.get(k,d5) if s in ('normal','half')else d5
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
        selected=max(['124E','129E',*new],key=value)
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
    x,y=data(c,k),data(c,b)
    avg=lambda v:v['rows'][:,3].mean()
    high,low,tag=(x,y,k)if avg(x)>avg(y)else(y,x,b)
    src=high;scale=1.075;gap=avg(high)-avg(low);trials=[[scale,gap]]
    best=(gap,scale,high)
    for i in range(6):
        if best[0]<=.00010:break
        deriv=src['rows'][cut:,4:6].sum()/N/1.075
        if len(trials)>1:
            last,old=trials[-2]
            if abs(scale-last)>1.e-9:deriv=np.clip((gap-old)/(scale-last),.20,.90)
        scale=float(np.clip(scale-gap/deriv,.85,1.075))
        if any(abs(scale-t[0])<1.e-9 for t in trials):break
        if tag=='E':
            late=a.entry(a.settings())[1](c,'109b','normal',scale=scale)[0]
            high=z.engine9.splice(late,c)
        elif tag=='39S':high=base124.simulate(c,tag,base124.cfg(tag),scale=scale)[0]
        elif tag in ('124E','129E'):high=parentRun.simulate(c,tag,parentRun.cfg(tag),scale=scale)[0]
        else:
            high=simulate(c,tag,cfg(tag),scale=scale)[0]
        gap=avg(high)-avg(low)
        trials.append([scale,gap])
        if abs(gap)<best[0]:best=(abs(gap),scale,high)
    err,q,v=best
    left,right=(v,low) if tag==k else (low,v)
    store_nav(dd,c,'matched-'+b,v)
    return [compare(c,k,b,'match',left,right,ph)|dict(scale=q,side=tag,attempts=trials,gap=err,matched=int(err<=.00010))for ph in ['full','pre','post']]
def counterworker(c):
    k=lead();y=parent(c);x=data(c,k)
    fills=[];obs=a.tape.flowdetail
    def trace(y):
        fills.append(np.array([[j,h,v,p]for _,j,h,p,v in y.source['fills']],float))
        return obs(y)
    with patch.object(a.tape,'flowdetail',trace):
        rebuilt=simulate(c,k,cfg(k),route=[cfg(k)]*1300)[0]
    assert len(fills)==1
    from .z8_wx06_water import du
    rows=fills[0];idx=np.searchsorted([v[3]for v in du.market[2]],rows[:,1],side='right')
    bought=np.zeros((1300,4));sold=np.zeros_like(bought)
    np.add.at(bought,(idx,rows[:,0].astype(int)),np.maximum(rows[:,2],0.))
    np.add.at(sold,(idx,rows[:,0].astype(int)),np.maximum(-rows[:,2],0.))
    qty=rebuilt['snapshots'][:,0,:4]
    errors=np.diff(qty,axis=0)-bought[:-1]+sold[:-1]
    assert abs(errors).max()<1.e-7
    z.store(dd/(c+'-confirmation.npz'),bought=bought,sold=sold,quantity=qty,errors=errors)
    save(dd,'receipts-'+c,[dict(cost=c,day=dates[cut+i],cryptoBuys=int(sum(bought[i]>0)),cryptoSells=int(sum(sold[i]>0)),v7Fills=receipts(c)[1][i+1] if i<1299 else '',evidenceOn=dates[cut+i+1],maxError=float(abs(errors[i]).max())if i<1299 else '')for i in range(1300)])
    compare_path(rebuilt,x)
    eq=[r for b in ['124E','129E','39S','E']for r in match(c,k,b)];save(dd,'match-'+c,eq)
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
        for b in ('124E','129E','39S','E'):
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
                details=dict(selected=lead(),stresses=['single','half','half3','stuck','omit'],rule='锁定第四轮结果，按原时钟复验延迟、半量、阻塞及去油。正常与加密半量来自筛选轮。恢复步幅0.5与1.5，不据此改选。')
                parents=[plan,*stages]
            else:
                details=dict(selected=lead(),masks=cuts(),walk={mode:decisions(mode)[1]for mode in ['expand','roll']},rule='仅在指定段恢复原124E申请，保留实际持仓、当前资金与在途。时序从第505个决策后每126日重选，隔一期；因为分组已有历史信息只能作诊断。配平全窗0.01个百分点容差，保留两段剩余误差。按名义差用割线步进，斜率截在0.2至0.9，至多六次。')
                parents=[plan,*stages,d5]
            seal(d,'135-'+d.name,parents,details,variants()|{lead():cfg(lead())})
            try:
                list(pool.map(fn,costs))
                finish(d,selected=lead())
            except Exception as exc:failed(d,exc);raise
if __name__=='__main__':execute5()
