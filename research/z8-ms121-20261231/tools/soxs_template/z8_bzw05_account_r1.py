"""BZW05. Separate continuous, unlevered account for the selected monthly instrument."""
from .z8_bzw04_match import *
from .z8_bzr06_audit import match
from collections import defaultdict
out=root/'unit-r1'
def replay(p,h,fee,delay=0):
 # Fractions only reset at a new target. No capital timing or orders from the two cores.
 nav=[1.];q=np.zeros(4);prior=(-1,0.);trace=[];amt=[];turn=[];requested=[]
 for i,(j,first)in p.winners.items():
  before=nav[-1];signal=1. if j>=0 else 0.
  if h and j>=0 and p.cl[i,j]<p.cl[i-h,j]:signal=.5
  requested.append((j,signal))
  if delay:j,signal=requested[-2] if len(requested)>1 else (-1,0.)
  if i==p.tr-1:assert q[3]==0.
  op=p.op[i+1]
  credit=q[3]*(p.fop[i+1]-p.fcl[i])if i>=p.tr else 0.
  eq=before+q@(op-p.px[i])+credit
  v=q*op;qty=q.copy()
  if (j,signal)!=prior or v.sum()>eq+1.e-10:
   qty[:]=0
   if j>=0:
    available=eq-fee*(v.sum()-v[j])
    sign=1. if signal*available>=v[j] else -1.
    invest=signal*(available+sign*fee*v[j])/(1+signal*sign*fee)
    qty[j]=invest/op[j]
  traded=abs(qty-q)@op;eq-=traded*fee
  assert abs(qty@op)<=eq+1.e-9 and min(qty)>=0,(p.days[i],j,v,qty,eq,op,credit)
  post=qty[3]*(p.fcl[i+1]-p.fop[i+1])if i>=p.tr else 0.
  nav.append(eq+qty@(p.px[i+1]-op)+post)
  assert nav[-1]>0
  amt.append(qty@op/eq);turn.append(traded/before)
  trace.append(dict(date=p.days[i],held=assets[j]if j>=0 else 'cash',target=signal,opening=amt[-1],end=nav[-1],rate=nav[-1]/before-1,turn=turn[-1],fund=(credit+post)/before))
  q=qty;prior=(j,signal)
 return np.array(nav),np.array(amt),np.array(turn),trace
def annual(v):
 g=(v[-1]/v[0])**(365.25/2047)-1;dd=max(1-v/np.maximum.accumulate(v));return dict(cagr=g,dd=dd,calmar=g/dd,multiple=v[-1]/v[0])
def evaluate_all():
 proto(out,'BZW05',dict(Hold='正分最高者连续1倍持有，月初换标',h5='5期方向转负改为50%，转非负恢复100%，状态变化时调仓，若资金费扣除后实仓超出本金则开盘缩回本金上限',h3='3期相邻',h10='10期相邻',delay='多等一次共同决策'),dict(inputs=[verify(same),verify(embedded),verify(dst)],method='诊断账户，无双核调拨，无杠杆，不择优。共同收盘判定，次开按可用净值比例成交。无被动排队假设，无跨月强平。每日现金息为零，BZ结算原始资金费。连续账本末日按市价计，申购最低金额与数量取整不计；日收盘指标单列。匹配对照比较单位净损益按平均开盘名义等比例缩小。'),__file__)
 p=market();tables=defaultdict(list);buckets={}
 for c,fee in zip(COST,[.001,.003]):
  for delay in (0,1):
   for h in ([0,5]if delay else [0,3,5,10]):
    v,amt,turn,trace=replay(p,h,fee,delay);k='h'+str(h)if h else 'Hold'
    if not h:orig=v;level=np.mean(amt)
    share=np.mean(amt)/level
    matched=np.cumprod(np.r_[1.,1+share*np.diff(orig)/orig[:-1]])
    stats0=annual(v)
    tables['unit'].append(dict(cost=c,key=k,lag=delay,**stats0,gross=np.mean(amt),matchedCAGR=annual(matched)['cagr'],relativeMatched=v[-1]/matched[-1]-1,turn=sum(turn)*365.25/2047,days=sum(turn>0)))
    for r in trace:tables['unitDays'].append(dict(cost=c,key=k,lag=delay,**r))
    if delay==0:buckets[c,k]=np.diff(v)/v[:-1]
    if h==5:
     for sym in assets+['BZ']:
      ids=np.array([r['held']==sym if sym!='BZ'else r['held']=='BNO'and r['date']>='2026-04-01'for r in trace])
      tables['unitAttribution'].append(dict(cost=c,lag=delay,symbol=sym,n=sum(ids),deltaLog=sum(np.diff(np.log(v/orig))[ids])))
  pair=readtab(same,'fit');name=[r['key']for r in pair if r['cost']==c][-1]
  for k,d in [('F',trial),('E',trial),('JLR96',trial),('H5BZ',embedded),(name,same),('A5',embedded),('H3',embedded),('H5',embedded),('H10',embedded),('H5lag',embedded),('F-single',check)]:
   x=loadp(d,c,k);y=loadp(check,c,'F-single') if k in ('H5lag','F-single') else loadp(trial,c,'F')
   phases={'delayed':(109,1409)}if k in ('H5lag','F-single')else dict(a.spans,listed=(1234,1409))
   for phase,(l,r)in phases.items():tables['joint'].append(dict(cost=c,key=k,phase=phase,**stats(x,l,r),relative=(x['nav'][r]/x['nav'][l])/(y['nav'][r]/y['nav'][l])-1))
   if k in ('H3','H5','H10','A5','H5BZ'):
    inc=np.diff(np.log(x['nav']/y['nav']));inc[abs(inc)<1.e-11]=0
    events={a.dates[i]:float(inc[i:i+63].sum()) for i in range(0,1409,63)}
    d0=rb.concentration(events)
    for width in (126,252):
     for tail in (False,True):
      w=rb.windows(a.dates,x['nav'],y['nav'],width,tail);d0[str(width)+('T'if tail else 'H')]=w['wins']/w['count']
    tables['robust'].append(dict(cost=c,key=k,**d0,**match(x,y),ex1=np.expm1(inc.sum()-max(events.values()))))
   if k in ['H5','F','A5','H3','H10']:buckets[c,'book'+k]=np.diff(x['nav'])/x['nav'][:-1]
  fv=loadp(embedded,c,'H5BZ');sv=loadp(same,c,name)
  dif=np.diff(np.log(fv['nav']/sv['nav']));mask=np.array(['2026-05-29'<=date<='2026-08-11'for date in a.dates[:-1]])
  for k,d in [('F',trial),('H5BZ',embedded),(name,same)]:
   f=readtab(d,c+'-'+k+'-fills')
   for m in ['04','05','06','07','08','12','total']:
    ix=[v for v in f if m=='total'or v['date'][5:7]==m]
    tables['oil'].append(dict(cost=c,key=k,month=m,gross=real(d,c,k),net=sum(float(v['pnl'])for v in ix),fee=sum(float(v['fee'])for v in ix),fund=sum(float(v['funding'])for v in ix),H5vsMatched=np.expm1(dif.sum()),removeCampaign=np.expm1(dif[~mask].sum())))
  for k,d in [('F',trial),('H5BZ',embedded)]:
   t=readtab(dst,'episodes')
   profit=sum(float(q['net']) for q in t if q['cost']==c and q['key']==k)
   assert abs(profit-sum(float(q['pnl'])for q in readtab(d,c+'-'+k+'-fills')))<1.e-7
 for scope,keys in [('unit',['Hold','h3','h5','h10']),('joint',['bookF','bookA5','bookH3','bookH5','bookH10'])]:
  x={c:np.stack([buckets[c,k] for k in keys],1)for c in COST}
  for b in (6,8):tables['pbo'].append(dict(scope=scope,blocks=b,pbo=rb.audit.pbo(x,b,keys)['pbo']))
  for c in COST:
   for j,k in enumerate(keys):tables['dsr'].append(dict(scope=scope,cost=c,key=k,**rb.dsr(x[c],j,len(keys))))
 for k,rows in tables.items():write(out,k,rows)
 close(out,counts={k:len(v)for k,v in tables.items()})
if __name__=='__main__':evaluate_all()

