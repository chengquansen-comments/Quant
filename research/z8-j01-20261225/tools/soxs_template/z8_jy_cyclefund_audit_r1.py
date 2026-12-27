"""Common-clock comparison. Post hoc mechanisms remain separate from the frozen candidate set."""
from .z8_jy_cyclefund_isolate import *
from . import z2_robustness as robust34
A34=loc34('audit-r1')
views34=refs+list(branches)
d34=phase34['dates'].tolist()
def read34(c,k,s='normal'):
    if k in arms34:return dict(np.load(diag34/f'{s}-{c}-{k}.npz'))
    if k=='JY33L':return get34(c,k,s) if s=='native' else dict(np.load(base34/f'{c}-{k}.npz' if s=='normal' else fr34/f'{s}-{c}-{k}.npz'))
    return get34(c,k,s)
def panel34(c):
    values={k:read28(c,k)['nav']for k in cfg28}
    for e in data(Z,'index'):
        if e['cost']==c and e['case']!='single':values[e['key']+'-'+e['case']]=np.load(Z/e['file'])['nav']
    for k in tests33:values[k]=np.load(D33/f'{c}-normal-{k}.npz')['nav']
    for k in [*trials,*arms34]:values[k]=read34(c,k)['nav']
    assert len(values)==60
    return values
def limits34(x):
    a=x.get('limits')
    if a is None:return None
    out=np.zeros(len(x['nav'])-1)
    np.maximum.at(out,a[:,0].astype(int),a[:,4]);return out
def run():
    d.locally(begin34,v34=v34|{k:pid(k)for k in arms34})(A34,'audit-r1',dict(sources={s.name:verified(s)for s in [base34,fr34,diag34]},tests='13段与逐年扣账、完整局部族及去重复敏感性、相同决策条件资金和现金归因、日历回撤、4种极端冲击。21/63期按前后两段独立循环重采样，固定种子34037，双成本分列。审批只在相同日志下核对，旧新重叠为上界。时间外推为并排独立路径下一段收益拼接诊断，不承诺跨策略无摩擦换仓。'))
    tb={}
    def save(table,**k):tb.setdefault(table,[]).append(k)
    rng=np.random.default_rng(34037);mat={};libraries={}
    new=[*trials,*arms34];allkeys=refs+new
    frame={}
    for c in cost:
        library=panel34(c);names=list(library);libraries[c]=library
        mat[c]=np.column_stack([np.diff(t)/t[:-1]for t in library.values()])
        for s in ['normal',*tests]:
            keys=allkeys if s=='normal'else views34+(list(arms34)if s=='single'else [])
            paths={k:read34(c,k,s)for k in keys}
            if s=='normal':frame[c]=paths
            bs=paths['J01'];r0=paths['JY33L']
            for k,x in paths.items():
                app=limits34(x);b=x['book']
                for ph,l,h in spans:
                    hdr=dict(key=k,cost=c,case=s,phase=ph)
                    z=funds.core.stats(x,bs,l,h);v=b[l:h]
                    cash=v[:,0].sum();fees=v[:,14]+v[:,16]+v[:,17]
                    rel=lambda a:(x['nav'][h]/x['nav'][l])/(a['nav'][h]/a['nav'][l])-1
                    save('metrics',**hdr,**z,vs33=rel(r0),vs31=rel(paths['JY31D']),cash=cash,cashDelta=cash-bs['book'][l:h,0].sum(),cash33=cash-r0['book'][l:h,0].sum(),fees=fees.sum(),fund=v[:,15].sum(),resize=v[:,16].sum(),gross=v[:,8].mean()/size,reserve=v[:,4].mean()/size,turn=v[:,10].sum()*365.25/(funds.core.days[h]-funds.core.days[l]),old=x['inv'][l:h,4].mean()if 'inv'in x else '',auth=sum(app[l:h]>=1.)if app is not None else '',authPeak=max(app[l:h]) if app is not None else '')
                for typ,sh,drop,mm in guard.scenes:
                    for tag,z in zip(['close','overlap'],pressure28(x,sh,drop,mm)):
                        for ph,l,h in spans:
                            y=z[l:h]
                            save('risk',key=k,cost=c,case=s,phase=ph,test=typ,clock=tag,peak=max(y),n85=sum(y>.85),hits=sum(y>=1),date=d34[1+l+int(np.argmax(y))],excess=np.maximum(y-1,0).sum())
                if s!='normal':continue
                if 'policy'in x:
                    for ph,l,h in spans:
                        w=x['policy'][l:h]
                        for j0,n in enumerate('i water recovery profit credit release denied pledged target floor wanted hair trimC trimV oldStress pending'.split()):
                            if not j0:continue
                            y=w[:,j0];mask=y>1e-8
                            save('use',key=k,cost=c,phase=ph,item=n,count=mask.sum(),runs=(mask&~np.r_[False,mask[:-1]]).sum(),mean=y.mean(),peak=y.max())
                if k not in [*views34,*arms34]:continue
                for ref in list(dict.fromkeys([*refs,'JY34'])):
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
                    if k not in branches or ref not in ('J01','JY33L','JY34'):continue
                    for width in [21,63]:
                        draws=[]
                        for ph,l,h in spans[1:]:
                            length=h-l
                            ii=(rng.integers(length,size=(3000,-(-length//width),1))+np.arange(width))%length
                            draws.append(delta[l:h][ii.reshape(3000,-1)[:,:length]].sum(1))
                        for part,z in zip(['pre','post','all'],[*draws,sum(draws)]):
                            lo,hi=np.expm1(np.quantile(z,[.025,.975]))
                            save('bootstrap',key=k,cost=c,ref=ref,phase=part,width=width,low=lo,high=hi,positive=np.mean(z>0))
            print(c,s,flush=True)
        native0=read34(c,'J01','native');native1=read34(c,'JY33L','native')
        for k in [*views34,*arms34]:
            x=read34(c,k,'native');v=x['nav'];y=x['cal'];legs=(x['raw']-native0['raw']).sum(0)
            save('native',cost=c,key=k,total=v[-1]/size-1,relative=v[-1]/native0['nav'][-1]-1,vs33=v[-1]/native1['nav'][-1]-1,dd=max(1-y/np.maximum.accumulate(y)),cash=legs.sum(),cr=legs[0],v7=legs[1],third=legs[2])
        for k in allkeys:
            v=library[k]
            for ref in refs+(['JY34']if k in branches and k!='JY34'else []):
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
    for label,cols in [('previous',range(40)),('planned',range(55)),('all',range(60)),('unique',keep)]:
        pick=[names[i]for i in cols]
        for n in [6,8]:
            p=robust34.audit.pbo({c:mat[c][:,list(cols)]for c in cost},n,pick)
            save('pbo',family=label,n=len(pick),blocks=n,pbo=p['pbo'],members=' '.join(pick),ties=sum(t['rank_fraction']==.5 for t in p['splits']))
            for rec in p['splits']:save('splits',family=label,blocks=n,**rec)
    for target in [*branches,'choice']:
        for c in cost:
            stitched=[]
            for i in range(504,1300,126):
                stop=min(i+126,1300)
                scores={k:min(funds.core.stats(frame[cc][k],frame[cc]['J01'],0,i-1)['calmar']for cc in cost)for k in branches}
                k=max(scores,key=scores.get)if target=='choice'else target
                v=libraries[c][k];z=np.diff(v[i:stop+1])/v[i:stop];stitched.extend(z)
                save('folds',target=target,cost=c,chosen=k,cut=d34[i-1],first=d34[i],last=d34[stop],score=scores[k],ret=np.prod(1+z)-1,**{r:np.prod(1+z)/(libraries[c][r][stop]/libraries[c][r][i])-1 for r in refs})
            a=np.r_[1.,np.cumprod(1.+np.array(stitched))]
            for r in refs:
                b=libraries[c][r][504:];aa,bb=[robust34.engine.nav_stats(y,d34[504:])for y in (a,b)]
                save('forward',target=target,cost=c,ref=r,relative=a[-1]*b[0]/b[-1]-1,calmar=aa['calmar'],base=bb['calmar'],dd=aa['drawdown'],refdd=bb['drawdown'])
    for n,t in tb.items():rowsave(A34,n+'.csv',t)
    finish(A34,dict(orders=False,qualified=[],forward=0,paths=names));print(verified(A34))
if __name__=='__main__':run()

