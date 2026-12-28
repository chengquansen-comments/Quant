"""Frozen promotion audit and common-cost same-age attribution."""
from .z8_jyp_lock_check import *
A=dest('audit-r1')
def panel5(c):
    base=panelp(c)
    base.update({k:read5(c,k)['nav']for k in choices})
    assert len(base)==86
    return base
def run():
    seal5(A,'audit-r1',dict(inputs={w.name:verified(w)for w in [L,X]},detail='72条原有加14条新路径，按原事件与窗口、暴露、成本标准。额外反证用维持V7旧新，只将已持及在途加密名义在申报前上漂5%或10%，按绝对量重计分档，不改净值、不选参数。V7新增许可原始压力和限后压力均留档。配对区间用21/63期分段块自助法3000次。'))
    tb={}
    def save(table,**k):tb.setdefault(table,[]).append(k)
    rng=np.random.default_rng(34037);mat={};libraries={}
    new=list(choices);allkeys=controls+new
    frame={}
    for c in cost:
        library=panel5(c);names=list(library);libraries[c]=library
        mat[c]=np.column_stack([np.diff(t)/t[:-1]for t in library.values()])
        for s in ['normal',*tests]:
            keys=allkeys if s in ('normal','stuck')else controls+cohort
            paths={k:read5(c,k,s)for k in keys}
            if s=='normal':frame[c]=paths
            bs=paths['J01'];r0=paths['JY33L']
            for k,x in paths.items():
                app=limits34(x);b=x['book']
                for ph,l,h in spans:
                    hdr=dict(key=k,cost=c,case=s,phase=ph)
                    z=funds.core.stats(x,bs,l,h);v=b[l:h]
                    cash=v[:,0].sum();fees=v[:,14]+v[:,16]+v[:,17]
                    rel=lambda a:(x['nav'][h]/x['nav'][l])/(a['nav'][h]/a['nav'][l])-1
                    save('metrics',**hdr,**z,vs33=rel(r0),vs01=rel(paths['JYP01']),vsParent=rel(paths[mapping[k]]) if k in mapping else '',cash=cash,cashDelta=cash-bs['book'][l:h,0].sum(),cash33=cash-r0['book'][l:h,0].sum(),fees=fees.sum(),fund=v[:,15].sum(),resize=v[:,16].sum(),gross=v[:,8].mean()/size,reserve=v[:,4].mean()/size,turn=v[:,10].sum()*365.25/(funds.core.days[h]-funds.core.days[l]),old=x['inv'][l:h,4].mean()if 'inv'in x else '',auth=sum(app[l:h]>=1.)if app is not None else '',authPeak=max(app[l:h]) if app is not None else '')
                for typ,sh,drop,mm in guard.scenes:
                    for tag,z in zip(['close','overlap'],pressure28(x,sh,drop,mm)):
                        for ph,l,h in spans:
                            y=z[l:h]
                            save('risk',key=k,cost=c,case=s,phase=ph,test=typ,clock=tag,peak=max(y),n85=sum(y>.85),hits=sum(y>=1),date=d34[1+l+int(np.argmax(y))],excess=np.maximum(y-1,0).sum())
                if k in choices:
                    q=x['decision'];cused=q[:,6:10]
                    def vpeak(r):
                        return np.maximum(np.maximum(abs(q[:,16:19]),abs(r))+np.where(q[:,16:19]*r<0,np.minimum(abs(q[:,16:19]),abs(r)),0.),np.maximum(abs(q[:,19:22]),abs(r))+np.where(q[:,19:22]*r<0,np.minimum(abs(q[:,19:22]),abs(r)),0.))
                    v0=vpeak(q[:,10:13]);v1=vpeak(q[:,13:16]);dirs=np.sign(-guard.g.SEVERE)
                    for drift in [1.,1.05,1.1]:
                        before=guard.pressures(np.c_[cused*drift,v0]*dirs,q[:,22],*guard.scenes[-1][1:])
                        after=guard.pressures(np.c_[cused*drift,v1]*dirs,q[:,22],*guard.scenes[-1][1:])
                        if drift==1:
                            np.testing.assert_allclose(q[:,1],before,atol=1.e-9);np.testing.assert_allclose(q[:,2],after,atol=1.e-9)
                        for ph,l,h in spans:
                            ix=slice(l,h);took=q[ix,5]<1.-1.e-9;extra=q[ix,1]>choices[k]['line']
                            before1=before[ix];after1=after[ix]
                            save('safety',cost=c,key=k,case=s,phase=ph,drift=drift,above=sum(extra),below=sum(~extra),spells=sum(extra&~np.r_[False,extra[:-1]]),active=sum(took),activeSpells=sum(took&~np.r_[False,took[:-1]]),maxBefore=max(before1),maxAfter=max(after1),hitsPre=sum(before1>=1.),hitsPost=sum(after1>=1.),removed=sum((before1>=1)&(after1<1)),blocked=q[ix,23].sum()*size)
                    for i in np.flatnonzero((q[:,5]<1.-1.e-9)|(q[:,1]>=.95)|(app>=.95)|(np.arange(1300)==1143)):
                        save('detail',key=k,cost=c,case=s,day=d34[i],end=d34[i+1],before=q[i,1],after=q[i,2],floor=q[i,3],scale=q[i,5],oldC=sum(cused[i]),semiBefore=sum(abs(q[i,10:13])),semiAfter=sum(abs(q[i,13:16])),third=q[i,22],defer=q[i,23]*size,auth=app[i],resize=x['book'][i,16])
            if s=='stuck':
                for k,hard in [('JYP05','JYP07'),('JYP06','JYP08')]:
                    for n,sm,step in [(10,k+'-H10',hard),(12,k,hard+'-H12'),('original',k,hard)]:
                        for ph,l,h in spans:
                            xx=paths[sm];yy=paths[step];u=funds.core.stats(xx,yy,l,h);v=funds.core.stats(yy,yy,l,h)
                            save('pair',key=k,cost=c,phase=ph,case=s,age=n,smooth=sm,hard=step,relative=u['relative'],cash=(xx['book'][l:h,0]-yy['book'][l:h,0]).sum(),dd=u['dd']-v['dd'],calmar=u['calmar']-v['calmar'],gross=(xx['book'][l:h,8]-yy['book'][l:h,8]).mean()/size)
            print(c,s,flush=True)
            if s!='normal':continue
            for k,x in paths.items():
                b=x['book']
                if 'policy'in x:
                    for ph,l,h in spans:
                        w=x['policy'][l:h]
                        for j0,n in enumerate('i water recovery profit credit release denied pledged target floor wanted hair trimC trimV oldStress pending'.split()):
                            if not j0:continue
                            y=w[:,j0];mask=y>1e-8
                            save('use',key=k,cost=c,phase=ph,item=n,count=mask.sum(),runs=(mask&~np.r_[False,mask[:-1]]).sum(),mean=y.mean(),peak=y.max())
                if k not in (controls+cohort):continue
                for ref in list(dict.fromkeys(controls)):
                    if ref==k:continue
                    r=paths[ref];delta=edge(x,r)
                    x1,x2=components(x);y1,y2=components(r)
                    np.testing.assert_allclose(x1+x2-y1-y2,delta,atol=1e-9)
                    q=money(x)-money(r)
                    for ph,l,h in spans:
                        v=delta[l:h];hdr=dict(key=k,cost=c,ref=ref,phase=ph)
                        a,b0=[funds.core.stats(jj,r,l,h)for jj in [x,r]]
                        m=phase34['mix21'][l:h]
                        tasks=lambda a:a['order'][l:h,1:,0]
                        wt=np.minimum(tasks(x),tasks(r))
                        def rate(a):
                            z=tasks(a)
                            return (wt*np.divide(a['flow'][l:h,1:,0],z,out=np.zeros_like(z),where=z>1e-9)).sum()/max(wt.sum(),1e-9)
                        rr=x['book'][l:h]-r['book'][l:h];legs=q[l:h].sum(0)
                        save('roles',**hdr,relative=np.expm1(v.sum()),water=rate(x)-rate(r),rate=rate(x),rate0=rate(r),wood=v[m==0].sum(),fire=v[m==1].sum(),fade=v[m==2].sum(),fall=v[m==3].sum(),earth=b0['ulcer']-a['ulcer'],metal=b0['es']-a['es'],cash=legs.sum(),crypto=legs[0],v7=legs[1],third=legs[2],reserve=rr[:,4].mean(),used=rr[:,5].mean(),move=rr[:,16].sum(),coreLog=sum(x1[l:h]-y1[l:h]),thirdLog=sum(x2[l:h]-y2[l:h]),thirdCashSameReserve=np.expm1(x2[l:h].sum()))
                        for clock in ['mix5','mix21','mix42']:
                            for st in range(4):
                                mk=phase34[clock][l:h]==st
                                save('phase',**hdr,clock=clock,state=st,n=mk.sum(),increment=v[mk].sum())
                    if k not in cohort or ref not in ('J01','JY33L','JYP01','JYP02','JYP04'):continue
                    for width in [21,63]:
                        draws=[]
                        for ph,l,h in spans[1:]:
                            length=h-l
                            ii=(rng.integers(length,size=(3000,-(-length//width),1))+np.arange(width))%length
                            draws.append(delta[l:h][ii.reshape(3000,-1)[:,:length]].sum(1))
                        for part,z in zip(['pre','post','all'],[*draws,sum(draws)]):
                            lo,hi=np.expm1(np.quantile(z,[.025,.975]))
                            save('bootstrap',key=k,cost=c,ref=ref,phase=part,width=width,low=lo,high=hi,positive=np.mean(z>0))
            for k,hard in [('JYP05','JYP07'),('JYP06','JYP08')]:
                for n,sm,step in [(10,k+'-H10',hard),(12,k,hard+'-H12'),('original',k,hard)]:
                    for ph,l,h in spans:
                        xx=paths[sm];yy=paths[step];u=funds.core.stats(xx,yy,l,h);v=funds.core.stats(yy,yy,l,h)
                        save('pair',key=k,cost=c,phase=ph,case=s,age=n,smooth=sm,hard=step,relative=u['relative'],cash=(xx['book'][l:h,0]-yy['book'][l:h,0]).sum(),dd=u['dd']-v['dd'],calmar=u['calmar']-v['calmar'],gross=(xx['book'][l:h,8]-yy['book'][l:h,8]).mean()/size)
        native0=read5(c,'J01','native');native1=read5(c,'JY33L','native')
        for k in (controls+cohort):
            x=read5(c,k,'native');v=x['nav'];y=x['cal'];legs=(x['raw']-native0['raw']).sum(0)
            save('native',cost=c,key=k,total=v[-1]/size-1,relative=v[-1]/native0['nav'][-1]-1,vs33=v[-1]/native1['nav'][-1]-1,dd=max(1-y/np.maximum.accumulate(y)),cash=legs.sum(),cr=legs[0],v7=legs[1],third=legs[2])
        for k in allkeys:
            v=library[k]
            for ref in controls:
                if ref==k:continue
                b=library[ref];net=np.diff(np.log(v/b));tag=dict(cost=c,key=k,ref=ref)
                g={str(l):net[l:h].sum()for l,h in old.blocks}
                for l,h in old.blocks:save('events',**tag,start=l,end=h,first=d34[l],last=d34[h],log=g[str(l)])
                for y in sorted(set(t[:4]for t in d34[1:])):
                    a=np.array([s[:4]==y for s in d34[1:]])
                    save('annual',**tag,year=y,gain=np.expm1(net[a].sum()),omit=np.expm1(net[~a].sum()))
                w={}
                for ph,l,h in spans:
                    for n,t in product([126,252],[False,True]):
                        f=robust34.windows(d34[l:h+1],v[l:h+1],b[l:h+1],n,t)
                        save('windows',**tag,phase=ph,n=n,tail=int(t),win=f['wins'],total=f['count'],remainder=f['remainder'],joint=sum(r['joint']for r in f['rows']),status=f['status'])
                        if ph=='all':w[str(n)+('T'if t else 'H')]=f['wins']/f['count']
                pos=sorted([max(0.,u)for u in g.values()],reverse=True)
                save('robust',**tag,**w,**robust34.dsr(mat[c],names.index(k),len(names)),**robust34.concentration(g),ex1=np.expm1(net.sum()-sum(pos[:1])),ex3=np.expm1(net.sum()-sum(pos[:3])))
    keep=[]
    for i in range(len(names)):
        if not any(all(np.allclose(mat[c][:,i],mat[c][:,j],rtol=1e-10,atol=1e-11)for c in cost)for j in keep):keep.append(i)
    for label,cols in [('previous',range(72)),('all',range(86)),('unique',keep)]:
        pick=[names[i]for i in cols]
        for n in [6,8]:
            p=robust34.audit.pbo({c:mat[c][:,list(cols)]for c in cost},n,pick)
            save('pbo',family=label,n=len(pick),blocks=n,pbo=p['pbo'],members=' '.join(pick),ties=sum(t['rank_fraction']==.5 for t in p['splits']))
            for rec in p['splits']:save('splits',family=label,blocks=n,**rec)
    for target in [*cohort,'choice']:
        for c in cost:
            stitched=[]
            for i in range(504,1300,126):
                stop=min(i+126,1300)
                scores={k:min(funds.core.stats(frame[cc][k],frame[cc]['J01'],0,i-1)['calmar']for cc in cost)for k in cohort}
                k=max(lead,key=scores.get)if target=='choice'else target
                v=libraries[c][k];z=np.diff(v[i:stop+1])/v[i:stop];stitched.extend(z)
                save('folds',target=target,cost=c,chosen=k,cut=d34[i-1],first=d34[i],last=d34[stop],score=scores[k],ret=np.prod(1+z)-1,**{r:np.prod(1+z)/(libraries[c][r][stop]/libraries[c][r][i])-1 for r in controls})
            a=np.r_[1.,np.cumprod(1.+np.array(stitched))]
            for r in controls:
                b=libraries[c][r][504:];aa,bb=[robust34.engine.nav_stats(y,d34[504:])for y in (a,b)]
                save('forward',target=target,cost=c,ref=r,relative=a[-1]*b[0]/b[-1]-1,calmar=aa['calmar'],base=bb['calmar'],dd=aa['drawdown'],refdd=bb['drawdown'])
    for n,t in tb.items():rowsave(A,n+'.csv',t)
    finish(A,dict(orders=False,qualified=[],forward=0,paths=names));print(verified(A))
if __name__=='__main__':run()
