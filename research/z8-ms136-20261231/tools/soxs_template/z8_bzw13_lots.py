"""BZW13. Lot lineage with three explicit conventions for allocating partial sales."""
from .z8_bzw13_ledger import *
def extract(c):
 t=defaultdict(list)
 for r0 in readtab(ledger13,'daily'):
  if r0['cost']!=c:continue
  r={k:(x if k in ('cost','date','end','asset','instrument','stage','winner') else int(x)if k in ('id','i','forced','closed')else float(x))for k,x in r0.items()}
  t[r['id']].append(r)
 return t
def part(r):
 for k,(s,d,e)in masks.items():
  if r['asset']==s and d<=r['date']<=e:return k
 return 'other'
def allocate_units(q,need,mode):
 if need==0:return np.zeros(len(q))
 assert need<=sum(q)+1.e-7
 if mode=='proportional':return q*(need/sum(q))
 base=q if mode=='FIFO'else q[::-1]
 taken=np.minimum(base,np.maximum(0,need-np.r_[0.,base.cumsum()[:-1]]))
 return taken if mode=='FIFO'else taken[::-1]
def trace(c,eid,t,mode,tables):
 n=sum(r['buy']>0 for r in t);count=len(t)
 pnl=np.zeros((n,count));balance=np.zeros(n);bought=np.zeros(n);basis=np.zeros(n)
 fee=np.zeros(n);fund=np.zeros(n);gross=np.zeros(n);sales=np.zeros(n);last=np.zeros(n,int)
 slots=[];holding=np.zeros(n);tag=part(t[0])
 for d,r in enumerate(t):
  assert r['asset']==t[0]['asset'] and r['i']==t[0]['i']+d
  assert abs(sum(balance)-r['old'])<1.e-6
  removed=allocate_units(balance,r['sold'],mode)
  if r['held']>0:
   frac=(balance-removed)/r['held']
   pnl[:,d]+=frac*r['carry'];fund+=frac*r['keepFunding']
  if r['sold']>0:
   frac=removed/r['sold'];pnl[:,d]+=frac*(r['exit']+r['bridge']);fund+=frac*r['saleFunding']
   fee+=frac*(r['fee']-r['bridge']);gross+=removed*r['fill'];sales+=removed
   last[removed>1.e-10]=d
  balance-=removed
  balance[abs(balance)<1.e-10]=0.
  if r['buy']>0:
   z=len(slots);slots.append(d)
   balance[z]=bought[z]=r['buy'];basis[z]=r['buy']*r['fill']
   pnl[z,d]+=r['first']+r['add'];fee[z]+=r['fee']-r['bridge'];fund[z]+=r['newFunding']
  assert abs(balance.sum()-r['post'])<1.e-6
  holding+=np.divide(balance,bought,out=np.zeros(n),where=bought>0)
  if r['forced']and r['post']>0:
   cost=balance/r['post']*r['bridge'];fee+=cost;pnl[:,d]-=cost;gross+=balance*r['close1'];sales+=balance
   last[balance>1.e-10]=d;balance.fill(0)
 np.testing.assert_allclose(pnl.sum(0),[r['net'] for r in t],atol=1.e-6)
 np.testing.assert_allclose(pnl.sum(1),gross+balance*t[-1]['close1']-basis-fee+fund,atol=1.e-5)
 np.testing.assert_allclose(bought,sales+balance,atol=1.e-8)
 total=pnl.sum(1);summary=pnl.sum(0);curve=np.r_[0.,summary.cumsum()];draw=np.maximum.accumulate(curve)-curve
 worst=int(np.argmax(draw));start=int(np.argmax(curve[:worst+1]))
 asset=t[0]['asset']
 for z,d in enumerate(slots):
  rr=t[d];closed=balance[z]<1.e-8
  tables['lots'].append(dict(cost=c,method=mode,id=eid,asset=asset,case=tag,lot=z+1,kind='add' if z else 'first',i=rr['i'],decision=rr['date'],purchase=rr['end'],through=t[last[z]]['end'] if closed else t[-1]['end'],closed=int(closed),bought=bought[z],saleQty=sales[z],openQty=balance[z],buyPrice=rr['fill'],amount=basis[z],proceeds=gross[z],openMark=balance[z]*t[-1]['close1'],weightedSessions=holding[z],fee=fee[z],fund=fund[z],entryPnL=pnl[z,d],laterPnL=total[z]-pnl[z,d],net=total[z],roi=total[z]/basis[z]))
 sums={k:sum(r[k]for r in t)for k in ['first','add','carry','exit','fee','fund','beforeOpen','afterOpen']}
 assert abs(total.sum()-sum(sums[k] for k in ('first','add','carry','exit')))<1.e-5
 closeMove=sum(r['exit'] for r in t if not r['goal'] or r['forced']);trim=sums['exit']-closeMove
 table=dict(cost=c,method=mode,id=eid,asset=asset,instrument=t[0]['instrument'],case=tag,decision=t[0]['date'],entry=t[0]['end'],last=t[-1]['end'],closed=t[-1]['closed'],sessions=len(t),numAdds=n-1,initial=basis[0],addUSD=sum(basis[1:]),maxMarked=max(r['postNominal'] for r in t),sales=sum(gross),markLeft=balance.sum()*t[-1]['close1'],firstLot=total[0],laterLots=sum(total[1:]),negativeAdds=sum(total[1:]<0),losingAddsUSD=-sum(np.minimum(0.,total[1:])),winningAddsUSD=sum(np.maximum(0.,total[1:])),peakPnL=max(curve),troughPnL=min(curve),maxFall=max(draw),peakDate=t[start-1]['end']if start else t[0]['date'],lowDate=t[worst-1]['end']if worst else t[0]['date'],declineFirstLot=sum(pnl[0,start:worst]),declineAddedLots=pnl[1:,start:worst].sum(),decrease=trim,clear=closeMove,**sums,net=sum(total))
 tables['campaigns'].append(table)
 return pnl,slots
def accumulate(tabs,c,mode):
 all0=[z for z in tabs['campaigns']if z['cost']==c and z['method']==mode]
 filt={'full':lambda x:True,'closed':lambda x:x['closed'],'proxy':lambda x:x['last']<='2021-10-06','original':lambda x:x['entry']>'2021-10-06','silver':lambda x:x['case']=='silver','oil':lambda x:x['case']=='oil','other':lambda x:x['case']=='other'}
 for sym in assets:filt[sym]=lambda x,s=sym:x['asset']==s
 for name,fn in filt.items():
  group=[x for x in all0 if fn(x)]
  if not group:continue
  sums={k:sum(v[k]for v in group)for k in ('numAdds','initial','addUSD','firstLot','laterLots','losingAddsUSD','winningAddsUSD','negativeAdds','first','add','carry','exit','decrease','clear','fee','fund','beforeOpen','afterOpen','net')}
  tabs['sleeve'].append(dict(cost=c,method=mode,scope=name,n=len(group),open=sum(not v['closed']for v in group),winner=sum(v['net']>0 for v in group),grossLoss=-sum(min(0.,v['net'])for v in group),**sums))
def runlots():
 if (lots13/'results.json').exists():verify13(lots13);return
 verify13(ledger13)
 lock13(lots13,'lots',__file__,[ledger13,spec13],rules='Per-asset lot ledger. Mark every tranche daily and allocate partial sale within actual price path. FIFO, pro rata and LIFO. Actual sell fees and funding by interval; final open holding marked without artificial sale. Terminal forced bridge separately booked.')
 tables=defaultdict(list);arrays={}
 for c in costs9:
  t=extract(c);baseline=loadp(trial,c,'F')
  for mode in methods:
   data=np.zeros((sum(sum(r['buy']>0 for r in v) for v in t.values()),1409));l=0
   for eid,spell in t.items():
    pnl,_=trace(c,eid,spell,mode,tables);s=spell[0]['i']
    data[l:l+len(pnl),s:s+len(spell)]=pnl;l+=len(pnl)
   np.testing.assert_allclose(data.sum(0),baseline['rows'][:,2]*S,atol=1.e-5)
   arrays[c+'_'+mode]=data
   accumulate(tables,c,mode)
   print(c,mode,l,round(sum(data.sum(1)),2),flush=True)
 store(lots13/'lotPnl.npz',**arrays);seal13(lots13,tables)
if __name__=='__main__':runlots()

