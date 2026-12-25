"""Supplemental diagnostic only. No new signals or refits."""
from .z8_j20_segments import *
from .z8_j17_evidence import blocks
check20=root.with_name('z8-j18-20-diagnostic_20261225')
def run():
    check20.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J18-J20-diagnostic',scoring='事后追加诊断。排除所有邻档最长84期预热后重设高水位，报告原日期与重置结果。固定种子171225，63、126期配对移动区块重抽5000次。新增转配量相同的分配对照，按决策时点计差异。直接比较J01、J17、加密转配留现。按实际单币及非加密分腿净收益计算有符号欧拉贡献，合计等于组合下行半偏差。',data_visibility=dict(source=verified(root),seg=verified(seg),code=digest(Path(__file__)),boot=digest(Path(inspect.getfile(blocks)))))
    freeze(check20,p)
    a=data(root,'metrics');z=dict(np.load(root/'paths.npz'));ds=z['dates'].tolist()
    ix=np.array([(date.fromisoformat(t)-date.fromisoformat(ds[0])).days for t in ds])
    idx={(q['cost'],q['key']):i for i,q in enumerate(a) if q['scenario']=='normal'}
    paths=[];comparisons=[];support0=[];reps=[];legs=[];yields=[]
    for c in cost:
        with np.load(root/(c+'_targets.npz'))as f:w=dict(zip(f['keys'].tolist(),f['targets']))
        with np.load(root/(c+'_risk.npz'))as f:
            v=f['features'][f['keys'].tolist().index(focus)];l0=int(f['firstH'])
        assert l0==936
        h=family[-1]
        np.testing.assert_allclose(w[h].sum(1),w[focus].sum(1),rtol=0,atol=1.e-10)
        for label,l,r in [('all',0,1300),('pre',0,982),('post',982,1300),('warm',84,1300),('warm-pre',84,982),('warm-post',l0+84,1300)]:
            period=ds[l:r+1]
            stats=lambda y:gate.engine.nav_stats(y,period)
            valid=(np.arange(l,r)>=63)&((np.arange(l,r)<982)|(np.arange(l,r)>=999))
            sel=np.arange(l,r)[valid]
            use=lambda k:w['dyn25'if k==j1 else k][sel,1:4]
            diff=abs(use(focus)-use(h)).sum(1)>1.e-10
            for k in probe+[h]:
                inc=use(k)-use(cash0)
                net=inc.sum(1);pool=v[sel,0]
                support0.append(dict(phase=label,cost=c,key=k,eligible=len(sel),pool_days=sum(pool>1.e-10),transfer=sum(net>1.e-10),joint=sum((inc>1.e-10).sum(1)>1),portion=net.sum()/pool.sum(),ETH=inc[:,0].mean(),SOL=inc[:,1].mean(),HYPE=inc[:,2].mean(),different_same=sum(diff)))
            for k in [*probe,*family[-4:]]:
                i=idx[c,k];y=z['nav'][i,l:r+1];v0=z['cal'][i,ix[l]:ix[r]+1]
                d=1-v0/np.maximum.accumulate(v0);tr=int(np.argmax(d));pk=int(np.argmax(v0[:tr+1]))
                iso=lambda t:str(date.fromisoformat(ds[l])+__import__('datetime').timedelta(days=t))
                parts=np.column_stack([z['coinp'][i,l:r],z['legs'][i,l:r,1:]])/y[:-1,None]
                total=parts.sum(1)
                ratio=np.divide(np.log1p(total),total,out=np.ones_like(total),where=total!=0.)
                credit=(parts*ratio[:,None]).sum(0)
                assert abs(credit.sum()-np.log(y[-1]/y[0]))<1.e-9
                legs.append(dict(key=k,cost=c,phase=label,**dict(zip(['btc','eth','sol','hype','v7','third'],credit))))
                paths.append(dict(phase=label,cost=c,key=k,start=ds[l],end=ds[r],ann=stats(y)['cagr'],dd=max(d),peak=iso(pk),trough=iso(tr),**math20.realized(parts)))
                for ref in [*controls20,h]:
                    j=idx[c,ref];b=z['nav'][j,l:r+1]
                    if k==ref:continue
                    dd=1-z['cal'][j,ix[l]:ix[r]+1]/np.maximum.accumulate(z['cal'][j,ix[l]:ix[r]+1])
                    g,f=z['gross'][[i,j],l:r+1]
                    scale=min(g.mean(),f.mean())/max(g.mean(),f.mean())
                    yy,bb=y,b
                    if g.mean()>f.mean():yy=du.u.r.g.p.dyn.prior.scale(y,g,du.u.COST[c],scale)[0]
                    else:bb=du.u.r.g.p.dyn.prior.scale(b,f,du.u.COST[c],scale)[0]
                    rel=lambda y,b:y[-1]/y[0]/(b[-1]/b[0])-1
                    comparisons.append(dict(phase=label,key=k,ref=ref,cost=c,end=rel(y,b),calmar=stats(y)['calmar']-stats(b)['calmar'],dd_saved=max(dd)-max(d),matched=rel(yy,bb),matched_calmar=stats(yy)['calmar']-stats(bb)['calmar']))
                    if k==focus and label in ('all','pre','post'):
                        for n in (63,126):
                            u=blocks(np.diff(np.log(y/b)),n,np.random.default_rng(171225))
                            reps.append(dict(phase=label,cost=c,ref=ref,n=n,positive=np.mean(u>1.e-10),p05=np.quantile(u,.05),median=np.median(u),p95=np.quantile(u,.95)))
    for n,v in [('pair',comparisons),('reset',paths),('support',support0),('blocks',reps),('legs',legs)]:rowsave(check20,n+'.csv',v)
    finish(check20,dict(posthoc=True,forward=0));print(verified(check20))
if __name__=='__main__':run()
