"""Only the Python standard library is needed to audit the frozen selector, NAVs and route."""
from pathlib import Path
import hashlib,math,json,csv,statistics,struct,zipfile,datetime
if not __debug__:raise RuntimeError('Assertions required')
root=Path(__file__).resolve().parent
r=root/'data/local/soxs_template'
d=r/'research/z8-ms173-176_20261231'
a=d/'06-panel';cat=r/'backtest_catalog'/d.name
g=d/'01-grid-r1';lock=d/'02-choices';walk=d/'03-outer'
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fp:return list(csv.DictReader(fp))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
def subset(data,**kw):return [v for v in data if all(v[k]==str(w)for k,w in kw.items())]
for file,h in read(root/'manifest.json').items():assert sha(root/file)==h,file
b=read(cat/'MS176.binding.json')
for field,f in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS176.html'),('code',root/'tools/soxs_template'/b['file'])]:assert sha(f)==b[field]
for name,h in b['seals'].items():
 p=d/name
 assert sha(p/'results.json')==h
 res=read(p/'results.json');assert res['protocol_sha256']==sha(p/'protocol.json')
 for file,v in res['artifacts_sha256'].items():assert sha(p/file)==v,file
 for file,v in read(p/'protocol.json')['data_visibility']['code'].items():assert sha(root/'tools/soxs_template'/file)==v,file
 record=read(cat/name/'backtest_record.json')['artifacts_sha256']
 assert record['results']==h and record['protocol']==res['protocol_sha256']
for name,h in b['failures'].items():
 p=d/name;f=p/'failed_run.json'
 assert read(f)['protocol_sha256']==sha(p/'protocol.json')
 if read(f).get('path_redacted'):assert read(f)['original_sha256']==h
 else:assert sha(f)==h
def group(file):
 out={}
 for v in rows(a/file):
  k=v['key'],v['cost'],v['series']
  q=out.setdefault(k,[])
  assert len(q)==int(v['i'])
  q.append((v['day'],float(v['nav'])))
 return out
nav=group('nav.csv');calendar=group('calendar.csv')
assert len(nav)==len(calendar)==60
def dd(x):
 top=worst=0.
 for n in x:
  top=max(top,n);worst=max(worst,1.-n/top)
 return worst
def vol(x):return statistics.stdev(y/v-1. for v,y in zip(x,x[1:]))
metrics=rows(a/'metrics.csv');assert len(metrics)==896
for v in metrics:
 k=v['key'],v['cost'],v['series']
 ref=v['ref'],v['cost'],v['series']
 paths=nav[k];daily=calendar[k]
 assert len(paths)==1410 and len(daily)==2048 and paths[1091][0]=='2025-09-05'
 l,h=[next(i for i,t in enumerate(paths)if t[0]==v[f])for f in ['start','end']]
 i,j=[next(i for i,t in enumerate(daily)if t[0]==v[f])for f in ['start','end']]
 for key,fields in [(k,('cagr','calmar','vol','dd')),(ref,('refCAGR','refCM','baseVol','refDD'))]:
  x=[u[1]for u in nav[key][l:h+1]]
  ann=(x[-1]/x[0])**(365.25/(j-i))-1.
  for field,val in zip(fields,[ann,ann/dd(x),vol(x)*math.sqrt(252),dd([u[1]for u in calendar[key][i:j+1]])]):eq(val,v[field])
 eq((paths[h][1]/paths[l][1])/(nav[ref][h][1]/nav[ref][l][1])-1,v['relative'])
def floats(path,key):
 with zipfile.ZipFile(path)as z:b=z.read(key+'.npy')
 assert b[:8]==b'\x93NUMPY\x01\x00'
 i=10+struct.unpack_from('<H',b,8)[0];assert b'<f8' in b[:i]
 return struct.unpack('<'+str((len(b)-i)//8)+'d',b[i:])
base='157T';costs=['main','stress'];mapping=read(d/'00-plan/protocol.json')['parameters']['detail']
days=[v[0]for v in nav[base,'main','raw']]
stamp=[datetime.date.fromisoformat(v).toordinal()for v in days]
def cm(x,l,h):
 v=x[l:h+1]
 return ((v[-1]/v[0])**(365.25/(stamp[h]-stamp[l]))-1)/dd(v)
data={};risk={}
for f in g.glob('*.npz'):
 c,k,s=f.stem.split('-')
 data[k,c,int(s)]=floats(f,'nav');risk[k,c,int(s)]=floats(f,'stress13')
assert len(data)==86
scales={}
for v in rows(lock/'fit.csv'):
 tag,q,k,c=[v[t] for t in ('tag','fold','key','cost')]
 l,h=[days.index(v[t])for t in ('fitStart','fitEnd')]
 def sd(key,s):return vol(data[key,c,s][l:h+1])
 tar=sd(base,1075)
 pairs=[(abs(sd(k,s)/tar-1),s)for s in ([1075] if k==base else [1075,1065,1055])]
 gap,size=pairs[0] if pairs[0][0]<=.005 else min(pairs)
 eq(v['scale'],size/1000);eq(v['gap'],gap);eq(v['vol'],sd(k,size));eq(v['refVol'],tar)
 assert int(v['matched'])==int(gap<=.005)
 scales[tag,q,k,c]=size
assert len(scales)==1320
inner=rows(lock/'inner.csv')
for v in inner:
 tag,q,k=[v[t] for t in ('tag','fold','key')]
 i,j=[days.index(v[t])for t in ('validStart','validEnd')]
 assert j-i==126 and days.index(v['trainEnd'])+21==i
 vals=[cm(data[k,c,scales[tag,q,k,c]],i,j)for c in costs]
 ref=min(cm(data[base,c,1075],i,j)for c in costs)
 eq(min(vals)-ref,v['delta'])
 eq(sum(sum(x>=1 for x in risk[k,c,scales[tag,q,k,c]][i-109:j-109])for c in costs),v['hit'])
 eq(sum(sum(x>=1 for x in risk[k,c,1075][i-109:j-109])for c in costs),v['hitRaw'])
assert len(inner)==462
rank=rows(lock/'rank.csv');choices=rows(lock/'choices.csv')
for tag in sorted(set(r['tag'] for r in rank)):
 score={r['key']:r for r in subset(rank,tag=tag)}
 def s(k):return float(score[k]['mean'])
 def w(k):return float(score[k]['lowStage'])
 def safety(k):return -int(score[k]['pressurePenalty']),-int(score[k]['invalid'])
 def floor(k):return (*safety(k),w(k),s(k),int(score[k]['components']))
 for k,row in score.items():
  folds=subset(inner,tag=tag,key=k)
  values=[float(r['delta'])for r in folds]
  eq(min(values),w(k));eq(sum(values)/3,s(k))
  n=sorted(s(v)for v in mapping['members'][k])
  h=max(1,len(n)//2);eq(sum(n[:h])/h,row['neighborhood'])
 p=max(mapping['nodes'],key=lambda v:(*safety(v),s(v),w(v)))
 z=max(mapping['blocks'],key=lambda v:(*safety(v),float(score[v]['neighborhood']),s(v)))
 low=max([*mapping['blocks'],'174Mix'],key=floor)
 selected={'point':p,'platform':z,'ensemble':'174Mix','worst':low,'nested':max([p,z,'174Mix',low],key=floor),'mother':'168C'}
 assert {r['method']:r['key']for r in subset(choices,tag=tag)}==selected
print('Verified 86 primitive ledgers, 896 metric pairs, 1320 calibrations, 462 inner validations, 11 selection decisions')
schedule=rows(lock/'schedule.csv')
assert len(schedule)==120
for c in costs:
 seen={}
 for row in rows(walk/('nav-'+c+'.csv')):
  k=row['method'],row['series'],row['scheme']
  L=seen.setdefault(k,[])
  assert int(row['i'])==777+len(L)
  L.append([float(row[z])for z in ['nav','ref','parent']])
 for r in rows(walk/('metrics-'+c+'.csv')):
  m,t,scheme=r['method'],r['series'],r['scheme']
  curve=seen[m,t,scheme]
  assert len(curve)==633
  i,j=days.index(r['start']),days.index(r['end'])
  segment=curve[i-777:j-776]
  results=[]
  for n,field in enumerate(['calmar','refCM','parentCM']):
   v=[z[n]for z in segment]
   multiple=v[-1]/v[0]
   results.append(multiple)
   ann=multiple**(365.25/(stamp[j]-stamp[i]))-1.
   eq(ann/dd(v),r[field])
   if not n:eq(ann,r['cagr'])
  eq(results[0]/results[1]-1.,r['relative'])
  eq(results[0]/results[2]-1.,r['vsParent'])
  if r['phase']!='walk':continue
  pinned=walk/(c+'-'+r['case']+'.npz')
  clock=floats(pinned,'scaleUsed')
  initial=floats(pinned,'nav')
  for aa,bb in zip(initial[:778],data[base,c,1075][:778]):eq(aa,bb)
  for aa,bb in zip(initial[777:],curve):eq(aa,bb[0])
  agenda=subset(schedule,cost=c,scheme=scheme,method=m)
  assert len(agenda)==5
  covered=[]
  for z0 in agenda:
   l,h,i,j=[int(z0[q]) for q in ('l','r','i','j')]
   assert h+21==i and (l==0 if scheme=='expand'else h-l==756)
   assert z0['key']==subset(choices,tag=z0['tag'],method=m)[0]['key']
   k0=z0['key']
   eq(scales[z0['tag'],'refit',k0,c]/1000,z0['scale'])
   for scale in clock[i-109:j-109]:eq(scale,z0['scale']if t=='risk'else 1.075)
   covered.extend(range(i,j))
  assert covered==list(range(777,1409))
  eq(dd(floats(pinned,'cal')[stamp[777]-stamp[0]:]),r['dd'])
 daily=rows(d/'04-stress'/('daily-'+c+'.csv'))
 for q in rows(d/'04-stress'/('union-'+c+'.csv')):
  if q['phase']!='full':continue
  p=subset(daily,key=q['key'],series=q['series'])
  assert len(p)==6*1300
  eq(max(float(v['pressure'])for v in p),q['peak'])
  eq(len({v['day']for v in p if float(v['pressure'])>=1}),q['hits'])
  eq(len({v['day']for v in p if float(v['heavy'])>=1}),q['heavy'])
 test=rows(d/'05-replay'/('test-'+c+'.csv'))
 assert len(subset(test,typ='event',phase='full'))==14
assert int(subset(rows(d/'07-audit/pbo.csv'),scope='union',phase='full',blocks=8)[0]['total'])==699
s=read(d/'state.json');assert not s['orders']and not s['promoted']
print('Verified all 120 fold choices, 24 continuous paths per cost, six margin scenarios, 14 event replays and 699 search paths')
