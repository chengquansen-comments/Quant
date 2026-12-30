"""Fourth pass: delete dependencies. Fifth: construct three risk-shrunk deployment rules."""
from .z8_bzw36_room import *
def screen_value(d):return read_json(d/'results.json')['results']['screen']
def base_values():
 return {c:a.z.metric(ref36(c,'31'),0,split21)for c in cost26}
def criterion(s):return min(v['calmar']for v in s.values())
def simplify():
 if ok36(o39):return
 for path in (plan36,o36,o37,o38):assert ok36(path)
 freeze36(o39,'39',v39,[plan36,o36,o37,o38],__file__,dict(aim='Remove risk estimates and persistence separately. Compare reserve sweep against 36F, 37V vs 39V. Keep fewest dependencies if within frozen tolerances.'))
 for tag,spec in v39.items():
  for c in cost26:play36(o39,c,tag,spec)
 _,v=design36(o39,v39)
 scores=screen_value(o36)|screen_value(o37)|screen_value(o38)
 best=max([q for q in scores if q!='36C'],key=lambda k:criterion(scores[k]))
 combined=scores|v|{'31':base_values()}
 def qualifies(k):
  return criterion(combined[k])>=.995*criterion(scores[best])and all(combined[k][c]['cagr']>=scores[best][c]['cagr']-.005 and combined[k][c]['dd']<=scores[best][c]['dd']+.001 for c in cost26)
 order=['31','39S','39T','39V',best]
 picked=next(k for k in order if qualifies(k))
 finish36(o39,winner=picked,bestOriginal=best,screen=v,qualify={k:bool(qualifies(k))for k in order})
 print('simplification',best,picked,flush=True)
def objective(c,k):
 n=split21;period=a.eng.days[n]/365.25
 increments={};worstDD=0.
 for sc in scenarios:
  x=ref36(c,k,sc);b=ref36(c,'31',sc)
  delta=np.diff(np.log(x['nav'][:n+1]/b['nav'][:n+1]));delta[abs(delta)<1.e-11]=0.
  increments[sc]=sum(delta)/period
  worstDD=max(worstDD,a.z.metric(x,0,n)['dd']-a.z.metric(b,0,n)['dd'])
  if sc=='normal':
   contributions=[sum(delta[i:i+63])for i in range(0,n,63)]
   high=sorted([r for r in contributions if r>0],reverse=True)
   increments.update(dropBest=(sum(delta)-sum(high[:1]))/period,drop3=(sum(delta)-sum(high[:3]))/period)
 return increments|dict(cost=c,key=k,ddPenalty=worstDD,minimum=min(increments.values())-worstDD)
def design40():
 if ok36(o40):return
 assert ok36(o39)
 selected=read_json(o39/'results.json')['results']['winner']
 anchor=selected if selected!='31'else read_json(o39/'results.json')['results']['bestOriginal']
 freeze36(o40,'40',v40|{anchor:all36[anchor]},[plan36,o39,e31],__file__,dict(aim='Actively change the budget, never just re-rank existing candidates. E consensus median, R consensus capped by jump and ES, P five-reading minimum of current vs average of R. Compare frozen simplification. Maximize worst design-period relative annual log growth under both costs and normal, lag, half and removed best and top3 63-day gains minus positive max-DD deterioration across execution paths. Zero fallback if negative; stress highest new mechanism regardless. Exclusion diagnostic removes changes, not time.',anchor=anchor))
 for k in [anchor,*v40]:
  for c in cost26:
   for sc in (('half3','single') if k==anchor else scenarios):play36(o40,c,k,all36[k],sc)
 t=[]
 for k in [anchor,*v40]:
  for c in cost26:t.append(objective(c,k))
 scores={k:min(v['minimum']for v in t if v['key']==k)for k in [anchor,*v40]}
 lead=max(v40,key=scores.get)
 finish36(o40,dict(training=t),anchor=anchor,probe=lead,choice=lead if scores[lead]>0. else '31',scores=scores,threshold=0)
 print('locked objective',scores,flush=True)
def tasks40():
 if ok36(drill40):return
 assert ok36(o40)
 z=read_json(o40/'results.json')['results']
 duo=list(dict.fromkeys([z['probe'],z['anchor']]))
 frozen={k+s:replace(all36[k],ceiling=cap)for k in duo for s,cap in [('L',.70),('U',.80)]}
 freeze36(drill40,'40-rebuttal',frozen,[plan36,o40,hold35],__file__,dict(paths=duo,rule='Normal parity and intraday exposure, .70/.80 clamps, 31 matched basket excluding oil, old stock stuck, suppress expansion in best 63-session block of training years per cost. Not used in design selection.'))
 for k in duo:
  for c in cost26:
   cfg=all36[k]
   x=ref36(c,k);b=ref36(c,'31')
   inc=np.diff(np.log(x['nav'][:split21+1]/b['nav'][:split21+1]))
   p=max(range(0,split21,63),key=lambda j:sum(inc[j:j+63]))
   for s in ['L','U']:play36(drill40,c,k+s,frozen[k+s])
   play36(drill40,c,k+'exOil',cfg,omit=True)
   play36(drill40,c,k+'exPulse',cfg,off=(p-109,min(split21,p+63)-109))
   play36(drill40,c,k,cfg,sc='stuck')
   play36(drill40,c,k,cfg,minute=True)
   y=loadp(drill40,c,k)
   for name in ['nav','cal','rows','goal','book','core','turn','prior','third']:np.testing.assert_array_equal(y[name],x[name])
 finish36(drill40,focus=duo)
if __name__=='__main__':simplify();design40();tasks40()

