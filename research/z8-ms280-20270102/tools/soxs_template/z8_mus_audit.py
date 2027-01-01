"""Fixed-window, paired risk, adverse execution, event concentration and historical multiple testing."""
from .z8_mus_validation import *
from . import z2_robustness as rb
from collections import defaultdict
import inspect,os,psutil
from . import z8_mur_family as archive
from tools.quant_research_slots import reserve
from .z8_jms108_design import save

def draw(v):return float(np.max(1.-v/np.maximum.accumulate(v)))
def windows(x,y,w,l=cut,h=N,tail=False):
    n=(h-l)//w;left=h-n*w if tail else l
    diff=[calmar(x['nav'],i,i+w)-calmar(y['nav'],i,i+w) for i in range(left,left+n*w,w)]
    return sum(v>1.e-10 for v in diff)/n
def growth(x,i,t):return x['nav'][t]/x['nav'][i]
def events(x,y,blocks):
    d=np.diff(np.log(x['nav']/y['nav']))
    vals={str(int(i)):float(sum(d[i:r])) for i,r in blocks}
    cons=rb.concentration(vals)
    plus=sorted([v for v in vals.values() if v>0],reverse=True)
    cons.update(net=float(np.expm1(sum(vals.values()))),remove1=float(np.expm1(sum(vals.values())-sum(plus[:1]))),
                remove3=float(np.expm1(sum(vals.values())-sum(plus[:3]))))
    return cons,vals
def rows_for_cost(c,mode,tab):
    data={k:normal(c,k,mode) for k in models}
    ref=data[F]
    for k,x in data.items():
        cfg=dict(key=k,id=ids[k],cost=c,mode=mode)
        np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1e-10)
        np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],x['rows'][:,:3].sum(1),atol=1e-9)
        if k in primary:
            tab['identity'].append(dict(**cfg,goal_le_rights=np.max(abs(x['goal'])-abs(x['rights'][:,7:14]))<1.e-8,
                     continuous=np.array_equal(x['rights'][:-1,7:14],x['rights'][1:,:7]),
                     covered=bool(np.all(x['decision'][:,22]+1e-9>=np.maximum(x['prior'],x['third'])))))
        for ph in ('full','pre','earlyClean','actual','dual','post','late','native94'):
            l,h=phases[ph]
            m=b.a.metric(x,ref,l,h)
            tab['metrics'].append(dict(**cfg,phase=ph,first=dates[l],end=dates[h],n=h-l,base=float(x['base']),
                                 **m,commonDD=draw(x['nav'][l:h+1]),vol=b.vol(x,l,h)))
        g=x['goal'];a=x['conditional'];held=x['inventoryTest'][:,0,:4]*x['inventoryTest'][:,1,:4]/S
        assert np.all(g[:,0]>=-1.e-10) and not np.any(g[:982,3])
        for phase in ('actual','dual','post'):
            start,stop=phases[phase];ix=slice(start-cut,stop-cut)
            m=x['btcTrace'][ix];nn=held[ix,0]
            tab['mechanism'].append(dict(**cfg,phase=phase,requested=int(sum(m[:,1]>1.e-10)) if models[k][2] else '',
              final=int(sum(g[ix,0]>1e-10)),held=int(sum(nn>1.e-10)),mean=float(nn.mean()),max=float(nn.max()),
              cryptoPeak=float(a[ix,12].max()),semiPeak=float(a[ix,13].max()),peakOffer=float(np.max(a[ix,2:4])),
              over145=int(np.sum(a[ix,12:].max(1)>1.45+1.e-9)),peakGross=float(x['rows'][start:stop,3].max()),
              feeDebits=float(x['fee'][ix].sum()),peakBudget=float(x['decision'][ix,22].max())))
        if k!=F:
            blocks=[(i,r)for i,r in breaks if i>=cut]
            assert blocks[0][0]==cut and blocks[-1][-1]==N
            cons,vals=events(x,ref,blocks)
            fixed,_=events(x,ref,[(i,min(i+63,N))for i in range(cut,N,63)])
            volume=x['rows'][cut:,4:7].mean(0);base=ref['rows'][cut:,4:7].mean(0)
            same=ref['rows'][cut:,:3]@(volume/base)
            row=dict(**cfg,**cons,**{'fixed63_'+q:g for q,g in fixed.items() if q in ('top1','top3','effective')},
                matchedGross=growth(x,cut,N)/np.prod(1+same)-1,grossResidual=float(sum(volume-(volume/base)*base)))
            for w in (126,252):
                for tail in (0,1):row['win'+str(w)+('tail' if tail else 'start')]=windows(x,ref,w,tail=tail)
            tab['robust'].append(row)
            for i,r in blocks:tab['events'].append(dict(**cfg,start=dates[i],end=dates[r],loggain=vals[str(i)]))
            for yr in range(2021,2027):
                q=[t for t in range(cut+1,N+1)if str(dates[t])[:4]==str(yr)]
                if q:
                    l,h=q[0]-1,q[-1]
                    tab['years'].append(dict(**cfg,year=yr,n=h-l,relative=growth(x,l,h)/growth(ref,l,h)-1,change=calmar(x['nav'],l,h)-calmar(ref['nav'],l,h)))
        if k in primary:
            for t in range(cut,N+1):
                tab['nav'].append(dict(**cfg,day=dates[t],value=x['nav'][t]/x['nav'][cut]))
    for ph in ('actual','dual','post','late','full'):
        l,h=phases[ph]
        for k,y in [(B,F),(L,F),(J,F),(J,L),(J,B),('283A',F),('283E',F),(L,'283A'),('283AB',B),('283EB',B),(J,'283AB')]:
            u,v=data[k],data[y]
            cash=(u['rows'][l:h,:3]-v['rows'][l:h,:3]).sum(0)*S
            tab['pairs'].append(dict(key=k,ref=y,cost=c,mode=mode,phase=ph,deltaCM=calmar(u['nav'],l,h)-calmar(v['nav'],l,h),
                relative=growth(u,l,h)/growth(v,l,h)-1,crypto=cash[0],semi=cash[1],third=cash[2],net=sum(cash)))
        a0,h0,i0,j0=[growth(data[k],l,h)for k in primary]
        tab['interaction'].append(dict(cost=c,mode=mode,phase=ph,ratio=(j0/i0)/(h0/a0)-1,
          contrast=calmar(data[J]['nav'],l,h)-calmar(data[L]['nav'],l,h)-calmar(data[B]['nav'],l,h)+calmar(ref['nav'],l,h)))
    return {k:np.diff(x['nav'])/x['nav'][:-1]for k,x in data.items()}

def population():
    # Recover just the historical return matrices through MS279 with every original consistency check.
    src=inspect.getsource(archive.population).split("    for scope in ('union',):")[0]
    assert 'assert len(set(names))==1653' in src
    env=dict(vars(archive))
    exec(src+'    return names,both\n',env)
    return env['population'](defaultdict(list))
def family(data,tab):
    names,past=population()
    new=[(m,k)for m in ('raw','risk')for k in models if k!=F]
    cols=names+[m+'/'+k for m,k in new]
    mtx={c:np.column_stack([past[c]]+[data[m,c][k]for m,k in new]) for c in costs}
    for c in costs:np.testing.assert_allclose(data['raw',c][F],mtx[c][:,names.index('275E')],rtol=0,atol=1.e-11)
    for ph in ('actual','dual','post','late','full'):
        l,h=phases[ph]
        used={};idx=[];slots=[]
        for i in range(len(cols)):
            token=tuple(np.rint(mtx[c][l:h,i]*1.e10).astype('i8').tobytes() for c in costs)
            if token not in used:used[token]=len(idx);idx.append(i)
            slots.append(used[token])
        arr={c:mtx[c][l:h,idx]for c in costs}
        res=rb.audit.pbo(arr,8,[cols[i]for i in idx])
        tab['pbo'].append(dict(phase=ph,records=len(cols),unique=len(idx),pbo=res['pbo']))
        for m,k in new:
            for c in costs:
                score=rb.dsr(arr[c],slots[cols.index(m+'/'+k)],len(cols)+6)
                tab['dsr'].append(dict(mode=m,key=k,cost=c,phase=ph,trials=len(cols)+6,**(score or {})))
        print('family',ph,len(idx),res['pbo'],flush=True)
def report_stress(tab):
    for c in costs:
        for mode in ('raw','risk'):
            for sc in scenes:
                x0=source(c,F,mode,sc)
                for k in primary:
                    x=source(c,k,mode,sc)
                    for ph in ('actual','dual','post','late','native94'):
                        l,h=phases[ph];sl=slice(l-cut,h-cut)
                        p=x['pressure'][sl];z0=x['heavy'][sl];parts=x['parts'][sl]
                        ratio=growth(x,l,h)/growth(x0,l,h)-1
                        row=dict(cost=c,mode=mode,key=k,scene=sc,phase=ph,cagr=growth(x,l,h)**(365.25/(days[h]-days[l]))-1,
                          dd=draw(x['cal'][days[l]:days[h]+1]),relative=ratio,calmar=calmar(x['nav'],l,h),
                          deltaCM=calmar(x['nav'],l,h)-calmar(x0['nav'],l,h),
                          peak=max(p),heavy=max(z0),pressureDay=dates[l+int(np.argmax(p))],heavyDay=dates[l+int(np.argmax(z0))],
                          warn=int(sum(p>=1.)),fixedWarn=int(sum(z0>=1.)),over=int(sum(np.maximum(p,z0)>2.)),
                          minute=max(parts[:,0]),pending=max(parts[:,1]),buyFirst=max(parts[:,2]),tie=max(parts[:,3]))
                        tab['stress'].append(row)
                        if ph=='actual':
                            for i in np.flatnonzero(np.maximum(p,z0)>=1.):
                                tab['alerts'].append(dict(cost=c,mode=mode,key=k,scene=sc,date=dates[l+i],peak=p[i],heavy=z0[i]))
                    if sc=='normal':
                        v=normal(c,k,mode)
                        for f in ['nav','cal','core','goal','order','rows']:
                            tab['replay'].append(dict(cost=c,key=k,mode=mode,field=f,maxDelta=float(np.max(abs(v[f]-x[f])))))
            for k in primary:
                periods=[row for row in tab['stress'] if row['cost']==c and row['mode']==mode and row['key']==k and row['phase']=='actual']
                assert len(periods)==8
                worst=max(periods,key=lambda r:r['peak']);fixed=max(periods,key=lambda r:r['heavy'])
                alert=[row for row in tab['alerts'] if row['key']==k and row['cost']==c and row['mode']==mode]
                tab['extreme'].append(dict(key=k,cost=c,mode=mode,peak=worst['peak'],scene=worst['scene'],day=worst['pressureDay'],
                    heavy=fixed['heavy'],fixedScene=fixed['scene'],fixedDay=fixed['heavyDay'],
                    days=len(set(v['date']for v in alert if v['peak']>=1)),fixedDays=len(set(v['date']for v in alert if v['heavy']>=1)),
                    over=len(set(v['date']for v in alert if max(v['peak'],v['heavy'])>2))))
def getrow(tab,name,**args):
    v=[r for r in tab[name]if all(r[j]==p for j,p in args.items())]
    assert len(v)==1,(name,args,len(v))
    return v[0]
def gates(tab):
    for k in models:
        if k==F:continue
        tests={}
        def ck(name,value):tests[name]=rb.gate(value)
        for c in costs:
            ck(c+'-fit',fit(c,k)['passed']=='1')
            for mode in ('raw','risk'):
                key=dict(key=k,cost=c,mode=mode)
                def met(tag,phase):return getrow(tab,'metrics',key=tag,cost=c,mode=mode,phase=phase)
                for ph in ('actual','dual','post','late','full'):
                    y=met(k,ph);h=met(F,ph)
                    prefix=c+'-'+mode+'-'+ph+'-'
                    if ph=='post':
                        vals=[y['multiple']>=h['multiple'],y['calmar']>=h['calmar'],y['dd']<=h['dd']]
                        tab['hype'].append(dict(**key,relative=y['relative'],excessCM=y['calmar']-h['calmar'],
                            deltaDD=y['dd']-h['dd'],passes=int(all(vals)),failed='/'.join(a for a,w in zip(['终值','Calmar','回撤'],vals) if not w)))
                        ck(prefix+'hype',all(vals))
                    ck(prefix+'calmar',y['calmar']>h['calmar'])
                    ck(prefix+'sortino',y['sortino']>=h['sortino'])
                    if ph=='actual' and mode=='raw':ck(prefix+'material',y['cagr']>=h['cagr']+.20 or y['dd']<=h['dd']-.05)
                    if ph in ('actual','dual','post','late'):
                        ds=getrow(tab,'dsr',**key,phase=ph)
                        ck(prefix+'DSR',min(ds['iid'],ds['adjusted'])>=.95 if 'iid'in ds else None)
                p=c+'-'+mode+'-'
                row=getrow(tab,'robust',**key)
                for w in ('126','252'):
                    ck(p+w,min(row['win'+w+'start'],row['win'+w+'tail'])>=.6)
                ck(p+'group',row['positive']>=5 and row['top1']<=.3 and row['top3']<=.6)
                ck(p+'fixed63',row['fixed63_top1'] is not None and row['fixed63_top1']<=.3 and row['fixed63_top3']<=.6)
                ck(p+'remove1',row['remove1']>0)
                ck(p+'remove3',row['remove3']>0)
                if k in primary:
                    ck(p+'stress',getrow(tab,'extreme',**key)['over']==0)
                    d=getrow(tab,'stress',**key,phase='actual',scene='single')
                    ck(p+'delay',d['relative']>0 and d['deltaCM']>0)
                else:ck(p+'execution',None)
            neigh={B:[B+'thin',B+'wide'],L:[L+'lo',L+'hi'],J:[J+'lo',J+'hi',J+'thin',J+'wide']}.get(k,[])
            if neigh:
                for mode in ('raw','risk'):
                    changes=[getrow(tab,'metrics',key=g,cost=c,mode=mode,phase='actual')['excessCM'] for g in neigh]
                    rate=sum(v>0 for v in changes)/len(changes)
                    tab['neighbors'].append(dict(cost=c,key=k,mode=mode,count=len(changes),rate=rate,near=' '.join(neigh)))
                    ck(c+mode+'near',rate>=.7)
        for ph in ('actual','dual','post','late'):ck(ph+'PBO',getrow(tab,'pbo',phase=ph)['pbo']<=.20)
        for name,v in tests.items():tab['gates'].append(dict(key=k,test=name,status=v))
        tab['verdict'].append(dict(key=k,verdict=rb.verdict(tests),passed=list(tests.values()).count(rb.PASS),failed=list(tests.values()).count(rb.FAIL),missing=list(tests.values()).count(rb.UNKNOWN)))
def walk(data,tab):
    # Forward blocks are fixed; also show a retrospective expanding selector with a 21-session purge.
    for l in range(train,N,126):
        h=min(l+126,N);last=l-21
        for style,left in [('expand',cut),('rolling',last-504)]:
            for k in primary:
                joint=lambda d,e:min(calmar(np.r_[1.,np.cumprod(1.+data['raw',c][k])],d,e)for c in costs)
                tab['walk'].append(dict(first=dates[l],last=dates[h],n=h-l,style=style,key=k,train=joint(left,last),test=joint(l,h)))
            fold=tab['walk'][-len(primary):];best=max(fold,key=lambda r:r['train'])
            for r in fold:r.update(selected=int(r==best),gain=r['test']-fold[0]['test'])
    for c in costs:
        for k in primary:
            x=data['raw',c][k];y=data['raw',c][F]
            for ph in ('actual','dual','post','late'):
                l,h=phases[ph];w=h-l
                rng=np.random.default_rng(280283);diffs=[]
                for _ in range(50):
                    ids0=(rng.integers(w,size=(100,(w+20)//21,1))+np.arange(21))%w+l
                    ids0=ids0.reshape(100,-1)[:,:w]
                    def vals(z0):
                        v=np.column_stack((np.ones(100),np.cumprod(1.+z0[ids0],axis=1)))
                        return (v[:,-1]**(365.25/(days[h]-days[l]))-1)/np.max(1.-v/np.maximum.accumulate(v,axis=1),axis=1)
                    diffs.extend(vals(x)-vals(y))
                tab['bootstrap'].append(dict(key=k,cost=c,phase=ph,p=float(np.mean(np.array(diffs)>0)),low=np.quantile(diffs,.025),high=np.quantile(diffs,.975)))
def run():
    if (V/'results.json').exists():return seal(V)
    for p in (P,D,M,T):seal(p)
    prior=archive.currentRun.familyC
    assert archive.currentRun.sealed(prior)
    freeze(V,[D,M,T,prior],dict(population='MS279及此前1653条加本批17条原始和17条风险配平，按双成本日收益去重。DSR另计六次历史中断。同步抽块21期5000次。撤段仅替换收益，另列归因，不作为策略重演通过。'))
    try:
        tab=defaultdict(list);data={}
        for mode in ('raw','risk'):
            for c in costs:data[mode,c]=rows_for_cost(c,mode,tab)
        print('metrics verified',flush=True)
        report_stress(tab)
        assert all(all(v[t]for t in ('goal_le_rights','continuous','covered')) for v in tab['identity'])
        walk(data,tab)
        family(data,tab)
        gates(tab)
        for key,items in tab.items():csvout(V,key,items)
        finish(V,counts={k:len(v)for k,v in tab.items()},results=tab['verdict'])
    except Exception:fail(V);raise
if __name__=='__main__':
    with reserve(maximum=1,startup_mib=780,per_process_mib=520)as slot:
        print(slot,flush=True)
        run()
