"""Closed-time eligibility, headroom, independently reproduced performance and attribution."""
from .z8_bzw40_audit_r1 import *
from collections import Counter
def verify40():
 dirs=(plan36,o36,o37,o38,o39,o40,drill40,audit40)
 for d in dirs:
  assert ok36(d)
  for name,sha in read_json(d/'protocol.json')['data_visibility']['inputs'].items():assert verify(R/name)==sha
 # Same-horizon no-oil, pulse and sensitivity tests are separate from normal ranking.
 info=read_json(o40/'results.json')['results']
 assert info['anchor']=='39S'and info['probe']=='40E'and info['choice']=='31'
 rows=readtab(o40,'training')
 for k in [info['anchor'],*v40]:
  got=min(float(v['minimum'])for v in rows if v['key']==k)
  for c in cost26:
   with patch.object(old40,'ref36',getpath):r=old40.objective(c,k)
   rec=next(y for y in rows if y['key']==k and y['cost']==c)
   for field in ('normal','dropBest','drop3','single','half3','ddPenalty','minimum'):
    assert abs(float(rec[field])-r[field])<1.e-11
  assert abs(got-info['scores'][k])<1.e-12
 checks=[];sequence=[]
 for c in cost26:
  b=ref36(c,'31');signal=market()
  for k,model in all36.items():
   x=ref36(c,k);t=readtab(paths36[k],c+'-'+k+'-capacity');orders=readtab(paths36[k],c+'-'+k+'-gate')
   prev=-1;ramp=0.
   assert len(orders)==len(t)==1300
   for i,(r,ctx)in enumerate(zip(orders,t)):
    idx=signal.lo+i+109;day=signal.days[idx]
    assert day==ctx['date']==r['date']
    price=signal.cl[:idx+1,:4];picks=[];votes=[]
    for w in [84,105,126]:
     v=price[-1]/price[-1-w]-1;votes.append(v>0)
     picks.append(int(v.argmax())if v.max()>0 else -1)
    lead=max(picks,key=picks.count) if max(picks.count(j)for j in picks)>1 else picks[1]
    eligible=np.sum(votes,axis=0)>=2
    room=float(ctx['room']);cap=float(ctx['actualCap']);ceiling=float(ctx['limit'])
    expected=min(room,ceiling,ramp+(.025 if ramp<=1.e-10 else .05))
    assert abs(cap-expected)<1.e-9
    ramp=expected
    if cap<=1.e-10:prev=-1
    elif prev<0 or not eligible[prev]:prev=lead if min(cap,.5)>float(r['refund'])+1.e-10 else -1
    assert r['asset']==asset26(prev),(c,k,day,prev,r['asset'])
    assert float(ctx['reserve'])>=max(float(ctx['prior']),float(ctx['deployed']))-1.e-8
    if model.sweep and float(ctx['returned'])>0:
     assert float(ctx['reserve'])>=.5-1.e-8
    if k=='39S':
     assert abs(ceiling-min(.75,max(.50,room)))<1.e-10
     if float(ctx['deployed'])>.5000001:
      sequence.append({'成本':c,'信号日':day,'标的':r['asset'],'上游可用上限%':room*100,'额度%':cap*100,'批准目标%':float(ctx['deployed'])*100,'实际预留%':float(ctx['reserve'])*100,'次收盘实持%':x['rows'][i+109,6]*100,'原31实持%':b['rows'][i+109,6]*100,'第三仓贡献变化U':(x['rows'][i+109,2]-b['rows'][i+109,2])*S,'双核心变化U':(x['rows'][i+109,:2]-b['rows'][i+109,:2]).sum()*S})
   daily=x['rows'][:,:3].sum(1)
   np.testing.assert_allclose(np.cumprod(1.+daily),x['nav'][1:],rtol=1.e-10)
   assert max(x['third'])<=model.ceiling+1.e-9
   if k=='36C':assert max(x['third'])<=.5+1.e-9
   checks.append(dict(key=k,cost=c,n=len(t),growth=float(np.prod(1.+daily)),peak=max(x['third']),maxDrift=max(x['rows'][109:,6]),worst=min(daily),avgLoss=np.mean(np.sort(daily)[:71])))
 write(r36,'verified',checks);write(r36,'expansion-CN',sequence)
 print('Validated',len(checks),'paths,',sum(x['n']for x in checks),'decisions, maturity and frozen objective.')
 return dirs
if __name__=='__main__':verify40()

