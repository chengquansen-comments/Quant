"""Post-hoc BZW11 controls: same total requested starter amount and extra execution lag."""
from .z8_bzw09_book import *
from . import z8_bzw09_book as driver
secondary=folder/'05-first-control'
class CheckFirst(Permission):
 def __init__(self,k,c):
  super().__init__('11',c);self.k0=k
  if k in ('11short','11long'):self.r=self_risk(15 if k=='11short'else 30)
  rows=[r for r in readtab(books,c+'-11-permission') if r['role']in ['first','reentry']]
  self.factor=sum(float(z['approved'])for z in rows)/sum(float(z['request'])for z in rows)
 def decide(self,i,raw,old,recipe,cap):
  pre=raw.copy();new=super().decide(i,raw,old,recipe,cap);z=self.log[-1];j=recipe.slot
  if self.k0=='11flat' and z['role']in ['first','reentry']:
   z['fraction']=self.factor;z['approved']=z['request']*self.factor;new[j]=old[j]+z['approved']
  assert max(new-pre)<1.e-10
  return new
def falsify11():
 if ready9(secondary):return
 assert ready9(books)
 lock9(secondary,'11-check',dict(purpose='看过主路径后的归因反证，不纳入候选排序。用11所有从零单实际提出金额的加权比例作为固定系数，检查动态分配是否超过统一少买。标注实际首单总额误差。新增单日延迟和原15/30期风险邻域。',extra={'Z8.BZW11flat@0.1.0':'固定首笔缩量','Z8.BZW11short@0.1.0':'15/45','Z8.BZW11long@0.1.0':'30/90','Z8.BZW11-single@0.1.0':'原延迟'}),[books,trial,check],__file__)
 with patch.object(driver,'Permission',CheckFirst):
  for k in ['11flat','11','11short','11long']:
   for c in costs9:simulate9(secondary,c,k,case='single' if k=='11' else 'normal')
 rows=[]
 for c in costs9:
  for k,p in [('F',books),('11',books),('11flat',secondary),('11short',secondary),('11long',secondary)]:
   t=[r for r in readtab(p,c+'-'+k+'-permission')if r['role']in ['first','reentry']]
   rows.append(dict(cost=c,key=k,n=len(t),sumApproved=sum(float(r['approved'])for r in t),sumRequested=sum(float(r['request'])for r in t)))
 seal9(secondary,{'notional':rows},posthoc=True)
if __name__=='__main__':falsify11()

