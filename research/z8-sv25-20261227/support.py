import csv,json,numpy as np
from pathlib import Path
from collections import Counter
D=Path('research/z8-sv25-20261227')
R=Path('data/local/soxs_template/research')
Z=R/'z6-v7-machine_20261220'; prev=R/'z8-sv25_20261227';root=R/'z8-sv25_20261227'
s=root/'inside';p=root/'portfolio'
def read(t):return json.loads(t.read_bytes())
def rows(name,folder=p):return list(csv.DictReader((folder/(name+'.csv')).open(encoding='utf-8-sig')))
def show(qs,fields):
 print(fields)
 for q in qs:
  def fmt(x):
   try:return '%.6g'%float(x)
   except:return str(x).split('@')[0].replace('Z8.SV','').replace('soxs-soxl-independent-shared-soxx-low38-v7-weekly-maintenance-outer2pp','V7')
  print(' '.join(fmt(q.get(k,''))for k in fields.split()))

s0=json.loads(Path('research/z8-sv13-20261227/support/trace.json').read_bytes())
for c in ('main','stress'):
 print(c)
 z=[q for q in s0 if q['g']=='SOXX'and q['c']==c]
 wait=False;regular=[];weather=[];events=[]
 for i,q in enumerate(z):
  if q['actual']: wait=q['actual']<0
  if q['reason']=='REFILL'and not wait and q['req']>0 and q['shares']>0:
   regular.append(q)
  if q['reason']=='WEATHER_COVER'and q['shares']>0 and abs(q['req'])<.999999*q['shares']:weather.append(q)
 def count(items):
  days=sorted(set(q['d']for q in items));ids={q['d']:i for i,q in enumerate(z)};prev=-99;n=0
  for t in days:
   if ids[t]-prev>=21:n+=1;prev=ids[t]
  return len(days),n,dict(Counter(d[:4]for d in days))
 for w in (regular,weather):
  print('total',count(w),'changes',count(q for q in w if q['extra']))
  for n in (.65,.7,.75,.8,.85,.9):
   t=[q for q in w if q['shares']/(q['shares']+q['space'])>n]
   print(n,count(t)[:2],len([q for q in t if q['extra']]))
 for field in ('short','long'):
  a=rows(c,Z)[-1301:]
  print(field,[(j,sum(q[field+'_SOXX_'+j]!=q[field+'_SMH_'+j]for q in a))for j in ['asset','qty','reason']])
 print('gear',Counter(q['gear'] for q in a))
 print('episodes',Counter(q['gear']for q,w in zip(a[1:],a) if q['gear']!=w['gear']))
