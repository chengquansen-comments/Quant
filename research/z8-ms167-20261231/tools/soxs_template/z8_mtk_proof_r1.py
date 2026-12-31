"""Post-selection validation. Every intervention is applied before order execution."""
from .z8_mtk_fit_r2 import *
def shifted(c,k,q,sc):
    if sc in ('innerLag','innerPartial'):
        label='157-delayed' if sc=='innerLag'else '157-partial'
        return innerpass(pressureDir,c,label,[q]*1300,'delay'if sc=='innerLag'else'partial')
    return sleeve(locator[k],c,k)
def stress(c):
    k=lead();q=keyrule(k);s,base=scales(c,k)
    results=[];risks=[];daily=[]
    for sc in [*stages,'innerLag','innerPartial']:
        inner=shifted(c,k,q,sc)
        session='normal' if sc in ('innerLag','innerPartial')else sc
        for use,alpha in [('raw',1.075),('risk',s)]:
            if sc=='normal':x=series(c,k,use);m0=loadmin(c,k,use)
            else:
                x,t,m0=execute_book(c,k,q,inner,alpha,session,True)
                persist(pressureDir,c,use,sc,x,t,m0)
            if use=='risk' and base!=1.075:
                ref=load(pressureDir/(c+'-'+session+'-standard.npz'))
            else:ref=F.stresspath(c,'E',session)
            assert abs(x['fee'].sum(1)-x['book'][:,16]).max()<1.e-7
            assert max(m0['submit_error'])<1.e-5 and max(m0['close_error'])<1.e-5
            parts,risk=downside(x,m0)
            for power in (1.1,1.3,1.5):
                moves=pair.sheet(dict(x,nav=x['nav'][cut:]),power)
                for label,v in moves.items():
                    if label!='upper':risks.append(dict(cost=c,key=k,case=sc,series=use,power=power,stage=label,peak=max(v),date=dates[cut+v.argmax()],hits=sum(v>=1.)))
            for label,v in parts.items():
                if label.startswith('minute'):risks.append(dict(cost=c,key=k,case=sc,series=use,power=1.3,stage=label,peak=max(v),date=dates[cut+v.argmax()],hits=sum(v>=1.)))
            for i,pr in enumerate(risk):daily.append(dict(cost=c,series=use,case=sc,date=dates[cut+i],peak=pr,fixed15=moves['fixed'][i]))
            for ph in ('full','pre','post','late'):
                l,r=segments[ph];left=max(0,l-cut);right=r-cut
                seq=risk[left:right];ix=left+seq.argmax()
                v=metric(x,ref,l,r);other=metric(ref,ref,l,r)
                results.append(dict(cost=c,key=k,series=use,case=sc,phase=ph,peakRisk=max(seq),kind=max(parts,key=lambda lbl:parts[lbl][ix]),date=dates[cut+ix],hits=sum(seq>=1.),heavy=sum(moves['fixed'][left:right]>=1.),refCM=other['calmar'],**v))
    save(pressureDir,'cases-'+c,results);save(pressureDir,'shocks-'+c,risks);save(pressureDir,'daily-'+c,daily)
def altbook(c):
    _,base=scales(c,lead())
    for sc in stages:storepath(pressureDir,c+'-'+sc+'-standard',baseline(c,base,sc))
def changes():
    x=keyrule(lead())
    return {'157L':replace(x,amount=.75),'157H':replace(x,amount=1.25)}
def masks():
    result={}
    for c in costs:
        diff=np.diff(np.log(series(c,lead())['nav']/full(c,'129E')['nav']))
        pos=sorted([(i,j)for i,j in breaks if i>=cut and diff[i:j].sum()>1.e-10],key=lambda p:-diff[slice(*p)].sum())
        for n in (1,3):
            if len(pos)>=n:result[c+str(n)]=sorted(pos[:n])
    return result
@lru_cache(2)
def schedules(mode):
    source0={(c,k):series(c,k)for c in costs for k in ['129E',*keys4]}
    route=[Rule()]*1300;steps=[]
    for i in range(525,N,126):
        l=0 if mode=='expand'else i-525
        r=min(N,i+126)
        def grade(k):return min(a.z.metric(source0[c,k],l,i-21)['calmar'] for c in costs)
        chosen=max(['129E',*keys4],key=grade)
        route[i-cut:r-cut]=[keyrule(chosen)]*(r-i)
        steps.append(dict(first=dates[i],end=dates[r],train=dates[l],through=dates[i-21],choice=chosen,score=grade(chosen),periods=r-i))
    return route,steps
def tests(c):
    k=lead();q=keyrule(k)
    cache={};rows=[]
    def path(route,name):
        code=tuple(route)
        if code in cache:return cache[code]
        if all(u==q for u in route):x=series(c,k)
        elif all(u==Rule()for u in route):x=full(c,'129E')
        else:
            inner=innerpass(proofDir,c,name,route)
            x=execute_book(c,k,q,inner)[0]
        storepath(proofDir,c+'-'+name,x)
        cache[code]=(x,name)
        return x,name
    for label,v in changes().items():
        x,name=path([v]*1300,label)
        for b in ('129E','E',k):
            rows.append(dict(cost=c,test='neighbor',variant=label,file=name,ref=b,**metric(x,series(c,b),0,N)))
    for label,parts in masks().items():
        route=[q]*1300
        for l,r in parts:route[l-cut:r-cut]=[Rule()]*(r-l)
        x,name=path(route,label)
        np.testing.assert_allclose(x['nav'][:parts[0][0]+1],series(c,k)['nav'][:parts[0][0]+1],rtol=1.e-10)
        for b in ('129E','E',k):
            rows.append(dict(cost=c,test='withdraw',variant=label,file=name,ref=b,**metric(x,series(c,b),0,N)))
    for label in ('expand','roll'):
        route,_=schedules(label)
        x,name=path(route,label)
        np.testing.assert_allclose(x['nav'][:526],full(c,'129E')['nav'][:526],rtol=1.e-10)
        for b in ('129E','E',k,'124E'):
            rows.append(dict(cost=c,test='walk',variant=label,file=name,ref=b,**metric(x,series(c,b),525,N)))
    save(proofDir,'validation-'+c,rows)
def run():
    assert all(check(p)for p in [plan,*dirs])
    with ProcessPoolExecutor(2)as pool:
        for path,fn in [(pressureDir,stress),(proofDir,tests)]:
            if check(path):continue
            data=dict(scenarios=[*stages,'innerLag','innerPartial'],note='innerLag 仅为冻结内层方向及外部档位延迟，innerPartial 为短模块首窗半量。额外两项与正常正式路径对比只表严重性，标准六种同情景。') if path==pressureDir else dict(configs={n:asdict(q)for n,q in changes().items()},switches=masks(),walk={tag:schedules(tag)[1]for tag in ('expand','roll')})
            freeze(path,path.name,[plan,*dirs],dict(selected=lead(),details=data))
            try:
                if path==pressureDir and any(scales(c,lead())[1]!=1.075 for c in costs):
                    with ProcessPoolExecutor(1)as isolated:list(isolated.map(altbook,costs))
                list(pool.map(fn,costs))
                end(path,'锁定第四轮结果，仅作反证。',selected=lead())
            except Exception as e:failed(path,e);raise
if __name__=='__main__':run()
