"""BZW06–08: closed-day winner diagnostics. Read-only dependencies, no production code."""
from .z8_bzw06_report import verify_all
from .z8_bzw05_account_r1 import *
from . import z8_bzw05_account_r1 as solo
from collections import Counter,defaultdict
import math,inspect,hashlib,zipfile
home=R/'z8-bzw06-08_20261230'
prep=home/'00-freeze';decomp=home/'01-phase';risk=home/'02-risk';validation=home/'03-test'
targets=('first','hold','reentry')
keys=['H','F','A','A3','A10','B']
def binding(d):return home.parent.parent/'backtest_catalog'/home.name/d.name/'backtest_record.json'
def complete(d,**what):
 finish(d,dict(orders=False,forward=0,**what))
 q=binding(d);q.parent.mkdir(parents=True,exist_ok=True)
 write_frozen(q,dict(strategy_id=read_json(d/'protocol.json')['strategy_id'],artifacts_sha256={'protocol.json':digest(d/'protocol.json'),'results.json':verify(d)}))
def save(d,tab,**kw):
 for name,records in tab.items():
  if records:write(d,name,records)
 complete(d,counts={n:len(t)for n,t in tab.items()},**kw)
def spec(d,key,parameters,sources=(),code=None):
 d.mkdir(exist_ok=True,parents=True)
 freeze(d,dict(strategy_id='Z8.'+key,strategy_version='0.1.0',baseline='Z8.BZW05-Hold@0.1.0',controls=[CTRL,'Z8.BZR03-F@0.1.0','Z8.JLR96@0.1.0'],variants={'Z8.BZW06-'+k+'@0.1.0':v for k,v in dict(H='原赢家',F='原5期转负半仓',A='两段减速或5与20同时为负',A3='3与20',A10='10与20',B='只看5与20同负').items()}|{'Z8.BZW08-'+k+'@0.1.0':k for k in ('role','phase','structure')},parameters=parameters,capital='独立1倍，原三仓只读固定75000 U决策状态',costs={'main':.001,'stress':.003},windows=['2021-05-03','2026-12-10',1409,109,1300,175],data_visibility=dict(files={p.name:digest(p)for p in [Path(__file__),Path(code or __file__)]},parents={p.name:verify(p)for p in sources}),execution='纽约共同收盘，下一实际纽约开盘。BNO复权为信号，4月1日锚后以BZ成交标记及实际资金费估值，独立账户无盘口排队。延迟再等一个共同决策。旧账本持有义务按原版。',scoring='分布预测先比留后CRPS、均值误差、胜率Brier及左尾分位损失。经济诊断以双成本较低Calmar为主，不升级。'))
def plan():
 if (prep/'results.json').exists():verify(prep);return
 verify_all()
 spec(prep,'BZW06-08',dict(
 question='短期增速下降是否先于深跌，能否在已知仓位身份后增加独立信息；真正衰退应当在其他资产和其他阶段也伴随更差的未来收益或左尾。',
 population='逐月105期正收益第一，原10月6日交接口径。首109期只看赢家；身份按收盘同资产库存与目标，还未卖完不视为从零。月内已实际持有后再从零申请算重入，跨月带入计已持有。首进和重入不由未来成交定义。',
 decomposition='BZW07 累加0-5、5-20、20-60、60-105段对数收益，105期分值变化拆新增与滚出。按各段正对数之和占比衡量上涨贡献。预警A=(近5期日均低于前15且20低于前40)或(5和20同负)，邻域3/10替代5。B同负，F只看5。',
 episodes='按连续赢家区间重置运行高点，每次跌离高点首次触到10%、20%各记一次，完全收复后重开。计前5期是否警报、首次至触线距离，另报峰值前5期、次开已跳空、活跃持仓日与误报。布油看BNO，单列执行合约。跨胜出段/临界数据不倒推。剔除整段白银2025年8月到2026年3月和布油2026年4月至8月、12月，另逐资产留出。',
 forecast='BZW08 主标签次开到第5收盘净回报，身份和收益分列，辅以1/10/20，持有另计今收至未来收盘含隔夜。原窗口标签复用，不跨BZ上市。按月扩展，先504期，首日前已结标签，3个月分块抽样2000次，非重叠5日全部相位、滚动504及逐资产移除。尾风险为最差10%均值、10%分位、跌5%概率。复用快慢模型。经验分布按全体→同身份→同身份阶段收缩，先验20个观测，邻域10/40。结构模型在同身份内按分段速度和滚动基数相似度加权，历史标准化高斯核，带宽1，无资产标签，权重与均值、胜率、盈亏比、左尾用同一分布。主评估在有申请的三种身份上对照只含身份模型。',
 validation='A/B 信号经济证伪，独立持仓从1倍向0.5倍每期最多移动25点，解除对称，换标按当前许可。单开诊断不调双核，复用Hold与h3/5/10，不寻优。126/252、双向对齐、6/8块PBO、DSR、63期分组撤回、同暴露现金配平、滞后一日、按年与去案例；原窗口全为已见。禁止把局部PBO当作全家族结果。'),
 [dst,out,trial,rank,embedded])
 complete(prep,inputs='BZW01–05 verified')
def feature0(p,i,j):
 q=np.log(p.cl[:i+1,j]);L=lambda h:q[-1]-q[-1-h]
 a5=L(5);a20=L(20);a60=L(60);a105=L(105)
 pieces=np.array([a5,a20-a5,a60-a20,a105-a60])
 assert abs(sum(pieces)-a105)<1e-11
 speeds=pieces/[5,15,40,45]
 fresh=L(5);lost=q[-106]-q[-111]
 assert abs(a105-(q[-6]-q[-111])-fresh+lost)<1e-11
 sig={}
 for h in [3,5,10]:
  dec=L(h)/h<(a20-L(h))/(20-h) and a20/20<(a60-a20)/40
  sig['A'if h==5 else 'A'+str(h)]=int(dec or L(h)<0 and a20<0)
 sig.update(B=int(a5<0 and a20<0),F=int(a5<0))
 phase=('expired'if a105<=0 else 'fall'if a5<0 and a20<0 else 'bounce'if a20<0 else 'pullback'if a5<0 else 'slower'if speeds[0]<speeds[1] else 'rise')
 return dict(phase=phase,**sig,**dict(zip(['d5','d15','d40','d45'],pieces)),**dict(zip(['s5','s15','s40','s45'],speeds)),r60=np.expm1(a60),recentShare=sum(np.maximum(0,pieces[:2]))/max(sum(np.maximum(0,pieces)),1e-12),rolloff=-lost,change5=fresh-lost,price=p.cl[i,j],d20dd=1-p.cl[i,j]/max(p.cl[i-19:i+1,j]))
def sample(p,c):
 prev=[r for r in readtab(dst,'samples')if r['cost']==c];ins=info(trial,c,'F');seen=set();seg=0;res=[]
 for n,(i,(j,begin))in enumerate(p.winners.items()):
  assert j>=0
  row=prev[n];date=p.days[i];asset=assets[j];key=(row['month'],asset)
  assert row['date']==date and row['asset']==asset and int(row['i'])==n
  if n==0 or asset!=res[-1]['asset']:seg+=1
  role='proxy';held=goal=0.
  if n>=109:
   rr=ins[n-109];held=float(rr['held']);goal=float(rr['goal'])
   assert rr['date']==date and rr['winner']==asset
   if held>1e-8:seen.add(key)
   role=('hold' if held>1e-8 else 'reentry' if key in seen else 'first') if goal>1e-8 else ('exit' if held>1e-8 else 'idle')
  x=feature0(p,i,j)
  assert abs(np.log1p(float(row['r105']))-sum(x['d'+h]for h in ('5','15','40','45')))<1e-10
  case='silver'if asset=='SLV'and '2025-08'<=date[:7]<='2026-03'else'oil'if asset=='BNO'and i>=p.tr else 'other'
  r=dict(cost=c,i=n,date=date,month=date[:7],asset=asset,case=case,spell=seg,role=role,legacy=row['role'],held=held,goal=goal,age=int(row['age']),**x)
  r.update({k:float(row[k])for k in ('r105','r5','r20','risk','gap','f1','f3','f5','f10','f20')})
  fee=.001 if c=='main' else .003
  if np.isfinite(r['f5']):
   assert abs(r['f5']-ret0(p,i,j,i+5,fee))<1.e-10
   cash=p.fcl[i+5]-p.fcl[i] if j==3 and i>=p.tr else 0.
   r['carry']=(p.px[i+5,j]*(1-fee)+cash)/p.px[i,j]-1
   r['overnight']=(p.op[i+1,j]+(p.fop[i+1]-p.fcl[i]if j==3 and i>=p.tr else 0.))/p.px[i,j]-1
  else:r['carry']=r['overnight']=np.nan
  res.append(r)
 return res
def episodes(p,t,cut):
 out=[];high=-1.;blocked=False;peak=0
 for i,r in enumerate(t):
  if not i or r['spell']!=t[i-1]['spell'] or r['price']>=high:
   high=r['price'];peak=i;blocked=False
  if blocked or r['price']>high*(1-cut):continue
  blocked=True
  for k in ['F','A','A3','A10','B']:
   def warns(end):return [u for u in range(max(0,end-5),end)if t[u]['spell']==r['spell'] and t[u][k]]
   before=warns(i);prior=warns(peak+1);j=assets.index(r['asset'])
   v=before[0]if before else i
   action=p.lo+v+1
   out.append(dict(key=k,level=cut,asset=r['asset'],case=r['case'],spell=r['spell'],peak=t[peak]['date'],cross=r['date'],peakToHit=i-peak,depth=1-r['price']/high,atPeak=t[peak][k],inPeak5=len(prior)>0,inPrev5=len(before)>0,first=t[v]['date']if before else '',lead=i-v,earliest=p.days[action]if before else '',openDD=1-p.op[action,j]/high if before else '',previous=t[i-1][k],atHit=r[k],atPeakHeld=t[peak]['held'],hitHeld=r['held']))
 return out
def phase_run():
 plan()
 if (decomp/'results.json').exists():verify(decomp);return
 spec(decomp,'BZW06-07',dict(rule='00-freeze',dates='All scored sessions, common close. Peak5 includes peak. Prev5 excludes crossing. Role from prior inventory and approved goal.'),[prep])
 p=market();tables=defaultdict(list)
 for c in COST:
  obs=sample(p,c);tables['features']+=obs
  tables['changes']+=[r for r in obs if r['role']!=r['legacy']]
  if c!='main':continue
  for level in [.10,.20]:
   tables['breaches']+=episodes(p,obs,level)
  for k in ('F','A','A3','A10','B'):
   for sub in ('all','other','silver','oil'):
    pool=[r for r in obs if sub=='all'or r['case']==sub];flags=[r for r in pool if r[k]and np.isfinite(r['f5'])]
    a0=[r for r in pool if np.isfinite(r['f5'])and not r[k]]
    for level in [.10,.20]:
     b=[r for r in tables['breaches']if r['key']==k and r['level']==level and (sub=='all'or r['case']==sub)]
     tables['detection'].append(dict(key=k,scope=sub,level=level,days=len(pool),episodes=len(b),warned=sum(q['inPrev5'] for q in b),aroundPeak=sum(q['inPeak5']for q in b),alerts=len(flags),other=len(a0),pLoss5Flag=sum(q['f5']<=-.05 for q in flags)/max(1,len(flags)),pLoss5Off=sum(q['f5']<=-.05 for q in a0)/max(1,len(a0)),meanFlag=np.mean([r['f5']for r in flags]),meanOff=np.mean([r['f5']for r in a0])))
 save(decomp,tables)
if __name__=='__main__':phase_run()

