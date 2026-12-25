"""Post-hoc J21 co-exposure audit on the original book. No counterfactual trades."""
from .z8_j21_events import *
diag=out.with_name('z8-j21-diagnosis_20261225')
def run():
    diag.mkdir(exist_ok=True)
    p=read_json(eventsdir/'protocol.json')
    p.update(strategy_id='Z8.J21-alignment',data_visibility=dict(parent={q.name:verified(q)for q in (eventsdir,out,root,du.inputs.out)},code=digest(Path(__file__))),
     scoring='事后条件归因，不能用于倒推交易。V7短SOXS、长SOXL同时有名义即同向，SPY单列。检查共同日发生率、每次峰谷和恢复的净贡献、最差单日、V7额外倍率按当日账面分拆、原有倍率净贡献、首度5%与10%可见后跌幅、恢复前三共同收盘和每年主导仓。冲击日前目标与真实成交区分开。')
    freeze(diag,p)
    f=dict(np.load(out/'daily.npz'));ix=f['ix'];ds=f['dates'].tolist();seam=ds.index(splitday)
    allrows=[q for q in data(eventsdir,'episodes')if q['scope']=='full']
    raw=data(root,'ledger');book=[];summ=[];timing=[];yearly=[];profiles=[]
    for i,c in enumerate(cost):
        y=f['nav'][i];pnl=f['pnl'][i];d=aggregate(pnl)
        rr=[q for q in raw if q['key']==j1 and q['cost']==c]
        assert [q['day']for q in rr]==[ds[j]for j in ix[:-1]]
        ratio=np.array([float(r['vratio'])for r in rr]);reserve=np.array([float(r['reserve'])for r in rr])
        w=np.load(du.inputs.out/(c+'.npz'))['w'][:-1,4:]*(ratio*(1-reserve))[:,None]
        assert (w[:,0]<=0).all() and (w[:,1:]>=0).all()
        both=(w[:,0]<0)&(w[:,1]>0);adj=1-1/ratio
        assert abs(d[:,1]).sum()-abs(d[ix[1:]-1,1]).sum()<1.e-6
        vr=d[ix[1:]-1,1]/y[ix[:-1]]
        for j,name in enumerate(('pre','post')):
            sel=(ix[:-1]>=seam)==bool(j)
            for state,active in [('all',sel),('both',sel&both),('other',sel&~both)]:
                r=vr[active];u=w[active]
                profiles.append(dict(cost=c,phase=name,group=state,days=sum(active),frequency=sum(active)/sum(sel),negative=sum(r<0),positive=sum(r>0),mean=r.mean(),
                  mean_short=-u[:,0].mean(),mean_long=u[:,1].mean(),mean_spy=u[:,2].mean(),worst=r.min(),best=r.max(),loss=-r[r<0].sum(),gain=r[r>0].sum(),
                  extra_loss=-np.minimum(r*adj[active],0).sum(),extra_gain=np.maximum(r*adj[active],0).sum()))
        for event in allrows:
            if event['cost']!=c:continue
            a,b,h=[ds.index(event[key])for key in ('peak','trough','end')]
            v=100/y[a];path=d[:,1]*v
            item=dict(id=event['id'],cost=c,phase=event['phase'],depth=float(event['depth']),peak=ds[a],low=ds[b],end=ds[h],closed=int(event['recovered']))
            for tag,lo,hi,sign in [('loss',a,b,-1.),('back',b,h,1.)]:
                sel=(ix[1:]>lo)&(ix[1:]<=hi)
                values=sign*path[ix[1:]-1]*sel
                assert abs(values.sum()-float(event[('loss'if tag=='loss'else 'recover')+'_v7']))<1.e-8
                item.update({tag+'_'+k:val for k,val in dict(v7=sum(values),overlap=sum(values[both]),extra=values@adj,core=values@(1-adj),days=sum(sel),both_days=sum(sel&both),
                    short=sign*v*pnl[lo:hi,4:6].sum(),long=sign*v*pnl[lo:hi,6:8].sum(),other=sign*v*pnl[lo:hi,8].sum()).items()})
                sel0=np.flatnonzero(sel)
                if len(sel0):
                    k=sel0[np.argmax(values[sel0])]
                    item.update({tag+'_'+n:t for n,t in dict(observed=ds[ix[k]],day=ds[ix[k+1]],impact=values[k],soxs=w[k,0],soxl=w[k,1],spy=w[k,2],both=int(both[k]),mult=ratio[k]).items()})
            book.append(item)
            hitdates=ix[(ix>b)&(ix<=h)]
            for n in (1,3,5):
                end=hitdates[n-1]if len(hitdates)>=n else h
                info=dict(id=item['id'],cost=c,n=n,phase=event['phase'],depth=item['depth'],closed=item['closed'],end=ds[end],share=(y[end]-y[b])/(y[a]-y[b]))
                emit(info,'back',expand(pnl[b:end].sum(0))*v)
                timing.append(info)
        for phase in ('all','pre','post'):
            for t in cuts:
                g=[r for r in book if r['cost']==c and (phase=='all'or r['phase']==phase)and r['depth']>t]
                done=[r for r in g if r['closed']]
                sm=dict(cost=c,phase=phase,threshold=t,n=len(g),closed=len(done),depth=sum(r['depth']for r in g))
                for side,events0 in [('loss',g),('back',done)]:
                    for tag in ('v7','short','long','other','overlap','extra','core','days','both_days','both','impact'):
                        name=side+'_'+tag;sm[name]=sum(q.get(name,0)for q in events0)
                for n in (1,3,5):
                    hits=[q for q in timing if q['n']==n and q['id'] in {r['id']for r in done}]
                    sm['recover'+str(n)]=sum(q['back_v7']for q in hits)
                summ.append(sm)
        for yr in sorted({r['peak'][:4]for r in book if r['cost']==c}):
            for t in cuts:
                g=[r for r in allrows if r['cost']==c and r['peak'][:4]==yr and float(r['depth'])>t]
                yearly.append(dict(cost=c,year=yr,threshold=t,n=len(g),**{n:sum(float(e[n])for e in g if e['recovered']=='1'or n.startswith('loss'))for n in [s+'_'+k for s in ['loss','recover']for k in cols]}))
    for name,rows in [('v7',book),('alignment',summ),('frequency',profiles),('first_recovery',timing),('annual',yearly)]:rowsave(diag,name+'.csv',rows)
    finish(diag,dict(records=len(book),scope='diagnostic',forward=0));print(verified(diag))
if __name__=='__main__':run()
