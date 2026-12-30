"""BZW20: remove state and data dependencies from BZW18S, compare against BZW19P."""
from .z8_bzw19_split import *
simple={'20E':'删波动扩张，保留效率','20V':'删效率，保留波动扩张','20D':'只要求首日收跌','20G':'删累计盈利门槛','20L':'仅凭收盘价连续两日下跌且跌破预警前支撑，当日一次减仓'}
def get17(k,life=5):
 if k=='18S':return Confirm('E5','18S',life)
 if k=='19P':return Split('E5','18S',k,life)
 return Lean(k,life)
class Lean(Confirm):
 def __init__(self,k,life=5):
  super().__init__('trigger','18S',life,gate=(k!='20G'));self.kind=k
  self.z=dict(self.z)
  x=self.z
  flag={'20E':x['D']&(x['eff5']<x['eff20']),'20V':x['D']&(x['sd5']>x['sd20']),'20G':x['E5'],'20D':x['D'],'20L':x['D']}
  self.z['trigger']=flag[k]
 def signal(self,st,j,idx):
  if self.kind!='20L':return super().signal(st,j,idx)
  x=self.z;ok=x['D'][idx-1,j]and x['D'][idx,j]and x['price'][idx,j]<x['floor5'][idx-1,j]
  return 2 if ok else 0
def fourth20():
 if ready17(p4):return
 valid17(p3)
 assert read17(p3)['winner']=='19P' and read17(p3)['route']=='18S' and read17(p3)['rule']=='E5'
 seal17(p4,'20',simple,[trial,p1,p2,p3],__file__,reason='19P tracked first ticket with only ~0.0001 improvement to lower Calmar over 18S. Drop cohort ledger and passive transfer; keep its archived parent 18S as stripped comparison. Then remove each dependency. 20L ignores PnL and alert memory; its two down days can start prior to entry. All still require current inventory. No promotion.',
  reduction='Order from fewest features 20L,20D,20V,20E,20G. Retain first version with dual CAGR within 0.25 percentage points of 19P, DD no more than 0.10 points worse and lower Calmar > F. Otherwise revert to 18S if qualified on those same criteria. F always final if robustness fails. In addition test the highest-scoring smaller arm even if below retention threshold. Economic simplification not retroactive re-registration.')
 for k in simple:
  for c in costs9:play17(p4,c,k,get17(k))
 def rank0(k):
  d=p2 if k=='18S'else p4
  return dual17(d,k)
 def ok(k):
  d=p2 if k=='18S'else p4
  for c in costs9:
   x=a.z.metric(loadp(d,c,k),0,1409);ref=a.z.metric(loadp(p3,c,'19P'),0,1409)
   if x['cagr']<ref['cagr']-.0025 or x['dd']>ref['dd']+.001:return False
  return rank0(k)>dual17(trial,'F')
 order=['20L','20D','20V','20E','20G','18S']
 pick=next((k for k in order if ok(k)),'F')
 top=max(simple,key=rank0)
 finish17(p4,winner=pick,probe=top,lower={k:rank0(k)for k in order},passed={k:ok(k)for k in order})
def extra20():
 valid17(p4)
 if ready17(p5):return
 selection=read17(p4);pick=selection['winner'];lead='18S'if pick=='F'else pick
 both=list(dict.fromkeys(['18S',lead,selection['probe']]))
 seal17(p5,'20-check',{k:'时序及执行反证'for k in both}|{lead+'3':'三期保护',lead+'7':'七期保护'},[trial,check,p4],__file__,focus=lead,scenes='Verify 18S and the strongest simplification in one-day execution delay. Primary simplified path also half third, old stuck, same core risk and unfilled orders. Normal rerun only for minute pressure, assert parity. 20L adjacent support 3/10 if selected; others duration 3/7. No re-selection.')
 for c in costs9:
  for k in both:play17(p5,c,k,get17(k),'single')
  for sc in ('half3','stuck'):play17(p5,c,lead,get17(lead),sc)
  for n in [3,7]:
   pol=get17(lead,n)
   if lead=='20L':pol.z['floor5']=pol.z['floor3' if n==3 else 'floor10']
   play17(p5,c,lead+str(n),pol)
  play17(p5,c,lead,get17(lead),minute=True)
  x=loadp(p5,c,lead);b=loadp(p2 if lead=='18S'else p4,c,lead)
  for name in ('nav','cal','rows','book','turn','core','third','prior','goal'):np.testing.assert_array_equal(x[name],b[name])
 finish17(p5,lead=lead,delayed=both)
if __name__=='__main__':fourth20();extra20()

