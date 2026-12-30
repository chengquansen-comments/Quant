"""BZW18. Further weakness after an alert, separate release clock. No order dispatch."""
from .z8_bzw17_peak import *
rmap={'17D':'D','17V':'V','17E':'E5','17B':'B5'}
confirm18={'18R':'隔日续跌确认，以预警前收盘为修复价','18Q':'隔日续跌确认，首次反弹恢复','18S':'隔日续跌且跌破预警前五收盘低点才减仓，收复支撑恢复'}
class Confirm(Gate17):
 def __init__(self,rule,route,life=5,gate=True):
  super().__init__(rule);self.route=route;self.life=life;self.gate=gate
 def signal(self,st,j,idx):
  x=self.z;now=x['price'][idx,j];last=x['price'][idx-1,j]
  if st.mode==2:
   st.age+=1
   if st.age>=self.life or (now>last if self.route=='18Q'else now>=st.level):
    st.mode=0;st.age=0
   else:return 2
  if st.mode==1:
   if now<last and (self.route!='18S' or now<st.level):
    st.mode=2;st.age=0;return 2
   st.mode=0
  if (not self.gate or st.peak>0.)and x[self.rule][idx,j]:
   st.mode=1
   st.level=x['floor5'][idx,j] if self.route=='18S' else last
  return st.mode
 def protect(self,st,mode,held,goal):
  return super().protect(st,mode==2,held,goal)
def path_context(tab):
 z=frozen17()
 for c in costs9:
  p=load_rows(c)
  for rule in rmap.values():
   events=[]
   for eid,t in extract(c).items():
    peak=profit=0.;j=assets.index(t[0]['asset']);nextEvent=-1
    for r in t:
     profit+=r['net'];peak=max(peak,profit)
     i=r['i']+1
     if r['closed']or i>=1409 or p[i]['asset']!=r['asset']or peak<=0 or not z[rule][i,j]or i<nextEvent:continue
     nextEvent=i+5
     price=z['price'][:,j];follow=price[i+1]<price[i]
     # Classifications use later outcomes only when measuring forecast errors, never for current flags.
     seen=i+5<=1409
     reclaimed=bool(np.any(price[i+1:i+6]>=price[i-1])) if seen else None
     after=float('nan')
     if i+1<1409 and p[i+1]['asset']==r['asset']:after=p[i+1]['f5']
     events.append(dict(cost=c,rule=rule,id=eid,asset=r['asset'],case=part(t[0]),date=r['end'],follow=int(follow),breach=int(price[i+1]<z['floor5'][i,j]),reclaim5=int(reclaimed)if seen else '',f5=p[i]['f5'],after=after))
   tab['events']+=events
   for group in ('all','other'):
    for cond in ['alert','continued','rebound','belowSupport']:
     pool=[r for r in events if (group=='all'or r['case']=='other')and (cond=='alert'or cond=='continued'and r['follow']or cond=='rebound'and not r['follow']or cond=='belowSupport'and r['follow']and r['breach'])]
     values=[r['f5'if cond=='alert'else 'after']for r in pool]
     tab['alerts'].append(dict(cost=c,rule=rule,scope=group,condition=cond,nEvents=len(pool),spells=len(set(r['id']for r in pool)),reclaim5=sum(r['reclaim5']==1 for r in pool),known=sum(r['reclaim5']!=''for r in pool),**empirical([u for u in values if np.isfinite(u)])))
def second18():
 if ready17(p2):return
 valid17(p1);choice=read17(p1)['winner'];rule=rmap[choice]
 seal17(p2,'18',confirm18,[p0,p1,trial],__file__,prior=choice,notes='The first alert only observes. Next strictly lower close initiates a 25% trim capped at 2.5pp, repeated on still-protected closes for up to five decisions. Three predetermined recovery tests. Each action limited to the original core approval. No intervention on a new purchase. Omit observations with incomplete labels; cluster independent warning dates by at least five joint periods. R1 was a hindsight peak study; this follow-up includes the open spell on the books and checks time-causal eligibility. F remains benchmark.')
 tab=defaultdict(list);path_context(tab)
 for k in confirm18:
  for c in costs9:play17(p2,c,k,Confirm(rule,k))
 scores={k:dual17(p2,k) for k in confirm18}
 finish17(p2,tab,winner=max(scores,key=scores.get),parent=choice,rule=rule,lower=scores,reference=dual17(trial,'F'))
if __name__=='__main__':second18()

