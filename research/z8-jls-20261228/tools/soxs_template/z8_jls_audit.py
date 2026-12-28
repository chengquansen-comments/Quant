"""Audit all waves including structural failures with the shared Z2 standard."""
from .z8_jls_withdraw import *
from . import z8_jlr_report as pub0
from tools.data_center.storage import canonical,atomic_write
refs=bench
trialkeys=[k for k in allparams if k!='JLS00']
retest=['JLS06','JLS21',*targetlist]
watchkey='JLS33'
paths0=[stage0,*sorted(set(dirs.values())),*map(newdir,retest),*map(cutbook,targetlist)]
auditdir=place('audit');reportdir=place('report')
def historical(c):
    y=priorlab.historical(c)
    for k in priorlab.trialkeys:y[k]=np.load(locate(k)/f'{c}-{k}.npz')['nav']
    assert len(y)==297
    return y
def extra(add,c,k,x):
    b=x['book'];p0=money(x)
    m=np.load(stage0/'regime.npz')['state']
    assert np.allclose(p0.sum(1),b[:,0])
    for ph,l,h in spans:
        base0=dict(key=k,cost=c,phase=ph)
        for mode in ['DEEP','ATTACK','NORMAL','TOP','remaining']:
            flag=(m==mode)if mode!='remaining'else ~np.isin(m,['DEEP','ATTACK','NORMAL','TOP'])
            flag[:l]=False;flag[h:]=False
            val=p0[flag].sum(0)
            add('role',**base0,state=mode,periods=flag.sum(),runs=count(flag)['onRuns'],C=val[0],V=val[1],T=val[2],total=val.sum())
            if mode=='DEEP'and ph=='all':
                for u,w in zip(np.flatnonzero(flag&~np.r_[False,flag[:-1]]),np.flatnonzero(flag&~np.r_[flag[1:],False])+1):
                    add('deep',key=k,cost=c,first=d34[u],last=d34[w],n=w-u,v7=sum(p0[u:w,1]),total=sum(b[u:w,0]))
        off=funds.core.days[l]-funds.core.days[0];end=funds.core.days[h]-funds.core.days[0]
        cal=x['cal'][off:end+1];dd=1-cal/np.maximum.accumulate(cal);peaks=np.flatnonzero(dd<1.e-13)
        depths=np.maximum.reduceat(dd,peaks)
        add('depth',**base0,**{'N'+str(v):sum(depths>v/100)for v in [15,17,18,19,20,21,22,23,24,25]},days20=sum(dd>.2),area20=np.maximum(dd-.2,0).sum(),area15=np.maximum(dd-.15,0).sum())
        date0=np.datetime64(d34[l]);stamp=lambda i:str(date0+int(i))
        for i,j in zip(peaks,np.r_[peaks[1:],len(cal)]):
            if max(dd[i:j])<=.15:continue
            trough=i+dd[i:j].argmax()
            a=max(l,np.searchsorted(funds.core.days,funds.core.days[l]+i,side='right')-1)
            e=min(h,np.searchsorted(funds.core.days,funds.core.days[l]+trough))
            v=p0[a:e].sum(0)
            add('drawdowns',**base0,peak=stamp(i),low=stamp(trough),recover=stamp(j)if j<len(cal)else 'open',days=min(len(cal)-1,j)-i,depth=dd[trough],days20=sum(dd[i:j]>.2),fromClose=d34[a],toClose=d34[e],C=v[0],V=v[1],T=v[2])
def test():
    links=[*paths0,AU,D5,*[checkdir(parent)],*[q[0]for q in priorlab.sources],*priorlab.paths0]
    seal3(auditdir,'audit',allparams,dict(tests=retest,withdraw=targetlist,neighbors=near3,
        metrics='三波共计52条新路径及原版逐项复现，38超限开跑前剔除。原生94期独立起账。双成本较低Calmar扩窗，分窗按原连续路径独立重置峰值。第三仓实际名义、预留和总敞口按共同期平均。等敞口另加固定现金配平和实际调低高侧重演。历史族含前297条并经济去重，局部含三对照。全系为已见历史，禁止下单。',failed=digest(broken/'failed_run.json')),list(dict.fromkeys(links)))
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
                    panel0[k]=x['nav'];extra(add,c,k,x)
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
        u=units3(spec0)
        def pass0(r,ph='all'):
            v=lambda key,c:cmp[key,c,'normal',ph,base]
            return int(all(v(k,c)['cagr']>=v(r,c)['cagr']-1e-10 and v(k,c)['dd']<=v(r,c)['dd']+1e-10 for c in cost))
        safe=int(all(sum(pick(k,c)[z]for z in ['authHits','cutHits','closeHits'])==0 for c in cost))
        a,b=map(lambda c:pick(k,c),cost)
        add('screen',key=k,id=version(k),spec=json.dumps(spec0),**u,main=a['cagr'],stress=b['cagr'],ddMain=a['dd'],ddStress=b['dd'],JYP06=pass0(base),JPL37=pass0(anchor),JLR96=pass0(parent),both=int(u['inside']and all(pass0(q)for q in refs)),bothAmounts=int(all(.10<=r[m]<=.12 for r in [a,b]for m in ('thirdUsed','reserve'))),less20=int(all(r['n20']<pick(parent,c)['n20']for c,r in zip(cost,[a,b]))),preGain=int(all(cmp[k,c,'normal','pre',parent]['relative']>=0 for c in cost)),countMain=a['n20'],countStress=b['n20'],noHits=safe,both_eras=int(all(pass0(r,ph)for r in refs for ph in ['pre','post'])))
    feasible=[k for k in trialkeys if units3(allparams[k])['inside']]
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
    except Exception as exc:d.locally(fail,writer=writer)(auditdir,exc);raise

