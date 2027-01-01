"""MS215-R1. Read-only reconciliation of frozen simulation data, no strategy selection."""
from pathlib import Path
import json,csv,hashlib,datetime,math
import numpy as np
R=Path(__file__).resolve().parent
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rd=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
def pick(p,n,**kw):return [r for r in rd(p/(n+'.csv')) if all(r[j]==str(v)for j,v in kw.items())]
A=R/'z8-ms211-214_20270101'
ZZ=R/'z8-ms207-210_20270101';old=R/'z8-ms188-189_20270101'
Z=R/'z8-ms215-200_20270101'
s6=Z/'06-walk';s2=Z/'02-robust'
V=R/'z8-ms194-197_20270101'
X=R/'z8-ms199-202_20270101'

K=['185EM','D06','R010','195WF','210L','210S','212O']
paths={k:loc for k,loc in zip(K,[old/'01b-raw',old/'01b-raw',old/'01b-raw',V/'02-fire',ZZ/'04-lean',ZZ/'04-lean',A/'02-queue'])}
families=dict(zip(K,[A,ZZ,ZZ,V,ZZ,ZZ,A]))
def path(k,c,u):
 if k=='195WF':return s6/(f'{c}-{k}-{u}.npz')
 return (paths[k] if u=='raw' else families[k]/'05-match')/(c+'-'+k+'-normal.npz')
def fit(k,c):
 if k=='195WF':return pick(s6,'metrics',cost=c,key=k,mode='risk',phase='actual')[0]
 return pick(families[k]/'05-match','fit',cost=c,key=k)[0]

for file,hash0 in read(R/'provenance.json').items():
 f=R/file;q=read(f.parent/'results.json')
 assert sha(f.parent/'protocol.json')==q['protocol_sha256']
 assert hash0==q['artifacts_sha256'][f.name]
 if f.exists():assert sha(f)==hash0
 else:assert f.name in ['main-195WF-normal.npz','stress-195WF-normal.npz']and f.parent.name=='02-fire'
for d in [V,X,ZZ,A]:
 for c in ['main','stress']:
  low=min(pick(d/'05-match','fit',cost=c),key=lambda r:float(r['raw_vol']))
  assert low['key']==('R010'if d==V else 'Equal') and np.isclose(float(low['raw_vol']),float(low['goal']))
def src(k,c,u):
 if u=='legacy':
  return V/'05-match'/(c+'-'+k+'-normal.npz')if k in ('195WF','185EM') else path(k,c,'raw')
 return path(k,c,u)
names={k:'MS'+k for k in K};names.update(D06='MS188D',R010='MS189R')
def dd(z):return np.max(1.-z/np.maximum.accumulate(z))
def matrix(k,c,u):
 with np.load(src(k,c,u))as g:return {name:g[name]for name in ['nav','cal','rows']}
def yearly(x,l,h,days):return (x[h]/x[l])**(365.25/days)-1.
periods={'full':(0,1409,'2021-05-03','2026-12-10'),'actual':(109,1409,'2021-10-06','2026-12-10'),'dual':(109,1091,'2021-10-06','2025-09-05'),'post':(1091,1409,'2025-09-05','2026-12-10'),'late':(922,1409,'2024-12-31','2026-12-10')}
day=lambda v:(datetime.date.fromisoformat(v)-datetime.date(2021,5,3)).days
out=[];cash=[]
for c in ('main','stress'):
 for u in ['raw','legacy','risk']:
  b=matrix('185EM',c,u)['nav']
  for k in (K if u!='legacy'else K[:4]):
   g=matrix(k,c,u);v=g['nav']
   scale=1.075 if u=='raw' else float(pick(V/'05-match','fit',cost=c,key=k)[0]['scale'])if u=='legacy'else float(fit(k,c)['scale'])
   volatility=np.std(np.diff(v[109:923])/v[109:922],ddof=1)*np.sqrt(252)
   assert np.allclose(g['rows'][:,:3].sum(1),np.diff(v)/v[:-1],rtol=1.e-9,atol=1.e-10)
   for ph,(l,h,t,z)in periods.items():
    length=day(z)-day(t);ann=yearly(v,l,h,length)
    rel=(v[h]/v[l])/(b[h]/b[l])-1.
    cm=ann/dd(v[l:h+1]);depth=dd(g['cal'][day(t):day(z)+1])
    out.append(dict(version=names[k],cost=c,setting=u,phase=ph,scale=scale,trainVol=volatility,cagr=ann,dd=depth,calmar=cm,multiple=v[h]/v[l],relative=rel))
    if ph in ('actual','dual','post','late'):
     if u=='legacy' or k in ('D06','R010'):
      q=pick((V if u=='legacy'else ZZ)/'08-metrics','metrics',key=k,cost=c,mode='risk'if u=='legacy'else u,phase=ph)
     else:q=pick(s6 if k=='195WF' else s2,'metrics',key=k,cost=c,mode=u,phase=ph)
     q=q[0]
     np.testing.assert_allclose([ann,depth,cm],[float(q['cagr']),float(q['dd']),float(q.get('calmar',q.get('cm')))],atol=1.e-9,rtol=1.e-9)
   if u!='risk':continue
   source=matrix(k,c,'raw')
   for ph in ('actual','dual','post'):
    l,h,_,_=periods[ph];r=source['rows'][l:h,:3];a=g['rows'][l:h,:3]
    y=r.sum(1);w=a.sum(1)
    mult=np.divide(np.log1p(y)-np.log1p(w),y-w,out=1/(1+y),where=abs(y-w)>1.e-12)
    effect=mult@(r-a)
    diff=np.log(source['nav'][h]/source['nav'][l]/(v[h]/v[l]))
    assert abs(effect.sum()-diff)<1.e-8
    cash.append(dict(version=names[k],cost=c,phase=ph,**{label:val for label,val in zip(['cryptoU','semiU','thirdU'],75000*(r-a).sum(0))},logCrypto=effect[0],logSemi=effect[1],logThird=effect[2],logTotal=diff))
def save(n,data):
 import io
 buf=io.StringIO(newline='');w=csv.DictWriter(buf,fieldnames=list(data[0]),lineterminator=chr(10))
 w.writeheader();w.writerows(data);p=R/(n+'.csv')
 if p.exists():assert p.read_text(encoding='utf-8-sig')==buf.getvalue()
 else:p.write_bytes(buf.getvalue().encode('utf-8-sig'))
save('comparison',out);save('attribution',cash)
print('Verified',len(out),'comparisons and',len(cash),'sleeve attributions')
