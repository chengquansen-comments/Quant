"""Diagnostics of cross-fold selection and sleeve-level cash, no selection feedback."""
from .z8_mtp_select import *
explain=home/'03b-stability'
def run():
    if check(explain):return
    assert check(walk) and check(lock) and check(grid)
    freeze(explain,'176-stability',[walk,lock,grid],dict(secondary=True,purpose='不改选。按折列出所选路径和相同换仓时钟的母版及正式成交现金差。各静态成员的内层相对排名能否延续到外层，仅作事后横截面检查，静态成员前史不相同，不当作外层资金收益。'))
    try:
        tab=defaultdict(list)
        agenda=table(lock,'schedule')
        meta=table(lock,'rank')
        ts=table(lock,'fit')
        bnav={c:bank(c,B)['nav']for c in costs}
        # Include every coordinate, not just the displayed methods.
        for scheme in ['roll','expand']:
            for n,(l,r,i,j)in enumerate(gen.outer(scheme=='roll')):
                tag=scheme+str(n)
                vx=pick(meta,tag=tag)
                xx=pick(ts,tag=tag,fold='refit')
                for k in keys:
                    curves=[]
                    for c in costs:
                        active=float(only(xx,cost=c,key=k)['scale'])
                        with np.load(path0(c,k,active))as f:nav=f['nav']
                        curves.append(cm(nav,i,j))
                    lift=min(curves)-min(cm(bnav[c],i,j)for c in costs)
                    rr=only(vx,key=k)
                    tab['retention'].append(dict(scheme=scheme,tag=tag,fold=n,key=k,group='point'if k in gen.nodes else 'blend',start=dates[i],end=dates[j],mean=rr['mean'],floor=rr['lowStage'],neighborhood=rr['neighborhood'],observed=lift,main=curves[0],stress=curves[1]))
                for group in ['point','blend']:
                    data=pick(tab['retention'],tag=tag,group=group)
                    y=np.array([q['observed']for q in data])
                    def rank(t):
                        a=np.array(t)
                        return np.array([(a<v).sum()+.5*(a==v).sum() for v in a])
                    for mark in ['mean','floor','neighborhood']:
                        z0=rank([float(q[mark]) for q in data]);z1=rank(y)
                        corr=float(np.corrcoef(z0,z1)[0,1])if np.std(z0)*np.std(z1)>0 else None
                        tab['ranking'].append(dict(scheme=scheme,fold=n,group=group,mark=mark,spearman=corr,positive=sum(y>1.e-9),n=len(y)))
        for c in costs:
            info=table(walk,'metrics-'+c)
            ref=bank(c,B)
            for scheme in ['expand','roll']:
                for typ in ['risk','raw']:
                    def loadm(m):
                        k=only(info,method=m,series=typ,scheme=scheme,phase='walk')['case']
                        return load(walk/(c+'-'+k+'.npz'))
                    p=loadm('mother')
                    for m in models:
                        x=loadm(m)
                        for label,b in [(B,ref),(P,p)]:
                            for fold,l,r in [('outer',777,N),('pre',777,1091),('post',1091,N)]+[(str(n),i,j) for n,(_,_,i,j) in enumerate(gen.outer(scheme=='roll'))]:
                                a0=x['rows'][l:r];b0=b['rows'][l:r]
                                extra=a0[:,:3]-b0[:,:3];cash=extra.sum(0)*S
                                eq=np.diff(np.log(x['nav'][l:r+1]/b['nav'][l:r+1]));idx=l+np.argmin(eq)
                                match=(1.-a0[:,7])/(1.-b0[:,7])
                                same=np.prod(1+b0[:,:2].sum(1)*match+b0[:,2])
                                delta=x['nav'][r]/x['nav'][l]/same-1.
                                book=x['book'][l-cut:r-cut];par=b['book'][l-cut:r-cut]
                                tab['cash'].append(dict(cost=c,scheme=scheme,series=typ,method=m,ref=label,fold=fold,first=dates[l],end=dates[r],crypto=cash[0],semi=cash[1],third=cash[2],net=sum(cash),fees=(book[:,[14,16,17]]-par[:,[14,16,17]]).sum(),transfer=(book[:,16]-par[:,16]).sum(),sameReserve=delta,reserveError=np.max(abs((1-b0[:,7])*match-(1-a0[:,7]))),grossA=a0[:,3].mean(),grossB=b0[:,3].mean(),tradesA=x['turn'][l:r].sum(),tradesB=b['turn'][l:r].sum(),relative=np.expm1(eq.sum()),worstDay=dates[idx+1],worstLog=min(eq),daysMoved=sum(abs(eq)>1.e-10)))
        for name,data in tab.items():save(explain,name,data)
        end(explain,'静态排序与实际跨折收益严格分列。',selected=subject())
    except Exception as e:failed(explain,e);raise
if __name__=='__main__':run()
