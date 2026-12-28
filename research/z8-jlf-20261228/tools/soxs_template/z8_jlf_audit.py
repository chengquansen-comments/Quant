"""Inventory controls and dual-cost floor Calmar. All failed hypotheses remain visible."""
from .z8_jlf_channel import *
refs=ctrl
allparams=models|channel
trialkeys=[k for k in allparams if k!='JLS61-R']
retest=mains+watch6
targetlist=retest
newdir=tcase
near3=near6
paths0=[*blocks6,stopdir,repair,attr,B,*map(tcase,retest),*map(rcase,retest)]
auditdir=path6('audit');reportdir=path6('report')
def look(c,k,s='normal'):
    if k in channel:return dict(np.load(B/f'normal-{c}-{k}.npz'))
    return view6(c,k,s)
def historical(c):
    y=lab5.historical(c)
    for k in lab5.trialkeys:y[k]=lab5.look(c,k)['nav']
    assert len(y)==453
    return y
comparisons={'JLS62-C':['JLS62-C0',parent],'JLS63-C':['JLS62-C0',parent],'JLS62':['JLS62-C','JLS61-None'],
 'JLS63':['JLS63-C','JLS61-None'],'JLS64':['JLS64-Core','JLS61-None'],'JLS62-Blend':['JLS61-E'],'JLS63-Age':['JLS61-E'],'JLS63-Gain':['JLS61-E'],'JLS64-Tight':['JLS61-E'],'JLS64-Shared':['JLS64'],'JLS64-T40':['JLS64-Third']}
def detail6(add,c,k,x):
    if k in refs:return
    a=x['controller']
    for ph,l,h in spans:
        z=a[l:h]
        for j,label in enumerate(['crypto','V7']):
            cut=z[:,2+j];before=z[:,j]
            add('state',cost=c,key=k,phase=ph,sleeve=label,avg=cut.mean(),original=before.mean(),increase=sum(cut>before+1.e-8),decrease=sum(cut<before-1.e-8),pressureDays=sum(z[:,16]>.60),third=sum(z[:,19]>1.e-9),**count(cut>1.e-8))
        for ref in comparisons.get(k,[]):
            y=look(c,ref);m=perf(x,y,l,h);o=perf(y,y,l,h)
            add('increment',key=k,cost=c,ref=ref,phase=ph,ddDelta=m['dd']-o['dd'],cagrDelta=m['cagr']-o['cagr'],cmDelta=m['calmar']-o['calmar'],**m)
    if k in retest:
        for i,row in enumerate(a):
            add('daily',cost=c,key=k,day=d34[i],**dict(zip(['oldC','oldV','cutC','cutV','ageC','ageV','stallC','stallV','peakC','peakV','givenC','givenV','pnlC','pnlV','pressureC','pressureV','joint','targetT','keptT','cutT','stop','active'],row)))
def test():
    assert selected()==mains
    lock6(auditdir,'audit',allparams|cohorts,dict(first=definitions,second=supplement,tests=retest,identity='既往453项加48个研究路径和5条停加仓诊断，累计及经济去重均报。两条错误周期的旧结果只用于逐项对账，不作为独立试验支持。策略内比较不含停加仓诊断及复现。逐期扩窗另列准许留用母版的选择。'),paths0+[lab5.auditdir])
    tables={};nav={};matrix={};cmp={}
    def add(keyname,**kw):tables.setdefault(keyname,[]).append(kw)
    for c in cost:
        panel0=historical(c)
        for k in cohorts:
            x=look(c,k)
            panel0[k]=x['nav']
            for ph,l,h in spans:add('stop',key=k,cost=c,phase=ph,stops=int(x['controller'][l:h,20].sum()),**perf(x,look(c,parent),l,h))
        for k in keys6:
            z=read6(c,k)
            checkparent(z,c)
            add('duplicates',key=k,cost=c,original=index6(k).name,actual='12',used=repair.name,rechecked=True)
        for s in ['normal',*tests,'native']:
            ctrls={a:look(c,a,s)for a in refs}
            for k in [*refs,*(trialkeys if s=='normal'else retest)]:
                x=look(c,k,s)
                if k in refs:store(auditdir/f'control-{s}-{c}-{k}.npz',**x)
                if s=='normal':
                    panel0[k]=x['nav'];extra(add,c,k,x);detail6(add,c,k,x)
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
        u=size6(spec0)
        def pass0(r,ph='all'):
            v=lambda key,c:cmp[key,c,'normal',ph,base]
            return int(all(v(k,c)['cagr']>=v(r,c)['cagr']-1e-10 and v(k,c)['dd']<=v(r,c)['dd']+1e-10 for c in cost))
        safe=int(all(sum(pick(k,c)[z]for z in ['authHits','cutHits','closeHits'])==0 for c in cost))
        a,b=map(lambda c:pick(k,c),cost)
        add('screen',key=k,id=version(k),spec=json.dumps(spec0),**u,main=a['cagr'],stress=b['cagr'],ddMain=a['dd'],ddStress=b['dd'],JYP06=pass0(base),JPL37=pass0(anchor),JLR96=pass0(parent),both=int(u['inside']and all(pass0(q)for q in refs)),bothAmounts=int(all(.10<=r[m]<=.12 for r in [a,b]for m in ('thirdUsed','reserve'))),less20=int(all(r['n20']<pick(parent,c)['n20']for c,r in zip(cost,[a,b]))),preGain=int(all(cmp[k,c,'normal','pre',parent]['relative']>=0 for c in cost)),fewerDays=int(all(r['deep']<pick(parent,c)['deep']for c,r in zip(cost,[a,b]))),countMain=a['n20'],countStress=b['n20'],noHits=safe,both_eras=int(all(pass0(r,ph)for r in refs for ph in ['pre','post'])))
    feasible=[k for k in trialkeys if size6(allparams[k])['inside']]
    for target in [*retest,'pick','retain']:
        r={c:[]for c in cost}
        for i in range(504,1300,126):
            h=min(i+126,1300)
            order=lambda k:min(gate0.engine.nav_stats(nav[c][k][:i],d34[:i])['calmar']for c in cost)
            chosen=max([parent]+feasible,key=order) if target=='retain'else max(feasible,key=order)if target=='pick'else target
            add('walk',target=target,cut=d34[i-1],start=d34[i],end=d34[h],chosen=chosen,score=order(chosen))
            for c in cost:r[c].extend(matrix[c][i:h,names.index(chosen)])
        for c in cost:
            v=np.r_[1.,np.cumprod(1+np.array(r[c]))];a=gate0.engine.nav_stats(v,d34[504:])
            for ref in refs:
                b=nav[c][ref][504:];q=gate0.engine.nav_stats(b,d34[504:])
                add('wf',target=target,cost=c,ref=ref,relative=v[-1]*b[0]/b[-1]-1,calmar=a['calmar'],base=q['calmar'],dd=a['drawdown'],dd_ref=q['drawdown'])
    store(auditdir/'family.npz',keys=np.array(names),main=matrix['main'],stress=matrix['stress'])
    for ph,l,h in spans:
        for sc in ['normal',*tests]:
            def keyscore(k):return min(float(cmp[k,c,sc,ph,parent]['calmar'])for c in cost)
            for rank,k in enumerate(sorted(refs+(trialkeys if sc=='normal'else retest),key=keyscore,reverse=True),1):
                metrics=[cmp[k,c,sc,ph,parent]for c in cost];baseStats=[cmp[parent,c,sc,ph,parent]for c in cost]
                add('rank',phase=ph,case=sc,rank=rank,key=k,score=keyscore(k),main=metrics[0]['calmar'],stress=metrics[1]['calmar'],both=int(all(float(a['calmar'])>float(b['calmar'])+1.e-10 for a,b in zip(metrics,baseStats))),scoreDelta=keyscore(k)-keyscore(parent))
    for name,v in tables.items():rowsave(auditdir,name+'.csv',v)
    finish(auditdir,dict(qualified=[],forward=0,orders=False));print(verified(auditdir))
if __name__=='__main__':
    try:test()
    except Exception as exc:record_failure(auditdir,exc);raise


