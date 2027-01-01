"""Replay-free, read-only consistency check using NumPy."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r0=r=base/'data/local/soxs_template'
d=r/'research/z8-ms261-265-elements_20270101';cat=r/'backtest_catalog'/d.name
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
binding=read(cat/'MS265.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS265.html'),('code',src/binding['file']),('display',src/'z8_mun_view.py')]:assert sha(path)==binding[k],k
for folder,h in binding['seals'].items():
 path=d/folder
 assert sha(path/'results.json')==h
 q=read(path/'results.json')
 assert sha(path/'protocol.json')==q['protocol_sha256']
 for k,v in q['artifacts_sha256'].items():assert sha(path/k)==v,k
 for k,v in read(path/'protocol.json')['data_visibility']['code'].items():assert sha(src/k)==v,k
 assert read(cat/folder/'backtest_record.json')['artifacts_sha256']==dict(protocol=q['protocol_sha256'],results=h)
assert not read(d/'state.json')['promoted']

import numpy as np
import sys
sys.path.insert(0,str(src))
import z8_mun_math as lab
assert lab.validate()==648
for row in rows(d/'00b-check/proof.csv'):
 eq(row['minutes'],2723100);eq(row['orderError'],0.);eq(row['navError'],0.)
a=d/'03-ceiling'
days=np.array([v['day']for v in rows(a/'nav.csv')if v['key']=='base'and v['ref']=='185EM'and v['mode']=='raw'and v['cost']=='main'])
assert len(days)==1410 and list(days[[0,109,922,1091,1409]])==['2021-05-03','2021-10-06','2024-12-31','2025-09-05','2026-12-10']
times=(days.astype('datetime64[D]')-np.datetime64(days[0])).astype(int)
idx=read(d/'00-plan/protocol.json')['windows']
def where(v):
 l,h,n=idx[v['phase']];i,j=list(days).index(l),list(days).index(h)
 assert j-i==n
 return i,j
def pos(k):return tuple(k[n]for n in ['ref','cost','mode'])
def dd(z):return np.max(1-z/np.maximum.accumulate(z))
db=defaultdict(dict)
for base0 in ['185EM','254C']:
 for c in ['main','stress']:
  for mode in ['raw','risk']:
   pp=db[base0,c,mode]
   for k in ['base',*[u+t for u in ['261W','262M','263F','264E','265K']for t in '12']]:
    f=d/('01b-probes'if mode=='raw'else'02-risk')/(c+'-'+base0+'-'+k+'.npz')
    with np.load(f,allow_pickle=False) as z:
     pp[k]=x={u:z[u]for u in ['nav','cal','order']}
     np.testing.assert_allclose(x['nav'],x['cal'][times],rtol=1e-8)
     np.testing.assert_allclose(z['rows'][:,:3].sum(1),np.diff(x['nav'])/x['nav'][:-1],atol=1e-9)
     if k!='base':
      if k.startswith('261'):assert not np.any(z['act'][:,5])
      else:assert not np.any(z['quoted'][:,1])
      assert np.all(abs(z['act'][:,5])<=z['act'][:,4]+1e-9)
for v in rows(d/'02-risk/summary.csv'):
 b=v['ref'];c=v['cost']
 r=lambda b,m,k:db[b,c,m][k]['nav'][109:923]
 vol=lambda v:(np.diff(v)/v[:-1]).std(ddof=1)
 eq(vol(r(b,'risk',v['key']))/vol(r('185EM','raw','base'))-1.,v['gap'])
for v in rows(a/'basic.csv'):
 table=db[pos(v)];x=table[v['key']];l,h=where(v);u=x['nav'][l:h+1];q=x['cal'][times[l]:times[h]+1]
 rate=(u[-1]/u[0])**(365.25/(times[h]-times[l]))-1
 eq(rate,v['cagr']);eq(dd(q),v['dd']);eq(rate/dd(u),v['calmar'])
 eq(-np.sort(np.diff(u)/u[:-1])[:int(np.ceil((h-l)*.05))].mean(),v['es'])
for v in rows(a/'frontier.csv'):
 table=db[pos(v)];l,h=where(v);tag=v['element']
 x=[table[k]for k in ['base',tag+'1',tag+'2']]
 spans=[(i,min(i+63,h))for i in range(l,h,63)]
 cv=np.stack([z['cal']for z in x]);p=cv[0,times[l]:times[h]+1]
 yrs=(times[h]-times[l])/365.25
 data=[cv[:,times[i]:times[j]+1]for i,j in spans]
 best,limit=lab.envelope(data)
 q=(p[-1]/p[0])**(1./yrs)
 eq(v['protectedAnn'],np.exp(best(dd(p))/yrs)-q)
 eq(v['floorDD'],dd(p)-limit(np.log(p[-1]/p[0])))
 eq(v['rmsRoom'],float(v['baseRMS'])-lab.min_rms(data))
 eq(v['bestAnn'],np.prod([max(z[:,-1]/z[:,0])for z in data])**(1./yrs)-q)
 losses=[1.-cv[:,times[i+1:j+1]]/cv[:,times[i:j]]for i,j in spans]
 eq(v['tailRoom'],float(v['baseES'])-lab.best_es(losses,int(np.ceil(.05*(h-l)))))
 orders=np.stack([z['order'][:,1:,:2].sum(1) for z in x])
 eq(v['exitRoom'],lab.best_ratio(np.stack([orders[:,i-109:j-109].sum(1)for i,j in spans]))-float(v['baseExit']))
print('verified',len(binding['seals']),'stages',sum(len(x)for x in db.values()),'paths',len(rows(a/'basic.csv')),'metrics',len(rows(a/'frontier.csv')),'bounds')
