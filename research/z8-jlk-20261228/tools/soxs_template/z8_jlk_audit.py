"""Gross matching, permission attribution and complete historical family checks."""
from .z8_jlk_more import *
refs=ctrl
allparams=arms|extraarms
trialkeys=list(allparams)
retest=[*main5,merge]
targetlist=main5
near3=near5
newdir=case5
paths0=[D,B5,*batches5,W,G5,*map(case5,retest),*map(remove5,main5)]
auditdir=folder5('audit');reportdir=folder5('report')
def look(c,k,s='normal'):
    if k in extraarms and s=='normal':return dict(np.load(G5/f'normal-{c}-{k}.npz'))
    return read5(c,k,s)
def historical(c):
    y=lab4.historical(c)
    for k in lab4.trialkeys:y[k]=lab4.look(c,k)['nav']
    assert len(y)==400
    return y
ablation={**counter,'JLS57-W':'JLS57-C0','JLS57-P':'JLS57-C0','JLS57-F':'JLS57-C0','JLS57-C':'JLS57-C0','JLS57-V':'JLS57-C0',
    'JLS58-L':'JLS58-C0','JLS58-P':'JLS58-C0','JLS58-A':'JLS58-C0','JLS58-X':'JLS58-C0','JLS58-C0':'JLS58-Age',
    'JLS59-F':'JLS59','JLS59-D':'JLS59','JLS59-Idle':'JLS59-D','JLS59-Base':'JLS59-D','JLS59-Merge':'JLS59-Base','JLS59-Flow':'JLS59-Merge',
    'JLS60-T':'JLS58-C0','JLS60-Merge':'JLS58-Merge','JLS60-Simple':'JLS59-Base','JLS60-Idle':'JLS60-Simple','JLS60-Age0':'JLS60-Merge'}
def analysis5(add,c,k,x):
    if k in refs and k!=parent:return
    if k==parent:x=dict(np.load(B5/f'{c}.npz'))
    a=x['requests']
    for ph,l,h in spans:
        for label,sl in [('crypto',slice(0,4)),('V7',slice(4,7)),('third',slice(7,8))]:
            b=a[l:h,:,sl].sum(2)
            vals={m:round(b[:,i].sum()*size,5)for i,m in enumerate(fields[:12])if m!='asked'}
            add('flow',key=k,cost=c,phase=ph,sleeve=label,**vals,days=sum(b[:,8]>1.e-9),affected=sum(b[:,11]>1.e-9),**count(b[:,11]>1.e-9))
        for r in ([ablation[k]] if k in ablation else [])+(['JLS58']if k=='JLS60'else []):
            y=look(c,r);v=perf(x,y,l,h);o=perf(y,y,l,h)
            add('increment',key=k,cost=c,phase=ph,ref=r,cagrDelta=v['cagr']-o['cagr'],ddDelta=v['dd']-o['dd'],n20Delta=v['n20']-o['n20'],daysDelta=v['deep']-o['deep'],**v)
    if k in [parent,*main5]:
        for j,n in enumerate(names5):
            for i in np.flatnonzero(a[:,8,j]>1.e-9):
                row=a[i,:,j]
                add('legs',key=k,cost=c,day=d34[i],symbol=n,**{m:round(float(v)*size,6)for m,v in zip(fields[:-1],row[:-1])},allowed=row[-1])
def test():
    lock(auditdir,'audit',allparams,criteria|dict(verify='前400条与本轮试验全部计算PBO，经济等价去重。账本独立打印常态、分段、半量、延迟、剔除布油、阻塞与原生。现金配平与重演分列。原DEEP按同一日期标记。按各自对照做消融。',pairs=ablation,extraStudy=reason5),paths0+[lab4.auditdir])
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
                    panel0[k]=x['nav'];extra(add,c,k,x);analysis5(add,c,k,x)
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
        u=complexity_all(spec0)
        def pass0(r,ph='all'):
            v=lambda key,c:cmp[key,c,'normal',ph,base]
            return int(all(v(k,c)['cagr']>=v(r,c)['cagr']-1e-10 and v(k,c)['dd']<=v(r,c)['dd']+1e-10 for c in cost))
        safe=int(all(sum(pick(k,c)[z]for z in ['authHits','cutHits','closeHits'])==0 for c in cost))
        a,b=map(lambda c:pick(k,c),cost)
        add('screen',key=k,id=version(k),spec=json.dumps(spec0),**u,main=a['cagr'],stress=b['cagr'],ddMain=a['dd'],ddStress=b['dd'],JYP06=pass0(base),JPL37=pass0(anchor),JLR96=pass0(parent),both=int(u['inside']and all(pass0(q)for q in refs)),bothAmounts=int(all(.10<=r[m]<=.12 for r in [a,b]for m in ('thirdUsed','reserve'))),less20=int(all(r['n20']<pick(parent,c)['n20']for c,r in zip(cost,[a,b]))),preGain=int(all(cmp[k,c,'normal','pre',parent]['relative']>=0 for c in cost)),fewerDays=int(all(r['deep']<pick(parent,c)['deep']for c,r in zip(cost,[a,b]))),countMain=a['n20'],countStress=b['n20'],noHits=safe,both_eras=int(all(pass0(r,ph)for r in refs for ph in ['pre','post'])))
    feasible=[k for k in trialkeys if complexity_all(allparams[k])['inside']]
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


