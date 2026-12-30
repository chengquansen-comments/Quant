"""BZW30. Measure robustness improvement against BZW22H under identical execution and costs."""
from .z8_bzw30_minimax import *
from .z8_bzw26_attribution import attribution26,clock26
audit30=home26/'07-audit'
def load26(c,k):return loadp(paths26[k],c,k)
def scenario30(c,k,scene):
 if k=='F':return loadp(check,c,'F-'+scene)
 if k=='22H':return loadp(pair25,c,k+'-'+scene)
 if k=='23M':return loadp(d25,c,k+'-'+scene)
 return loadp(d30 if scene!='stuck'else gate30,c,k+'-'+scene)
def statistical(d,tab):
 # Reuse all local comparison paths, including failed research variants. Deduplication is by BOTH cost series.
 old=list(dict.fromkeys(['F',*rmap,*confirm18,*arms19,*simple,'20A','20G3','20G7',*rates,*models21,*models22,*models23,*simple24()[1]]))
 for k in old:
  for c in cost26:
   if (c,k)not in d:
    root0=paths24()[k]if k in paths24()else old20.paths20[k]if k in old20.paths20 else run16
    with np.load(root0/(c+'-'+k+'.npz'))as s:d[c,k]={'nav':s['nav']}
 for root0,items in [(books,list(families)),(secondary,['11flat','11short','11long']),(embedded,['A5','H3','H5','H10','H5BZ']),(addon,['P3','P5','P10']),(trial,['E','P','T','M','C','G']),(opt,list('IRLQAHDVXBKZ')),(check,['low','high']),(d25,['25low','25high']),(pair25,['24T-84','24T-126','22H-84','22H-126']),(gate30,['30low','30high'])]:
  for k in items:
   label='arch-'+k;old.append(label)
   for c in cost26:
    with np.load(root0/(c+'-'+k+'.npz'))as s:d[c,label]={'nav':s['nav']}
 for title,pool in [('before',['F','22H',*r26,*r27,*r28,*r29]),('robust',['F','22H',*r30]),('current',['F','22H',*cfg26]),('cumulative',old+list(cfg26))]:
  keys=[];seen=set()
  for k in pool:
   blob=b''.join(np.rint(navret(d[c,k])*1.e10).astype('i8').tobytes()for c in cost26)
   if blob not in seen:keys.append(k);seen.add(blob)
  mat={c:np.stack([navret(d[c,k])for k in keys],axis=1)for c in cost26}
  for n in [6,8]:
   au=rb.audit.pbo(mat,n,keys);tab['pbo'].append(dict(scope=title,total=len(pool),unique=len(keys),blocks=n,pbo=au['pbo'],ties=sum(v['rank_fraction']==.5 for v in au['splits'])))
   tab['splits']+=[dict(scope=title,n=n,**r)for r in au['splits']]
  for c in cost26:
   for j,k in enumerate(keys):
    z=rb.dsr(mat[c],j,len(pool))
    if z is not None:tab['dsr'].append(dict(cost=c,scope=title,key=k,**z))
def refit(d,tab,extra):
 for mode in ('expand','rolling'):
  for i in range(505,1409,126):
   l=0 if mode=='expand'else i-505;h=min(i+126,1409)
   def calmar0(k):return min(a.z.metric(d[c,k],l,i-1)['calmar']for c in cost26)
   def robust0(k):
    values=[]
    for c in cost26:
     x=d[c,k];b=d[c,'F']
     dd=np.diff(np.log(x['nav']/b['nav']))[l:i-1]
     values.append(sum(dd)-max([0.]+[sum(dd[t:t+63])for t in range(0,len(dd),63)]))
     for sc in ['single','half3']:
      r=extra[c,k,sc];ref=extra[c,'F',sc];values.append(np.log((r[i-1]/r[l])/(ref[i-1]/ref[l])))
    return min(values)
   # No calendar event in walk-forward scoring: date of the SLV hold was unknown then.
   sets={'raw':max(['F','22H',*r26,*r27,*r28,*r29],key=calmar0),'minimax':max(['F',*r30],key=robust0),'forced':max(r30,key=robust0)}
   for category,pick in sets.items():
    for c in cost26:
     def mult(k):return d[c,k]['nav'][h]/d[c,k]['nav'][i]
     tab['walk'].append(dict(method=mode,kind=category,trainFirst=a.dates[l],trainLast=a.dates[i-1],start=a.dates[i],end=a.dates[h],cost=c,key=pick,relative=mult(pick)/mult('F')-1))
def scenes30(d,tabs,c,lead,extra):
 for scene in ['single','half3','stuck']:
  b=scenario30(c,'F',scene)
  for k in (['F','22H',lead]if scene=='stuck'else['F','22H',*r30]):
   x=scenario30(c,k,scene);capital(x,scene);extra[c,k,scene]=x['nav']
   np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
   for name,l,h in [('original',109,1409),('late',split21,1409)]:
    tabs['execution'].append(dict(cost=c,key=k,scenario=scene,scope=name,**point(x,l,h,b)))
 for k in ['F',lead]:
  source=check/(c+'-minute-F.npz')if k=='F'else gate30/(c+'-'+k+'-minutes.npz')
  with np.load(source)as z:
   for n in ('peak_equity','peak_pending','peak_buy_first','peak_tie_first'):
    q=z[n];tabs['safety'].append(dict(cost=c,key=k,stage=n,hits=sum(q>=1),peak=max(q),decision=a.dates[109+int(np.argmax(q))]))
 orig=d[c,'F']
 for k in ['22H',lead]:
  for name,locus,filename in [('84',pair25 if k=='22H'else gate30,'22H-84' if k=='22H'else '30low'),('126',pair25 if k=='22H'else gate30,'22H-126' if k=='22H'else '30high'),('noOil',pair25 if k=='22H'else gate30,'22H-noBNO'if k=='22H'else'30noOil'),('September',leave25 if k=='22H'else gate30,'25X'if k=='22H'else'30withdraw')]:
   b=loadp(check,c,'F-noOil')if name=='noOil'else orig
   x=loadp(locus,c,filename)
   if name=='September':
    stop=a.dates.index('2024-09-03')
    np.testing.assert_array_equal(x['nav'][:stop+1],d[c,k]['nav'][:stop+1])
   if name=='noOil'and k==lead:
    assert all(r['asset']!='BNO' for r in readtab(gate30,c+'-'+filename+'-gate'))
   tabs['refute'].append(dict(cost=c,key=k,scenario=name,**point(x,109 if name=='noOil'else 0,1409,b)))
def actions30(tabs,k,directory,c):
 t=readtab(directory,c+'-'+k+'-gate')
 assert len(t)==1300
 for i,r in enumerate(t):
  assert r['date']==a.dates[i+109]
  if float(r['step'])>float(r['originalStep'])+1.e-9:
   assert float(r['other'])<1.e-8 and float(r['confirmed'])>float(r['originalStep'])
  if float(r['retained'])>1.e-10:
   assert float(r['newDemand'])<=max(0.,float(r['cap'])-float(r['prior']))+1.e-9
 for period,rows_ in [('all',t),('design',t[:split21-109]),('late',t[split21-109:])]:
  tabs['decisions'].append(dict(cost=c,key=k,scope=period,disagree=sum(r['asset']!=r['base']and float(r['after'])>1.e-8 for r in rows_),rebuild=sum(float(r['step'])>float(r['originalStep'])+1.e-9 for r in rows_),mixed=sum(float(r['retained'])>1.e-8 for r in rows_),retained=sum(float(r['retained'])for r in rows_)*S,rotate=sum(int(r['roll'])and r['incumbent']!='CASH'and r['incumbent']!=r['asset']for r in rows_)))
def runaudit30():
 if good26(audit30):return
 for q in [protocol26,d26,d27,d28,d29,d30,gate30,clock26]:assert good26(q)
 lead=read_json(d30/'results.json')['results']['probe']
 freeze26(audit30,'30-audit',cfg26,[d26,d27,d28,d29,d30,gate30,clock26,trial,check,final25,leave25],__file__,dict(lead=lead,walk='Decision at each past fold omits largest winner but never uses a future dated September flag. Design selection at end of 2024 includes September. Fixed winner and fallback both reported.',post='Stage 5 scores computed during design, then frozen. No candidate change. All-seen 2025–26 is time holdout only. Paired incremental log changes, no promotion.'))
 tab=defaultdict(list);d={};extra={}
 for c in cost26:
  t=load_rows(c)
  for k,place in paths26.items():
   x=d[c,k]=loadp(place,c,k);b=d[c,'F']
   np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
   np.testing.assert_allclose(x['nav'],x['cal'][a.eng.days],rtol=1.e-10)
   for ph,(l,h)in dict(a.spans,design=(0,split21),late=(split21,1409),BZ=(1234,1409)).items():
    tab['summary'].append(dict(cost=c,key=k,phase=ph,**point(x,l,h,b)))
   if k not in cfg26 and k not in ('22H','20A','20G','24T','24F'):continue
   if k in cfg26:
    capital(x,'normal');actions30(tab,k,place,c)
    np.testing.assert_array_equal(x['rows'][:109],b['rows'][:109])
   attribute(tab,c,k,x,b);stability(tab,c,k,x,b,t);uncertainty(tab,c,k,x,b)
   dx=np.diff(np.log(x['nav']/b['nav']));inc=S*(x['rows'][:,:3]-b['rows'][:,:3])
   for name,mask in [('design',np.arange(len(t))<split21),('late',np.arange(len(t))>=split21),('sep24',np.array([r['date'][:7]=='2024-09' for r in t])),('silver',np.array([r['case']=='silver'for r in t])),('oil',np.array([r['case']=='oil'for r in t])),('other',np.array([r['case']=='other'for r in t]))]:
    vals=inc[mask].sum(0)
    tab['allocation'].append(dict(cost=c,key=k,group=name,crypto=vals[0],v7=vals[1],third=vals[2],relative=np.expm1(sum(dx[mask]))))
  scenes30(d,tab,c,lead,extra)
  for lhs,rhs in [('26S','26D'),('27C','27F'),('28H','26D'),('28P','26D'),('28C','28H'),('29P','26H'),('30S','22H'),('30V','22H'),('30R','30S'),('30R','30V'),('30R','22H')]:
   x=d[c,lhs];b=d[c,rhs];leg=S*(x['rows'][:,:3]-b['rows'][:,:3]).sum(0)
   tab['paired'].append(dict(cost=c,key=lhs,base=rhs,relative=x['nav'][-1]/b['nav'][-1]-1,crypto=leg[0],v7=leg[1],third=leg[2],deltaTurn=stats(x)['turn']-stats(b)['turn']))
 for k in ['22H',*cfg26]:
  for c in cost26:
   for who in cost26:
    vals=[v for v in tab['blocks']if v['key']==k and v['cost']==who and v['log']>0]
    for n in [1,3]:
     omitted={v['date']for v in sorted(vals,key=lambda r:-r['log'])[:n]}
     gain=sum(v['log']for v in tab['blocks']if v['key']==k and v['cost']==c and v['date']not in omitted)
     tab['cross'].append(dict(cost=c,key=k,selected=who,n=n,relative=np.expm1(gain)))
 refit(d,tab,extra);statistical(d,tab)
 seal26(audit30,tab,probe=lead,independent=False,promotion=False)
if __name__=='__main__':runaudit30()

