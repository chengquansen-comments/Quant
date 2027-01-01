"""Fixed comparisons and accounting of the three separate permission changes."""
from .z8_mul_fit import *
integrated=home/'13-merged'
def run():
    if sealed(integrated):return
    assert sealed(metricsC) and sealed(fitC) and sealed(attrC)
    freeze(integrated,[fitC,metricsC,priorC.metricsC,attrC],dict(scope='按MS251B同日需求与实际库存核对资金竞争。分列加密净缺口和半导体批准缺口。核对风险额度、第三仓占用及多阶段分解。'))
    try:
        comparisons=[];rated=[];effect=[];cross=[]
        m=table(metricsC,'metrics');old=table(priorC.metricsC,'metrics')
        for a0,b0 in sorted(set([(k,base0)for k in variants for base0 in [F0,T,G]]+[('255J','253P'),('255J','254C'),('255R','255J'),('255R','253P'),('256L','255J'),('256L',leadersC()[0])])):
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
                stock=ref['inventoryTest'];pos=stock[:,0]*stock[:,1]/S;due=abs(stock[:,7])/S
                rights=ref['rights'][:,7:14]
                def need0(w,h):return np.maximum(0.,abs(w)-np.where(w*h>0.,abs(h),0.))
                demand=np.maximum(0.,need0(rights,pos)-due)
                joint=(demand[:,:4].sum(1)>1.e-10)&(demand[:,4:].sum(1)>1.e-10)
                joint[-1]=False
                def deficit(x0):
                    live=x0['inventoryTest']
                    crypto=np.roll(live[:,0,:4],-1,axis=0)*live[:,1,:4]/S
                    reached=np.c_[crypto,x0['goal'][:,4:]]
                    missing=np.minimum(demand,need0(rights,reached))
                    approved=np.minimum(demand,need0(rights,x0['goal']))
                    return np.stack([approved[:,:4].sum(1),missing[:,:4].sum(1),missing[:,4:].sum(1)],1)
                origin=deficit(ref)
                cols='sold bought release debit prior crGap semiGap planned parkGoal cap trigger stopped trimmed selection beforeAdd sectorGross native requested strong before after available encumbered limit extra budgetCost room maxMult'.split()
                for k in [G,*variants]:
                    x=paths[k];obs=deficit(x)
                    live=x['inventoryTest'];assert np.allclose(live[:,1,:4],stock[:,1,:4])
                    assert min(x['book'][:,4]/S-x['prior'])>=-1.e-8
                    assert min(x['decision'][:,22]-np.maximum(x['prior'],x['third']))>=-1.e-8
                    reserve=x['book'][:,4]/S
                    if k!=G:
                        log0=np.column_stack([x['releaseRisk'],x['priority'],x['transfer']]);assert log0.shape==(1300,len(cols))
                        qty=live[:,0,:4];price=live[:,1,:4]/S
                        retired=np.minimum(np.maximum(0.,qty[:-1]*price[:-1]-x['goal'][:-1,:4]),np.maximum(0.,qty[:-1]-qty[1:])*price[:-1])
                        np.testing.assert_allclose(retired.sum(1),log0[1:,0],atol=1.e-9)
                        np.testing.assert_allclose((np.maximum(0.,qty[1:]-qty[:-1])*price[:-1]).sum(1),log0[1:,1],atol=1.e-9)
                        for i,entry in enumerate(log0):
                            bars.append(dict(key=k,mode=mode,cost=c,decision=dates[cut+i],**dict(zip(cols,entry)),occupied=x['decision'][i,22],cash=reserve[i],actualThird=x['rows'][cut+i,6],sectorGoal=sum(abs(x['goal'][i,4:])),sectorRef=sum(abs(ref['goal'][i,4:])),compete=int(joint[i]),crShort=obs[i,1],semiShort=obs[i,2]))
                    for ph in periods:
                        l,r=phases[ph];sl=slice(l-cut,r-cut);mask=joint[sl]
                        a0=obs[sl][mask];b0=origin[sl][mask];total0=demand[sl][mask].sum()
                        change=(a0[:,1:]-b0[:,1:]).sum(1)
                        exits.append(dict(key=k,cost=c,mode=mode,phase=ph,days=sum(mask),gross=total0*S,cryptoDenied=a0[:,0].sum()*S,cryptoGap=a0[:,1].sum()*S,sectorGap=a0[:,2].sum()*S,total=a0[:,1:].sum()*S,share=a0[:,1:].sum()/max(1.e-10,total0),both=sum((a0[:,1]>1.e-9)&(a0[:,2]>1.e-9)),better=sum(change<-1.e-8),worse=sum(change>1.e-8),delta=change.sum()*S,book=reserve[sl][mask].mean(),park=x['rows'][l:r,6][mask].mean()))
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
                            for g in [B,F0,T,G]:
                                if g==k:continue
                                cash=one(table(attrC,'cash'),key=k,cost=c,phase=ph,ref=g)
                                amounts=np.array([float(cash[x0])for x0 in ['btc','eth','sol','hype','semi','third']])
                                pos=np.maximum(amounts,0.)
                                coin=pos[:4];major=int(coin.argmax())
                                combined.append(dict(key=k,ref=g,phase=ph,cost=c,largest=['BTC','ETH','SOL','HYPE'][major]if coin.sum()>0 else '',coinTop=max(coin)/coin.sum()if sum(coin)>0 else None,coinHHI=sum((coin/sum(coin))**2)if sum(coin)>0 else None,legTop=max(pos)/sum(pos)if sum(pos)>0 else None,omitted=amounts.sum()-max(coin),net=sum(amounts),maxCoin=max(coin)))
                        if k in anchors:continue
                        u=x['transfer'][s];t0=x['priority'][s];idx=u[:,9]>1.e-10
                        spans=np.flatnonzero(idx)
                        v=(x['rows'][l:r,:3]-ref['rows'][l:r,:3]).sum(0)*S
                        log=np.log(x['nav'][r]/x['nav'][l]*ref['nav'][l]/ref['nav'][r])
                        vals[k]=log
                        effect.append(dict(key=k,cost=c,mode=mode,phase=ph,asks=sum(idx),clusters=int(len(spans)>0)+sum(np.diff(spans)>21),paused=sum(t0[:,7]>1.e-10),trimmed=sum(t0[:,8]>1.e-10),returnDays=sum(x['releaseRisk'][s,2]>x['releaseRisk'][s,3]+1.e-10),avgAsk=u[:,9].mean(),peakAsk=max(u[:,9]),sector=(abs(x['goal'][s,4:])-abs(ref['goal'][s,4:])).sum(1).mean(),crNom=(abs(x['goal'][s,:4])-abs(ref['goal'][s,:4])).sum(1).mean(),bank=x['book'][s,4].mean()/S,hold=x['rows'][l:r,6].mean(),unfilled=sum(x['prior'][s]>x['third'][s]+1.e-9),crypto=v[0],semi=v[1],third=v[2],net=v.sum(),log=log,relative=np.expm1(log)))
                    cross.append(dict(cost=c,mode=mode,phase=ph,source=vals['253P'],cycle=vals['254C'],joint=vals['255J'],interaction=vals['255J']-vals['253P']-vals['254C'],recall=vals['255R']-vals['255J'],recallTotal=vals['255R'],lean=vals['256L']))
        for label,data in [('pairs',comparisons),('peaks',peaks),('effect',effect),('cross',cross),('bars',bars),('exits',exits),('contribution',combined)]:csvout(integrated,label,data)
        end(integrated,leaders=leadersC())
    except Exception:fail(integrated);raise
if __name__=='__main__':run()
