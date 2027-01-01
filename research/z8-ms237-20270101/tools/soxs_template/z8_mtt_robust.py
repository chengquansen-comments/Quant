"""Family selection audit. Existing D06 and R010 paths are not counted again."""
from .z8_mtt_metrics import *
def population(tab):
    past=load(old.lineage.L/'families.npz');o=load(old.first/'05-audit/matrix.npz')
    prior=load(old.oldAudit/'local.npz');current=load(old.A/'local.npz')
    names=list(past['keys'])+list(o['keys'])[1:]+['old/'+k for k in prior['keys'][1:]]+list(current['keys'][1:])
    assert len(names)==1296 and len(set(names))==len(names)
    daily=lambda x:np.diff(x['nav'])/x['nav'][:-1]
    both={c:np.column_stack([past[c],o[c][:,1:],prior[c][:,1:],current[c][:,1:]])for c in costs}
    assert all(q in names for q in cand)
    for k in cand:
        for c in costs:np.testing.assert_allclose(both[c][:,names.index(k)],daily(load(fp(raw,c,k))),atol=1.e-12)
    for scope in ('union','clean','joint','raw'):
        cols=names if scope=='union'else keys
        mat=both if scope=='union'else {c:np.column_stack([daily(ref(c,scope)),*[daily(load(fp(raw,c,k)))for k in cand]]) for c in costs}
        for ph in ['full','actual','late','pre','dual','post']:
            if scope=='clean'and ph in ('full','pre'):continue
            l,h0=phases[ph]
            used={};indices=[];slots=[]
            for i,lab in enumerate(cols):
                code=tuple(np.rint(mat[c][l:h0,i]*1.e10).astype('i8').tobytes() for c in costs)
                if code not in used:used[code]=len(indices);indices.append(i)
                slots.append(used[code])
                tab['family'].append(dict(scope=scope,phase=ph,key=lab,first=cols[indices[slots[-1]]]))
            arr={c:mat[c][l:h0,indices]for c in costs}
            for n in (6,8):
                res=rb.audit.pbo(arr,n,[cols[i]for i in indices])
                if scope=='union'and ph in ['full','pre','post','late']:
                    oldp=one(table(old.A,'pbo'),phase=ph,scope='union',n=n)
                    assert abs(float(oldp['pbo'])-res['pbo'])<1.e-10
                tab['pbo'].append(dict(scope=scope,phase=ph,n=n,records=len(cols),unique=len(indices),pbo=res['pbo'],ties=sum(v['rank_fraction']==.5 for v in res['splits'])))
                for item in res['splits']:tab['splits'].append(dict(scope=scope,phase=ph,n=n,**item))
            if scope=='union':
                for k in cand:
                    for c in costs:
                        q=rb.dsr(arr[c],slots[cols.index(k)],len(names)+2)
                        tab['dsr'].append(dict(key=k,cost=c,phase=ph,trials=len(names)+2,**(q or {})))
def choice():
    nav={(c,k):load(fp(raw,c,k))['nav']for c in costs for k in keys}
    all0={};folds=[]
    for method in ('expand','roll'):
        path=[B]*(N+1)
        for t in range(train,N,126):
            l=cut if method=='expand'else t-525
            end=t-21;stop=min(t+126,N)
            def score(k):
                def cm(c):
                    v=nav[c,k][l:end+1]
                    return ((v[-1]/v[0])**(365.25/(days[end]-days[l]))-1)/max(1.e-10,max(1.-v/np.maximum.accumulate(v)))
                return min(cm(c)for c in costs)
            k=max(keys,key=score)
            path[t:stop]=[k]*(stop-t)
            folds.append(dict(method=method,first=dates[t],last=dates[stop],start=dates[l],locked=dates[end],choice=k,**{j0:score(j0)for j0 in keys}))
        path[-1]=path[-2];all0[method]=path
    for k in cand:all0[k]=[B]*train+[k]*(N+1-train)
    return all0,folds
def forward(c):
    routes,_=choice()
    base=ref(c,'raw');cache={};w={k:j.intent(c,k)for k in keys}
    rows=[]
    for label,route in routes.items():
        if tuple(route)not in cache:
            x,_=replay(c,np.stack([w[q][i]for i,q in enumerate(route)]),minute=False,mask=np.array([float(q!=B)for q in route]))
            np.testing.assert_allclose(x['nav'][:train+1],base['nav'][:train+1],rtol=1.e-10)
            z.store(fp(robust,c,label),**{v:x[v]for v in ['nav','cal','turn','rows','core','order','rights','third']})
            cache[tuple(route)]=(label,x)
        src,v=cache[tuple(route)]
        for ph in ['late','post','lateTwo']:
            l,r=phases[ph];ctrl=a.metric(base,base,l,r)
            rows.append(dict(key=label,source=src,phase=ph,cost=c,refCM=ctrl['calmar'],refDD=ctrl['dd'],**a.metric(v,base,l,r)))
    return rows
def run():
    if sealed(robust):return
    assert sealed(fit)
    routes,folds=choice()
    freeze(robust,[raw,fit,old.A,old.oldAudit,old.first/'05-audit',old.lineage.L],dict(criterion='原路径已在累计1296列中，不作为新证据。去重后PBO。DSR保守按1298列修正，另列三项局部PBO。原统计族复核四窗再新增去代理。追加诊断为锁定后487期从正式状态切换，前缀正式、信号仍预热。扩展从109起或504滚动，隔21，126期锁定。已看过历史，不作独立前瞻。',folds=folds,ids={k:'Z8.MS189-tail-'+k+'@0.1.0'for k in routes}))
    try:
        tab=defaultdict(list);population(tab)
        for title,rows in tab.items():csvout(robust,title,rows)
        print('population complete',flush=True)
        with ProcessPoolExecutor(2)as pool:vals=sum(pool.map(forward,costs),[])
        csvout(robust,'walk',folds);csvout(robust,'switch',vals)
        end(robust,universe=1296)
    except Exception:fail(robust);raise
if __name__=='__main__':run()