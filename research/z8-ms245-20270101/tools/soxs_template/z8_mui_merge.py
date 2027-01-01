"""Fixed comparisons and accounting of the three separate permission changes."""
from .z8_mui_fit import *
integrated=home/'13-merged'
def run():
    if sealed(integrated):return
    assert sealed(metricsC) and sealed(fitC) and sealed(attrC)
    freeze(integrated,[fitC,metricsC,priorC.metricsC,attrC],dict(scope='分解回吐、衰减与退出未覆盖对盈利存量的影响。对照MS234A真实审批与成交，核对共同回撤、每阶段收缩强度及集中度。'))
    try:
        comparisons=[];rated=[];effect=[];cross=[]
        m=table(metricsC,'metrics');old=table(priorC.metricsC,'metrics')
        for a0,b0 in sorted(set([(k,G)for k in variants]+[('243J',q)for q in variants[:3]]+[('242F','241P'),('243W','241P'),('244L','243J'),('244L',leadersC()[0])])):
            for mode in modes:
                for c in costs:
                    for ph in ('actual','dual','post','late','native94'):
                        pick0=lambda k:one(m,key=k,phase=ph,ref=B,cost=c,mode=mode)
                        high,low=pick0(a0),pick0(b0)
                        delta=lambda key:float(high[key])-float(low[key])
                        comparisons.append(dict(key=a0,ref=b0,cost=c,mode=mode,phase=ph,dYear=delta('cagr'),dDD=delta('dd'),dCM=delta('calmar'),relative=float(high['multiple'])/float(low['multiple'])-1.,turn=delta('turn'),preserved=delta('dd')<=.001 and delta('cagr')>=-.005 and float(high['calmar'])/float(low['calmar'])>=.995))
        peaks=[];bars=[];combined=[];exits=[];periods=['actual','dual','post','late','native94']
        for c in costs:
            for mode in modes:
                paths={k:book(c,k,mode)for k in subjects}
                ref=paths[G]
                for k in variants:
                    x=paths[k];u=x['stockTest'];state=x['inventoryTest']
                    np.testing.assert_allclose(x['goal'][:,1:4],u[:,:,24],atol=1.e-9)
                    np.testing.assert_allclose(u[:,:,23],u[:,:,8]-u[:,:,24],atol=1.e-9)
                    np.testing.assert_allclose(x['goal'][:,0],x['preProtect'][:,0],atol=1.e-9)
                    assert np.all(u[:,:,25]>=-1.e-10)
                    assert min(x['book'][:,4]/S-np.maximum(x['prior'],x['third']))>=-1.e-8
                    px=state[:,1,1:4]
                    need=np.maximum(0.,u[:,:,4]-u[:,:,8])
                    extra=u[:,:,25]
                    req=need+extra
                    np.testing.assert_allclose(req[:-1],u[1:,:,0],atol=1.e-9)
                    got=np.maximum(0.,u[1:,:,1]-need[:-1])
                    assert np.all(got<=extra[:-1]+1.e-9)
                    names='need sold windowNeed windowCovered held pnl high base upper back unfilled buffer normalized fade score repair lock floor overlap premium old reference wish blocked allowed extra'.split()
                    assert len(names)==26
                    for i,mx in enumerate(u):
                        for j0,leg in enumerate(['ETH','SOL','HYPE']):
                            if i<982 and j0==2:continue
                            row0=mx[j0]
                            if row0[23]<=1.e-10 and row0[20]<=1.e-10 and row0[1]<=1.e-10:continue
                            bars.append(dict(cost=c,key=k,mode=mode,decision=dates[cut+i],asset=leg,**dict(zip(names,row0)),confirmed=got[i,j0]if i<len(got)else None))
                    for ph in periods:
                        l,r=phases[ph];b=l-cut;e=r-cut
                        for horizon in [1,5]:
                            end0=min(e-horizon+1,len(u)-horizon)
                            sl=slice(b,end0)
                            # At the next decision use the previously observed net reduction.
                            mass=got[sl]
                            change=px[b+horizon:end0+horizon]/px[sl]-1.
                            marked=mass*change
                            d0=extra[sl].sum()
                            for asset,ix in [('all',slice(None)),('ETH',0),('SOL',1),('HYPE',2)]:
                                weight=mass[:,ix];claim=extra[sl,ix];m0=marked[:,ix]
                                on=weight>1.e-10;positive=np.maximum(m0,0.).sum();saved=-np.minimum(m0,0.).sum()
                                exits.append(dict(key=k,cost=c,mode=mode,phase=ph,horizon=horizon,asset=asset,protectionDays=sum((u[sl,:,23]>1.e-10).any(1)),saleDays=sum((claim>1.e-10).reshape(len(mass),-1).any(1)),coveredDays=sum(on.reshape(len(mass),-1).any(1)),requests=claim.sum()*S,netSold=weight.sum()*S,coverage=weight.sum()/claim.sum()if claim.sum()>1.e-9 else None,avoided=saved*S,missed=positive*S,hit=(m0[on]<0.).mean()if on.any()else None,weighted=(saved-positive)/weight.sum()if weight.sum()>1.e-9 else None))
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
                        if mode=='raw':
                            for g in [B,T,G]:
                                if g==k:continue
                                cash=one(table(attrC,'cash'),key=k,cost=c,phase=ph,ref=g)
                                amounts=np.array([float(cash[x0])for x0 in ['btc','eth','sol','hype','semi','third']])
                                pos=np.maximum(amounts,0.)
                                coin=pos[:4];major=int(coin.argmax())
                                combined.append(dict(key=k,ref=g,phase=ph,cost=c,largest=['BTC','ETH','SOL','HYPE'][major]if coin.sum()>0 else '',coinTop=max(coin)/coin.sum()if sum(coin)>0 else None,coinHHI=sum((coin/sum(coin))**2)if sum(coin)>0 else None,legTop=max(pos)/sum(pos)if sum(pos)>0 else None,omitted=amounts.sum()-max(coin),net=sum(amounts),maxCoin=max(coin)))
                        if k in anchors:continue
                        u=x['stockTest'][s];idx=(u[:,:,23]>1.e-10).any(1)
                        spans=np.flatnonzero(idx)
                        v=(x['rows'][l:r,:3]-ref['rows'][l:r,:3]).sum(0)*S
                        log=np.log(x['nav'][r]/x['nav'][l]*ref['nav'][l]/ref['nav'][r])
                        vals[k]=log
                        effect.append(dict(key=k,cost=c,mode=mode,phase=ph,cutDays=sum(idx),clusters=int(len(spans)>0)+sum(np.diff(spans)>21),forced=sum((u[:,:,25]>1.e-10).any(1)),paused=sum(((u[:,:,23]-u[:,:,25])>1.e-10).any(1)),avgCut=u[:,:,23].sum(1).mean(),peakCut=max(u[:,:,23].sum(1)),changed=sum(abs(x['goal'][s,:4]-ref['goal'][s,:4]).sum(1)>1.e-8),crypto=v[0],semi=v[1],third=v[2],net=v.sum(),log=log,relative=np.expm1(log)))
                    cross.append(dict(cost=c,mode=mode,phase=ph,profit=vals['241P'],trend=vals['242F'],exitOnly=vals['243W'],joint=vals['243J'],interaction=vals['243J']-vals['242F']-vals['243W']+vals['241P'],lean=vals['244L']))
        for label,data in [('pairs',comparisons),('peaks',peaks),('effect',effect),('cross',cross),('bars',bars),('exits',exits),('contribution',combined)]:csvout(integrated,label,data)
        end(integrated,leaders=leadersC())
    except Exception:fail(integrated);raise
if __name__=='__main__':run()