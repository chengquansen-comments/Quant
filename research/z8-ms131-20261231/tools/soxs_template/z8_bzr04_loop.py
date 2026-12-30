"""BZR04–06. Sequential, pre-declared third-sleeve mechanisms and independent refutation."""
from .z8_bzr03_book_r2 import *
import calendar
from collections import Counter
from . import z2_robustness as rb
opt=rt/'loop';check=rt/'counter';audit=rt/'audit'
# Never grant more than the amount approved upstream. No daily rotation.
modes={
 'I':'首次或重新从零申请时，弱于自身均线限制至1.25点，恢复后走原步长',
 'R':'只对本月已有仓退出后的重入执行相同限制',
 'L':'当月末七个日历日从零申请时等新月复核，已有仓不动',
 'Q':'从零买入但已丢失105期第一，限制至1.25点，重回第一或次月复核解除',
 'A':'在均线下暂停所有新增，原仓按需归还，均线上恢复',
 'H':'均线下批准目标减半，每天额外减仓不超过五点',
 'D':'只有均线下且当日105排名落后才按H收缩',
 'V':'按近21期四者下行波动率中位数与赢家下行波动率之比限额，最高100%',
 'X':'正105期月度赢家同时需要近21期为正，按原序递补，否则留现',
 'B':'105期与21期对数收益过半共识，按两者日均标准化累计收益等权排序，只买双正',
 'K':'同月初四资产长势为正者按105期收益除以同期下行波动排序',
 'Z':'对照，第三仓目标全留现，保留被动预留与资金调拨'}
def dirs():return {'BZR03':trial,'BZR04':opt,'BZR05':check}
def loadp(d,c,k):
 return a.eng.load(d/(c+'-'+k+'.npz'))
def readtab(d,n):
 with (d/(n+'.csv')).open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def info(d,c,k):return readtab(d,c+'-'+k+'-intent')
def stats(x,l=0,r=1409):
 v=x['nav'][l:r+1];daily=v[1:]/v[:-1]-1
 cal=x['cal'][a.eng.days[l]:a.eng.days[r]+1];dd=1.-cal/np.maximum.accumulate(cal)
 year=(len(cal)-1)/365.25;rv=x['rows'][l:r];at=int(np.argmax(dd));high=int(np.argmax(cal[:at+1]));resume=np.flatnonzero(cal[at:]>=cal[high])
 hit=[w for w in np.split(dd,np.flatnonzero(dd==0)) if len(w)]
 return a.z.metric(x,l,r)|dict(turn=float(x['turn'][l:r].sum()/year),sharpe=float(np.mean(daily)/np.std(daily,ddof=1)*np.sqrt(252)),sortino=float(np.mean(daily)/max(1.e-12,np.mean(np.minimum(0.,daily)**2)**.5)*np.sqrt(252)),episodes10=sum(max(w)>=.1 for w in hit),deep10=int(sum(dd>=.10)),daysToRecover=int(resume[0]) if len(resume)else -1,longest=max(map(len,hit))-1,tail05=float(np.sort(daily)[:max(1,int(np.ceil(len(daily)*.05)))].mean()),oilBudget=float(rv[:,6].mean()),reserve=float(rv[:,7].mean()),third=float(rv[:,2].sum()*S),core=float(rv[:,:2].sum()*S))
def score(d,k,l=0,r=1409):
 return min(a.z.metric(loadp(d,c,k),l,r)['calmar']for c in COST)
def support():
 hits=[]
 for c in COST:
  t=info(trial,c,'F');px,off=a.rt.panel();seen=set()
  for i,v in enumerate(t):
   if v['winner']=='CASH' or float(v['goal'])<=float(v['held'])+1.e-8:continue
   j=assets.index(v['winner']);m=(v['date'][:7],j);q=i+off
   role='add' if float(v['held'])>1.e-8 else 'reentry' if m in seen else 'first'
   seen.add(m);p=px[q];y=p/px[q-105]-1;d=datetime.date.fromisoformat(v['date'])
   hits.append(dict(cost=c,date=v['date'],role=role,symbol=v['winner'],month=m[0],weak=int(p[j]<np.mean(px[q-19:q+1,j])),lost=int(y[j]<max(y)),late=int((d+datetime.timedelta(days=7)).month!=d.month)))
 write(opt,'support',hits)
class Policy:
 def __init__(self,k,w=21,drop=None):self.k=k;self.w=w;self.drop=drop
 def start(self,b):
  self.b=b;self.seen=set();self.lock=None;self.prev=None
  self.stats=[]
 def decide(self,i,raw,old,recipe,cap):
  b=self.b;d=b.dates[i];month=d[:7];p=b.px[:b.off+i+1,:4];q=p[-1]
  j=recipe.slot;k=self.k;w=self.w;ma=20 if w==21 else w
  if i in b.slot:
   self.lock=None
   if k in ('X','B','K','EX'):
    y=np.log(q/p[-106]);z=np.log(q/p[-1-w])
    scores=y.copy()
    if k=='B':scores=y/np.sqrt(105)+z/np.sqrt(w)
    if k in ('X','B'):scores[(y<=0)|(z<=0)]=-np.inf
    if k=='K':scores/=np.sqrt(np.mean(np.minimum(0,np.diff(np.log(p[-106:]),axis=0))**2,axis=0)).clip(1.e-6)
    if k=='EX':scores[self.drop]=-np.inf
    self.choice=int(scores.argmax()) if scores.max()>0 else -1
  if k in ('X','B','K','EX'):
   j=self.choice;raw,_=a.cap.request(j,cap,old,recipe.info['refund'])
   recipe.info['winner']=assets[j] if j>=0 else 'CASH'
  if j<0:return raw
  if k=='Z':raw[:]=0.;return raw
  held=old[j];goal=raw[j];m=(month,j)
  if held>1.e-8:self.seen.add(m)
  if goal<=1.e-9:return raw
  y=q/p[-106]-1
  weak=q[j]<np.mean(p[-ma:,j]);lost=y[j]<max(y)
  if k in ('I','R','Q'):
   flag=lost if k=='Q' else weak
   if not flag:self.lock=None
   if held<1.e-8 and flag and (k!='R'or m in self.seen):self.lock=m
   if self.lock==m:raw[j]=min(goal,max(held,.0125))
  if k=='L'and held<1.e-8 and (datetime.date.fromisoformat(d)+datetime.timedelta(days=7)).isoformat()[:7]!=month:raw[j]=0.
  if k=='A'and weak:raw[j]=min(goal,held)
  fraction=1.
  if (k=='H' and weak)or(k=='D'and weak and lost):fraction=.5
  if k=='V':
   vol=np.sqrt(np.mean(np.minimum(0,np.diff(np.log(p[-1-w:]),axis=0))**2,axis=0))
   fraction=min(1.,np.median(vol)/max(vol[j],1.e-8))
  if fraction<1:raw[j]=min(goal,max(held-.05,goal*fraction))
  return raw
def runner(d,c,key,policy=None,scene='normal',scale=None,signal='BNO',mode='fund'):
 f=d/(c+'-'+key+'.npz')
 if f.exists():return
 result=run(c,key,signal,mode,policy,scene,scale)
 persist(d,c,key,result)
def stage1():
 assert (trial/'results.json').exists();verify(trial)
 freeze_run(opt,'BZR04',modes,dict(parent=verify(trial),tiers=['I R L Q','A H D V','X B K Z'],decision='first 109 proxy frozen unchanged for all. Start at original 2021-10-06, daily risk check only following joint close, no leverage increase, steps unchanged, funding and actual BZ, no forced clearance. L last 7 calendar days. H-D-V hold at least prior minus 5 points unless core requests lower. MA20, one month 21. B sums log returns divided by sqrt horizon with both positive. No double oil fees.',selection='Joint lower Calmar vs F; if no better still audit leader, Z only cash control. Freeze next pass 15/30 neighbors where applicable, delay, half, stuck, basket rotation, exposure matched, 6+8 PBO all tried, 126/252 ends, DSR, 63-session event blocks, calendar and HYPE, 504 training + 1 skip +126, record no future evidence. Material hurdle +20pp CAGR or 5pp DD.'),[__file__])
 support()
 for k in modes:
  for c in COST:runner(opt,c,k,Policy(k))
 seal(opt,focus=max([k for k in modes if k!='Z'],key=lambda k:score(opt,k)))
if __name__=='__main__':stage1()

