"""WX33B. Compare resonance with similarly exposed profitable days in the same era."""
from .z8_wx33_growth import *
M=folder('wx33-within')
def config():
    p=w.read_json(A/'protocol.json')
    p.update(strategy_id='Z8.WX33B-within',data_visibility=dict(source=w.verified(A),state=w.verified(R/'z8-wx25-state_20261227'),code=w.digest(Path(__file__))))
    p['parameters'].update(extra='发现同步组平均名义明显更高。按相同仓、相同时期的其他盈利日中选3个最相似对照，相距至少21期。按全阶段目标名义及63期行情波动的经验秩最近，再加入利润和趋势匹配。排名仅用于事后归因。允许复用，保留匹配差。另按阶段分别划定21期非重叠起点，逐个对齐方向。每日持仓条件不变，不把匹配日作为可交易规则。')
    return p
def ranks(a):return (np.searchsorted(np.sort(a),a)+np.searchsorted(np.sort(a),a,side='right'))*.5/len(a)
def run():
    M.mkdir(exist_ok=True);w.freeze(M,config())
    O=load(R/'z8-wx25-state_20261227'/'state.npz')
    records=[];stat=[];shifts=[];contrib=[];priorities=[]
    for c in w.cost:
        z=load(A/(c+'.npz'));nav=z['nav'];episodes=drawdowns(np.log(nav),ds)
        for j0,name in enumerate(['crypto','v7']):
            power=z['credit'][:,j0];g=z['gross'][:,j0];b=z['share'][:,j0];l=z['lev'][:,j0]
            for ph,start,end in w.spans[1:]:
                for L in [5,21,63]:
                    t=np.arange(max(start,L,63),end-5)
                    profit=(power[t]-power[t-L])/nav[t];flag=profit>0
                    both=(b[t]>b[t-L])&(l[t]>l[t-L]);take=np.flatnonzero(flag&both);others=np.flatnonzero(flag&~both)
                    # Known day t, then wait a full common period.
                    v=(power[t[:,None]+np.arange(1,7)]-power[t+1,None])/nav[t+1,None]
                    y=np.c_[g[t],profit,v.min(1),v.max(1),v[:,-1],nav[t+6]/nav[t+1]-1]
                    X=np.column_stack([ranks(a)for a in [g[t],O['v63'][t,j0,2],profit,O['v63'][t,j0,5]]])
                    for dim in [2,4]:
                        tag=dict(cost=c,name=name,phase=ph,L=L,controls=dim)
                        for apart,ids in enumerate([take,take[np.isin(t[take],separate(t[take],5))]]):
                            rr=[]
                            for i in ids:
                                pool=others[abs(t[others]-t[i])>=21]
                                if len(pool)<3:continue
                                m=np.linalg.norm(X[pool,:dim]-X[i,:dim],axis=1)
                                js=pool[np.argsort(m,kind='stable')[:3]]
                                rr.append((i,js))
                                if L==21:records.append(dict(**tag,apart=apart,day=ds[t[i]],peers='/'.join(ds[t[q]]for q in js),own=g[t[i]],control=g[t[js]].mean(),low=v[i].min(),refLow=v[js].min(1).mean(),end=v[i,-1],refEnd=v[js,-1].mean()))
                            if not rr:continue
                            i=np.array([q[0]for q in rr]);o=np.stack([q[1]for q in rr])
                            a=y[i];r=y[o].mean(1);cols='gross profit down up end book'.split()
                            stat.append(dict(**tag,apart=apart,n=len(i),distinct=len(np.unique(o)),**{k:val for k,val in zip(cols,a.mean(0))},**{'ref'+k:val for k,val in zip(cols,r.mean(0))},**{'diff'+k:val for k,val in zip(cols,(a-r).mean(0))}))
                            for shift in range(21):
                                pick=t[i]%21==shift
                                if pick.any():shifts.append(dict(**tag,apart=apart,offset=shift,n=pick.sum(),down=(a-r)[pick,2].mean(),end=(a-r)[pick,4].mean()))
            for e in episodes:
                i=e['peak'];t=e['trough']
                if e['depth']<.1:continue
                loss=(z['credit'][t]-z['credit'][i])/nav[i];dominant=int(loss.argmin())
                if dominant!=j0:continue
                cond=lambda k:int(power[k]>power[k-21]and b[k]>b[k-21]and l[k]>l[k-21])if k>=21 else None
                before=[k for k in range(max(21,i-4),i+1)if cond(k)]
                priorities.append(dict(cost=c,name=name,peak=ds[i],low=ds[t],depth=e['depth'],joint=cond(i),prior5=int(bool(before))if i>=21 else None))
    for k,tab in [('matched',stat),('peers',records),('offsets',shifts),('lead',priorities)]:w.rowsave(M,k+'.csv',tab)
    w.finish(M,dict(forward=0));print(w.verified(M))
if __name__=='__main__':run()
