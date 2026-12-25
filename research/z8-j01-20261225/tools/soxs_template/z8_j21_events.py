"""J21 event decomposition. No resets inside an event and no future data in any trade decision."""
from .z8_j21_ledger import *
from . import z8_j21_ledger as ledger
cols=sleeves+legs
def expand(m):return np.r_[aggregate(m),m]
def emit(row,tag,v):
    row.update({tag+'_'+k:float(u)for k,u in zip(cols,v)})
def events(ds,ix,y,x,c,scope,a,b,seam):
    peaks=np.flatnonzero(np.maximum.accumulate(y[a:b+1])==y[a:b+1])+a
    records=[];hits=[];ident=('M' if c=='main'else 'S')+dict(full='',early='E',late='L')[scope]
    for p,h in zip(peaks,np.r_[peaks[1:],b+1]):
        if h-p<2:continue
        end=min(b,h);low=p+int(np.argmin(y[p:h]))
        unit=y[p]/100.
        depth=(y[p]-y[low])/unit
        if depth<=5.:continue
        assert y[low]<y[p] and (h>b or y[h]>=y[p])
        phase='pre' if p<seam else 'post'
        uid=ident+str(len(records)+1).zfill(2)
        def amount(i,j):return expand(x[i:j].sum(0))/unit
        loss=-amount(p,low);rec=amount(low,end)
        assert abs(sum(loss[:3])-depth)<1.e-8 and abs(sum(rec[:3])-(y[end]-y[low])/unit)<1.e-8
        row=dict(id=uid,cost=c,scope=scope,phase=phase,peak=ds[p],trough=ds[low],end=ds[end],
            recovered=int(h<=b),cross=int(p<seam<end),bucket=max(t for t in cuts if depth>t),depth=depth,
            peak_nav=y[p],trough_nav=y[low],end_nav=y[end],fall=low-p,rise=end-low,duration=end-p,
            recovered_pp=sum(rec[:3]),from_low=100*(y[end]/y[low]-1),over=100*(y[end]/y[p]-1),
            driver=sleeves[np.argmax(loss[:3])],rebound=sleeves[np.argmax(rec[:3])] if max(rec[:3])>0 else '',
            driver_leg=legs[np.argmax(loss[3:])],rebound_leg=legs[np.argmax(rec[3:])] if max(rec[3:])>0 else '',
            joint=int(loss[0]>0 and loss[1]>0))
        emit(row,'loss',loss);emit(row,'recover',rec)
        dd=(y[p]-y[p:low+1])/unit
        cn=ix[(ix>p)&(ix<=low)]
        for t in cuts:
            if depth<=t:continue
            first=p+np.flatnonzero(dd>t)[0]
            dates=cn[dd[cn-p]>t]
            seen=dates[0] if len(dates) else low
            left=-amount(seen,low)
            after=(y[seen]-y[low])/unit
            assert abs(sum(left[:3])-after)<1.e-8
            hit=dict(id=uid,cost=c,scope=scope,phase=phase,threshold=t,peak=ds[p],trough=ds[low],
                 depth=depth,first=ds[first],at_first=dd[first-p],common=ds[seen]if len(dates)else '',
                 days_before_low=low-seen,visible_before=int(seen<low),after=after,at_first_common=dd[seen-p]if len(dates)else '',
                 initial_share=dd[first-p]/depth)
            emit(hit,'left',left);hits.append(hit)
        records.append(row)
    return records,hits
def summarize(records,hits,c,scope,phase,mode,t):
    r=[v for v in records if (v['cost'],v['scope'])==(c,scope) and (phase=='all'or phase==v['phase']) and (v['depth']>t if mode=='nested'else v['bucket']==t)]
    done=[v for v in r if v['recovered']]
    seen=[v for v in hits if v['threshold']==t and v['id']in {u['id'] for u in r}]
    assert len(r)==len(seen)
    def sums(q,key):return sum(v[key]for v in q)
    def med(q,key):return np.median([v[key]for v in q]) if q else None
    burden=sums(r,'depth');cover=sums(done,'recovered_pp')
    def div(x,y):return float(x/y)if y else None
    info=dict(cost=c,scope=scope,phase=phase,mode=mode,threshold=t,episodes=len(r),closed=len(done),
              joint=sums(r,'joint'),peak_pp=burden,recovery_pp=cover,median_depth=med(r,'depth'),
              worst=max((v['depth']for v in r),default=None),fall_median=med(r,'fall'),rise_median=med(done,'rise'),
              duration_median=med(done,'duration'),visible=sums(seen,'visible_before'),after_pp=sums(seen,'after'),
              remaining=div(sums(seen,'after'),burden),first_fraction=med(seen,'initial_share'))
    contributions=[]
    for k in cols:
        main=k in sleeves
        vals=np.array([v['loss_'+k]for v in r])
        plus=vals.clip(0);total=vals.sum()
        recover=sums(done,'recover_'+k)
        loss_closed=sums(done,'loss_'+k)
        top=sorted(plus,reverse=True)
        rv=dict(**info,level='sleeve' if main else 'leg',name=k,loss=total,share=div(total,burden),closed_loss=loss_closed,
            recovery=recover,rec_share=div(recover,cover),recovery_minus_loss=recover-loss_closed,
            contributor=sum(vals>1.e-9),hedge=sum(vals< -1.e-9),largest=sum(v['driver' if main else 'driver_leg']==k for v in r),
            recovery_largest=sum(v['rebound' if main else 'rebound_leg']==k for v in done),
            left=sums(seen,'left_'+k),positive=plus.sum(),negative=vals.clip(max=0).sum(),top1=div(sum(top[:1]),sum(top)),
            top3=div(sum(top[:3]),sum(top)),ex1=total-sum(top[:1]),ex3=total-sum(top[:3]))
        contributions.append(rv)
        if main:info[k+'_loss']=total;info[k+'_recovery']=recover
    return info,contributions
def run():
    eventsdir.mkdir(exist_ok=True)
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.J21-drawdowns',data_visibility=dict(source=verified(out),code=digest(Path(__file__)),source_code=digest(Path(ledger.__file__))))
    freeze(eventsdir,p)
    z=dict(np.load(out/'daily.npz'));ds=z['dates'].tolist();seam=ds.index(splitday)
    recs=[];hits=[];overview=[];attr=[];split=[];early=[];risk=[]
    for i,c in enumerate(cost):
        v=z['nav'][i];x=z['pnl'][i];ix=z['ix']
        for scope,a,b in [('full',0,len(ds)-1),('early',0,seam),('late',seam,len(ds)-1)]:
            rr,hh=events(ds,ix,v,x,c,scope,a,b,seam)
            recs.extend(rr);hits.extend(hh)
            for phase in (['all','pre','post']if scope=='full'else ['all']):
                for t,mode in product(cuts,['nested','band']):
                    s0,u=summarize(rr,hh,c,scope,phase,mode,t)
                    overview.append(s0);attr+=u
                if scope!='full':continue
                group=[e for e in rr if phase in ('all',e['phase'])]
                for t,q in product(cuts,cuts):
                    if q<t:continue
                    selected=[h for h in hh if h['threshold']==t and h['depth']>q and h['id']in {m['id']for m in group}]
                    dep=sum(h['depth']for h in selected);left=sum(h['after']for h in selected)
                    risk.append(dict(cost=c,phase=phase,threshold=t,exceed=q,count=len(selected),visible=sum(h['visible_before']for h in selected),sum_depth=dep,remaining=left,share=left/dep if dep else None,**{k:sum(h['left_'+k]for h in selected)for k in cols}))
            if scope!='full':continue
            for row in rr:
                p0,lo,h=[ds.index(row[k])for k in ('peak','trough','end')]
                for kind,start,stop,sign in [('loss',p0,lo,-1),('recover',lo,h,1)]:
                    for epoch,u,w in [('pre',start,min(stop,seam)),('post',max(start,seam),stop)]:
                        if w<=u:continue
                        delta=sign*expand(x[u:w].sum(0))*100/v[p0]
                        split.append(dict(cost=c,id=row['id'],side=kind,phase=epoch,first=ds[u],last=ds[w],**dict(zip(cols,delta))))
                # Biggest single calendar loss in each fall, observed in the original order only.
                j=p0+int(np.argmin(np.diff(v[p0:lo+1])))
                neg=-expand(x[j])*100/v[p0]
                early.append(dict(cost=c,id=row['id'],phase=row['phase'],depth=row['depth'],day=ds[j+1],drop=sum(neg[:3]),
                     fraction=sum(neg[:3])/row['depth'],**dict(zip(cols,neg))))
    for n,u in [('episodes',recs),('crossings',hits),('summary',overview),('contributions',attr),('split',split),('worst_day',early),('timing',risk)]:
        rowsave(eventsdir,n+'.csv',u)
    finish(eventsdir,dict(episodes=sum(r['scope']=='full'for r in recs),costs=list(cost),forward=0));print(verified(eventsdir))
if __name__=='__main__':run()
