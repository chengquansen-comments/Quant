"""Focused Z8.J01 checks. No cryptocurrency 351 component participates."""
from .z8_jmix_run import *
from . import z8_durable_cross as cross,z8_jmix_run as r0
refs=[base,vote,style]
focus=[*refs,j1]
short=[*focus,neighbors[j1][-1]]
testdir=extra.with_name('z8-jmix195-check-r2_20261225')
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
    for ref in refs:
        masks=set()
        for c in cost:
            v=np.log(get(c,j1)/get(c,ref))
            part=[float(v[j]-v[i])for i,j in groups()]
            events0.extend(dict(cost=c,ref=ref,idx=n,start=ds[l],end=ds[h],value=part[n])for n,(l,h)in enumerate(groups()))
            best=sorted([n for n,v in enumerate(part) if v>0],key=lambda n:-part[n])
            for count in (1,3):
                if len(best)>=count:masks.add(tuple(sorted(best[:count])))
        for mask in masks:
            sch={}
            for n in mask:
                i,j=groups()[n];sch[i]=ref;sch[j]=j1
            tag=ref+'/'+'-'.join(str(i)for i in mask)
            plans[tag]=sch
            jobs.extend((c,j1,tag,sch)for c in cost)
    for y in sorted(set(d[:4] for d in ds[:-1])):
        ix=[i for i,d in enumerate(ds[:-1])if d[:4]==y]
        tag='year'+y;sch={min(ix):style,max(ix)+1:j1}
        plans[tag]=sch
        jobs.extend((c,j1,tag,sch)for c in cost)
    for length in [0,504]:
        sch={};ks=[style,j1,*neighbors[j1]]
        for i in range(631,len(ds)-1,126):
            lo=max(126,i-length-1)if length else 126
            def score(k):return min(gate.engine.nav_stats(get(c,k)[lo:i],ds[lo:i])['calmar'] for c in cost)
            sch[i]=max(ks,key=score)
        tag='walk'+str(length);plans[tag]=sch
        jobs.extend((c,style,tag,sch)for c in cost)
    for js in [(0,),(1,),(2,),(3,),(0,1,2,3)]:
        name='basket'+'+'.join(cross.repl[j]for j in js)
        jobs.extend((c,k,name,js)for c,k in product(cost,[style,j1]))
    jobs.extend((c,k,'cash',None)for c,k in product(cost,focus))
    return jobs,plans,events0
def native():
    nt.prepare_native()
    for c in cost:
        with np.load(root/f'{c}_targets.npz')as z:
            assert z['dates'].tolist()==du.dates
            du.control[c]=dict(zip(z['keys'].tolist(),z['targets']))
    older=data(du.native,'stats')+data(root.with_name('z8-regime362-native-r2_20261225'),'stats')
    rr=[];paths=[]
    for c,k in product(cost,short):
        for mode,amounts in [('liquid',nt.sizes),('thin',[100000])]:
            for amt in amounts:
                fn,fees=nt.exec_fn(mode);fees[0]=nt.ctx[c].fee
                a,t=engine(c,k,native=(nt.sl,nt.dates,nt.tape,nt.ctx[c],fn,amt))
                nav=a['nav'];v=a['calendar']
                days=np.array([(date.fromisoformat(d)-date.fromisoformat(nt.dates[0])).days for d in nt.dates])
                np.testing.assert_allclose(v[days],nav,rtol=1e-11)
                ret=nav[-1]/amt-1;dd=max(1-v/np.maximum.accumulate(v))
                if k in refs and mode=='liquid':
                    p=next(b for b in older if b['key']==k and b['cost']==c and int(b['seed'])==amt and b['mode']==mode and b.get('book','funded')=='funded')
                    np.testing.assert_allclose([ret,dd],[float(p['total']),float(p['dd'])],rtol=1e-9)
                req=sum(b['request'] for b in t)
                rr.append(dict(key=k,cost=c,mode=mode,seed=amt,total=ret,dd=dd,final=nav[-1],coverage=sum(b['matched']for b in t)/req if req else None,unfilled=max(b['over']/nav[i+1]for i,b in enumerate(t))))
                paths.append(nav)
        print('native',c,k,flush=True)
    rowsave(testdir,'native.csv',rr);store(testdir/'native.npz',dates=nt.dates,nav=np.stack(paths))
def run():
    testdir.mkdir(exist_ok=True)
    with du.u.r.catalog_lock(testdir):
        p=read_json(root/'protocol.json')
        p.update(strategy_id='Z8.J01-focus',baseline=style,controls=refs,variants={k:spec[k]for k in [j1,*neighbors[j1]]},data_visibility=dict(parent=verify(root),code=digest(Path(__file__)),history={q.name:verify(q)for q in (du.native,transfers.out,du.panel.out,root.with_name('z8-regime362-native-r2_20261225'))}))
        p['parameters'].update(primary=[j1],neighbors={j1:neighbors[j1]},eventrefs={j1:refs},specification='按用户澄清只整合第三仓351-vote与加密355，旧同号趋势351无关。第三仓五组替换与355配对；同预留资金全留现；原生合约2026-07-29至12-10四本金重开，单列第三仓薄盘口。逐年切回355，双成本交叉撤回最佳和前三。扩展和最近504期只在355、J01和J01相邻档中选择。')
        p['data_visibility'].update(exit1=digest(extra/'failed_run.json'))
        p['parameters']['cash_note']='现金对照锁定已实现的每日预留与核心倍率，第三仓按零息现金，不重新申请增强。'
        freeze(testdir,p)
        state=prepare();jobs,plans,events0=records()
        rowsave(testdir,'events.csv',events0)
        atomic_write(testdir/'plans.json',canonical(plans))
        res=[]
        with ProcessPoolExecutor(5,initializer=boot,initargs=(state,))as pool:
            for j,t in enumerate(pool.map(checkjob,jobs)):
                if j%10==0:print(j,len(jobs),flush=True)
                res.append(t)
        rowsave(testdir,'contrast.csv',[v[0]for v in res])
        store(testdir/'contrast.npz',dates=du.dates,nav=np.stack([v[1]for v in res]),cal=np.stack([v[2]for v in res]),gross=np.stack([v[3]for v in res]))
        native()
        finish(testdir,dict(total=len(res),forward=0));print(verify(testdir))
if __name__=='__main__':run()
