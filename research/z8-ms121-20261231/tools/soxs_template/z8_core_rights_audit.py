"""V7 stress fixtures and counterfactual CE comparisons; fixed historical inputs only."""
from .z8_core_rights_isolate import *
from collections import Counter,defaultdict
import hashlib,gzip,datetime
from . import z8_core_eligibility_audit as diag
svdir=R/'z8-sv43-r_20261229'
shelf=R/'z3-brkb-inputs_20261219'
ceFocus=['CE00','CE01','CE02','CE03','CE04','CE05']
def result(c,k,case):
 return loadp(c5,c,k+'-'+case) if k=='CE05'else pathce(c,k,case)
def v7input(c):
 w=svdir/'check'/(c+'-SV44-live_early.npz')
 z=np.load(w);x=np.load(svdir/'inside2'/(c+'-SV44-live.npz'))
 ds=np.load(R/'z8-r10-panel_20261229/market.npz')['ds'].tolist()[:-1]+x['dates'].tolist()
 assert len(ds)==2514 and ds[0]=='2016-12-09'and ds[-1]=='2026-12-10'
 begin=ds.index('2017-01-03');assert ds[begin:]==z['dates'].tolist()
 assert ds[-1301:]==x['dates'].tolist()
 v=np.vstack([np.zeros((begin,3)),z['e'][:-1301],x['e']])
 assert v.shape==(2514,3) and (v*diag.jr.SIGN[4:]>=0).all()
 series=[]
 for symbol in ['SOXS','SOXL','SPY']:
  raw=gzip.decompress((shelf/(symbol+'.json.gz')).read_bytes())
  assert hashlib.sha256(raw).hexdigest()==read_json(shelf/'receipts.json')[symbol]['raw']
  f=json.loads(raw)['chart']['result'][0]
  prices={datetime.datetime.fromtimestamp(k,datetime.timezone.utc).date().isoformat():px for k,px in zip(f['timestamp'],f['indicators']['adjclose'][0]['adjclose'])}
  series.append([prices[dt]for dt in ds])
 px=np.array(series).T;assert np.all(px>0)
 return ds,v,px
def synthetic_v7(tab,c):
 ds,v,px=v7input(c)
 for mode in ('standalone','embedded'):
  n0=0 if mode=='standalone'else len(ds)-1301
  target=v[n0:-1]if mode=='standalone'else result(c,'CE02','normal')['goal'][:,4:]
  mark=px[n0:];dates=ds[n0:]
  for scene in ['full','half','delay','sellBlocked','oldBeforeNew']:
   pos=np.zeros(3);prev=np.zeros(3);blocked=np.zeros(3,bool)
   records=[]
   for i,g in enumerate(target):
    req=target[max(0,i-1)] if scene=='delay' else g
    if scene=='delay'and i==0:req=np.zeros(3)
    qty=req*S/mark[i];held=pos*mark[i]/S
    # Signed positions in one-way mode. Cross-zero changes require an independent second step.
    if (qty*pos<0).any():raise AssertionError('unexpected sign in frozen input')
    dec=abs(qty)<abs(pos)-1.e-10
    inc=abs(qty)>abs(pos)+1.e-10
    rate=np.ones(3)
    if scene=='half':rate[:]=.5
    if scene=='sellBlocked':
     blocked=dec&~blocked;rate[blocked]=0.
    if scene=='oldBeforeNew'and dec.any():rate[inc]=0.
    nextq=pos+rate*(qty-pos)
    nextq[abs(nextq*mark[i])<.01]=0.
    new=nextq*mark[i]/S
    overlap=abs(held)+np.maximum(0.,abs(req)-abs(held))
    assert np.all(abs(new)<=overlap+1.e-8)
    assert (nextq*diag.jr.SIGN[4:]>=0).all()
    stats0=dict(mode=mode,cost=c,scene=scene,date=dates[i],underlyingGoal=3*(req[1]-req[0]),requested=sum(abs(req)),old=sum(abs(held)),oldPlusNew=sum(overlap),stale=sum((abs(held)>1.e-8)&(abs(req)<=1.e-8)),reentry=int(sum((abs(prev)<=1.e-8)&(abs(g)>1.e-8)&(abs(held)>1.e-8))),freshFromZero=int(sum((abs(prev)<=1.e-8)&(abs(g)>1.e-8))),unfilledExit=int(sum((abs(new)>1.e-8)&(abs(req)<=1.e-8))),rotation=int(inc.any()and dec.any()))
    # Check qualification from the actual pure rule with and without the simulated position.
    raw=np.r_[np.zeros(4),g];prior=np.r_[np.zeros(4),prev]
    on=rights.priority_mask(prior,raw,np.r_[np.zeros(4),held],raw,'v7')
    off=rights.priority_mask(prior,raw,np.zeros(7),raw,'v7')
    stats0['identityChanged']=sum(x!=y for x,y in zip(on[4:],off[4:]))
    assert stats0['identityChanged']==0
    stats0['stockPriorityDiff']=sum(bool(held[k]*g[k]>0)!=bool(on[k+4]) for k in range(3))
    if stats0['reentry'] or stats0['unfilledExit']:tab['v7-events'].append(stats0)
    records.append(stats0);pos=nextq;prev=g
   tab['v7'].append(dict(mode=mode,cost=c,scene=scene,begin=dates[0],end=dates[-1],n=len(records),**{k:sum(t[k]for t in records)for k in ('reentry','freshFromZero','stale','unfilledExit','rotation','identityChanged','stockPriorityDiff')}))
def auditce():
 for p in (c0,c1,c5):assert checkedce(p)
 if checkedce(c2):return
 protoce(c2,'CE-audit',__file__,[c0,c1,c5],dict(scope='MS109b 1409 performance. CE05 only reentry pricing separate. V7 2513 standalone and embedded 1300 are inventory-only diagnostics at fixed original targets. Adj close price, step to settled quantity or half, one-decision delay, reductions postponed one period, and block additions on reductions; under .01 U treated as zero for finite precision. No synthetic performance.',sv={c:digest(svdir/'check'/(c+'-SV44-live_early.npz'))for c in cost26},reports='Mix pre-HYPE fixed historical allocation shape and formal after; same core and original 345 execution model. Local 6/8 PBO and DSR are diagnostics only. No independent forward or promotion.'))
 tab=defaultdict(list)
 for c in cost26:
  synthetic_v7(tab,c)
  t=load_rows(c)
  for scene in casesCE:
   b=result(c,'CE00',scene)
   for k in ceFocus:
    x=result(c,k,scene)
    trace=x['rights'];g=x['goal'];raw=trace[:,7:14];old=x['approval'][:,31:38]
    assert len(raw)==1300 and (abs(g)<=abs(raw)+1.e-8).all()and not np.any(g*raw<-1.e-10)
    np.testing.assert_allclose(x['nav'],x['cal'][a.eng.days],rtol=1.e-10)
    for phase,(l,h)in dict(a.spans,design=(0,split21),late=(split21,1409)).items():
     tab['metrics'].append(dict(key=k,cost=c,case=scene,phase=phase,**point(x,l,h,b)))
    if k!='CE00':
     other=defaultdict(list);stability(other,c,k,x,b,t)
     for name in ['stability','windows','year','blocks']:
      tab[name].extend(dict(case=scene,**v)for v in other[name])
    counter=Counter()
    p=c0 if k=='CE00'else c5 if k=='CE05'else c1
    r=readtab(p,c+'-'+k+'-'+scene+'-quotes')
    for q in r:
     left=q['baseline'];right=q['candidate']
     if k in ('CE00','CE01','CE02')or(k=='CE05'and right!='first'):right=left
     if left!=right:counter[left+'_'+right]+=1
    tab['change'].append(dict(key=k,cost=c,case=scene,orders=len(r),quoteChanges=sum(counter.values()),reentry=counter['raise_first']+counter['drift_first'],noStockCarry=counter['first_raise']+counter['first_drift'],raiseDrift=counter['drift_raise']+counter['raise_drift'],priorityCrypto=int(np.sum(trace[:,14:18]!=trace[:,21:25])),priorityV7=int(np.sum(trace[:,18:21]!=trace[:,25:28])),goalDeltaDays=int(sum(np.any(abs(g-b['goal'])>1.e-8,1))),stockOnZero=int(sum(((abs(raw)<1.e-8)&(abs(old)>1.e-8)).any(1)))))
 for scene in casesCE:
  chosen=[];seen=set();data={}
  for k in ceFocus:
   for c in cost26:data[c,k]=navret(result(c,k,scene))
   fingerprint=b''.join(np.rint(data[c,k]*1.e10).astype('i8').tobytes()for c in cost26)
   if fingerprint not in seen:chosen.append(k);seen.add(fingerprint)
  mat={c:np.stack([data[c,k]for k in chosen],1)for c in cost26}
  for n in (6,8):
   z=rb.audit.pbo(mat,n,chosen)
   tab['pbo'].append(dict(case=scene,total=len(ceFocus),unique=len(chosen),blocks=n,pbo=z['pbo']))
  for c in cost26:
   for j,k in enumerate(chosen):
    r=rb.dsr(mat[c],j,len(ceFocus))
    if r:tab['dsr'].append(dict(case=scene,cost=c,key=k,**r))
 donece(c2,tab,promotion=False)
if __name__=='__main__':auditce()

