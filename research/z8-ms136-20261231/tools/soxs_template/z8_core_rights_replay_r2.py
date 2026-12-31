"""CE01–04: process-local research instrumentation, no edits to frozen policies."""
from .z8_bzw30_audit import *
from . import z8_core_rights as rights
from . import z8_mta_policy as official_policy
from unittest.mock import patch
from collections import defaultdict
import inspect, contextlib, io
rootCE=R/'core-rights-r2_20261231'
c0=rootCE/'00-parity';c1=rootCE/'01-variants';c2=rootCE/'02-evidence'
refcheck=R/'core-eligibility-audit_20261231'
ceModels={'CE00':('none',False),'CE01':('crypto',False),'CE02':('v7',False),'CE03':('none',True),'CE04':('both',True)}
casesCE=['normal','half','single','stuck']
def catce(p):return rootCE.parent.parent/'backtest_catalog'/rootCE.name/p.name/'backtest_record.json'
def protoce(p,name,src,parents,details):
 p.mkdir(parents=True,exist_ok=True)
 freeze(p,dict(strategy_id='Z8.'+name,strategy_version='0.1.0',variants={'Z8.'+k+'@0.1.0':v for k,v in ceModels.items()},baseline=CTRL,controls=['Z8.JLR96@0.1.0'],capital=S,windows=dict(main=['2021-05-03','2026-12-10',1409],proxy=109,original=1300,preHype=1091,postHype=318),costs=dict(main=.001,stress=.003),data_visibility=dict(inputs={str(q.relative_to(R)):verify(q) for q in parents},code={Path(q).name:digest(Path(q)) for q in [__file__,src,rights.__file__,official_policy.__file__,a.adapter0.__file__,Path(__file__).with_name('z8_profit_engine_r1.py')]}),execution='Frozen MS109b. Original instruments and oil proxy, not a replacement portfolio. NY common close, unchanged minute replay, no intraday decisions. First 109 prefix shared. Unsettled claims and position aging preserved. Lab only, never appends live receipts.',parameters=details,scoring='Fixed variants, no parameter selection or promotion. Dual common Calmar, calendar DD, active changes, 126/252 both ends, 63-period blocks, exposure match, day lag, partial and stuck, previous PBO limits. No new forward data.'))
def donece(p,t=None,**details):
 if t:
  for k,rows in t.items():
   if rows:write(p,k,rows)
 finish(p,dict(orders=False,production=False,forward=0,**details))
 q=catce(p);q.parent.mkdir(exist_ok=True,parents=True)
 write_frozen(q,dict(strategy_id=read_json(p/'protocol.json')['strategy_id'],artifacts_sha256={'protocol.json':digest(p/'protocol.json'),'results.json':verify(p)}))
def checkedce(p):
 if not (p/'results.json').exists():return False
 h=verify(p)
 assert read_json(catce(p))['artifacts_sha256']==dict(zip(['protocol.json','results.json'],[digest(p/'protocol.json'),h]))
 for key,v in read_json(p/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(key))==v
 return True
def referencece(c,case):
 z=a.eng.load(n.W1/(case+'-'+c+'.npz'))
 return {**z,**engine9.splice(z,c)}
def pathce(c,k,case):
 if k=='MS109b':return referencece(c,case)
 return loadp(c0 if k=='CE00'else c1,c,k+'-'+case)
def make_permit():
 # Preserve incumbent margin, pending and remaining limits byte-for-byte except for priority.
 s=inspect.getsource(official_policy.permit)
 token='restore=np.where(held*goal>0.,inc,0.)'
 assert s.count(token)==1
 env=dict(vars(official_policy))
 exec(compile(s.replace(token,'restore=np.where(memory,inc,0.)'),'<CE rights only>','exec'),env)
 return env['permit']
class Trace:
 def __init__(self,k):
  self.scope,self.quote=ceModels[k];self.allow=make_permit()
  self.lines=[];self.classified=[]
 def permission(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
  i,previous,now=memory
  if i==0:self.lines=[];self.classified=[]
  assert i==len(self.lines)
  mask=rights.priority_mask(previous,now,held,goal,self.scope)
  self.lines.append(np.r_[previous,now,mask,np.asarray(held)*goal>0])
  return self.allow(cfg,held,pending,carry,goal,owed,boost,mask,stress,net)
 def category(self,i,j,buy,category,qty,kind):
  if not buy or j>=4:return category
  assert i<len(self.lines)
  v=self.lines[i];previous=v[j];now=v[7+j]
  # No fabricated prior application at the handoff. Leave the first execution unchanged.
  label=category if not i else rights.Leg(str(j),previous).buy_class(now)
  self.classified.append([i,j,float(qty),previous,now,category,label,str(kind)])
  return label if self.quote else category
def replayce(c,k,case):
 tr=Trace(k);raw=inspect.getsource;hits=[0,0]
 def intercept(fn):
  s=raw(fn)
  if fn is a.adapter0.late:
   hit='            f=super().apply(i,raw,share,r,common,fv)'
   assert s.count(hit)==1
   s=s.replace(hit,"""            intent=raw.copy()
            if not self.native and i<982:
                # The historical two-coin handoff reassigns the crypto vector before this call.
                intent[:4]=common[:4]*share
            self.memory=(i,getattr(self,'priorIntent',np.zeros(7)),intent)
            self.priorIntent=intent.copy()
"""+hit);hits[0]+=1
  if fn.__name__=='replay'and "category='sell' if not buy" in s:
   hit='                remain=abs(r)'
   assert s.count(hit)==1
   s=s.replace(hit,"""                category=allocation.last['ce_class'](i,j,buy,category,qty[j],kind)
"""+hit);hits[1]+=1
  return s
 def mark(fn):
  s=intercept(fn)
  if fn is a.adapter0.late:
   hit='            target=common*share'
   assert s.count(hit)==1
   s=s.replace(hit,hit+"\n            r['ce_class']=ce_callback")
  return s
 layer=a.m.d.locally(a.entry,permit=tr.permission)
 with patch.object(a.adapter0,'ce_callback',tr.category,create=True),patch.object(inspect,'getsource',mark):
  full,later=layer(a.settings())
  x,t=later(c,'109b',case)
 # Compiled replay functions may be cached. The actual callback list proves execution.
 assert hits[0] and len(tr.lines)==1300 and tr.classified,(hits,len(tr.lines),len(tr.classified))
 combo=engine9.splice(x,c)
 trace=np.stack(tr.lines)
 assert np.all(abs(x['goal'])<=abs(trace[:,7:14])+1.e-8)
 assert np.all(x['goal']*trace[:,7:14]>=-1.e-12)
 assert np.max(np.abs(trace[:-1,7:14]-trace[1:,:7]))<1.e-10
 if k=='CE00':
  check0=referencece(c,case)
  for name,arr in {**x,**t,**combo}.items():
   if name in check0:np.testing.assert_array_equal(arr,check0[name])
 for item in [combo]:
  np.testing.assert_allclose(navret(item),item['rows'][:,:3].sum(1),atol=1.e-10)
  np.testing.assert_allclose(item['nav'],item['cal'][a.eng.days],rtol=1.e-10)
 assert (x['book'][:,4]/S>=x['prior']-1.e-8).all()
 return combo,x,t,trace,tr.classified
def taskce(folder,c,k,case):
 key=c+'-'+k+'-'+case;fn=folder/(key+'.npz')
 if fn.exists():return
 combo,x,t,trace,quotes=replayce(c,k,case)
 records=[dict(i=i,day=a.dates[109+i],leg=j,old=old,prior=pr,current=now,baseline=before,candidate=after,kind=kind)for i,j,old,pr,now,before,after,kind in quotes]
 write(folder,key+'-quotes',records)
 store(fn,**combo,book=x['book'],goal=x['goal'],core=x['core'],decision=x['decision'],prior=x['prior'],third=x['third'],approval=t['approval'],rights=trace)
 print(key,len(quotes),sum(r['baseline']!=r['candidate']for r in records),flush=True)
def ce_run():
 a.valid(n.W1)
 if not checkedce(c0):
  protoce(c0,'CE00',__file__,[n.W1,a.T,refcheck],dict(plan='Check exact archived reference, 1300 late. CE01 crypto priority from sleeve application (legacy 982 crypto dates use the final split handoff, otherwise pre-age), CE02 semi likewise, CE03 crypto entry/raise/drift based on prior and current pre-age application, CE04 both changes. Clear formally retires when pre-age request zero. No new trading on missing signal. First frame has no previous for quote comparison, so retain archived first quote.',scenarios=casesCE))
  for c in cost26:
   for s in casesCE:taskce(c0,c,'CE00',s)
  donece(c0,parity=True)
 if not checkedce(c1):
  protoce(c1,'CE01-04',__file__,[c0,n.W1],dict(only='Compare each change alone and jointly. Unissued risk reductions do not reset signal continuity; liquidation quantity and direction constraints still apply.'))
  for k in ('CE01','CE02','CE03','CE04'):
   for c in cost26:
    for s in casesCE:taskce(c1,c,k,s)
  donece(c1)
if __name__=='__main__':ce_run()

