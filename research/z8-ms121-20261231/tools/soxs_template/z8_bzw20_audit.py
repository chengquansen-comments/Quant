"""BZW17–20. Walk-forward, cash controls and account audit on frozen paths."""
from .z8_bzw20_check_r2 import *
paths20={**dict.fromkeys(['F','JLR96','E'],trial),'11':books,'15':run16,**dict.fromkeys(rmap,p1),**dict.fromkeys(confirm18,p2),**dict.fromkeys(arms19,p3),**dict.fromkeys(simple,p4),'20A':pa,'20G3':p5,'20G7':p5}
def compare_selection(data,tables):
 main=['F',*rmap,*confirm18,*arms19,*simple]
 extended=[*main,'20A','20G3','20G7',*rates]
 for root_,ks in [(books,list(families)),(secondary,['11flat','11short','11long']),(embedded,['A5','H3','H5','H10','H5BZ']),(addon,['P3','P5','P10']),(trial,['E','P','T','M','C','G']),(opt,list('IRLQAHDVXBKZ')),(check,['low','high'])]:
  for x in ks:
   k='prev'+x;extended.append(k)
   for c in costs9:
    with np.load(root_/(c+'-'+x+'.npz'))as z:data[c,k]={'nav':z['nav']}
 for k in rates:
  if k=='15':continue
  for c in costs9:data[c,k]=loadp(run16,c,k)
 for name,names in [('current',main),('combined',extended)]:
  pool=[];seen=set()
  for k in names:
   raw=b''.join(np.rint(navret(data[c,k])*1.e10).astype('i8').tobytes()for c in costs9)
   if raw not in seen:pool.append(k);seen.add(raw)
  mat={c:np.stack([navret(data[c,k])for k in pool],1)for c in costs9}
  for n in (6,8):
   audit0=rb.audit.pbo(mat,n,pool)
   tables['pbo'].append(dict(family=name,blocks=n,entries=len(names),unique=len(pool),pbo=audit0['pbo'],selected=json.dumps(Counter(r['winner']for r in audit0['splits']))))
   for r in audit0['splits']:tables['splits'].append(dict(family=name,n=n,**r))
  for c in costs9:
   for i,k in enumerate(pool):
    result=rb.dsr(mat[c],i,len(names))
    if result:tables['dsr'].append(dict(family=name,key=k,cost=c,**result))
 for style in ('rolling','expanding'):
  for i in range(505,1409,126):
   l=i-505 if style=='rolling'else 0;h=min(1409,i+126)
   def choose(ks):
    return max(ks,key=lambda k:min(a.z.metric(data[c,k],l,i-1)['calmar']for c in costs9))
   for group,ks in [('initial',main[:5]),('conditional',main),('fixed',['20G'])]:
    pick=choose(ks)
    for c in costs9:
     def mul(k):return data[c,k]['nav'][h]/data[c,k]['nav'][i]
     tables['walk'].append(dict(method=style,scope=group,trainStart=a.dates[l],trainEnd=a.dates[i-1],start=a.dates[i],end=a.dates[h],cost=c,key=pick,relative=mul(pick)/mul('F')-1))
def hit(tables):
 for c in costs9:
  timeline=readtab(p0,'timeline');peaks=readtab(p0,'peaks')
  for k in ['D','V','E5','B5']:
   for case in ('all','other'):
    rng=np.random.default_rng(20261230)
    hits=0;ref=np.zeros(4000);events=0
    for p in peaks:
     if p['cost']!=c or int(p['actionable'])!=1 or float(p['giveback'])<=0 or case=='other'and p['case']!='other':continue
     t=[r for r in timeline if r['cost']==c and r['id']==p['id']and float(r['peakSoFar'])>0]
     events+=1
     if not t:continue
     y=np.array([float(r[k])for r in t]);w=np.array([-4<=int(r['offset'])<=0 for r in t])
     if not any(w):continue
     hits+=int(y[w].any());moves=np.array([int(np.roll(y,n)[w].any())for n in range(len(t))])
     ref+=rng.choice(moves,size=len(ref))
    tables['placebo'].append(dict(cost=c,rule=k,scope=case,n=events,hits=hits,expected=ref.mean(),p=(1+sum(ref>=hits))/4001))
def runaudit():
 if ready17(p6):return
 for d in (p0,p1,p2,p3,p4,p5,pa):valid17(d)
 seal17(p6,'20-audit',{k:k for k in paths20},[p0,p1,p2,p3,p4,p5,pa,rob16,review9],__file__,notes='Prior and current local family, ties deduplicated across both costs. Primary 20G. 20A is action ablation only. Time-fold comparison conditional on paths searched on known history; no independent forward claim. Compare 19R vs 19P separately. Cash controls and gross match are attribution. Event shifts rotate within campaign; five closes ending at PnL high. One-sided diagnostic.')
 data={};tabs=defaultdict(list);hit(tabs)
 for c in costs9:
  t=load_rows(c)
  for k,d in paths20.items():
   x=data[c,k]=loadp(d,c,k);b=data[c,'F']
   np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
   np.testing.assert_allclose(x['cal'][a.eng.days],x['nav'],rtol=1.e-10)
   for phase,(l,h)in dict(a.spans,BZ=(1234,1409)).items():
    tabs['main'].append(dict(key=k,cost=c,phase=phase,**point(x,l,h,b)))
   if k in ('F','JLR96','E','11','15'):continue
   capital(x,'normal')
   np.testing.assert_array_equal(x['rows'][:109],b['rows'][:109])
   attribute(tabs,c,k,x,b);stability(tabs,c,k,x,b,t)
   g=readtab(d,c+'-'+k+'-gate');diff=x['rows']-b['rows']
   assert len(g)==1300
   for i,r in enumerate(g):
    assert r['date']==a.dates[i+109] and min(float(r['after']),float(r['before'])-float(r['after']))>=-1.e-9
    if float(r['held'])<=1.e-10:assert float(r['blocked'])<=1.e-10
    if k in ('19P','19H','19R'):assert float(r['after'])+1.e-8>=min(float(r['before']),float(r['seed']))
    if k=='19R'and float(r['released'])>1.e-10:
     assert i>0 and float(r['released'])<=float(g[i-1]['blocked'])+1.e-9
   tabs['action'].append(dict(cost=c,key=k,active=sum(float(r['blocked'])>1.e-8 for r in g),reduced=sum(float(r['after'])+1.e-8<min(float(r['held']),float(r['before']))for r in g),releases=sum(float(r['released'])>1.e-8 for r in g),released=sum(float(r['released'])for r in g)*S,reserve=x['rows'][:,7].mean(),thirdGross=x['rows'][:,6].mean()))
   for focus in ('silver','oil','other',*assets):
    sel=np.array([v['case']==focus or v['asset']==focus for v in t])
    z=diff[sel,:3].sum(0)*S
    tabs['cases'].append(dict(key=k,cost=c,scope=focus,crypto=z[0],v7=z[1],third=z[2],relative=np.expm1(np.diff(np.log(x['nav']/b['nav']))[sel].sum())))
   for segment,left,right in [('SLV_rise','2025-12-08','2026-01-15'),('SLV_fall','2026-01-29','2026-02-05'),('SLV_march','2026-03-04','2026-03-17'),('BZ_summer','2026-05-29','2026-08-11'),('BNO_early','2022-01-03','2022-03-29')]:
    l=a.dates.index(left);h=a.dates.index(right)
    tabs['focal'].append(dict(cost=c,key=k,window=segment,date=left,end=right,baseline=sum(b['rows'][l:h,2])*S,third=sum(x['rows'][l:h,2])*S,core=diff[l:h,:2].sum()*S,net=diff[l:h,:3].sum()*S))
  for k0,k1 in [('19R','19P'),('19P','18S'),('20G','19P'),('20A','20G'),('20G','18S'),('19A','18S')]:
   x=data[c,k0];b=data[c,k1];delta=(x['rows']-b['rows']).sum(0)*S
   tabs['ablation'].append(dict(cost=c,arm=k0,base=k1,relative=x['nav'][-1]/b['nav'][-1]-1,cagr=stats(x)['cagr']-stats(b)['cagr'],crypto=delta[0],v7=delta[1],third=delta[2],reserve=(x['rows'][:,7]-b['rows'][:,7]).mean(),turn=stats(x)['turn']-stats(b)['turn']))
  for scene in ('single','stuck','half3'):
   orig=loadp(check,c,'F-'+scene)
   for key in ['F','20G']+(['18S','19A','20A']if scene=='single'else []):
    x=orig if key=='F'else loadp(pa if key in ('19A','20A')else p5,c,key+'-'+scene)
    capital(x,scene);d=x['third']-x['book'][:,4]/S
    tabs['execution'].append(dict(cost=c,key=key,case=scene,above=sum(d>1.e-9),maxExcess=max(d),**point(x,109,1409,orig)))
  for k in ('F','20G'):
   mm=np.load(check/(c+'-minute-F.npz')if k=='F'else p5/(c+'-20G-minutes.npz'))
   for tag in ('peak_equity','peak_pending','peak_buy_first','peak_tie_first'):
    v=mm[tag];tabs['pressure'].append(dict(cost=c,key=k,stage=tag,peak=max(v),breach=sum(v>=1),date=a.dates[109+int(np.argmax(v))]))
 compare_selection(data,tabs)
 finish17(p6,tabs,forwardIndependent=False)
if __name__=='__main__':runaudit()

