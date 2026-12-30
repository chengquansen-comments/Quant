"""BZW01–02. Model the chosen asset independently of core cash availability."""
from .z8_bzw03_fast import *
from collections import defaultdict
dst=root/'research'
horizons=[1,3,5,10,20]
def market():
 a0=np.load(panel0);z=np.load(feature)
 assert a0['ds'][-1]==z['dates'][0]=='2021-10-06'
 days=list(a0['ds'][:-1])+list(z['dates']);lo=days.index('2021-05-03')
 cl=np.r_[a0['cl'][:-1]*z['px'][0,:4]/a0['cl'][-1],z['px'][:,:4]]
 op=np.r_[a0['op'][:-1]*z['px'][0,:4]/a0['cl'][-1],z['op'][:,:4]]
 px=cl.copy();tr=days.index('2026-04-01');n=len(days);b=inputs()
 fcl=np.zeros(n);fop=fcl.copy()
 for i in range(tr,n):
  px[i,3]=b.mark[i-tr]
  fcl[i]=b.fc[np.searchsorted(b.ft,stamp(days[i]),'right')]
  t=stamp(days[i],True);op[i,3]=b.b[np.searchsorted(b.b[:,0],t),1]
  fop[i]=b.fc[np.searchsorted(b.ft,t,'right')]
 winners={};order=info(trial,'main','F')
 assert len(days)-lo==1410 and tr-lo==1234
 for i in range(lo,n-1):
  if days[i][:7]!=days[i-1][:7] or days[i]=='2021-10-06':
   j=a.cap.winner(cl[i-105],cl[i]);first=i
  if i>=lo+109:assert assets[j]==order[i-lo-109]['winner'] and j>=0
  winners[i]=(j,first)
 return NS(**{k:v for k,v in locals().items() if k in ('days','lo','cl','op','px','tr','n','fcl','fop','winners')})
def ret0(p,i,j,e,cost):
 if e>=p.n or j==3 and i<p.tr<=e:return np.nan
 enter=p.op[i+1,j];exit=p.px[e,j];f=p.fcl[e]-p.fop[i+1] if j==3 and i>=p.tr else 0.
 return (exit*(1-cost)+f)/(enter*(1+cost))-1.
def events(p,c,fee):
 intents=info(trial,c,'F');out=[];seen=set()
 for i,(j,first) in p.winners.items():
  if j==-1:continue
  date=p.days[i];month=date[:7];r=p.cl[i]/p.cl[i-105]-1
  role='proxy';oi=i-p.lo-109
  if oi>=0:
   t=intents[oi];u=float(t['held']);g=float(t['goal'])
   after=float(intents[oi+1]['prior'])if oi+1<len(intents)else float(t['oil'])
   if j==3 and i>=p.tr:after=float(t['oil'])
   role='idle' if max(u,after)<1.e-8 else 'exit' if after<1.e-8 else 'hold' if u>1.e-8 else 'reentry' if (month,j)in seen else 'first'
   if max(u,after)>1.e-8:seen.add((month,j))
  moves={'r'+str(h):p.cl[i,j]/p.cl[i-h,j]-1 for h in horizons}
  targets={'f'+str(h):ret0(p,i,j,i+h,fee)for h in horizons}
  dif=np.diff(np.log(p.cl[i-20:i+1,j]))
  gap=r[j]-max(np.delete(r,j))
  out.append(dict(cost=c,i=i-p.lo,date=date,month=month,asset=assets[j],bz=int(j==3 and i>=p.tr),age=i-first,monthly=int(i==first and date!='2021-10-06'),role=role,r105=r[j],gap=gap,risk=np.std(dif,ddof=1),**moves,**targets))
 return out
def summary(ret):
 x=np.asarray(ret);x=x[np.isfinite(x)];up=x[x>0];dn=x[x<0]
 return dict(n=len(x),avg=np.mean(x)if len(x)else '',median=np.median(x)if len(x)else '',win=np.mean(x>0)if len(x)else '',gain=np.mean(up)if len(up)else '',loss=np.mean(dn)if len(dn)else '',pay=-np.mean(up)/np.mean(dn) if len(up)*len(dn)else '')
def ridge(t):
 # A prediction made in a month can only fit labels closed before that month.
 features=['r105','gap','age','risk','r5','r20']
 allx=np.array([[r[k]for k in features]for r in t],float)
 days=np.array([r['i']for r in t]);month=np.array([r['month']for r in t]);y=np.array([r['f5']for r in t])
 out=[]
 for m in sorted(set(month)):
  sel=month==m;cut=min(days[sel])
  if cut<504:continue
  train=(days+5<cut)&np.isfinite(y);avg=y[train].mean()
  assert max(days[train])+5<cut
  z=(allx-allx[train].mean(0))/np.maximum(allx[train].std(0),1.e-9)
  pred={}
  for name,size in [('slow',4),('fast',6)]:
   x=z[train,:size]
   slope=np.linalg.solve(x.T@x+len(x)*.1*np.eye(size),x.T@(y[train]-avg))
   pred[name]=avg+z[:,:size]@slope
  for i in np.flatnonzero(sel):
   out.append(dict(**t[i],train_n=int(sum(train)),train_through=int(max(days[train])+5),naive=avg,slow=pred['slow'][i],fast=pred['fast'][i]))
 return out
def evaluate(rows,c,model):
 fresh=[r for r in model if np.isfinite(r['f5'])]
 for key in ['all',*assets,'BZUSDT','entry','hold','monthly']:
  for phase in (['all','noBZ'] if key=='all'else ['all']):
   chosen=[r for r in fresh if (phase=='all'or not r['bz']) and (key=='all'or key==r['asset'] or key=='BZUSDT' and r['bz'] or key=='entry'and r['role']in ('first','reentry')or key=='hold'and r['role']=='hold'or key=='monthly'and r['monthly'])]
   if len(chosen)<2:continue
   v=np.array([[r[k]for k in ('f5','slow','fast','naive')] for r in chosen])
   z=v[:,0];sq=(v[:,1:]-z[:,None])**2
   delta=sq[:,0]-sq[:,1];mo=np.array([r['month']for r in chosen]);blocks=np.array([delta[mo==m].sum()for m in sorted(set(mo))]);N=len(blocks)
   ids=np.random.default_rng(20261230).integers(0,N,(2000,(N+2)//3))
   idx=((ids[:,:,None]+np.arange(3))%N).reshape(2000,-1)[:,:N]
   den=np.array([sq[mo==m,0].sum()for m in sorted(set(mo))])
   ci=np.quantile(blocks[idx].sum(1)/den[idx].sum(1),[.025,.975])
   rows['model'].append(dict(cost=c,scope=key,phase=phase,months=N,start=chosen[0]['date'],end=chosen[-1]['date'],n=len(chosen),increment=delta.sum()/sq[:,0].sum(),ciLow=ci[0],ciHigh=ci[1],vsMean=1-sq[:,1].sum()/sq[:,2].sum(),hitSlow=np.mean((v[:,1]>0)==(z>0)),hitFast=np.mean((v[:,2]>0)==(z>0)),up=np.mean(z>0)))
   for sign in (True,False):
    rows['forecast'].append(dict(cost=c,scope=key,phase=phase,positive=int(sign),**summary(z[(v[:,2]>0)==sign])))
def campaign(rows,p,c,k,d):
 fills=readtab(d,c+'-'+k+'-fills')
 tape=[];camp=0;prior=0.
 for r in fills:
  date=r['date'];i=p.days.index(date);before=float(r['old']);after=float(r['qty'])
  assert abs(prior-before)<1.e-6
  if before<1.e-8 and after>1.e-8:camp+=1
  if max(before,after)<1.e-8:continue
  paid=before*(p.fop[i+1]-p.fcl[i])
  carry=before*(float(r['open'])-float(r['mark0']))+paid
  pnl=float(r['pnl']);prior=after
  fields={'r'+str(h):p.cl[i,3]/p.cl[i-h,3]-1 for h in horizons}
  tape.append(dict(key=k,cost=c,id=camp,decision=date,day=r['end'],held=before,after=after,oldUSD=before*float(r['mark0']),newUSD=after*float(r['mark1']),fund=float(r['funding']),fee=float(r['fee']),beforeOpen=carry,fromOpen=pnl-carry,net=pnl,**fields))
 rows['oilDays']+=tape
 for j in range(1,camp+1):
  a0=[r for r in tape if r['id']==j]
  rows['episodes'].append(dict(key=k,cost=c,id=j,start=a0[0]['decision'],entry=a0[0]['day'],end=a0[-1]['day'],closed=int(a0[-1]['after']<1.e-8),n=len(a0),open5=a0[0]['r5'],**{col:sum(r[col] for r in a0)for col in ('net','fee','fund','beforeOpen','fromOpen')}))
 for h in horizons:
  for neg in [True,False]:
   s=[r for r in tape if (r['r'+str(h)]<0)==neg]
   rows['exposure'].append(dict(key=k,cost=c,h=h,negative=int(neg),n=len(s),campaigns=len(set(r['id']for r in s)),**{col:sum(r[col]for r in s)for col in ('net','beforeOpen','fromOpen','oldUSD','newUSD')}))
def market_research():
 proto(dst,'BZW01-02',dict(M='月初独立105期最优正分资产',slow='105期收益、距第二名、月选后年龄、20日波动',fast='slow加5期和20期收益'),dict(primary='次开建仓，持有至第5个收盘，完整双边扣费。未来收益不随月检提前结束。纽约共同日，实际BZ开盘及标记价、按单位收付费。跨上市的标签丢弃。1、3、10、20期旁证。仅作预测，不交易。',stats='满504日后逐月扩展，标准化岭回归，惩罚0.1乘训练数，当月首日以前已结标签；增量为相对slow的平方误差降幅，按连续三个月循环抽块2000次，观察独立事件和全样本外方向。见过的行情。',roles='正式1300期以实际隔日库存变化确认首进和月内重入；独立赢家计分含原109期，10月6日换账重选单列。BZ实际持有段按完全平仓分。'),__file__)
 p=market();rows=defaultdict(list)
 for c,fee in zip(COST,[.001,.003]):
  t=events(p,c,fee);rows['samples']+=t;model=ridge(t);rows['predictions']+=model;evaluate(rows,c,model)
  for key in ['all',*assets,'BZUSDT']:
   pool=[v for v in t if key=='all'or v['asset']==key or key=='BZUSDT' and v['bz']]
   for role in ('all','monthly','first','reentry','hold','entry'):
    sub=[r for r in pool if role=='all'or role=='monthly' and r['monthly']or role==r['role']or role=='entry'and r['role']in('first','reentry')]
    if not sub:continue
    for h in horizons:
     for flag in (-1,0,1):
      sel=[v for v in sub if flag==0 or (v['r5']<0)==(flag<0)]
      rows['conditional'].append(dict(cost=c,scope=key,role=role,h=h,r5sign=flag,months=len(set(r['month']for r in sel if np.isfinite(r['f'+str(h)]))),**summary([r['f'+str(h)]for r in sel])))
  starts=[i for i in p.winners if p.days[i][:7]!=p.days[i-1][:7]]
  for i,e in zip(starts,starts[1:]):
   j=p.winners[i][0]
   if j<0:continue
   r=ret0(p,i,j,e,fee)
   rows['month'].append(dict(cost=c,date=p.days[i],end=p.days[e],asset=assets[j],bz=int(j==3 and i>=p.tr),overlap=int(i< p.lo+109 <e),r5=p.cl[i,j]/p.cl[i-5,j]-1,net=r,runner=ret0(p,i,int(np.argsort(p.cl[i]/p.cl[i-105])[-2]),e,fee)))
  campaign(rows,p,c,'F',trial)
  if (embedded/(c+'-H5BZ.npz')).exists():campaign(rows,p,c,'H5BZ',embedded)
 for name,table in rows.items():write(dst,name,table)
 close(dst,counts={k:len(v)for k,v in rows.items()})
if __name__=='__main__':market_research()

