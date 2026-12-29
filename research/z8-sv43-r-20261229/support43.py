from pathlib import Path
import numpy as np,sys,json,inspect,hashlib,csv
from tools.soxs_template import z8_jlc60r_replay as origin, z8_jlc60r_official as oficial,z8_jlv_ledger as motor,z8_jlv_semi as semi
s=origin.sim;sv=semi.sv;R=s.R;ds=s.d34;D=Path('research/z8-sv43-r-20261229');root=R/'z8-sv43-r_20261229'
def read(f):return json.loads(f.read_bytes())

from collections import Counter,defaultdict
from state43 import E,REF,step,direction,carry,SPECS
fn,vc=semi.engine8()
sig=sv.prev.compiled[0]
tape=vc(lambda d:dict(mode='cool'))('SMH',sig,None)
warm=vc(lambda d:dict(mode='original' if d<ds[0] else 'cool'))('SMH',sig,None)
v=direction(sig,warm,lambda _:E,ds[0])
assert v==warm
print('day equality',len(v))
from itertools import product
n=0
for last,cold in [(None,0),('T',1),('T',2),('D',1),('D',2),('N',0),('N',1),('N',2),('L',0),('A1',0),('B',1),('B',2)]:
 for flags in product([False,True],repeat=8):
  x=dict(zip(['bull','above200','top','flip','above20','rising20','bubble'],flags))
  for draw in (.10,.1499,.15,.1999,.20,.3999,.40,.50):
   x['dd']=draw
   a=semi.risk('cool',x,flags[-1],last,cold)
   b=step(x,flags[-1],'X' if last in ('L','B')else last,cold,SPECS[E])
   assert a==b,(a,b,last,cold,x)
   n+=1
print('counterfactual state checks',n)
out=defaultdict(list)
prev=age=0;month=None;weak=False
for day,series in sig.items():
 x=series['SMH'];bull=x['bull'];above=x['above200'];dd=x['dd'];deep=dd>=(.20 if bull else .40)
 if bull and x['relative']<0:weak=True
 elif month!=day[:7]and x['relative']>=0:weak=False
 month=day[:7]
 a=0 if x['flip']else age
 state,asset,w,t=tape[day]
 d={'bull':bull,'above':above,'dd15':dd>=.15,'deep':deep,'top':x['top'],'locked':state=='TOP','weak':bull and weak,'bubble':x['bubble'],'fall':not x['rising20'],'rebound':not above and not deep and dd>=.15 and x['above20'],'fast':not above and not deep and dd>=.15 and x['rising20'],'coldOnly':not bull and not deep and a==1 and x['rising20'] and state.startswith('WAIT'),'add':state.startswith('ADD'),'clamp':state=='DEFENSE','alt':x['above20']!=x['rising20'],'weakOnly':bull and weak and x['relative']>=0,'cut':day in sv.prev.shared['overlays'][0]}
 if day in ds[:-1]:
  for k,x0 in d.items():out[k].append(bool(x0))
 age=0 if asset=='SOXL'else min(2,1+a)
print('phases',Counter(tape[j][0]for j in ds[:-1]))
def count(f):
 a=np.array(f,dtype=int);ix=np.flatnonzero(a);g=[];last=-21
 for i in ix:
  if i-last>=21:g.append(ds[i]);last=i
 return int(a.sum()),int(sum(np.diff(np.r_[0,a])>0)),len(g),len(set(q[:4]for q in g)),int(a[982:].sum())
for k,a0 in out.items():print(k,count(a0),count(np.logical_not(a0)))
for c in s.cost:
 a=fn((c,'cool','normal',None))
 print('gears',c,Counter(a['levels'][-1301:-1,0]))
 with np.load(s.sm/f'{c}-cool.npz') as f:
  assert np.array_equal(f['x'],a['x'][-1301:])and np.array_equal(f['e'],a['exp'][-1301:])
 print('base verified')
print('cost',s.cost,'source dirs',[(q.name,s.verify(q)) for q in [s.sm,s.follow,s.tcase('JLC60-R'),s.F,s.linked]])

