"""Fixed comparisons and accounting of the three separate permission changes."""
from .z8_muf_fit_r1 import *
integrated=home/'13-merged'
def run():
    if sealed(integrated):return
    assert sealed(metricsC) and sealed(fitC)
    freeze(integrated,[fitC,metricsC,priorC.metricsC],dict(scope='复核联合版和三单项、预设精简与锁定代表。按日原倍率统计有效天数。另按相同的813期波动目标，比较两母版仅调加密与上轮双核心同调。'))
    try:
        comparisons=[];rated=[];effect=[];cross=[]
        m=table(metricsC,'metrics');old=table(priorC.metricsC,'metrics')
        for a0,b0 in sorted(set([(k,G)for k in variants]+[('231J',q)for q in variants[:3]]+[('232L','231J'),('232L',leadersC()[0])])):
            for mode in modes:
                for c in costs:
                    for ph in ('actual','dual','post','late','native94'):
                        pick0=lambda k:one(m,key=k,phase=ph,ref=B,cost=c,mode=mode)
                        high,low=pick0(a0),pick0(b0)
                        delta=lambda key:float(high[key])-float(low[key])
                        comparisons.append(dict(key=a0,ref=b0,cost=c,mode=mode,phase=ph,dYear=delta('cagr'),dDD=delta('dd'),dCM=delta('calmar'),relative=float(high['multiple'])/float(low['multiple'])-1.,turn=delta('turn'),preserved=delta('dd')<=.001 and delta('cagr')>=-.005 and float(high['calmar'])/float(low['calmar'])>=.995))
        for c in costs:
            ref=book(c,G,'raw')
            paths={k:book(c,k,'raw')for k in variants}
            for ph in ['actual','dual','post','late','native94']:
                l,r=phases[ph];s=slice(l-cut,r-cut)
                for k in [G,T]:
                    key=dict(key=k,ref=B,cost=c,phase=ph)
                    joint=one(old,mode='risk',**key);split=one(m,mode='risk',**key)
                    for field in ('cagr','dd','calmar','relative'):
                        assert float(one(m,mode='raw',**key)[field])==float(one(old,mode='raw',**key)[field])
                    def fit0(q):return one(table(q,'fit'),key=k,cost=c)
                    xx=book(c,k,'risk');yy=priorC.book(c,k,'risk')
                    assert np.allclose(xx['nav'][:cut+1],ref['nav'][:cut+1],atol=1.e-9)
                    delta=(xx['rows'][l:r,:3]-yy['rows'][l:r,:3]).sum(0)*S
                    rated.append(dict(**key,scale=fit0(fitC)['scale'],jointScale=fit0(priorC.fitC)['scale'],error=fit0(fitC)['gap'],jointError=fit0(priorC.fitC)['gap'],joint=joint['relative'],split=split['relative'],relative=float(split['multiple'])/float(joint['multiple'])-1.,jointYear=joint['cagr'],splitYear=split['cagr'],jointDD=joint['dd'],splitDD=split['dd'],jointCM=joint['calmar'],splitCM=split['calmar'],crypto=delta[0],semi=delta[1],third=delta[2]))
                vals=[]
                for k,x in paths.items():
                    u=x['capitalTest'][s]
                    assert abs(u[:,3]-u[:,4]-u[:,5]).max()<1.e-8
                    assert np.all(u[:,4]+1.e-10>=np.minimum(.025,u[:,3]))
                    assert min(x['book'][s,4]/S-np.maximum(x['prior'][s],x['third'][s]))>=-1.e-8
                    diff=x['goal'][s]-ref['goal'][s];change=lambda p:int(sum(abs(p)>1.e-9))
                    v=(x['rows'][l:r,:3]-ref['rows'][l:r,:3]).sum(0)*S
                    log=np.log(x['nav'][r]/x['nav'][l]*ref['nav'][l]/ref['nav'][r])
                    vals.append(log)
                    effect.append(dict(key=k,cost=c,phase=ph,cryptoCut=sum(u[:,8]>u[:,10]+1.e-10),semiCut=sum(u[:,9]>u[:,11]+1.e-10),fire=sum(u[:,9]<u[:,11]-1.e-10),refund=change(u[:,5]),avgRelease=u[:,5].mean(),freed=sum(u[:,5])*S,hold=x['rows'][l:r,6].mean(),extra=sum(abs(x['third'][s]-ref['third'][s])>1.e-9),crTarget=change(abs(diff[:,:4]).sum(1)),vTarget=change(abs(diff[:,4:]).sum(1)),vHold=change(abs(x['core'][s,4:]-ref['core'][s,4:]).sum(1)),crypto=v[0],semi=v[1],third=v[2],net=v.sum(),log=log,relative=np.expm1(log)))
                cross.append(dict(cost=c,phase=ph,earth=vals[0],water=vals[1],fire=vals[2],sum0=sum(vals[:3]),joint=vals[3],interaction=vals[3]-sum(vals[:3]),lean=vals[4]))
        for label,data in [('pairs',comparisons),('coupling',rated),('effect',effect),('cross',cross)]:csvout(integrated,label,data)
        end(integrated,leaders=leadersC())
    except Exception:fail(integrated);raise
if __name__=='__main__':run()