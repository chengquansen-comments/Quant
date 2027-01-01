"""Diagnostic horizon returns, transition frequencies, stage attribution and interaction."""
from .z8_mtz_fit import *
diag=home/'11-cycles'
comparisons=[('207F',B),('207R',B),('208B',B),('208D',B),('208B','208D'),('209C','206C'),('209G','208B'),('209G','209C'),('210L','210S'),('210S','208B'),('210L','209G')]
def run():
    if sealed(diag):return
    assert sealed(matched)
    freeze(diag,[coverage,matched,studyY.metrics],dict(scope='冻结选型之外的机制归因，1、5、20共同期后各阶段及流转的价格表现。按入篮、正申请与阶段分层，严格截止本段，收益观察不用于生成信号。旧206C用上一轮同口径实测路径。两种倍率各保留各自训练配平。',comparisons=comparisons,previous=studyY.ids['206C']))
    try:
        tab=defaultdict(list)
        for c in costs:
            f=features(c)
            st,ps,ok=[f[q]for q in ('phase','price','ok')]
            w=load(archive.coverage/(c+'.npz'))['request']
            phase_groups=['actual','earlyClean','dual','late','post','native94']
            if c=='main':
                for ph in phase_groups:
                    l,r=phases[ph];l-=cut;r-=cut
                    for j0,leg in enumerate(('ETH','SOL','HYPE')):
                        for p0 in range(8):
                            for p1 in range(8):
                                n=sum((st[l:r-1,j0]==p0)&(st[l+1:r,j0]==p1))
                                tab['transitions'].append(dict(phase=ph,leg=leg,earlier=p0,later=p1,n=n))
                    for hold in ['all','request']:
                        allowed=(w>1.e-10)if hold=='request'else ok
                        for n in (1,5,20):
                            a0=slice(l,min(r-n,len(st)-n));a1=slice(l+n,r)
                            valid=allowed[a0]&ok[a1]
                            ret=np.divide(ps[a1],ps[a0],out=np.ones_like(ps[a0]),where=valid)-1.
                            avg=ret.sum(1)/np.maximum(1,valid.sum(1))
                            for s0 in range(8):
                                mask=(st[a0]==s0)&valid
                                r0=ret[mask]
                                n0=np.flatnonzero(mask.any(1))
                                diff=ret-avg[:,None]
                                multi=mask&(valid.sum(1)>1)[:,None]
                                tab['response'].append(dict(phase=ph,basket=hold,horizon=n,code=s0,label=state_names[s0],n=len(r0),days=len(n0),clusters=int(len(n0)>0)+sum(np.diff(n0)>21),win=np.mean(r0>0)if len(r0)else '',mean=np.mean(r0)if len(r0)else '',median=np.median(r0)if len(r0)else '',excess=np.mean(diff[multi])if multi.any()else '',paired=multi.sum()))
                            v0=st[a0];num=ok[a0].sum(1)
                            mask0=(v0==7).sum(1)-(v0==0).sum(1)
                            for label,flag in [('allUp',mask0==num),('allDown',mask0==-num),('mixUp',(mask0>0)&(mask0<num)),('mixDown',(mask0<0)&(mask0>-num)),('flat',mask0==0)]:
                                v=avg[flag&valid.any(1)]
                                tab['breadth'].append(dict(phase=ph,basket=hold,horizon=n,group=label,n=len(v),mean=np.mean(v)if len(v)else '',median=np.median(v)if len(v)else '',win=np.mean(v>0)if len(v)else ''))
            for mode in ['raw','risk']:
                books={k:book(c,k,mode)for k in [B,*active]}
                books['206C']=studyY.book(c,'206C',mode)
                for ph in phase_groups:
                    l,r=phases[ph];sl=slice(l-cut,r-cut)
                    def term(k):return books[k]['nav'][r]/books[k]['nav'][l]
                    for k,ref0 in comparisons:
                        a1=books[k];a2=books[ref0]
                        m1=a.metric(a1,a2,l,r);m2=a.metric(a2,a2,l,r)
                        tab['contrast'].append(dict(cost=c,mode=mode,phase=ph,key=k,ref=ref0,relative=term(k)/term(ref0)-1.,dd=m1['dd']-m2['dd'],calmar=m1['calmar']-m2['calmar']))
                    tab['interaction'].append(dict(cost=c,mode=mode,phase=ph,joint=term('209G')/term(B)-1.,synchrony=term('208B')/term(B)-1.,allocation=term('209C')/term(B)-1.,interaction=term('209G')*term(B)/(term('208B')*term('209C'))-1.))
                    for k in active:
                        a1=books[k];g=a1['allocationX'][sl];d=g[:,:,1]-g[:,:,0]
                        raw=g[:,:,0].sum(1);adj=g[:,:,4].sum(1)-raw
                        pairs=np.maximum(g[:,:,1]-g[:,:,4],0.).sum(1)
                        hit=np.flatnonzero(np.max(abs(d),1)>1.e-10)
                        same=lambda col:((a1[col][sl,1:4]-books[B][col][sl,1:4])*d).sum(1)>1.e-14
                        vol=lambda b:np.std(np.diff(b['nav'][l:r+1])/b['nav'][l:r],ddof=1)*np.sqrt(252)
                        tab['totals'].append(dict(cost=c,mode=mode,phase=ph,key=k,expand=sum(adj>1.e-10),reduce=sum(adj< -1.e-10),avgTotal=adj.mean(),avgUsed=raw.mean(),pairs=sum(pairs>1.e-10),amount=sum(pairs)*S,applied=len(hit),approved=same('goal').sum(),inventory=same('core').sum(),vol=vol(a1),baseVol=vol(books[B]),nom=a1['rows'][l:r,4].mean(),baseNom=books[B]['rows'][l:r,4].mean()))
                        if mode=='raw' and k in ('207F','208B','209G','210S'):
                            for v0 in range(8):
                                mask=st[sl]==v0
                                tab['changes'].append(dict(cost=c,key=k,phase=ph,code=v0,label=state_names[v0],n=sum((g[:,:,0][mask]>0)),original=sum(g[:,:,0][mask]),budget=sum(g[:,:,4][mask]),final=sum(g[:,:,1][mask])))
        for n,rows in tab.items():csvout(diag,n,rows)
        end(diag,diagnostic=True)
    except Exception:fail(diag);raise
if __name__=='__main__':run()