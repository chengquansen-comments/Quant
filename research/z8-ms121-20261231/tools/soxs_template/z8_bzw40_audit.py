"""BZW40. Like-for-like attribution, stress, concentration and chronology checks."""
from .z8_bzw40_resume import *
from . import z8_bzw35_audit_r1 as prior35
def statistics40(data,tab,extras):
 # Extend the already enumerated historical series; no removal of failed models.
 prev={};tmp=defaultdict(list)
 for c in cost26:
  for k in ['F',*variants35]:prev[c,k,'normal']=archive35(c,k)
 for k in extras:
  for c in cost26:prev[c,k,'normal']=data[c,k]
 oldvar=prior35.variants35
 collection=list(oldvar)+list(extras)
 # Run only the historical combined block of the previous auditor.
 src=inspect.getsource(prior35.families35).split(' for scene in scenarios:')[0]
 src=src.replace('for k in [\'F\',*variants35]','for k in [\'F\',*variants35]')
 env=dict(vars(prior35),variants35=collection)
 exec(compile(src,'<BZW40 cumulative diagnostic>','exec'),env)
 env['families35'](prev,tmp,['31','32','35S'])
 for field in ['pbo','dsr','splits']:
  for v in tmp[field]:tab[field].append(v)
 for family,ks in [('round',['31',*all36]),('fifth',['31',*v40,read_json(o40/'results.json')['results']['anchor']])]:
  pool=[];seen=set()
  for k in ks:
   h=b''.join(np.rint(navret(data[c,k])*1.e10).astype('i8').tobytes()for c in cost26)
   if h not in seen:pool.append(k);seen.add(h)
  mat={c:np.stack([navret(data[c,k])for k in pool],1)for c in cost26}
  for n in (6,8):
   z=rb.audit.pbo(mat,n,pool)
   tab['pbo'].append(dict(scope=family,total=len(ks),unique=len(pool),blocks=n,pbo=z['pbo'],ties=sum(r['rank_fraction']==.5 for r in z['splits'])))
   for row in z['splits']:tab['splits'].append(dict(scope=family,n=n,**row))
  for c in cost26:
   for j,k in enumerate(pool):
    q=rb.dsr(mat[c],j,len(ks))
    if q:tab['dsr'].append(dict(cost=c,scope=family,key=k,**q))
def rolling40(tab,data,stress):
 for style in ('expand','rolling'):
  for i in range(505,1409,126):
   l=i-505 if style=='rolling'else 0;end=min(1409,i+126)
   def score(k):
    return min(a.z.metric(data[c,k],l,i-1)['calmar']for c in cost26)
   def utility(k):
    outcomes=[]
    for c in cost26:
     x=data[c,k];b=data[c,'31']
     diff=np.diff(np.log(x['nav'][l:i]/b['nav'][l:i]));yrs=(a.eng.days[i-1]-a.eng.days[l])/365.25
     pos=sorted([max(0.,sum(diff[j:j+63]))for j in range(0,len(diff),63)],reverse=True)
     vals=[(sum(diff)-sum(pos[:3]))/yrs];dd=0.
     for s in scenarios:
      x0=x if s=='normal'else stress[c,k,s];b0=b if s=='normal'else stress[c,'31',s]
      vals.append(np.log(x0['nav'][i-1]/x0['nav'][l]/(b0['nav'][i-1]/b0['nav'][l]))/yrs)
      dd=max(dd,a.z.metric(x0,l,i-1)['dd']-a.z.metric(b0,l,i-1)['dd'])
     outcomes.append(min(vals)-dd)
    return min(outcomes)
   best=max(v40,key=utility)
   for policy,choice in [('normal',max(['31',*v36,*v37,*v38,*v39],key=score)),('robust',best if utility(best)>0. else '31'),('fixed-39S','39S')]:
    for c in cost26:
     b=data[c,'31'];x=data[c,choice]
     tab['walk'].append(dict(cost=c,method=style,policy=policy,pick=choice,fromDay=a.dates[l],through=a.dates[i-1],first=a.dates[i],last=a.dates[end],relative=x['nav'][end]/x['nav'][i]/(b['nav'][end]/b['nav'][i])-1))
def audit36():
 if ok36(audit40):return
 for p in (plan36,o36,o37,o38,o39,o40,drill40):assert ok36(p)
 meta=read_json(o40/'results.json')['results'];lead=meta['probe'];anchor=meta['anchor']
 focus=[anchor,lead]
 freeze36(audit40,'40-audit',all36,[o36,o37,o38,o39,o40,drill40,plan36,e31,hold35],__file__,dict(focus=focus,terms='Frozen normal anchor and selected fifth probe, both vs 31; 1300 actual scene reruns with proxy excluded, net cash transfers, average nominal matched static cash. Added subject fee and unused reservation replay. Ex-focus uses original reference signal-day changes only. Folds retain original inventory and exclude inter-model switching charges. No live claim.'))
 tables=defaultdict(list);data={};other={}
 for c in cost26:
  t=load_rows(c)
  for k in ['31','E','F','JLR96','30V',*all36]:
   x=data[c,k]=ref36(c,k);b=data[c,'31']
   np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
   np.testing.assert_allclose(x['cal'][a.eng.days],x['nav'],rtol=1.e-10)
   for tag,(l,h) in dict(a.spans,design=(0,split21),late=(split21,1409),BZ=(1234,1409)).items():
    tables['metrics'].append(dict(cost=c,key=k,phase=tag,**point(x,l,h,b)))
   if k not in all36:continue
   capital(x,'normal')
   np.testing.assert_array_equal(x['rows'][:109],b['rows'][:109])
   attribute(tables,c,k,x,b);stability(tables,c,k,x,b,t);uncertainty(tables,c,k,x,b)
   ledger=readtab(paths36[k],c+'-'+k+'-capacity')
   counts=Counter();days0=set()
   assert len(ledger)==1300
   for i,row in enumerate(ledger):
    v=float(row['actualCap']);zz=float(row['reserve']);grant=float(row['deployed'])
    assert v<=float(row['room'])+1.e-9 and v<=float(row['limit'])+1.e-9 and grant<=v+1.e-9
    assert zz+1.e-9>=max(grant,float(row['prior'])) and abs(x['book'][i,4]/S-zz)<1.e-8
    assert abs(grant-x['third'][i])<1.e-9
    if grant>.5000001:counts[row['asset']]+=1;days0.add(row['date'][:7])
   # Isolate the count of expanded days from mere price drift above the cap.
   tables['capacity'].append(dict(cost=c,key=k,expansions=sum(counts.values()),months=len(days0),**{s:counts[s]for s in assets},peakApproval=max(x['third']),peakMarked=max(x['book'][:,5])/S,reserve=np.mean(x['book'][:,4])/S,avgStock=np.mean(x['book'][:,5])/S))
   inc=np.diff(np.log(x['nav']/b['nav']));legs=(x['rows']-b['rows'])[:,:3]*S
   for region in ('silver','oil','other',*assets):
    mask=[q['case']==region or q['asset']==region for q in t]
    r=legs[mask].sum(0)
    tables['focus'].append(dict(cost=c,key=k,group=region,relative=np.expm1(sum(inc[mask])),crypto=r[0],semi=r[1],third=r[2]))
   idx=np.array([float(v['actualCap'])>.5+1.e-9 for v in ledger])
   for l,h in np.flatnonzero(np.diff(np.r_[False,idx,False].astype(int))).reshape(-1,2):
    ii=slice(109+l,109+h)
    tables['pulses'].append(dict(cost=c,key=k,asset=ledger[l]['asset'],start=a.dates[109+l],end=a.dates[109+h],n=h-l,relative=np.expm1(sum(inc[ii])),third=legs[ii,2].sum(),core=legs[ii,:2].sum()))
  for lhs,rhs in [('36F','36C'),('36H','36F'),('37V','36F'),('37D','36F'),('37B','36F'),('38M','37B'),('38W','37B'),('38R','38M'),('39S','36F'),('39V','37V'),(lead,anchor)]:
   v=data[c,lhs];u=data[c,rhs];y=(v['rows'][:,:3]-u['rows'][:,:3]).sum(0)*S
   tables['incremental'].append(dict(cost=c,arm=lhs,ref=rhs,annual=stats(v)['cagr']-stats(u)['cagr'],terminal=v['nav'][-1]/u['nav'][-1]-1,crypto=y[0],semi=y[1],third=y[2]))
  for sc in ('single','half3','stuck'):
   base=ref36(c,'31',sc)if sc!='stuck'else loadp(hold35,c,'31-stuck')
   other[c,'31',sc]=base
   for k in (['31',*focus]if sc=='stuck'else['31',anchor,*v40]):
    x=base if k=='31'else loadp(drill40,c,k+'-stuck') if sc=='stuck'else getpath(c,k,sc)
    other[c,k,sc]=x
    capital(x,sc)
    np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
    for label,l in [('original',109),('late',split21)]:
     tables['execution'].append(dict(cost=c,key=k,scene=sc,scope=label,**point(x,l,1409,base)))
  for k in focus:
   for suf in ['L','U','exOil','exPulse']:
    x=loadp(drill40,c,k+suf);data[c,k+suf]=x
    b=data[c,'31']if suf!='exOil'else loadp(hold35,c,'31-noOil')
    if suf=='exOil':assert all(v['asset']!='BNO' for v in readtab(drill40,c+'-'+k+suf+'-gate'))
    tables['rebuttal'].append(dict(cost=c,key=k,case=suf,**point(x,109 if suf=='exOil'else 0,1409,b)))
  for k in ['31',*focus]:
   loc=hold35 if k=='31'else drill40
   path=loc/(c+'-'+k+'-minutes.npz')
   with np.load(path)as z:
    for field in ('peak_equity','peak_pending','peak_buy_first','peak_tie_first'):
     y=z[field]
     tables['pressure'].append(dict(cost=c,key=k,field=field,maximum=max(y),breaches=sum(y>=1),date=a.dates[109+int(y.argmax())],post50max=max(y[data[c,k]['third']>.500001]) if np.any(data[c,k]['third']>.500001)else ''))
 for k in all36:
  for c in cost26:
   for partner in cost26:
    pos=sorted([r for r in tables['blocks']if r['key']==k and r['cost']==partner and r['log']>0],key=lambda z:-z['log'])
    for n in (1,3):
     drop={r['date']for r in pos[:n]}
     delta=sum(r['log']for r in tables['blocks']if r['key']==k and r['cost']==c and r['date']not in drop)
     tables['cross'].append(dict(key=k,cost=c,basedOn=partner,n=n,relative=np.expm1(delta)))
 rolling40(tables,data,other)
 statistics40(data,tables,[*all36,*[k+suffix for k in focus for suffix in ('L','U')]])
 finish36(audit40,tables,anchor=anchor,lead=lead,trade=False)
if __name__=='__main__':audit36()

