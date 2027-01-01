"""Exact all-subset contrasts on frozen ledgers and common daily marks."""
from .z8_mtw_base import *
sections={'post':(start,N),'first':(start,start+159),'second':(start+159,N),'native':(N-94,N)}
sections.update({'block'+str(i+1):(start+i*63,start+(i+1)*63)for i in range(5)})
def corr(rows,px,phase,dates0):
    r=np.diff(np.log(px),axis=0)
    for mode,mask in [('all',np.ones(len(r),bool)),('down',r[:,0]<0),('up',r[:,0]>=0)]:
        money=r[mask]
        matrix=np.corrcoef(money.T)
        for i,h in combinations(range(r.shape[1]),2):
            x,y=money[:,i],money[:,h]
            beta1=float((x-x.mean())@(money[:,0]-money[:,0].mean())/sum((money[:,0]-money[:,0].mean())**2))
            beta2=float((y-y.mean())@(money[:,0]-money[:,0].mean())/sum((money[:,0]-money[:,0].mean())**2))
            partial=np.corrcoef(x-beta1*money[:,0],y-beta2*money[:,0])[0,1] if i!=0 else None
            rows.append(dict(phase=phase,first=dates0[0],end=dates0[-1],mode=mode,n=len(x),pair=instruments[i]+'-'+instruments[h],rho=matrix[i,h],residual=partial,negative=int(sum((x<0)&(y<0))),same=float(np.mean(x*y>0))))
def compute(c):
    a0=defaultdict(list)
    vault={k:load(fp(books,c,k))for k in cases}
    b=vault[key(15)]
    assert b['snapshots'].shape==(1300,2,7)
    for ph in ('dual','post'):
        l,h=phases[ph];sl=slice(l-cut,h-cut)
        base=b['request'][l:h]
        goal=b['goal'][sl,:4];core=b['core'][sl,:4]
        count=(base[:,1:]>0.).sum(1)
        if c=='main':
            px=b['snapshots'][l-cut:min(N-cut,h-cut+1),1,:4 if ph=='post'else 3]*S
            corr(a0['corr'],px,ph,dates[l:l+len(px)])
            if ph=='post':
                for offset in range(5):
                    t=offset*63
                    corr(a0['corr'],px[t:t+64],'block'+str(1+offset),dates[l+t:l+t+64])
        for i,n in enumerate(instruments):
            sel=base[:,i]>0.
            a0['usage'].append(dict(phase=ph,cost=c,asset=n,requestDays=int(sum(sel)),goalDays=int(sum(goal[:,i]>1.e-9)),heldDays=int(sum(core[:,i]>1.e-9)),meanRequest=base[:,i].mean(),meanGoal=goal[:,i].mean(),meanHeld=core[:,i].mean(),weight=core[:,i].sum()/core.sum(),residualDays=int(sum((~sel)&(core[:,i]>1.e-8))),both=int(sum(sel&(count>0))),only=int(sum(sel&(count==0)))))
        for label,mask in [('cash',(count==0)&(base[:,0]==0)),('btc',(count==0)&(base[:,0]>0)),('alts',(count>0)&(base[:,0]==0)),('both',(count>0)&(base[:,0]>0))]:
            v=b['rows'][l:h,:3][mask]
            a0['state'].append(dict(cost=c,phase=ph,label=label,n=int(sum(mask)),starts=int(sum(np.diff(np.r_[0,mask.astype(int)])==1)),coin=v[:,0].sum()*S,semi=v[:,1].sum()*S,third=v[:,2].sum()*S))
    for phase,(l,h)in sections.items():
        cash={};logs={}
        for k,x in vault.items():
            u=slice(l-cut,h-cut);g=x['rows'][l:h,:3]
            pnl=g.sum(0)*S;cash[k]=pnl
            logs[k]=np.log(x['nav'][h]/x['nav'][l])
            assert abs(logs[k]-np.log1p(g.sum(1)).sum())<1.e-9
            stats=a.metric(x,b,l,h)
            order=x['order'][u];pressure=x['pressure13'][u]
            a0['metrics'].append(dict(cost=c,key=k,phase=phase,first=dates[l],end=dates[h],n=h-l,legC=pnl[0],legS=pnl[1],legT=pnl[2],p13=max(pressure),hits=sum(pressure>=1.),heavy=sum(x['pressure15'][u]>=1.),fill=order[:,:,1].sum()/max(1.e-9,order[:,:,0].sum()),residual=sum(np.any((x['request'][l:h]==0)&(x['core'][u,:4]>1.e-8),axis=1)),**stats))
        terms=[]
        for i,n in enumerate(instruments):
            marginal=[];logpart=[];contrib=[]
            for subset in range(16):
                if subset&(1<<i):continue
                j0=bin(subset).count('1');weight=factorial(j0)*factorial(3-j0)/24.
                high=key(subset|(1<<i));low=key(subset)
                value=logs[high]-logs[low]
                logpart.append(weight*value);contrib.append(weight*(cash[high]-cash[low]));marginal.append(value)
                a0['marginal'].append(dict(cost=c,phase=phase,leg=n,without=low,withLeg=high,weight=weight,logDelta=value))
            total=sum(logpart);by=sum(contrib)
            terms.append(np.r_[total,by])
            a0['attribution'].append(dict(cost=c,phase=phase,asset=n,logPart=total,meanFactor=np.expm1(total),coin=by[0],semi=by[1],third=by[2],total=sum(by),positive=sum(v>0. for v in marginal),rawRemove=np.expm1(logs[key(15^(1<<i))]-logs[key(15)])))
        np.testing.assert_allclose(sum(terms),np.r_[logs[key(15)]-logs[key(0)],cash[key(15)]-cash[key(0)]],rtol=1.e-11,atol=1.e-8)
    for k,x in vault.items():
        for i in range(start,N+1):
            a0['nav'].append(dict(key=k,day=dates[i],cost=c,nav=x['nav'][i]/x['nav'][start]))
    for name,values in a0.items():csvout(results,c+'-'+name,values)
    return a0
def run():
    if sealed(results):return
    assert sealed(books)
    freeze(results,[design,books],dict(role='事后机制分析。撤腿空出本金和固定三币总量重配分列。Shapley按24个进入次序等权，三仓分账用日现金，组合用净对数增长。前后各159期，另看5个独立63期并说明尾部未覆盖。收盘价取已有决策快照，缺最后估值日个币价，仅317个变化。负BTC条件相关与剔除同期BTC的线性残差都是描述性统计。'))
    try:
        for c in costs:compute(c)
        end(results,diagnostic=True)
    except Exception:fail(results);raise
if __name__=='__main__':run()
