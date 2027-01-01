"""Fixed comparisons and accounting of the three separate permission changes."""
from .z8_muh_fit import *
integrated=home/'13b-merged'
def run():
    if sealed(integrated):return
    assert sealed(metricsC) and sealed(fitC) and sealed(attrC)
    freeze(integrated,[fitC,metricsC,priorC.metricsC,attrC],dict(retry=digest(home/'13-merged/failed_run.json'),correction='拆分母版放行比例与本轮剩余空间的同名列。原模拟路径原样。',scope='分解衰减与承载力机制的独立和联合效果。对照MS234A真实审批与成交，核对共同回撤、每阶段收缩强度及集中度。'))
    try:
        comparisons=[];rated=[];effect=[];cross=[]
        m=table(metricsC,'metrics');old=table(priorC.metricsC,'metrics')
        for a0,b0 in sorted(set([(k,G)for k in variants]+[('239J',q)for q in variants[:2]]+[('239D','239J'),('240L','239D'),('240L','239J'),('240L',leadersC()[0])])):
            for mode in modes:
                for c in costs:
                    for ph in ('actual','dual','post','late','native94'):
                        pick0=lambda k:one(m,key=k,phase=ph,ref=B,cost=c,mode=mode)
                        high,low=pick0(a0),pick0(b0)
                        delta=lambda key:float(high[key])-float(low[key])
                        comparisons.append(dict(key=a0,ref=b0,cost=c,mode=mode,phase=ph,dYear=delta('cagr'),dDD=delta('dd'),dCM=delta('calmar'),relative=float(high['multiple'])/float(low['multiple'])-1.,turn=delta('turn'),preserved=delta('dd')<=.001 and delta('cagr')>=-.005 and float(high['calmar'])/float(low['calmar'])>=.995))
        peaks=[];bars=[];combined=[];periods=['actual','dual','post','late','native94']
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
                        limit=x['restriction'][i]
                        bars.append(dict(cost=c,key=k,mode=mode,decision=dates[cut+i],base=v[0],mother=v[1],vote=v[2],rolling=v[3],delta=v[4],state=v[5],母版预留压力=v[6],母版放行=v[7],premium=v[8],corrected=v[9],motherTotal=v[10],motherFactor=v[11],btc=x['nativeBTC'][i,0],**dict(zip('gross lower revocable fade riskFade dominant pressure0 pressure1 room needed missing fraction desired discount factor reduced'.split(),limit))))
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
                        u=x['restriction'][s];idx=u[:,13]>1.e-10
                        spans=np.flatnonzero(idx)
                        v=(x['rows'][l:r,:3]-ref['rows'][l:r,:3]).sum(0)*S
                        log=np.log(x['nav'][r]/x['nav'][l]*ref['nav'][l]/ref['nav'][r])
                        vals[k]=log
                        effect.append(dict(key=k,cost=c,mode=mode,phase=ph,cutDays=sum(idx),clusters=int(len(spans)>0)+sum(np.diff(spans)>21),fading=sum(u[:,3]>1.e-10),tight=sum(u[:,10]>1.e-10)if k not in ('237F','240L')else None,avgCut=u[:,15].mean(),peakCut=max(u[:,15]),changed=sum(abs(x['goal'][s,:4]-ref['goal'][s,:4]).sum(1)>1.e-8),crypto=v[0],semi=v[1],third=v[2],net=v.sum(),log=log,relative=np.expm1(log)))
                    cross.append(dict(cost=c,mode=mode,phase=ph,fade=vals['237F'],room=vals['238R'],joint=vals['239J'],riskWeighted=vals['239D'],weightDelta=vals['239D']-vals['239J'],lean=vals['240L']))
        for label,data in [('pairs',comparisons),('peaks',peaks),('effect',effect),('cross',cross),('bars',bars),('contribution',combined)]:csvout(integrated,label,data)
        end(integrated,leaders=leadersC())
    except Exception:fail(integrated);raise
if __name__=='__main__':run()