"""WX17 confirmation and interval bias checks, outside of the original five-role tests."""
from .z8_wx17_flow_r2 import *
evidence=R/'z8-wx17-test_20261226'
def entry_indices(z,m,k):
    a=z[m+'D'+str(k)][:,0]
    return np.flatnonzero(np.r_[False,(a[1:]==1)&(a[:-1]==-1)])
def contribution(v,nav,l,h):
    a=v[l:h].sum(0);den=np.log(nav[h]/nav[l])
    np.testing.assert_allclose(a.sum(),den,atol=1.e-10)
    return dict(crypto=a[0],semi=a[1],third=a[2],total=den,profit=np.expm1(den))
def run():
    evidence.mkdir(exist_ok=True)
    p=read_json(flowdir/'protocol.json')
    p.update(strategy_id='Z8.WX17-test',data_visibility=dict(cycles=verified(cycle),parent=verified(flowdir),code=digest(Path(__file__))))
    p['parameters'].update(followup='事后反证。首轮完整流转周期较长。每个确认日级转强时点统一观察已经走完的21期，在第21个收盘后单独衡量后续5和21期。所有24种次序同窗，另检非重叠事件、较早和较晚两段及粗尺度。另以序列右端是否有下一次市场转强对比结束日前盈亏，剔除末次确认反弹；统计三仓跨周期贡献、正贡献来源轮换及最大周期撤除。只评价原账，不构建新交易路径。')
    p['scoring']='若同观察长度下相生次序不占优，或走完后收益没有在两段、双成本保持同向，不能把它视为独立领先规律。不重设原关系判据。'
    freeze(evidence,p)
    z=dict(np.load(cycle/'states.npz'));ds=z['ds'];C=dict(np.load(study/'clock.npz'))
    vol=np.array([np.nanmedian(v)if np.isfinite(v).any()else np.nan for v in C['volume']])
    seqs=[(0,*s,0)for s in permutations(range(1,5))]
    actual='水木火土金水'
    book=data(flowdir,'cycle_book');trial=data(flowdir,'order_trials')
    fields=['crypto','semi','third']
    frames=[];endings=[];switch=[];groups=[];fixedwin=[];chain=[];asset=[];future0=[];hist=[];summary=[]
    for c in cost:
        a,v=account(c);nav=a['nav'];flags,_=indicator(a,v,vol)
        for t in periods:
            for k in ks:
                cycles0=[q for q in book if q['market']=='mix'and q['freq']==t and float(q['k'])==k and q['cost']==c]
                prev=None
                for q in cycles0:
                    l,r,h=[int(q[n])for n in ['l','r','s']]
                    # End leg follows the true observed trough *inside* the interval; never available before its confirmation.
                    i=r+int(np.argmin(z['mixD'][r:h+1]))
                    phase=range_name(l,h)
                    vals=np.array([float(q[f])for f in fields])
                    lead=fields[int(np.argmax(vals))]if vals.max()>0 else 'none'
                    name=dict(cost=c,freq=t,k=k,phase=phase,start=ds[l],top=ds[r],end=ds[h],low=ds[i],l=l,r=r,s=h)
                    status=next((t0 for t0 in trial if t0['seq']==actual and t0['freq']==t and t0['cost']==c and t0['start']==ds[l]),None)if k==2. else None
                    corepair=vals[:2]
                    award=np.where(vals>0,vals,0.)
                    row=dict(**name,lead=lead,previous=prev,changed=int(prev!=lead)if prev is not None else None,days=h-l,
                        late=h-i,until_low=nav[i]/nav[r]-1,rebound=nav[h]/nav[i]-1,after_confirm=nav[h]/nav[r]-1,
                        market_until=np.expm1(z['mixD'][i]-z['mixD'][r]),market_rebound=np.expm1(z['mixD'][h]-z['mixD'][i]),
                        gross_win=int(corepair.min()>0),offset=int(corepair.min()<0 and vals.sum()>0),third_offset=int(corepair.sum()<0 and vals.sum()>0),
                        steps=status['steps'] if status else None,done=status['complete']if status else None,**contribution(v,nav,l,h))
                    switch.append(row);prev=lead
                    for key,u,w in [('first',l,r),('fall',r,i),('bounce',i,h)]:
                        endings.append(dict(**name,part=key,n=w-u,**contribution(v,nav,u,w)))
                if k!=2.:continue
                xx=[t0 for t0 in switch if t0['cost']==c and t0['freq']==t and t0['k']==k]
                for ph,l,h in spans:
                    chosen=[r for r in xx if l<=r['l'] and r['s']<=h]
                    if not chosen:continue
                    hist0=dict(cost=c,freq=t,phase=ph)
                    pos=[r for r in chosen if r['lead']!='none']
                    pairs=[(u,r)for u,r in zip(chosen[:-1],chosen[1:])if u['lead']!='none' and r['lead']!='none'and u['s']==r['l']]
                    gain=np.array([[r[f]for f in fields]for r in chosen])
                    contribs=gain.sum(0)
                    check=sorted(chosen,key=lambda r:r['total'],reverse=True)
                    for remove in [0,1,3]:
                        z0=check[remove:]
                        if not z0:continue
                        x0=np.array([[r[f]for f in fields]for r in z0]).sum(0)
                        asset.append(dict(**hist0,removed=remove,n=len(z0),crypto=x0[0],semi=x0[1],third=x0[2],**{f+'_share':ratio(x0[j],x0.sum())for j,f in enumerate(fields)}))
                    summary.append(dict(**hist0,n=len(chosen),both=sum(r['gross_win']for r in chosen),rescued=sum(r['offset']for r in chosen),third_rescue=sum(r['third_offset']for r in chosen),
                        pairs=len(pairs),switched=sum(u['lead']!=q['lead']for u,q in pairs),eligible=len(pos),**{f+'_lead':sum(r['lead']==f for r in chosen)for f in fields},
                        until_win=sum(r['until_low']>1.e-10 for r in chosen),until_median=np.median([r['until_low']for r in chosen]),down_win=sum(r['after_confirm']>0 for r in chosen),
                        bounce_win=sum(r['rebound']>0 for r in chosen),bounce_median=np.median([r['rebound']for r in chosen]),
                        down_median=np.median([r['after_confirm']for r in chosen]),end=np.median([np.expm1(r['total'])for r in chosen])))
                    for done in [0,1]:
                        u=[r for r in chosen if int(r['done'])==done]
                        if not u:continue
                        groups.append(dict(**hist0,done=done,n=len(u),days=np.median([r['days']for r in u]),end=np.median([np.expm1(r['total'])for r in u]),
                            wn=sum(r['total']>0 for r in u),daily=sum(r['total']for r in u)/sum(r['days']for r in u)))
        for k in ks:
            starts=entry_indices(z,'mix',k)
            for horizon in [5,21]:
                # origin is the confirmation at i. Signals over (i,i+21] are evaluated only on the following, disjoint future.
                for ph,l,h in spans:
                    ix=starts[(starts>=max(21,l))&(starts+21+horizon<=h)&~((starts<982)&(starts+21+horizon>982))]
                    for apart in [0,1]:
                        select=disjoint(ix,21+horizon)if apart else ix
                        for j,per in enumerate(seqs):
                            name=''.join(roles[p]for p in per);coh=[]
                            for i in select:
                                t=i+21;s=t+horizon
                                e=sequence(flags[i+1:t+1],per)
                                q=dict(cost=c,k=k,h=horizon,phase=ph,apart=apart,i=i,signal=ds[i],known=ds[t],end=ds[s],count=e,complete=int(e==6),
                                   at=nav[t]/nav[i]-1,after=nav[s]/nav[t]-1,market=np.expm1(z['mixD'][s]-z['mixD'][t]),log=np.log(nav[s]/nav[t]))
                                if not apart and j==0 and ph=='all':fixedwin.append(q)
                                coh.append(q)
                            a0=[q for q in coh if q['complete']];b0=[q for q in coh if not q['complete']]
                            def agg(g,n):return np.mean([r[n] for r in g]) if g else None
                            delta=agg(a0,'after')-agg(b0,'after') if a0 and b0 else None
                            future0.append(dict(cost=c,k=k,h=horizon,phase=ph,apart=apart,seq=name,n=len(coh),complete=len(a0),prior_a=agg(a0,'at'),prior_b=agg(b0,'at'),after_a=agg(a0,'after'),after_b=agg(b0,'after'),
                                   median_a=np.median([r['after']for r in a0])if a0 else None,median_b=np.median([r['after']for r in b0])if b0 else None,market_a=agg(a0,'market'),market_b=agg(b0,'market'),diff=delta))
    for tag,items in [('cycle',switch),('legs',endings),('totals',summary),('sequence',groups),('fixed',fixedwin),('follow',future0),('contributions',asset)]:rowsave(evidence,tag+'.csv',items)
    finish(evidence,dict(cycles=len(switch),traces=len(fixedwin),forward=0));print(verified(evidence))
if __name__=='__main__':run()
