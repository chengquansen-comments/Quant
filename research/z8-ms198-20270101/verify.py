"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r=base/'data/local/soxs_template'
d=r/'research/z8-ms198_20270101';cat=r/'backtest_catalog'/d.name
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
binding=read(cat/'MS198.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS198.html'),('code',src/binding['file']),('display',src/'z8_mtw_view.py')]:assert sha(path)==binding[k],k
for folder,h in binding['seals'].items():
 path=d/folder
 assert sha(path/'results.json')==h
 q=read(path/'results.json')
 assert sha(path/'protocol.json')==q['protocol_sha256']
 for k,v in q['artifacts_sha256'].items():assert sha(path/k)==v,k
 for k,v in read(path/'protocol.json')['data_visibility']['code'].items():assert sha(src/k)==v,k
 assert read(cat/folder/'backtest_record.json')['artifacts_sha256']==dict(protocol=q['protocol_sha256'],results=h)
def dd(v):
 p=m=0.
 for q in v:p=max(p,q);m=max(m,1.-q/p)
 return m
from itertools import permutations
port=read(d/'state.json')['ids']
assert len(port)==22
for c in ('main','stress'):
 def book(k):return d/'01-ledgers'/(c+'-'+k+'-normal.npz')
 metrics=rows(d/'02-review'/(c+'-metrics.csv'))
 ref=book('K1111');n0=arr(ref,'nav');request=arr(ref,'request')
 pots={}
 for k in port:
  f=book(k)
  n=arr(f,'nav')
  assert n[:1092]==n0[:1092] and len(n)==1410
  cal=arr(f,'cal')
  req=arr(f,'request')
  assert req[:4*1091]==request[:4*1091]
  for i in range(1091,1409):
   q=req[i*4:i*4+4];a=request[i*4:i*4+4]
   for u,v in zip(a,q):assert u>0 or v==0
   if k.startswith('ex') or k=='even':
    eq(q[0],a[0]);eq(sum(q),sum(a))
   if k.startswith('K'):
    for j0,keep in enumerate(k[1:]):eq(q[j0],a[j0]*int(keep))
  m=next(t for t in metrics if t['key']==k and t['phase']=='post')
  ds=(datetime.date.fromisoformat(m['end'])-datetime.date.fromisoformat(m['first'])).days
  v=n[-1]/n[1091];pots[k]=math.log(v)
  eq(v,m['multiple']);eq(v*n0[1091]/n0[-1]-1.,m['relative']);eq(dd(cal[-ds-1:]),m['dd'])
  eq((v**(365.25/ds)-1)/dd(n[1091:]),m['calmar'])
  eq(max(arr(f,'pressure13')[982:]),m['p13'])
 def code(g):return 'K'+''.join('1' if i in g else '0' for i in range(4))
 co=[0.]*4
 for perm in permutations(range(4)):
  group=[]
  for j in perm:
   co[j]+=(pots[code(group+[j])]-pots[code(group)])/24.
   group.append(j)
 for v,name in zip(co,('BTC','ETH','SOL','HYPE')):
  row=next(x for x in rows(d/'02-review'/(c+'-attribution.csv'))if x['phase']=='post'and x['asset']==name)
  eq(v,row['logPart'])
 eq(sum(co),pots['K1111']-pots['K0000'])
print('Verified all 44 paths, prefix, weights, stress and 24 permutations per cost')
