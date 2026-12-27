from pathlib import Path
import hashlib,pickle,json,collections
R=Path('data/local/soxs_template/research')
p=R/'z6-v7-replay-inputs_20261220'
def read(name):
 f=p/(name+'.pickle');assert hashlib.sha256(f.read_bytes()).hexdigest()==json.loads((p/'receipt.json').read_bytes())[f.name]
 return pickle.loads(f.read_bytes())
days=read('sample');xx=read('signals');z=read('relative');ml=read('forecasts');ends=read('ends')
print(days[0],days[-1],len(days),len(ml))
for start in ('2017-01-03','2021-10-06'):
 ds=[d for d in days if d>=start and d<days[-1]]
 def stat(name,pred):
  a=[i for i,d in enumerate(ds) if pred(d,xx[d]['SMH'])]
  last=-1000;n=0
  for i in a:
   if i-last>=21:last=i;n+=1
  print(name,len(a),sum(i-1 not in a for i in a),n,dict(collections.Counter(ds[i][:4] for i in a)))
 print(start)
 stat('sahm',lambda d,r:r['sahm']!=None and r['sahm']>=.5 and not r['above200'] and not r['above50'])
 stat('bubble',lambda d,r:r['bubble'])
 stat('top',lambda d,r:r['top'])
 stat('relative',lambda d,r:z[d]['relative_weak'])
 stat('restore',lambda d,r:not z[d]['base_restore_allowed'] and not z[d]['relative_weak'])
 stat('gain',lambda d,r:d in ends and d in ml and ml[d].get('threshold')!=None and ml[d]['cut_gain']>ml[d]['threshold'])
 stat('gate',lambda d,r:d in ends and d in ml and ml[d].get('threshold')!=None and ml[d]['cut_gain']>ml[d]['threshold']and ml[d]['tail_loss']>=.1)
 stat('shallow',lambda d,r:not r['above200'] and r['dd']>=(.2 if r['bull']else .4)and r['dd252']<.3)
 stat('above20',lambda d,r:not r['above200']and r['above20'] and r['dd']>=.15)
print(xx[days[-1]]['SMH'].keys(),z[days[-1]].keys())
for sample in (days,days[-1301:]):
 for level in [0.,.05,.1,.15,.2]:
  eligible=[v['tail_loss']>=level for d,v in ml.items() if d in ends and d in sample and v.get('threshold')!=None]
  print('tail filter',level,sum(eligible),len(eligible))
import sys
sys.path.insert(0,str(Path.cwd()))
sys.setrecursionlimit(5000)
from tools.soxs_template.weather_long_audit import decision
def target(d,row,state,cold,weak,i,disable):
 r=dict(row)
 if disable=='top':r['top']=False
 if disable=='shallow':r['dd252']=1.
 if disable=='above':r['above20']=False
 if disable=='slope':r['rising20']=True
 if disable=='age'and cold!=None:cold=i-10
 st,t,w=decision('SMH',r,weak and disable!='weak',state,cold,i,True)
 if disable!='macro'and r['sahm']!=None and r['sahm']>=.5 and not r['above200'] and not r['above50']:return 'SAHM',None,0.
 if disable!='bubble' and t=='SOXL'and r['bubble']:return ('BUBBLE','SMH',.5)if r['above200']and r['above50']else('BUBBLE',None,0.)
 return st,t,w
state=cold=month=None;weak=False
changes=collections.defaultdict(list)
for i,d in enumerate(days):
 r=xx[d]['SMH']
 if r['bull']and r['relative']<0:weak=True
 elif d[:7]!=month and r['relative']>=0:weak=False
 month=d[:7];v=target(d,r,state,cold,weak,i,None)
 for key in ('top','shallow','above','slope','age','weak','macro','bubble'):
  if target(d,r,state,cold,weak,i,key)!=v:changes[key].append(d)
 state=v[0];cold=(i if cold==None or r['flip'] else cold)if v[1]!='SOXL'else None
print('long',[(k,len(y),sum(x>='2021-10-06' for x in y))for k,y in changes.items()])

