"""Rank fixed paths, report risk, robustness and both parents on matching dates."""
from .z8_jlr_extend import *
from .z8_jpl_audit import past,exfolder,family5
from .z8_jpl_report import reportdir as olddelivery
trialkeys=list(allspec)
retest=['JLR34','JLR54','JLR65','JLR80','JLR90','JLR96']
watchkey='JLR96'
checkdir=lambda k:outp('check-'+k.lower())
dropdir=lambda k:outp('withdraw-'+k.lower())
paths0=[V,C,F,VE,D3,T2,ZV,*[q[0]for q in sources],*map(checkdir,retest),*map(dropdir,refs)]
AU=outp('audit');OUT=outp('report')
def historical(c):
    y=family5(c)
    for k in past:
        f=exfolder(k);verified(f)
        for q in data(f,'index'):
            if q['cost']==c and q['case']=='normal':y[q['key']]=np.load(f/q['file'])['nav']
    for k in plans:y[k]=np.load(dir0(k)/f'{c}-{k}.npz')['nav']
    assert len(y)==181
    return y
def ledger(c,k,s='normal'):return fetch(k,c,s)
def annual(r,l,h):
    return np.exp(np.log1p(r).sum()*365.25/(funds.core.days[h]-funds.core.days[l]))-1
def test():
    freeze0(AU,'audit',allspec,dict(verification=retest,primary='JLR96',clock='主压、全期、分段和情景各与双基线比较；跨日预留与追加版本逐批保留。双成本最低Calmar为历史排名，严格候选只看组数和信号数上限，504期后126期一折，末日隔离一日。当前族、全可复核旧族以及经济去重分列。',matching='在重新执行的缩双核名义对照之外，补充整体现金配平归因。保持同一个7.5万执行账户原有实际交易与费用，按相对总名义权重折入无息现金。只作恒定混合归因，非再成交。',validity='各轮全窗已见，额外决策门槛不追认为独立前瞻。'),paths0)
    tables={};nav={};matrix={};cmp={}
    def add(keyname,**kw):tables.setdefault(keyname,[]).append(kw)
    for c in cost:
        panel0=historical(c)
        for s in ['normal',*tests,'native']:
            ctrls={a:ledger(c,a,s)for a in refs}
            for k in [*refs,*(trialkeys if s=='normal'else retest)]:
                x=ledger(c,k,s)
                if s=='normal':panel0[k]=x['nav']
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
                        if s!='normal' or k not in retest:continue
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
    for k,spec0 in allspec.items():
        u=complexity(spec0)
        def pass0(r,ph='all'):
            v=lambda key,c:cmp[key,c,'normal',ph,base]
            return int(all(v(k,c)['cagr']>=v(r,c)['cagr']-1e-10 and v(k,c)['dd']<=v(r,c)['dd']+1e-10 for c in cost))
        safe=int(all(sum(pick(k,c)[z]for z in ['authHits','cutHits','closeHits'])==0 for c in cost))
        a,b=map(lambda c:pick(k,c),cost)
        add('screen',key=k,id=version(k),spec=json.dumps(spec0),**u,main=a['cagr'],stress=b['cagr'],ddMain=a['dd'],ddStress=b['dd'],JYP06=pass0(base),JPL37=pass0(anchor),both=int(u['inside']and pass0(base)and pass0(anchor)),noHits=safe,both_eras=int(all(pass0(r,ph)for r in refs for ph in ['pre','post'])))
    feasible=[k for k in trialkeys if complexity(allspec[k])['inside']]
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
    for name,v in tables.items():rowsave(AU,name+'.csv',v)
    finish(AU,dict(qualified=[],forward=0,orders=False));print(verified(AU))
if __name__=='__main__':test()

