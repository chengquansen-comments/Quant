"""WX21F. Where did each excursion start, and which sleeve did the damage?"""
from .z8_wx21_coverage_r2 import *
drivers21=dest21('drivers')
def protoF():
    p=read_json(coverage21/'protocol.json')
    p.update(strategy_id='Z8.WX21F-drivers',strategy_version='1.0.0',data_visibility=dict(parent=verified(coverage21),prior=verified(invalid21),script=digest(Path(__file__))),
        variants={'Z8.WX21F-'+q+'@1.0.0':q for q in ['before','pre','post','full','origin','extension','residual']})
    p['parameters'].update(scopeF='覆盖主窗无20%事件，另按全历史第22个共同收盘起连续诊断，保留预热期和两个边界差别。只用首报日期，不重训模型。将每轮首次越线从峰值到越线日的组合对数增量按三仓拆分，最负者称主损失来源。峰值到首次越线为全程，前一档到本档为新增，若同日跨档则不重复记新增。标明已有下跌程度、主损失仓自身是否已有预警及预警期覆盖。跨市同步需另核，不从HYPE日期推断因果。')
    return p
def run():
    drivers21.mkdir(exist_ok=True);freeze(drivers21,protoF());print('sealed',flush=True)
    Z=dict(np.load(tape21/'clock.npz'));ds=Z['dates'][:1301]
    rows=[];tot=[];comp=[];old=data(coverage21,'crossings')
    sig=[notices21(side21(Z,n,2.)[:len(ds)])for n in names21[:3]]
    for c in cost:
        P=Z[c+'Power'];nav=P.sum(1);V=Z[c+'Gross']
        for id0,e in enumerate(drawdowns(nav,ds)):
            peak=e['peak'];last=peak
            for m,t in e['hits'].items():
                if t<22:last=t;continue
                curr=P[t]-P[peak];leg=int(np.argmin(curr));q=names21[leg];r=curr.sum()
                np.testing.assert_allclose(r,nav[t]-nav[peak],atol=1.e-10)
                phase='early'if t<=504 else 'pre'if 526<=t<=982 else 'post'if t>=1004 else 'gap'
                usable=[s[(s>=t-22)&(s<=t-2)]for s in sig]
                both=sorted(set(usable[0])|set(usable[1]));late=any(np.any((s>=t-1)&(s<=t))for s in sig[:2])
                when=('prior'if both[0]<=peak else 'inside')if len(both)else 'late'if late else 'miss'
                if phase in ['pre','post']:
                    ref=next(r for r in old if r['cost']==c and r['level']==str(m)and r['scope']=='either'and r['k']=='2.0'and r['day']==ds[t])
                    assert ref['when']==when
                obs=P[t]-P[last];inc=names21[int(obs.argmin())]if t!=last else 'same'
                rows.append(dict(cost=c,episode=id0,phase=phase,level=m,i=t,day=ds[t],peak=ds[peak],trough=ds[e['trough']],recovery=ds[e['recovery']]if e['recovery']else None,
                    duration=t-peak,deep=e['depth'],at=-np.expm1(r),previous=-np.expm1(nav[t-1]-nav[peak]),lastReturn=np.expm1(nav[t]-nav[t-1]),driver=q,
                    crypto=curr[0],semi=curr[1],third=curr[2],extension=inc,extensionLog=obs.sum(),priorGross=V[t-1,leg],priorFire=Z[c+'Roles'][t-1,leg,2],
                    priorEarth=Z[c+'Roles'][t-1,leg,3],priorMetal=Z[c+'Roles'][t-1,leg,4],priorWater=Z[c+'Roles'][t-1,leg,0],
                    own=int(len(usable[leg])>0),either=int(len(both)>0),when=when,lead=t-both[0] if both else None,
                    next=ds[both[0]+1]if both else None,remaining=(nav[t]-nav[both[0]+1])if both else None,lossShare=-curr[leg]/(-curr.clip(max=0)).sum()))
                last=t
        for phase,keep in [('full',lambda g:True),('early',lambda g:g=='early'),('pre',lambda g:g=='pre'),('post',lambda g:g=='post'),('test',lambda g:g in ('pre','post'))]:
            for m in [5,10,15,20]:
                selected=[q for q in rows if q['cost']==c and keep(q['phase']) and q['level']==m]
                if not selected:continue
                def x(k):return np.array([a[k]for a in selected])
                tot.append(dict(cost=c,phase=phase,level=m,n=len(selected),crypto=(x('driver')=='crypto').sum(),semi=(x('driver')=='semi').sum(),third=(x('driver')=='third').sum(),
                    own=x('own').sum(),either=x('either').sum(),early=(x('when')=='prior').sum(),late=(x('when')=='late').sum(),miss=(x('when')=='miss').sum(),
                    days=np.median(x('duration')),dominant=x('lossShare').mean(),logCrypto=x('crypto').sum(),logSemi=x('semi').sum(),logThird=x('third').sum(),
                    extraC=(x('extension')=='crypto').sum(),extraS=(x('extension')=='semi').sum(),extraA=(x('extension')=='third').sum(),same=(x('extension')=='same').sum()))
    a=data(invalid21,'coverage');b=data(coverage21,'coverage')
    for q,r in zip(a,b):
        if q!=r:
            assert all(q[n]==r[n]for n in ['cost','phase','k','scope','level','n','days'])
            comp.append({**{k:r[k]for k in ['cost','phase','k','scope','level']},'prior_hits':q['hits'],'correct_hits':r['hits'],'prior_days':q['active'],'correct_days':r['active']})
    for n,a in [('drivers',rows),('totals',tot),('correction',comp)]:rowsave(drivers21,n+'.csv',a)
    finish(drivers21,dict(events=len(rows),corrected=len(comp),forward=0));print(verified(drivers21))
if __name__=='__main__':run()
