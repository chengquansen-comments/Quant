"""Integrate JY16 post-table variants into the full evidence set."""
from .z8_jy_integration_audit import *
from .z8_jy_integrated_water_r1 import Y,YD,D,L,candidates
from .z8_jy_integration_counter import near
R16=root('water-audit');H16=root('review')
joint16=[*primary,*candidates]
allruns=[*bundles,A,L,D,Y,YD]
def real(c,k):
    return named(Y if k=='JY16'else YD,f'{c}-{k}-normal.npz') if k in candidates else readp(c,k)
def rawref(k):return tag(grid[candidates.get(k,k)][0],1,1)
def thirdref(k):return grid[candidates.get(k,k)][0]
def run():
    R16.mkdir(exist_ok=True);p=read_json(A/'protocol.json')
    p.update(strategy_id='Z8.JY16-audit',data_visibility=dict(parent={s.name:verified(s)for s in allruns},script=digest(Path(__file__))))
    p['variants'].update({k:'Z8.'+k+'@0.1.0'for k in candidates})
    p['parameters'].update(post='追加反证后重算含JY16、16D及其邻域的完整本轮族，另合并双成本下净值路径一致的重复版本。所有方案均为已见历史。21和63期配对自助诊断只解释协调增量，不能替代验收。V7市场状态滞后与执行延迟拆分。')
    freeze(R16,p);print('sealed',flush=True)
    today=np.load(study/'clock.npz');ds=today['dates'].tolist();m=today['mix21'][:-1]
    met=[];wc=[];compare=[];growth=[];splits=[];roles=[];checks=[];annual=[];ret={};pbo=[];fw=[];drops=[];ci=[];changes={}
    for c in cost:
        book={k:real(c,k)for k in keys+list(candidates)};b=book['J01']
        series={k:y['nav']for k,y in book.items()}
        for r in data(N,'index'):
            if r['cost']==c and r['case']in near:series[r['key']+'-'+r['case']]=np.load(N/r['file'])['nav']
        for r in data(B,'index'):
            if r['cost']==c and r['key']!='dates':series['off-'+r['key']]=np.load(B/r['file'])['nav']
        for k,f in [('JY16',Y),('JY16D',YD)]:
            ref=thirdref(k);x=book[k];reserve=named(f,f'{c}-{k}-reserve.npz')
            np.testing.assert_allclose(reserve['raw'][:,:2],x['book'][:,1:3],atol=1.e-6)
            for row in data(f,'index'):
                if row['cost']!=c:continue
                s=row['case'];z=named(f,row['file'])
                if s in near:series[k+'-'+s]=z['nav']
                stress=s in ['delay','single','half','half3','block3','thin','stuck']
                control=named(T,f'{s}-{c}-J01.npz') if stress else b
                anchor=named(T,f'{s}-{c}-{ref}.npz')if stress else book[ref]
                for ph,l,h in ([('all',504,1300),('pre',504,982),('post',982,1300)]if s=='walk'else spans):
                    t=obs(z,control,l,h)
                    met.append(dict(key=k,case=s,cost=c,phase=ph,**t))
                    v=funds.core.stats(z,anchor,l,h);w=funds.core.stats(anchor,anchor,l,h)
                    compare.append(dict(key=k,case=s,cost=c,phase=ph,ref=ref,vsJ=t['relative'],vsThird=v['relative'],diff=v['calmar']-w['calmar'],vsJcm=t['calmar']-funds.core.stats(control,control,l,h)['calmar']))
            q=named(f,f'{c}-{k}-native.npz');r=named(L,f'{c}-J01.npz')
            fw.append(dict(key=k,cost=c,total=q['nav'][-1]/size-1,relative=q['nav'][-1]/r['nav'][-1]-1,dd=max(1-q['cal']/np.maximum.accumulate(q['cal'])),trigger=q['trigger'].sum()))
            for base in ['J01',ref,rawref(k),candidates[k],'X109'if ref=='X93'else'X93']:
                y=book[base];cc=named(B,f'cash-{c}-{base}.npz')
                net=edge(x,y);core=edge(reserve,cc);v=money(x)-money(y)
                if base==rawref(k):changes.setdefault(k,[]).append(net)
                for ph,l,h in spans:
                    tag0=dict(cost=c,key=k,phase=ph,ref=base)
                    delta=v[l:h].sum(0)
                    growth.append(dict(**tag0,relative=np.expm1(net[l:h].sum()),net=net[l:h].sum(),coreLog=core[l:h].sum(),tradeLog=(net-core)[l:h].sum(),cash=delta.sum(),C=delta[0],V=delta[1],T=delta[2],reserve=(x['book'][l:h,4]-y['book'][l:h,4]).mean(),gross=(x['book'][l:h,8]-y['book'][l:h,8]).mean()))
                    for j0 in range(4):
                        ids=np.flatnonzero(m[l:h]==j0)+l;z0=v[ids].sum(0)
                        roles.append(dict(**tag0,stage=j0,n=len(ids),log=net[ids].sum(),C=z0[0],V=z0[1],T=z0[2]))
                for i,h in old.blocks:drops.append(dict(key=k,ref=base,cost=c,start=ds[i],end=ds[h],log=net[i:h].sum()))
        order=list(series)
        if c=='main':originalOrder=order
        else:assert order==originalOrder
        ret[c]=np.column_stack([np.diff(z)/z[:-1]for z in series.values()])
        for i,k in enumerate(order):
            if k not in joint16:continue
            for ref in ['J01',thirdref(k)]:
                z=series[k];a=series[ref];dlt=np.diff(np.log(z/a))
                g={str(l):dlt[l:h].sum()for l,h in old.blocks}
                pos=sorted([max(0,t)for t in g.values()],reverse=True)
                checks.append(dict(key=k,ref=ref,cost=c,**rb.dsr(ret[c],i,len(order)),**rb.concentration(g),ex1=np.expm1(sum(g.values())-sum(pos[:1])),ex3=np.expm1(sum(g.values())-sum(pos[:3]))))
                for yr in sorted(set(t[:4]for t in ds[1:])):
                    mask=np.array([t[:4]==yr for t in ds[1:]])
                    annual.append(dict(key=k,cost=c,ref=ref,year=yr,relative=np.expm1(dlt[mask].sum()),omit=np.expm1(dlt[~mask].sum())))
                for ph,l,h in spans:
                    for width,tail in product([126,252],[False,True]):
                        out=rb.windows(ds[l:h+1],z[l:h+1],a[l:h+1],width,tail)
                        wc.append(dict(key=k,cost=c,ref=ref,phase=ph,width=width,tail=int(tail),n=out['count'],wins=out['wins'],status=out['status']))
    unique=[]
    for i in range(len(order)):
        if not any(all(np.max(abs(ret[c][:,i]-ret[c][:,h]))<1.e-12 for c in cost)for h in unique):unique.append(i)
    for subset in [list(range(len(order))),unique]:
        for n in [6,8]:
            z=rb.audit.pbo({c:t[:,subset]for c,t in ret.items()},n,[order[i]for i in subset])
            pbo.append(dict(n=n,family=len(subset),pbo=z['pbo'],ties=sum(r['rank_fraction']==.5 for r in z['splits'])))
            for r in z['splits']:splits.append(dict(n=n,family=len(subset),**r))
    rng=np.random.default_rng(15093)
    for k in candidates:
        z=np.mean(changes[k],axis=0)
        for w in [21,63]:
            draws=[]
            for _,l,h in spans[1:]:
                n=h-l;ids=(rng.integers(n,size=(4000,(n+w-1)//w,1))+np.arange(w))%n
                draws.append(z[l:h][ids.reshape(4000,-1)[:,:n]].sum(1))
            lo,hi=np.expm1(np.quantile(sum(draws),[.025,.975]))
            ci.append(dict(key=k,width=w,low=lo,high=hi))
    for n,v in [('metrics',met),('windows',wc),('comparisons',compare),('attribution',growth),('phases',roles),('check',checks),('pbo',pbo),('splits',splits),('annual',annual),('native',fw),('events',drops),('ci',ci)]:rowsave(R16,n+'.csv',v)
    finish(R16,dict(paths=order,unique=[order[i]for i in unique],orders=False,forward=0,qualified=[]));print(verified(R16))
if __name__=='__main__':run()
