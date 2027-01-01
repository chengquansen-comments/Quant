"""Fixed comparisons and accounting of the three separate permission changes."""
from .z8_mug_fit import *
integrated=home/'13-merged'
def run():
    if sealed(integrated):return
    assert sealed(metricsC) and sealed(fitC)
    freeze(integrated,[fitC,metricsC,priorC.metricsC],dict(scope='分解预留、抵扣、交互、提交复核与精简贡献。逐日核对等比例缩放、BTC目标、跨仓现金和共同回撤。静态归因不作选型。'))
    try:
        comparisons=[];rated=[];effect=[];cross=[]
        m=table(metricsC,'metrics');old=table(priorC.metricsC,'metrics')
        for a0,b0 in sorted(set([(k,G)for k in variants]+[('235C',q)for q in variants[:2]]+[('235J','235C'),('235J','234A'),('236L','235J'),('236L','233P'),('236L',leadersC()[0])])):
            for mode in modes:
                for c in costs:
                    for ph in ('actual','dual','post','late','native94'):
                        pick0=lambda k:one(m,key=k,phase=ph,ref=B,cost=c,mode=mode)
                        high,low=pick0(a0),pick0(b0)
                        delta=lambda key:float(high[key])-float(low[key])
                        comparisons.append(dict(key=a0,ref=b0,cost=c,mode=mode,phase=ph,dYear=delta('cagr'),dDD=delta('dd'),dCM=delta('calmar'),relative=float(high['multiple'])/float(low['multiple'])-1.,turn=delta('turn'),preserved=delta('dd')<=.001 and delta('cagr')>=-.005 and float(high['calmar'])/float(low['calmar'])>=.995))
        peaks=[];bars=[];periods=['actual','dual','post','late','native94']
        for c in costs:
            for mode in modes:
                paths={k:book(c,k,mode)for k in subjects}
                ref=paths[G]
                for k in variants:
                    x=paths[k]
                    b=x['mixture'][:,:,4];w=x['overlay']
                    np.testing.assert_allclose(w[:,1],b.sum(1),atol=1.e-10)
                    np.testing.assert_allclose(w[:,10],w[:,1]*w[:,11],atol=1.e-10)
                    np.testing.assert_array_equal(x['nativeBTC'][:,0],x['nativeBTC'][:,1])
                    assert min(x['book'][:,4]/S-np.maximum(x['prior'],x['third']))>=-1.e-8
                    assert np.min(w[:,11])>0.
                    for i,v in enumerate(w):
                        bars.append(dict(cost=c,key=k,mode=mode,decision=dates[cut+i],base=v[0],mother=v[1],vote=v[2],rolling=v[3],delta=v[4],state=v[5],load=v[6],room=v[7],premium=v[8],corrected=v[9],applied=v[10],factor=v[11],btc=x['nativeBTC'][i,0]))
                for ph in periods:
                    l,r=phases[ph];s=slice(l-cut,r-cut)
                    vals={}
                    for k in subjects:
                        x=paths[k]
                        nav=x['nav'][l:r+1];dd=1.-nav/np.maximum.accumulate(nav)
                        z0=int(dd.argmax());hi=int(np.argmax(nav[:z0+1]))
                        q=one(m,key=k,mode=mode,ref=B,phase=ph,cost=c)
                        assert abs(float(q['calmar'])*float(dd[z0])-float(q['cagr']))<1.e-8
                        peaks.append(dict(key=k,mode=mode,cost=c,phase=ph,high=dates[l+hi],trough=dates[l+z0],commonDD=dd[z0],calendarDD=q['dd'],calmar=q['calmar'],relative=q['relative']))
                        if k in anchors:continue
                        u=x['overlay'][s];sub=x['submission'];sub=sub[(sub[:,0]>=l-cut)&(sub[:,0]<r-cut)]
                        v=(x['rows'][l:r,:3]-ref['rows'][l:r,:3]).sum(0)*S
                        log=np.log(x['nav'][r]/x['nav'][l]*ref['nav'][l]/ref['nav'][r])
                        vals[k]=log
                        effect.append(dict(key=k,cost=c,mode=mode,phase=ph,up=sum(u[:,11]>1.+1.e-10),down=sum(u[:,11]<1.-1.e-10),reserve=sum(u[:,9]>u[:,10]+1.e-10),suppression=(u[:,9]-u[:,10]).mean(),rejected=sum(sub[:,1]>sub[:,2]+1.e-10),queueDays=len(set(sub[sub[:,1]>sub[:,2]+1.e-10,0])),crTarget=sum(abs(x['goal'][s,:4]-ref['goal'][s,:4]).sum(1)>1.e-9),vTarget=sum(abs(x['goal'][s,4:]-ref['goal'][s,4:]).sum(1)>1.e-9),crypto=v[0],semi=v[1],third=v[2],net=v.sum(),log=log,relative=np.expm1(log)))
                    cross.append(dict(cost=c,mode=mode,phase=ph,reserve=vals['233P'],center=vals['234A'],combined=vals['235C'],interaction=vals['235C']-vals['233P']-vals['234A'],order=vals['235J']-vals['235C'],joint=vals['235J'],lean=vals['236L']))
        for label,data in [('pairs',comparisons),('peaks',peaks),('effect',effect),('cross',cross),('bars',bars)]:csvout(integrated,label,data)
        end(integrated,leaders=leadersC())
    except Exception:fail(integrated);raise
if __name__=='__main__':run()