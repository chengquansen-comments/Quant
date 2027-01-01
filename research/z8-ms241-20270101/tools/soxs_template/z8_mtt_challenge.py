"""Counterfactual switches use signed intentions and include the add-on margin guard."""
from .z8_mtt_book_r1 import *
def pick(rows,**kw):return [r for r in rows if all(str(r[k])==str(v)for k,v in kw.items())]
def one(rows,**kw):
    q=pick(rows,**kw)
    assert len(q)==1,(kw,len(q))
    return q[0]
def walk(method):
    nav={(c,k):load(fp(raw,c,k))['nav'] for c in costs for k in keys}
    route=[B]*(N+1);folds=[]
    for i in range(525,N,126):
        l=0 if method=='expand'else i-525;stop=min(i+126,N);lock=i-21
        def score(k):
            def cm(c):
                v=nav[c,k][l:lock+1]
                return ((v[-1]/v[0])**(365.25/(days[lock]-days[l]))-1.)/max(1.e-10,max(1.-v/np.maximum.accumulate(v)))
            return min(cm(c)for c in costs)
        win=max(keys,key=score);route[i:stop]=[win]*(stop-i)
        folds.append(dict(method=method,train=dates[l],locked=dates[lock],first=dates[i],last=dates[stop],key=win,n=stop-i,**{k:score(k)for k in keys}))
    route[-1]=route[-2]
    return route,folds
def trial(job):
    c,k=job;cmp=load(fp(raw,c,B));results=[];used={}
    baseline=j.intent(c,B);w0=j.intent(c,k)if k!=B else baseline
    def measure(case,w,mask,prior=None):
        sig=hashlib.sha256(w.tobytes()+mask.tobytes()).hexdigest()
        if sig not in used:
            x,_=replay(c,w,minute=False,guard=bool(mask.any()),mask=mask)
            z.store(fp(challenge,c,k,case),**{v:x[v]for v in ['nav','cal','rows','turn','core','goal','order','third','rights','book','approval']})
            used[sig]=(case,x)
        alias,x=used[sig]
        err=0.
        if prior:
            tar=one(table(j.T,'tests'),key=k,cost=c,case=prior)
            old0=j.retrieve(c,tar['source'])[0]if tar['source'] in [k,B]else load(j.pf(j.T,c,k+'-'+tar['source']))
            for name in ['nav','cal','rows','turn','goal','core','order']:
                np.testing.assert_allclose(old0[name],x[name],atol=1.e-9,rtol=1.e-10)
            err=float(max(abs(old0['nav']-x['nav'])))
        if case=='noProxy':
            np.testing.assert_allclose(x['nav'][:cut+1],cmp['nav'][:cut+1],atol=1.e-10,rtol=1.e-10)
            xx=load(fp(raw,c,k))
            for name in ['core','order','book','goal','rights']:np.testing.assert_array_equal(xx[name],x[name])
            np.testing.assert_allclose(x['nav'][cut:]/x['nav'][cut],xx['nav'][cut:]/xx['nav'][cut],atol=1.e-9,rtol=1.e-10)
        for ph in ['full','actual','late','dual','post','walk']:
            l,r=phases[ph];bp=a.metric(cmp,cmp,l,r)
            results.append(dict(cost=c,key=k,case=case,path=alias,phase=ph,reference=prior,error=err,refCM=bp['calmar'],refDD=bp['dd'],**a.metric(x,cmp,l,r)))
        print('switch',c,k,case,alias,flush=True)
    if k==B:
        for m in ['roll','expand']:
            route,_=walk(m);signals={q:j.intent(c,q)for q in keys}
            measure(m,np.stack([signals[q][i]for i,q in enumerate(route)]),np.array([float(v!=B)for v in route]))
    else:
        routes=read(j.FLOW/'routes.json')['withdraw']
        for label,spans in [('noProxy',[(0,cut)])]+[(t,routes[k+'-'+t])for t in ['main1','main3','stress1','stress3','quarter']]+[(f'event{i+1:02}',[b])for i,b in enumerate(breaks)]:
            w=w0.copy();mask=np.ones(N+1)
            for l,r in spans:w[l:r]=baseline[l:r];mask[l:r]=0.
            measure(label,w,mask,None if label.startswith('event')else label)
        for edge in 'LH':measure(edge,j.intent(c,k+edge),np.ones(N+1),k+edge)
        measure('noGuard',w0,np.zeros(N+1),'noGuard')
        measure('guardOnly',baseline,np.ones(N+1),'shieldOnly')
    csvout(challenge,c+'-'+k,results)
    return results
def run():
    if sealed(challenge):return
    assert sealed(raw)
    freeze(challenge,[plan,raw,j.T,j.FLOW],dict(routes={m:walk(m)[1]for m in ('roll','expand')},schedules=read(j.FLOW/'routes.json')['withdraw'],modes='原单项0.8、1.2，14段、逐成本最佳与前三、二季度、代理、信号及缓冲拆分。按当前三项重选，原100项重选另存。开头109期替换为正式，核对后1300期交易库存不变。',ids={k:ids[k].split('@')[0]+'-quarter@0.1.0'for k in cand}))
    try:
        jobs=[(c,k)for k in keys for c in costs]
        with ProcessPoolExecutor(int(os.getenv('MTT_N','2')))as pool:rows=sum(pool.map(trial,jobs),[])
        csvout(challenge,'tests',rows);csvout(challenge,'walk',sum([walk(m)[1]for m in ('roll','expand')],[]));end(challenge,paths=len(rows))
    except Exception:fail(challenge);raise
if __name__=='__main__':run()