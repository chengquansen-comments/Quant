from .z8_jrob_cap_run import *
from . import z8_durable_cross as cross,z8_jrob_cap_run as source
def alt_run(c,k,js):
    with np.load(transfers.out/'prices.npz')as a,np.load(du.panel.out/(c+'.npz'))as p:
        asset=list(du.assets);t=du.dates;N=len(t);cl,op,px=p['cl'],p['op'],p['px']
        assert a['assets'].tolist()==cross.repl and a['days'].tolist()==t==p['dates'].tolist()
        for j in js:
            asset[j]=cross.repl[j];px[:,j]=a['px'][:,j];op[:,j]=a['op'][:,j];cl[:,j]=px[-N:,j]
        ctx=du.ctx[c,'funded'];save0=ctx.cl,ctx.op
        ctx.cl,ctx.op=dict(zip(asset,cl.T)),dict(zip(asset,op.T))
        series=cross.parent.signals(px,t,1.)[0][195]
        book=(tuple(asset),series,[1.]*N,'lgs',[(1.,)*6]*N,True,.5)
        try:return engine(c,k,alt=book)
        finally:ctx.cl,ctx.op=save0
def checkjob(job):
    c,k,tag,change=job
    if tag.startswith('basket'):y=alt_run(c,k,change)
    elif tag=='cash':
        book=[t for t in data(root,'ledger') if t['cost']==c and t['key']==k]
        assert len(book)==len(du.dates)-1
        fn=locally(du.settled.replay,pricing=SimpleNamespace(REF=quotes.REF,choose=quotes.choose if spec[k][0]=='plain' else jt.joint(jt.lead)))
        def cash(i,total,carry,liquid,common):
            row=book[i];fv=float(row['vratio'])
            common[:4]*=float(row['cratio']);common[4:]*=fv
            cash.last=dict(eligible=0.,vratio=fv,quote=du.Q)
            return total*float(row['reserve']),-total*du.u.COST[c]*float(row['resize']),0.
        def confirm(i,total,carry,liquid,common):
            reserve=cash(i,total,carry,liquid,common)[0];confirm.last=cash.last
            return reserve,total*float(book[i]['third'])/float(book[i]['equity']),total*float(book[i]['third_mark'])/float(book[i]['equity'])
        def live(cb):
            return fn(du.market,du.dates,du.control[c][spec[k][0]],du.clock[c][1],du.u.COST[c],du.core,allocation=cb,vols=du.volumes)
        test=live(confirm)
        np.testing.assert_allclose(test['nav'][1:],[float(row['nav'])for row in book],rtol=1e-9)
        res=live(cash);v=res['calendar']
        return (dict(tag=tag,key=k,cost=c,calendar_dd=max(1-v/np.maximum.accumulate(v)),**gate.engine.nav_stats(res['nav'],du.dates)),res['nav'],v,res['gross'])
    else:y=engine(c,k,schedule=change)
    m=du.metric(c,k,tag,y)
    return (dict(m,tag=tag),y.nav,y.calendar,y.gross)
def records():
    rows=data(root,'metrics');ds=du.dates
    with np.load(root/'paths.npz')as z:
        assert ds==z['dates'].tolist()
        nav=z['nav']
    def get(c,k):
        i=next(i for i,t in enumerate(rows)if (t['key'],t['cost'],t['scenario'])==(k,c,'normal'))
        return nav[i]
    jobs=[];plans={};events0=[]
    for candidate in primary:
        for ref in refs:
            masks=set()
            for c in cost:
                v=np.log(get(c,candidate)/get(c,ref))
                part=[float(v[j]-v[i])for i,j in groups()]
                events0.extend(dict(cost=c,candidate=candidate,ref=ref,idx=n,start=ds[l],end=ds[h],value=part[n])for n,(l,h)in enumerate(groups()))
                best=sorted([n for n,v in enumerate(part) if v>0],key=lambda n:-part[n])
                for count in (1,3):
                    if best:masks.add(tuple(sorted(best[:count])))
            for mask in sorted(masks):
                sch={}
                for n in mask:
                    i,j=groups()[n];sch[i]=ref;sch[j]=candidate
                tag=ref+'/'+'-'.join(str(i)for i in mask)
                plans[candidate+'#'+tag]=sch
                jobs.extend((c,candidate,tag,sch)for c in cost)
        for y in sorted(set(d[:4] for d in ds[:-1])):
            ix=[i for i,d in enumerate(ds[:-1])if d[:4]==y]
            tag='year'+y;sch={min(ix):style,max(ix)+1:candidate}
            plans[candidate+'#'+tag]=sch
            jobs.extend((c,candidate,tag,sch)for c in cost)
    for length in [0,504]:
        sch={};ks=[style,j1,*primary]
        for i in range(631,len(ds)-1,126):
            lo=max(126,i-length-1) if length else 126
            def score(k):return min(gate.engine.nav_stats(get(c,k)[lo:i],ds[lo:i])['calmar'] for c in cost)
            sch[i]=max(ks,key=score)
        tag='walk'+str(length);plans[tag]=sch
        jobs.extend((c,style,tag,sch)for c in cost)
    for js in [(0,),(1,),(2,),(3,),(0,1,2,3)]:
        name='basket'+'+'.join(cross.repl[j]for j in js)
        jobs.extend((c,k,name,js)for c,k in product(cost,primary))
    jobs.extend((c,k,'cash',None)for c,k in product(cost,primary))
    return jobs,plans,events0
def run():
    testdir.mkdir(exist_ok=True)
    with du.u.r.catalog_lock(testdir):
        p=read_json(root/'protocol.json')
        p.update(strategy_id='Z8.J12-14-withdrawals',data_visibility=dict(parent=verified(root),prior=verified(original_audit.testdir),code=digest(Path(__file__)),alt=verify(transfers.out)))
        freeze(testdir,p)
        state=prepare();jobs,plans,events0=records()
        rowsave(testdir,'events.csv',events0)
        atomic_write(testdir/'plans.json',canonical(plans))
        res=[]
        with ProcessPoolExecutor(5,initializer=boot,initargs=(state,))as pool:
            for j,t in enumerate(pool.map(checkjob,jobs)):
                res.append(t)
                if j%15==0:print(j,len(jobs),flush=True)
        with np.load(original_audit.testdir/'contrast.npz')as z:
            for i,row in enumerate(data(original_audit.testdir,'contrast')):
                if row['key']in refs and (row['tag']=='cash' or row['tag'].startswith('basket')):
                    res.append((row,z['nav'][i],z['cal'][i],z['gross'][i]))
        rowsave(testdir,'contrast.csv',[t[0] for t in res])
        store(testdir/'contrast.npz',dates=du.dates,nav=np.stack([v[1] for v in res]),cal=np.stack([v[2]for v in res]),gross=np.stack([v[3]for v in res]))
        finish(testdir,dict(total=len(res),forward=0));print(verified(testdir))
if __name__=='__main__':run()
