"""Four-control robustness and economic attribution on the exact same clock."""
from .z8_jld_slim import *
refs=controls4
allparams=proposals|light
trialkeys=[k for k in allparams if k!='JLS54-R']
retest=main4
targetlist=main4
near3=near4
newdir=case4
cutbook=remove4
paths0=[*batchdirs,simple,*map(case4,retest),*map(remove4,retest)]
auditdir=here('audit');reportdir=here('report')
def look(c,k,s='normal'):
    if k in light:return dict(np.load(simple/f'normal-{c}-{k}.npz'))
    return read4(c,k,s)
def historical(c):
    y=prior33.historical(c)
    for k in prior33.trialkeys:y[k]=np.load(dirs[k]/f'normal-{c}-{k}.npz')['nav']
    assert len(y)==349
    return y
def analysis4(add,c,k,x):
    if k in refs:return
    a=x['allocation'];b=x['book'];new=mapped=k in main4
    for ph,l,h in spans:
        q=a[l:h];w=q[:,4]>1.e-9
        g=count(w)
        add('allocations',key=k,cost=c,phase=ph,periods=h-l,available=q[:,4].mean(),C_block=q[:,7].mean(),V_block=q[:,8].mean(),C_granted=sum(q[:,7]+1.e-9<q[:,4]),V_granted=sum(q[:,8]+1.e-9<q[:,4]),riskDays=sum(q[:,10:12].max(1)>1e-9),allDays=sum(q[:,12:14].max(1)>1.e-9),activeBoost=sum(q[:,18:20].max(1)>1.+1.e-9),**g)
    if not new:return
    m=np.load(stage0/'regime.npz')['state']
    y=look(c,b33);q=look(c,'JLS54-E')
    for ref,z in [(b33,y),('JLS54-E',q)]:
        for label,s in [('cash',a[:,4]>1.e-9),('noCash',a[:,4]<=1.e-9),('pressure',a[:,9]>.5),('safe',a[:,9]<=.5),('deep',m=='DEEP')]:
            v=(money(x)-money(z))[s].sum(0)
            add('conditional',key=k,cost=c,ref=ref,scope=label,periods=sum(s),C=v[0],V=v[1],T=v[2],net=v.sum(),log=edge(x,z)[s].sum())
    for i,row in enumerate(a):
        add('daily',key=k,cost=c,date=d34[i],phase=m[i],room=row[1],shadow=row[2],reserve=row[3],cash=row[4],cFlag=int(row[5]),vFlag=int(row[6]),cHeld=row[7],vHeld=row[8],pressure=row[9],cBudget=row[10],vBudget=row[11],cTrim=row[12],vTrim=row[13],prior=b[i,5]/size,coreC=b[i,6]/size,coreV=b[i,7]/size)
def test():
    links=[*paths0,*traces]
    lock4(auditdir,'audit',allparams,dict(tests=retest,neighbors=near4,verify='完整历史349条加新策略，JLS54-R复现不重计。旧对照、库存、压力及每段许可分列，原始和按经济路径去重的PBO均保留。非前瞻。'),links)
    tables={};nav={};matrix={};cmp={}
    def add(keyname,**kw):tables.setdefault(keyname,[]).append(kw)
    for c in cost:
        panel0=historical(c)
        for s in ['normal',*tests,'native']:
            ctrls={a:look(c,a,s)for a in refs}
            for k in [*refs,*(trialkeys if s=='normal'else retest)]:
                x=look(c,k,s)
                if k in refs:store(auditdir/f'control-{s}-{c}-{k}.npz',**x)
                if s=='normal':
                    panel0[k]=x['nav'];extra(add,c,k,x);analysis4(add,c,k,x)
                if s=='native':
                    for ref,y in ctrls.items():
                        v=x['nav'];cal=x['cal']
                        add('native',key=k,cost=c,ref=ref,total=v[-1]/size-1,relative=v[-1]/y['nav'][-1]-1,dd=max(1-cal/np.maximum.accumulate(cal)),auth=sum(x['limits'][:,4]>=1.))
                    continue
                dec=x['decision'];auth=x['limits'][:,4]
                upper=x.get('uncut',x['conservative'][:,3]if 'conservative'in x else dec[:,1]*0+dec[:,2])
                if k in retest or k in refs:
                    for i in np.flatnonzero((dec[:,2]>=1)|(auth>=1)|(upper>=1)):
                        add('breaches',key=k,cost=c,case=s,decision=d34[i],after=d34[i+1],risk=dec[i,2],approved=auth[i],uncut=upper[i],heldCrypto=sum(dec[i,6:10]),approvedV=sum(abs(dec[i,13:16])),heldV=sum(abs(dec[i,16:19])),priorV=sum(abs(dec[i,19:22])))
                for ph,l,h in spans:
                    for ref,y in ctrls.items():
                        a=perf(x,y,l,h);hdr=dict(key=k,cost=c,case=s,phase=ph,ref=ref)
                        a.update(uncutHits=sum(upper[l:h]>=1.),uncutPeak=max(upper[l:h]),timing=(dec[l:h,5]<1.-1.e-9).sum(),C=x['book'][l:h,6].mean()/size,V=x['book'][l:h,7].mean()/size)
                        add('metrics',**hdr,**a);cmp[k,c,s,ph,ref]=a
                        if s!='normal' or k not in trialkeys:continue
                        gross=a['gross'];g0=y['book'][l:h,8].mean()/size
                        ra=np.diff(x['nav'][l:h+1])/x['nav'][l:h];rb=np.diff(y['nav'][l:h+1])/y['nav'][l:h]
                        p=min(gross,g0)
                        z0=ra*p/gross;z1=rb*p/g0
                        add('cash_match',**hdr,mu=p,weightA=p/gross,weightB=p/g0,relative=np.prod(1.+z0)/np.prod(1.+z1)-1,cagr=annual(z0,l,h),baseline=annual(z1,l,h))
                    if s=='normal' and k in retest:
                        for n in ['mix5','mix21','mix42']:
                            for stage in range(4):
                                cells=phase34[n][l:h]==stage
                                add('cycles',key=k,cost=c,phase=ph,clock=n,state=stage,n=cells.sum(),**{ref:edge(x,y)[l:h][cells].sum()for ref,y in ctrls.items()})
            print('read',s,c,flush=True)
        nav[c]=panel0;names=list(panel0)
        matrix[c]=np.column_stack([np.diff(v)/v[:-1]for v in panel0.values()])
        for k in trialkeys:
            v=panel0[k]
            for ref in refs:
                b=panel0[ref];net=np.diff(np.log(v/b));tag=dict(key=k,cost=c,ref=ref)
                g={str(l):net[l:h].sum()for l,h in old.blocks}
                for l,h in old.blocks:add('events',**tag,start=l,end=h,first=d34[l],last=d34[h],log=g[str(l)])
                for y in sorted(set(z[:4]for z in d34[1:])):
                    mask=np.array([t[:4]==y for t in d34[1:]])
                    add('annual',**tag,year=y,gain=np.expm1(net[mask].sum()),omit=np.expm1(net[~mask].sum()))
                rates={}
                for ph,l,h in spans:
                    for n,t in product([126,252],[False,True]):
                        z=gate0.windows(d34[l:h+1],v[l:h+1],b[l:h+1],n,t)
                        if ph=='all':rates[str(n)+('T'if t else 'H')]=z['wins']/z['count']
                        add('windows',**tag,phase=ph,n=n,tail=int(t),win=z['wins'],total=z['count'],remainder=z['remainder'],joint=sum(r['joint']for r in z['rows']),status=z['status'])
                pos=sorted((max(0.,u)for u in g.values()),reverse=True)
                add('robust',**tag,**rates,**gate0.concentration(g),**gate0.dsr(matrix[c],names.index(k),len(names)),ex1=np.expm1(net.sum()-sum(pos[:1])),ex3=np.expm1(net.sum()-sum(pos[:3])))
        print(c,len(names),flush=True)
    def uniq(pool):
        keep=[]
        for i in pool:
            if not any(all(np.allclose(matrix[c][:,i],matrix[c][:,j],atol=1.e-11,rtol=1.e-10)for c in cost)for j in keep):keep.append(i)
        return keep
    allids=list(range(len(names)));newids=[names.index(k)for k in [*refs,*trialkeys]]
    for label,cols in [('new',newids),('newUnique',uniq(newids)),('history',allids),('unique',uniq(allids))]:
        for blocks in [6,8]:
            family0=[names[i]for i in cols]
            result=gate0.audit.pbo({c:matrix[c][:,cols]for c in cost},blocks,family0)
            add('pbo',scope=label,versions=len(cols),blocks=blocks,pbo=result['pbo'],ties=sum(r['rank_fraction']==.5 for r in result['splits']),names=' '.join(family0))
            for r in result['splits']:add('splits',scope=label,blocks=blocks,**r)
    pick=lambda k,c:cmp[k,c,'normal','all',base]
    for k in trialkeys:
        spec0=allparams[k]
        u=measure4(spec0)
        def pass0(r,ph='all'):
            v=lambda key,c:cmp[key,c,'normal',ph,base]
            return int(all(v(k,c)['cagr']>=v(r,c)['cagr']-1e-10 and v(k,c)['dd']<=v(r,c)['dd']+1e-10 for c in cost))
        safe=int(all(sum(pick(k,c)[z]for z in ['authHits','cutHits','closeHits'])==0 for c in cost))
        a,b=map(lambda c:pick(k,c),cost)
        add('screen',key=k,id=version(k),spec=json.dumps(spec0),**u,main=a['cagr'],stress=b['cagr'],ddMain=a['dd'],ddStress=b['dd'],JYP06=pass0(base),JPL37=pass0(anchor),JLR96=pass0(parent),JLS33=pass0(b33),both=int(u['inside']and all(pass0(q)for q in refs)),bothAmounts=int(all(.10<=r[m]<=.12 for r in [a,b]for m in ('thirdUsed','reserve'))),less20=int(all(r['n20']<pick(parent,c)['n20']for c,r in zip(cost,[a,b]))),preGain=int(all(cmp[k,c,'normal','pre',parent]['relative']>=0 for c in cost)),fewerDays=int(all(r['deep']<pick(parent,c)['deep']for c,r in zip(cost,[a,b]))),countMain=a['n20'],countStress=b['n20'],noHits=safe,both_eras=int(all(pass0(r,ph)for r in refs for ph in ['pre','post'])))
    feasible=[k for k in trialkeys if measure4(allparams[k])['inside']]
    for target in [*retest,'pick']:
        r={c:[]for c in cost}
        for i in range(504,1300,126):
            h=min(i+126,1300)
            order=lambda k:min(gate0.engine.nav_stats(nav[c][k][:i],d34[:i])['calmar']for c in cost)
            chosen=max(feasible,key=order)if target=='pick'else target
            add('walk',target=target,cut=d34[i-1],start=d34[i],end=d34[h],chosen=chosen,score=order(chosen))
            for c in cost:r[c].extend(matrix[c][i:h,names.index(chosen)])
        for c in cost:
            v=np.r_[1.,np.cumprod(1+np.array(r[c]))];a=gate0.engine.nav_stats(v,d34[504:])
            for ref in refs:
                b=nav[c][ref][504:];q=gate0.engine.nav_stats(b,d34[504:])
                add('wf',target=target,cost=c,ref=ref,relative=v[-1]*b[0]/b[-1]-1,calmar=a['calmar'],base=q['calmar'],dd=a['drawdown'],dd_ref=q['drawdown'])
    store(auditdir/'family.npz',keys=np.array(names),main=matrix['main'],stress=matrix['stress'])
    for name,v in tables.items():rowsave(auditdir,name+'.csv',v)
    finish(auditdir,dict(qualified=[],forward=0,orders=False));print(verified(auditdir))
if __name__=='__main__':
    try:test()
    except Exception as exc:record_failure(auditdir,exc);raise

