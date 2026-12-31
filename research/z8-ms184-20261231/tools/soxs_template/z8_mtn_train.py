"""MS167–169 development. Lock every decision using first 922 returns only."""
from .z8_mtn_core import *
def fit(c,k):return only(table(pathN(k),'fit-'+c),key=k)
def pair_path(c,k,b=False,use='risk'):
    if use=='risk':
        rec=fit(c,k)
        if float(rec['base'if b else 'scale'])!=(1.075 if b else spec(k).scale):return load(file(pathN(k),c,k,'matched'))
    return pathM(c,B if b else k)
def normal(c,k):
    if k==B:return basic(c)
    return pathM(c,k),load(pathN(k)/f'{c}-{k}-raw-minutes.npz')
def matchN(c,k,model,u,x,t,m,ref,mm):
    path=pathN(k)
    high=k if vol(x)>=vol(ref)else B
    target=min(vol(x),vol(ref))
    s=spec(high).scale
    gap=max(vol(x),vol(ref))/target-1.
    trace=[[s,gap]];best=(gap,s,None)
    for j in range(4):
        if best[0]<=.005:break
        slope=(1.+gap)/s
        if j:
            prior,before=trace[-2]
            slope=float(np.clip((gap-before)/(s-prior),.15,2.))
        s=float(np.clip(s-gap/slope,.8,spec(high).scale))
        if min(abs(s-w[0])for w in trace)<1.e-9:break
        v=replayN(c,high,spec(high),u,s)
        gap=vol(v[0])/target-1.
        trace.append([s,gap])
        if abs(gap)<best[0]:best=abs(gap),s,v
    err,alpha,v=best
    a,b=x,ref;am,bm=m,mm
    if v is not None:
        persist(path,c,k,'matched',*v)
        if high==k:a,_,am=v
        else:b,_,bm=v
    assert abs(abs(vol(a)/vol(b)-1.)-err)<.0001
    fitrow=dict(cost=c,key=k,high=high,scale=alpha if high==k else model.scale,base=alpha if high==B else 1.075,matched=int(err<=.005),gap=err,steps=trace)
    data=[]
    for mode,f,g,h in [('raw',x,ref,m),('risk',a,b,am)]:
        seq=downside(f,h)[1][:train-cut]
        base=metric(g,g,0,train)
        data.append(dict(cost=c,key=k,series=mode,refCM=base['calmar'],refDD=base['dd'],refCAGR=base['cagr'],stressMax=max(seq),hits=sum(seq>=1.),**metric(f,g,0,train)))
    return fitrow,data
def worker(c,n):
    p=rounds[n];rows=[];paired=[];u=officialM(c);b,bm=basic(c)
    if n==0:
        same,_,minute=replayN(c,'167check',Limit(),u)
        compare_path(same,b)
        for name in bm:np.testing.assert_array_equal(minute[name],bm[name])
        for name in ['approval','rights','third','fee','order','room']:np.testing.assert_array_equal(same[name],b[name])
        print('verified',c,flush=True)
    for k in groupsN[n]:
        params0=spec(k)
        x,t,m=replayN(c,k,params0,u)
        persist(p,c,k,'raw',x,t,m)
        if k in ('167A','167B'):assert np.max(x['approval'][:,11:13])>1.15+1.e-5
        f,trainrows=matchN(c,k,params0,u,x,t,m,b,bm)
        paired.append(f);rows.extend(trainrows)
        print(c,k,'train',trainrows[-1]['calmar'],'gap',f['gap'],flush=True)
    save(p,'train-'+c,rows)
    save(p,'fit-'+c,paired)
def choose(n):
    rows=[v for p in rounds[:n+1]for v in both(p,'train')]
    def val(k,name,mode='risk'):return [num(only(rows,key=k,cost=c,series=mode),name)for c in costs]
    def rank(k):
        hits=sum(sum(val(k,'hits',m))for m in ('raw','risk'))
        return (-hits,min(float(fit(c,k)['matched'])for c in costs),min(val(k,'calmar')),min(val(k,'calmar','raw')),min(val(k,'sortino')))
    pool=groupsN[n]if n==1 else groupsN[0][:2] if n==0 else [*elected(),*groupsN[2]]
    picked=winner=max(pool,key=rank)
    if n==2:
        for k in ('169L','169S'):
            if rank(k)[:2]!=rank(winner)[:2]:continue
            if any(min(u/v for u,v in zip(val(k,'calmar',m),val(winner,'calmar',m)))<.995 or min(u-v for u,v in zip(val(k,'cagr',m),val(winner,'cagr',m)))<-.005 or max(u-v for u,v in zip(val(k,'dd',m),val(winner,'dd',m)))>.001 for m in ('risk','raw')):continue
            picked=k;break
    save(rounds[n],'summary',rows)
    end(rounds[n],'以训练段冻结代表，固定倍率只作归因。',selected=picked,best=winner,rank=rank(picked))
    print('LOCK',n,picked,flush=True)
def run():
    initial()
    with ProcessPoolExecutor(2)as pool:
        for n,p in enumerate(rounds):
            if check(p):continue
            freeze(p,str(167+n)+'-trial',[planN,*rounds[:n]],dict(spec={k:asdict(v)for k,v in setup(n).items()},fixed=elected(),train=train))
            try:
                list(pool.map(worker,costs,[n,n]))
                choose(n)
            except Exception as e:failed(p,e);raise
if __name__=='__main__':run()
