"""MS180–183 read-only audit using only Python's standard library."""
from pathlib import Path
import hashlib, math, json, statistics, csv, zipfile, struct
if not __debug__:raise ValueError('请启用断言')
root=Path(__file__).resolve().parent
r=root/'data/local/soxs_template'
d=r/'research/z8-ms180-183_20261231'
a=d/'07-metrics';cat=r/'backtest_catalog'/d.name
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fp:return list(csv.DictReader(fp))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
def floats(path,key):
 with zipfile.ZipFile(path)as z:b=z.read(key+'.npy')
 assert b[:8]==b'\x93NUMPY\x01\x00'
 i=10+struct.unpack_from('<H',b,8)[0];assert b'<f8' in b[:i]
 return struct.unpack('<'+str((len(b)-i)//8)+'d',b[i:])
for file,h in read(root/'manifest.json').items():assert sha(root/file)==h,file
b=read(cat/'MS183.binding.json')
for field,f in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS183.html'),('code',root/'tools/soxs_template'/b['file'])]:assert sha(f)==b[field]
for name,h in b['seals'].items():
 p=d/name
 assert sha(p/'results.json')==h
 res=read(p/'results.json');assert res['protocol_sha256']==sha(p/'protocol.json')
 for file,v in res['artifacts_sha256'].items():assert sha(p/file)==v,file
 for file,v in read(p/'protocol.json')['data_visibility']['code'].items():assert sha(root/'tools/soxs_template'/file)==v,file
 record=read(cat/name/'backtest_record.json')['artifacts_sha256']
 assert record['results']==h and record['protocol']==res['protocol_sha256']
def group(file):
 out={}
 for v in rows(a/file):
  k=v['key'],v['cost'],v['series']
  q=out.setdefault(k,[])
  assert len(q)==int(v['i'])
  q.append((v['day'],float(v['nav'])))
 return out
nav=group('nav.csv');calendar=group('calendar.csv')
rungs=[p for p in d.glob('*-rung-*')]
grids=rungs+[d/'04-lean']
choices={row['key']:p for p in grids for row in rows(p/'fit-main.csv')}
cnt=len(rungs)+3; assert len(choices)==cnt
assert set(nav)==set(calendar)
assert all((k,c,m)in nav for k in choices for c in ('main','stress')for m in ('raw','risk'))
def dd(x):
 top=worst=0.
 for n in x:
  top=max(top,n);worst=max(worst,1.-n/top)
 return worst
def vol(x):return statistics.stdev(y/v-1. for v,y in zip(x,x[1:]))*math.sqrt(252.)
metrics=rows(a/'metrics.csv');assert len(metrics)==len(set((q['key'],q['ref'],q['series'],q['phase'],q['cost'])for q in metrics))
for v in metrics:
 k=v['key'],v['cost'],v['series']
 ref=v['ref'],v['cost'],v['series']
 paths=nav[k];daily=calendar[k]
 assert len(paths)==1410 and len(daily)==2048 and paths[1091][0]=='2025-09-05'
 l,h=[next(i for i,t in enumerate(paths)if t[0]==v[f])for f in ['start','end']]
 i,j=[next(i for i,t in enumerate(daily)if t[0]==v[f])for f in ['start','end']]
 for g,fields in [(k,('cagr','calmar','vol','dd')),(ref,('refCAGR','refCM','baseVol','refDD'))]:
  x=[u[1]for u in nav[g][l:h+1]]
  ann=(x[-1]/x[0])**(365.25/(j-i))-1.
  for field,val in zip(fields,[ann,ann/dd(x),vol(x),dd([u[1]for u in calendar[g][i:j+1]])]):eq(val,v[field])
 eq((paths[h][1]/paths[l][1])/(nav[ref][h][1]/nav[ref][l][1])-1,v['relative'])
 if v['phase']=='design'and v['series']=='risk'and v['ref'].startswith('ref-')and v['key']in choices:
  flag=next(t for t in rows(choices[v['key']]/('fit-'+v['cost']+'.csv')) if t['key']==v['key'])
  x,y=float(v['vol']),float(v['baseVol'])
  gap=abs((y/x if flag['high']=='157T'else x/y)-1.)
  eq(flag['gap'],gap);assert int(flag['matched'])==(gap<=.005)
s=read(d/'state.json')
assert len(s['rounds'])==4 and not s['promoted']and not s['orders']
for folder in ['01-discount','02-reduce','03-exit','04-lean']:
 z=d/folder
 q=rows(z/'frontier.csv')
 if folder!='04-lean':
  assert len(q)>2 and [round(float(v['cap'])*100)for v in q]==list(range(25,25+5*len(q),5))
  for f in ['risk','raw','riskFull','rawFull']:
   assert max(float(v[f])for v in q[-2:])<=max(float(v[f])for v in q[:-2])+1.e-10
 for v in q:
  k=v['key']
  for t in ('raw','risk'):
   for stop,f in [(922,t),(1409,t+'Full')]:
    cm=[]
    for c in ('main','stress'):
     x=[j[1]for j in nav[k,c,t][:stop+1]]
     dt=[j[0]for j in calendar[k,c,t]].index(nav[k,c,t][stop][0])
     cm.append(((x[-1]/x[0])**(365.25/dt)-1.)/dd(x))
     eq(cm[-1],v[f+'_'+c])
    eq(min(cm),v[f])
   if k not in choices:continue
   for c in ('main','stress'):
    fr=next(r for r in rows(choices[k]/('fit-'+c+'.csv'))if r['key']==k)
    suffix='matched' if t=='risk'and float(fr['scale'])!=float(v['scale'])else 'raw'
    x=floats(choices[k]/(c+'-'+k+'-'+suffix+'.npz'),'nav')
    assert len(x)==1410
    for j,(_,r)in zip(x,nav[k,c,t]):eq(j,r)
for c in ('main','stress'):
 sc=rows(d/'05-stress'/('scenes-'+c+'.csv'));assert len(sc)==8*6*4
 days=rows(d/'05-stress'/('daily-'+c+'.csv'));assert len(days)==8*6*1300
 for row in sc:
  if row['phase']!='full':continue
  x=[float(v['pressure'])for v in days if v['series']==row['series']and v['key']==row['key']and v['case']==row['case']]
  eq(max(x),row['pressure']);eq(sum(j>=1 for j in x),row['hits'])
 assert len([v for v in rows(d/'06-replay'/('test-'+c+'.csv'))if v['typ']=='event'and v['phase']=='full'])==14
p=next(v for v in rows(d/'08-audit/pbo.csv')if v['scope']=='union' and v['phase']=='full' and v['blocks']=='8')
assert int(p['total'])==709+cnt
print('Verified',len(b['seals']),'sealed stages,',len(nav),'NAV series,',len(metrics),'comparisons, 3 ceilings, 8 stress scenarios, 14 withdrawals,',p['total'],'trials')
import io
def clip_rows():
 out=io.StringIO(newline='')
 w=csv.writer(out,lineterminator='\n')
 w.writerow(['key','cost','basis','cap','sessionStart','sessionEnd','previousCryptoApproval','cryptoRequest','cryptoApproval','semiApproval','priorThird','targetThird','approvedThirdReserve','heldPeak','withPendingPeak','sameMinuteFirstPeak','allBuysFirstPeak','everAllBuysFirstAbove','allDaysAllBuysFirstPeak','buyFirstDate'])
 for k,path in sorted(choices.items()):
  cfg=read(path/'protocol.json')['parameters']['detail']
  cap=cfg['config']['cap']if 'config'in cfg else cfg['spec'][k]['cap']
  for c in ('main','stress'):
   f=next(v for v in rows(path/('fit-'+c+'.csv'))if v['key']==k)
   for m in ('raw','risk'):
    mode='matched'if m=='risk'and float(f['scale'])!=1.075 else 'raw'
    t=path/(c+'-'+k+'-'+mode+'.npz')
    u=path/(t.stem+'-minutes.npz')
    j=[v[0]for v in nav[k,c,m]].index('2023-10-31')
    i=j-109
    apps=floats(t,'approval')
    x=[floats(u,'peak_'+z)for z in ('equity','pending','tie_first','buy_first')]
    b=x[-1];idx=b.index(max(b))
    prior=floats(t,'prior')[i];target=floats(t,'third')[i];occupied=floats(t,'decision')[i*24+22]
    assert occupied+1.e-9>=max(prior,target)
    w.writerow([k,c,m,cap,nav[k,c,m][j][0],nav[k,c,m][j+1][0],apps[(i-1)*45+11],floats(t,'recordQ')[23*i+1],apps[i*45+11],apps[i*45+12],prior,target,occupied,*[v[i]for v in x],sum(y>=1. for y in b),max(b),nav[k,c,m][109+idx][0]])
 return out.getvalue()
for c in ['main','stress']:
 for suffix in ['raw','matched','raw-minutes','matched-minutes']:
  def members(k):
   f=choices[k]/(c+'-'+k+'-'+suffix+'.npz')
   if not f.exists():return {}
   with zipfile.ZipFile(f)as a:return {n:hashlib.sha256(a.read(n)).hexdigest()for n in a.namelist()}
  assert members('183X')==members('182X-30')

assert clip_rows().encode()==(root/'boundary.csv').read_bytes()
print('boundary, duplicate path OK')
q=d/'09b-neighbor'
info=read(q/'protocol.json')['parameters']['detail']
assert sha(root/'tools/soxs_template'/info['file'])==info['code']
assert sha(d/'09-neighbor/failed_run.json')==info['previous']
assert info['priorTest']==sha(d/'06-replay/protocol.json')
assert sha(q/'results.json')==read(cat/q.name/'backtest_record.json')['artifacts_sha256']['results']
assert read(q/'results.json')['protocol_sha256']==sha(q/'protocol.json')
for rel,h in read(q/'results.json')['artifacts_sha256'].items():assert sha(q/rel)==h
for c in ['main','stress']:
 extra=rows(q/('boundary-'+c+'.csv'))
 assert len(extra)==4
 for row in extra:
  stem=c+'-'+row['key']+'-'+row['case']
  n=floats(q/(stem+'.npz'),'nav')
  eq((n[-1]**(365.25/2047)-1.)/dd(n),row['calmar'])
  if row['case']=='normal':assert n==floats(d/'06-replay'/(c+'-'+row['key']+'.npz'),'nav')
  eq(floats(q/(stem+'-minutes.npz'),'peak_buy_first')[520],row['overlap'])
print('Adjacent cap checks OK')
