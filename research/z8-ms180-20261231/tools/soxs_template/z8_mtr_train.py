"""MS180–183 development. Lock every decision using first 922 returns only."""
from .z8_mtr_core import *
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


def worker(c,keys):
    u=officialM(c);b,bm=basic(c)
    for k in keys:
        p=pathN(k)
        r=spec(k)
        if k=='180C-30':
            x0,t0,m0=replayN(c,'177C',spec('177C'),u)
            compare_path(x0,pathM(c,'177C'))
            for f,x in normal(c,'177C')[1].items():np.testing.assert_array_equal(x,m0[f])
        x,t,m=replayN(c,k,r,u)
        persist(p,c,k,'raw',x,t,m)
        f,trainrows=matchN(c,k,r,u,x,t,m,b,bm)
        save(p,'fit-'+c+'-'+k,[f])
        save(p,'stats-'+c+'-'+k,trainrows)
        print('measured',k,c,round(trainrows[-1]['calmar'],4),round(f['gap'],6),flush=True)
def collect(d,keys):
    for c in costs:
        for name in ['fit','stats']:
            save(d,name+'-'+c,[r for k in keys for r in table(d,name+'-'+c+'-'+k)])
def minutes(c,k,mode):
    p=pathN(k)
    if mode=='risk'and float(fit(c,k)['scale'])!=spec(k).scale:return load(p/f'{c}-{k}-matched-minutes.npz')
    return normal(c,k)[1]
@lru_cache(None)
def point(k):
    out=dict(key=k,cap=spec(k).cap,scale=spec(k).scale)
    for mode in ['raw','risk']:
        rows=[]
        for c in costs:
            x=pair_path(c,k,False,mode);b=pair_path(c,k,True,mode)
            _,w=downside(x,minutes(c,k,mode))
            a=metric(x,b,0,train);z0=metric(x,b,0,N)
            g=x['approval'][:,11:13].max(1)-1.
            rows.append([a['calmar'],z0['calmar'],a['sortino'],sum(w[:train-cut]>=1.),sum(w>=1.),max(w),max(g),sum(g>=spec(k).cap-1.e-8),max(abs(x['core']).sum(1)),a['cagr'],a['dd']])
            out[mode+'_'+c]=float(a['calmar'])
            out[mode+'Full_'+c]=float(z0['calmar'])
        m=np.asarray(rows)
        out.update({mode:float(m[:,0].min()),mode+'Full':float(m[:,1].min()),mode+'Sort':float(m[:,2].min()),mode+'Hits':int(m[:,3].sum()),mode+'AllHits':int(m[:,4].sum()),mode+'Peak':float(m[:,5].max()),mode+'Grant':float(m[:,6].max()),mode+'Touch':int(m[:,7].min()),mode+'MaxGross':float(m[:,8].max())})
    out['matched']=min(int(fit(c,k)['matched'])for c in costs)
    return out
def rank(k):
    r=point(k)
    return (-(r['rawHits']+r['riskHits']),r['matched'],r['risk'],r['raw'],r['riskSort'],-r['cap'])
def climb(n,pool):
    folder=rounds[n]
    if check(folder):return
    parent=anchors[n];hist=[dict(point(parent),eligible=1)]
    running=True;lev=30
    while True:
        k=tag(n,lev);p=pathN(k)
        if not check(p):
            freeze(p,str(180+n)+'-ceiling',[planN,priorQ.pathN(parent)]+([pathN(hist[-1]['key'])]if len(hist)>1 else []),dict(ids={k:diag(k),k+'-risk':diag(k+'-risk')},key=k,parent=parent,config=asdict(spec(k)),devEligible=running,train=train))
            try:
                list(pool.map(worker,costs,[[k],[k]]))
                collect(p,[k])
                end(p,'按封存阶梯继续。',selected=k)
            except Exception as e:failed(p,e);raise
        hist.append(dict(point(k),eligible=int(running)))
        running=methodR.advance(hist,('raw','risk'))
        flat=all(max(r[f]for r in hist[-2:])<=max(r[f]for r in hist[:-2])+1.e-10 for f in ('riskFull','rawFull'))if len(hist)>=3 else False
        print('probe',k,[(f,round(hist[-1][f],5)) for f in ['raw','risk','rawFull','riskFull']],running,flat,flush=True)
        if (not running and flat)or lev>=6500:break
        lev+=5
    active=[r['key']for r in hist[1:]if r['eligible']]
    pick0=max(active,key=rank)
    opt=max([parent,*active],key=rank)
    freeze(folder,str(180+n)+'-lock',[planN,*[pathN(r['key'])for r in hist[1:]]],dict(parent=parent,active=active,ids={r['key']:diag(r['key'])for r in hist},last=lev))
    save(folder,'frontier',hist)
    end(folder,'开发期代表与含原版最优项分列；全窗仅用于诊断。',selected=pick0,best=opt,stop=lev,flat=flat)
def simplify(pool):
    p=rounds[3]
    if check(p):return
    parent=max(elected()[:3],key=rank)
    r=spec(parent)
    options=dict(zip(shortlist,[replace(r,even=True),replace(r,mode='simple'),replace(r,mode='simple',even=True)]))
    freeze(p,'183-lean',[planN,*rounds[:3]],dict(parent=parent,spec={k:asdict(v)for k,v in options.items()},ids={k:diag(k)for k in shortlist}))
    try:
        list(pool.map(worker,costs,[shortlist,shortlist]))
        collect(p,shortlist)
        ks=[parent,*shortlist];best=max(ks,key=rank);win=best
        def keep(k,m,c):
            x=metric(pair_path(c,k,False,m),pathM(c,B),0,train)
            b=metric(pair_path(c,best,False,m),pathM(c,B),0,train)
            return x['calmar']>=.995*b['calmar'] and x['dd']<=b['dd']+.001 and x['cagr']>=b['cagr']-.005
        for k in ['183U','183X','183V']:
            if rank(k)[:2]==rank(best)[:2]and all(keep(k,m,c)for m in ['raw','risk']for c in costs):win=k;break
        save(p,'frontier',[dict(point(k),eligible=1)for k in ks])
        end(p,'简化保全按开发段评价，不用留后结果挑选。',best=best,selected=win,parent=parent)
        print('LOCK',win,flush=True)
    except Exception as e:failed(p,e);raise
def run():
    initial()
    with ProcessPoolExecutor(2)as pool:
        for n in range(3):climb(n,pool)
        simplify(pool)
if __name__=='__main__':run()
