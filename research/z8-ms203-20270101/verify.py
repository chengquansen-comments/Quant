"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r0=r=base/'data/local/soxs_template'
d=r/'research/z8-ms203-206_20270101';cat=r/'backtest_catalog'/d.name
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
 with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-9),(x,y)
def arr(f,k):
 with zipfile.ZipFile(f)as z:b=z.read(k+'.npy')
 assert b[:8]==b'\x93NUMPY\x01\x00'
 i=10+struct.unpack_from('<H',b,8)[0];assert b'<f8'in b[:i]
 return struct.unpack('<'+str((len(b)-i)//8)+'d',b[i:])
for k,v in read(base/'manifest.json').items():assert sha(base/k)==v,k
binding=read(cat/'MS206.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS206.html'),('code',src/binding['file']),('display',src/'z8_mty_view.py')]:assert sha(path)==binding[k],k
for folder,h in list(binding['seals'].items())+[('12-rare',sha(d/'12-rare/results.json'))]:
 path=d/folder
 assert sha(path/'results.json')==h
 q=read(path/'results.json')
 assert sha(path/'protocol.json')==q['protocol_sha256']
 for k,v in q['artifacts_sha256'].items():assert sha(path/k)==v,k
 for k,v in read(path/'protocol.json')['data_visibility']['code'].items():assert sha(src/k)==v,k
 assert read(cat/folder/'backtest_record.json')['artifacts_sha256']==dict(protocol=q['protocol_sha256'],results=h)
assert not read(d/'state.json')['promoted']
def dd(v):
 t=q=0
 for y in v:
  t=max(t,y);q=max(q,1.-y/t)
 return q
def vol(v):return statistics.stdev(y/x-1. for x,y in zip(v,v[1:]))*math.sqrt(252)
def load(name):
 z=defaultdict(list)
 for row in rows(d/'08-metrics'/(name+'.csv')):
  k=row['key'],row['cost'],row['mode'];z[k].append(float(row['nav']))
 return z
nav=load('nav');cal=load('calendar')
dates=[row['day']for row in rows(d/'08-metrics/nav.csv')if row['cost']=='main'and row['key']=='185EM' and row['mode']=='raw']
assert [dates[i] for i in [0,109,922,1091,1409]]==['2021-05-03','2021-10-06','2024-12-31','2025-09-05','2026-12-10']
day=lambda s:(datetime.date.fromisoformat(s)-datetime.date(2021,5,3)).days
assert len(nav)==len(cal)==48
stats=rows(d/'08-metrics/metrics.csv')
for v in stats:
 l,h=dates.index(v['first']),dates.index(v['end']);i,j=day(dates[l]),day(dates[h])
 for k,f in [('key',('cagr','dd','calmar','vol')),('ref',('refYear','refDD','refCM','refVol'))]:
  t=v[k],v['cost'],v['mode'];x=nav[t][l:h+1];q=cal[t][i:j+1]
  aa=(x[-1]/x[0])**(365.25/(j-i))-1
  for field,val in zip(f,[aa,dd(q),aa/dd(x),vol(x)]):eq(v[field],val)
 c=v['cost'];x=nav[v['key'],c,v['mode']];q=nav[v['ref'],c,v['mode']]
 eq(x[h]/x[l]*q[l]/q[h]-1,v['relative'])
reg=read(d/'state.json');best=reg['winner'];assert best in reg['registry']
fit=rows(d/'05-match/fit.csv')
assert len(fit)==24
for v in fit:
 k,c=v['key'],v['cost']
 p=nav[k,c,'risk'][109:923];q=nav['185EM',c,'risk'][109:923];w=nav['D06',c,'risk'][109:923]
 eq(vol(p)/vol(q)-1,v['gap']);eq(vol(p)/vol(w)-1,v['motherGap'])
 for mode in ['risk','raw']:
  x=nav[k,c,mode][109:923]
  eq(((x[-1]/x[0])**(365.25/(day(dates[922])-day(dates[109])))-1)/dd(x),v[mode+'_cm'])
for cost in ['main','stress']:
 for k in ['203X','203R','204P','204F','205N','205G','206L','206C']:
  folder={'203':'01-pair','204':'02-receiver','205':'03-natural','206':'04-lean'}[k[:3]]
  path=d/folder/(cost+'-'+k+'-normal.npz')
  x=arr(path,'nav')
  for i,t in enumerate(x):eq(t,nav[k,cost,'raw'][i])
  sigma=arr(d/'00-input'/(cost+'.npz'),'cov')
  for mode in ['raw','risk']:
   g=d/'05-match'/(cost+'-'+k+'-normal.npz')
   data=arr(g if mode=='risk' and g.exists() else path,'allocationX')
   assert len(data)==1300*16*3
   for i in range(1300):
    f=[data[i*48+16*j:i*48+16*j+16]for j in range(3)]
    before=[j[0]for j in f];after=[j[1]for j in f]
    q=lambda w:sum(sigma[9*i+3*j+l]*w[j]*w[l]for j in range(3)for l in range(3))
    assert abs(sum(after)-sum(before))<=1.e-12 and q(after)<=q(before)+1.e-12
    assert sum(j[8]for j in f)<=sum(j[6]for j in f)+1.e-10
    for j in f:
     assert (j[0]>0)==(j[1]>0)
     assert j[6]<=max(0.,j[0]-j[10]-j[12])+1.e-10
     assert j[0]-j[1]<=j[6]+1.e-11
     eq(max(j[1]-j[0],0),j[8])
     if k in ('204F','205N'):assert j[6]<=j[13]+1.e-10
     if k in ('204F','205N','204P','205G'):assert .52*j[8]<=max(0,j[11])+1.e-10
    prev=prior if i else [0.,0.,0.]
    for r,j in enumerate(f):
     if k in ('205G','206L','206C'):assert j[0]-j[1]<=max(0.,j[0]-prev[r])+1.e-11
     if k=='205N':
      assert j[1]-j[0]<=max(0.,j[0]-prev[r])+1.e-11
      assert j[0]-j[1]<=max(0.,prev[r]-j[0])+1.e-11
    prior=before
 for k in ['185EM','D06','R010','Equal',best]:
  seq=defaultdict(list)
  for sc in read(d/'00-plan/protocol.json')['parameters']['scenarios']:
   for v in rows(d/'06-risk'/(cost+'-'+sc+'-'+k+'.csv')):
    seq[v['mode'],sc].append((float(v['peak']),float(v['heavy']),v['day']))
  for v in rows(d/'06-risk/union.csv'):
   if v['cost']!=cost or v['key']!=k:continue
   start,end,_=read(d/'00-plan/protocol.json')['windows'][v['phase']]
   rr=[item for sc in read(d/'00-plan/protocol.json')['parameters']['scenarios'][:int(v['n'])]for item in seq[v['mode'],sc]if start<=item[2]<end]
   eq(max(w[0]for w in rr),v['peak'])
   for i,m in enumerate(['hits','heavy']):eq(len(set(w[2]for w in rr if w[i]>=1)),v[m])
 rr=rows(d/'07-tests/replay.csv')
 for ref in ['D06','185EM']:
  assert len([v for v in rr if v['cost']==cost and v['phase']=='actual'and v['ref']==ref and v['case'].startswith('E')and v['case'].endswith('-'+ref)])==14
assert all(int(r['records'])==1340 for r in rows(d/'09-audit/pbo.csv')if r['scope']=='union')
floor=rows(d/'08-metrics/hype.csv')
assert len(floor)==44
for q in floor:
 z=next(r for r in stats if r['key']==q['key'] and r['ref']=='185EM' and r['phase']=='post' and r['mode']==q['mode'] and r['cost']==q['cost'])
 good=float(z['relative'])>=0 and float(z['excessCM'])>=0 and float(z['dd'])<=float(z['refDD'])
 assert good==(q['status']=='通过')
newKeys=['203X','203R','204P','204F','205N','205G','206L','206C']
assert reg['hype_pass']==[k for k in newKeys if all(r['status']=='通过' for r in floor if r['key']==k)]
old=rows(r0/'research/z8-ms199-202_20270101/08-metrics/metrics.csv')
for t in rows(d/'11-flow/pairs.csv'):
 for side,arr0,col in [('current',stats,'key'),('prior',old,'previous')]:
  v=next(q for q in arr0 if q['mode']=='raw' and q['ref']=='185EM' and q['cost']==t['cost'] and q['phase']==t['phase'] and q['key']==t[col])
  eq(t[side],v['relative'])
 eq(t['change'],(1+float(t['current']))/(1+float(t['prior']))-1)
import io,statistics
def risk_share_rows():
    out=io.StringIO(newline='')
    wr=csv.writer(out,lineterminator='\n')
    wr.writerow(['cost','key','phase','n','before','after','meanBefore','meanAfter','q95Before','q95After','sameOrLower'])
    for c in ('main','stress'):
        s=arr(d/'00-input'/(c+'.npz'),'cov')
        for k in ['203X','203R','204P','204F','205N','205G','206L','206C']:
            folder={'203':'01-pair','204':'02-receiver','205':'03-natural','206':'04-lean'}[k[:3]]
            changes=arr(d/folder/(c+'-'+k+'-normal.npz'),'allocationX')
            for label,start,stop,required in [('dual',0,982,2),('post',982,1300,3)]:
                initial=[];approved=[]
                for i in range(start,stop):
                    row=changes[48*i:48*(i+1)]
                    if sum(x>1.e-10 for x in row[0::16])!=required:continue
                    for w,store in [(row[0::16],initial),(row[1::16],approved)]:
                        loss=[w[j]*sum(w[h]*s[i*9+j*3+h]for h in range(3)) for j in range(3)]
                        store.append(max(loss)/sum(loss))
                q95=lambda y:statistics.quantiles(y,n=100,method='inclusive')[94]
                wr.writerow([c,k,label,len(initial),statistics.median(initial),statistics.median(approved),statistics.mean(initial),statistics.mean(approved),q95(initial),q95(approved),sum(a<=b+1.e-10 for a,b in zip(approved,initial))])
    return out.getvalue()
assert risk_share_rows().encode()==(base/'concentration.csv').read_bytes()
rare=d/'12-rare'
for t in rows(rare/'withdraw.csv'):
 c=t['cost'];k=t['case'];u='raw' if k=='rawOff' else 'risk'
 v=arr(rare/(c+'-'+k+'-normal.npz'),'nav');before=nav['185EM',c,u]
 left,right,_=read(d/'00-plan/protocol.json')['windows'][t['phase']]
 l,h=dates.index(left),dates.index(right)
 eq(v[h]/v[l]*before[l]/before[h]-1,t['relative'])
 if k.endswith('Off'):
  f=arr(rare/(c+'-'+k+'-normal.npz'),'allocationX')
  for i in range(dates.index(t['first'])-109,dates.index(t['end'])-109):
   for j in range(3):eq(f[48*i+j*16],f[48*i+j*16+1])
assert len(rows(rare/'withdraw.csv'))==24
print('Verified',1+len(binding['seals']),'sealed stages',len(stats),'metrics',len(nav),'NAV paths, 44 HYPE gates, 41600 risk periods and 8 stresses')
