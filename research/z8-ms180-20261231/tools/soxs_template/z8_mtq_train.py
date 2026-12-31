"""MS177–179 development. Lock every decision using first 922 returns only."""
from .z8_mtq_core import *
def fit(c,k):return priorN.fit(c,k) if k==P else only(table(pathN(k),'fit-'+c),key=k)
def pair_path(c,k,b=False,use='risk'):
    if k==P:return priorN.pair_path(c,k,b,use)
    if use=='risk':
        rec=fit(c,k)
        if float(rec['base'if b else 'scale'])!=(1.075 if b else spec(k).scale):return load(file(pathN(k),c,k,'matched'))
    return pathM(c,B if b else k)
def normal(c,k):
    if k in ctrl:return priorN.normal(c,k)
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

def older(c,k,sc='slow',use='raw'):
    if sc=='normal':return normal(c,k)
    suffix=k+'-risk' if k==P and use=='risk' else k
    return load(file(priorSlow,c,suffix,sc)),load(priorSlow/f'{c}-{suffix}-{sc}-minutes.npz')
def worker(c,n):
    p=rounds[n];rows=[];paired=[];u=officialM(c);b,bm=basic(c)
    if n==0:
        for tag in [P,B]:
            for sc in ['normal','slow'] if tag==P else ['normal']:
                original,priorMM=older(c,tag,sc)
                same,_,minute=replayN(c,tag,spec(tag),u,sc=sc)
                compare_path(same,original)
                for name in priorMM:np.testing.assert_array_equal(minute[name],priorMM[name])
                for name in ['approval','rights','third','fee','order','room']:np.testing.assert_array_equal(same[name],original[name])
                z.store(p/f'{c}-{tag}-{sc}-audit.npz',record=same['recordQ'])
                print('verified',c,tag,sc,flush=True)
    for k in groupsN[n]:
        r=spec(k)
        x,t,m=replayN(c,k,r,u)
        persist(p,c,k,'raw',x,t,m)
        f,data=matchN(c,k,r,u,x,t,m,b,bm)
        paired.append(f)
        rows.extend(dict(q,case='normal')for q in data)
        v,t0,mm=replayN(c,k,r,u,sc='slow')
        persist(p,c,k,'slow',v,t0,mm)
        y,ym=older(c,B)
        xx,yy,nn=v,y,mm
        if f['scale']!=r.scale or f['base']!=1.075:
            tag=f['high']
            v0=replayN(c,tag,spec(tag),u,f['base']if tag==B else f['scale'],'slow')
            persist(p,c,k,'slowfit',*v0)
            if tag==B:yy=v0[0]
            else:xx,_,nn=v0
        for mode,h,o,ml in [('raw',v,y,mm),('risk',xx,yy,nn)]:
            seq=downside(h,ml)[1][:train-cut]
            ref=metric(o,o,0,train)
            rows.append(dict(cost=c,key=k,series=mode,refCM=ref['calmar'],refDD=ref['dd'],refCAGR=ref['cagr'],stressMax=max(seq),hits=sum(seq>=1.),**metric(h,o,0,train),case='slow'))
        print('training',c,k,data[-1]['calmar'],rows[-1]['calmar'],flush=True)
    save(p,'train-'+c,rows)
    save(p,'fit-'+c,paired)
def choose(n):
    rows=[v for p in rounds[:n+1]for v in both(p,'train')]
    def val(k,name,mode='risk',case='normal'):return [num(only(rows,key=k,cost=c,series=mode,case=case),name)for c in costs]
    def rank(k):
        hits=sum(sum(val(k,'hits',m,case))for m in ('raw','risk')for case in ['normal','slow'])
        ratio=min(u/v for case in ['normal','slow']for u,v in zip(val(k,'calmar','risk',case),val(k,'refCM','risk',case)))
        return (-hits,min(float(fit(c,k)['matched'])for c in costs),ratio,min(val(k,'calmar')),min(val(k,'calmar','raw')),min(val(k,'sortino')))
    pool=groupsN[n]if n<2 else [*elected(),*groupsN[2]]
    picked=winner=max(pool,key=rank)
    if n==2:
        for k in ('179S','179X'):
            if rank(k)[:2]!=rank(winner)[:2]:continue
            if any(min(u/v for u,v in zip(val(k,'calmar',m,h),val(winner,'calmar',m,h)))<.995 or min(u-v for u,v in zip(val(k,'cagr',m,h),val(winner,'cagr',m,h)))<-.005 or max(u-v for u,v in zip(val(k,'dd',m,h),val(winner,'dd',m,h)))>.001 for m in ('risk','raw')for h in ('normal','slow')):continue
            picked=k;break
    save(rounds[n],'summary',rows)
    end(rounds[n],'训练期冻结代表，留后不重选。',selected=picked,best=winner,rank=rank(picked))
    print('LOCK',picked,flush=True)
def run():
    initial()
    with ProcessPoolExecutor(2)as pool:
        for n,p in enumerate(rounds):
            if check(p):continue
            freeze(p,str(177+n)+'-trial',[planN,*rounds[:n]],dict(spec={k:asdict(v) for k,v in setup(n).items()},fixed=elected(),train=train))
            try:
                list(pool.map(worker,costs,[n,n]))
                choose(n)
            except Exception as e:failed(p,e);raise
if __name__=='__main__':run()
