"""Equal counterfactual event withdrawal on the two non-selected designs. No reranking."""
from .z8_bzw30_audit import *
counter30=home26/'06b-withdraw'
def withdraw30():
 if good26(counter30):return
 assert good26(gate30)
 freeze26(counter30,'30-event',{k:r30[k]for k in ('30V','30S')},[d30,gate30],__file__,dict(role='Supplementary parity of actual replacement at the previously known September 2024 event for non-selected arms. Diagnostic only. Training selection fixed.',date='2024-09-03',rule='Original 105 winner and no old-sleeve protection on this decision; keep actual implementation and only approved independent cash in split-order scenarios.'))
 for c in cost26:
  for k in ['30V','30S']:play26(counter30,c,k,r30[k],withdraw=True)
 out1=[]
 for c in cost26:
  b=loadp(trial,c,'F')
  for k in ['22H',*r30]:
   base=load26(c,k)
   x=loadp(leave25,c,'25X')if k=='22H'else loadp(gate30,c,'30withdraw')if k=='30R'else loadp(counter30,c,k)
   stop=a.dates.index('2024-09-03')
   np.testing.assert_array_equal(base['nav'][:stop+1],x['nav'][:stop+1])
   for tag,v in [('before',base),('after',x)]:
    out1.append(dict(cost=c,key=k,scenario=tag,**point(v,0,1409,b),thirdVsF=sum(v['rows'][:,2]-b['rows'][:,2])*S))
 seal26(counter30,dict(withdraw=out1))
if __name__=='__main__':withdraw30()

