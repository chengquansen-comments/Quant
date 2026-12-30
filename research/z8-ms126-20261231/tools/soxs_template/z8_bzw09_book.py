"""BZW09–12. Frozen research family; previous market and book paths are immutable."""
from .z8_bzw608_report import *
from . import z8_bzr03_book_r2 as engine9
from functools import lru_cache
from unittest.mock import patch
import time
folder=R/'z8-bzw09-12_20261230'
plan9=folder/'00-plan';atime=folder/'01-clock';books=folder/'02-book';scenes9=folder/'03-check';review9=folder/'04-audit'
families={'09':'额度扩张须多等一日，已有仓照旧，今日额度仍为上限',
'10':'已有仓位按扣双程费用后的浮盈相对20日波动分步开放新增',
'11':'从零申请独立按波动、低开、尾损三项相对自身历史的最严比例缩小首笔',
'12':'10和11分别控制持有期间加仓与从零首笔，不叠乘',
'10gate':'已有仓只查是否覆盖双程费用，盈利后原步长',
'11vol':'仅首笔波动率','11gap':'仅首笔低开风险','11tail':'仅首笔历史左尾',
'12short':'12用15/45日风险期','12long':'12用30/90日风险期'}
costs9=['main','stress'];mains9=['09','10','11','12']
def bind9(p):
 return folder.parent.parent/'backtest_catalog'/folder.name/p.name/'backtest_record.json'
def seal9(p,tables=None,**kwargs):
 if tables:
  for k,v in tables.items():
   if v:write(p,k,v)
 finish(p,dict(orders=False,forward=0,**kwargs))
 q=bind9(p);q.parent.mkdir(parents=True,exist_ok=True)
 write_frozen(q,dict(strategy_id=read_json(p/'protocol.json')['strategy_id'],artifacts_sha256={'protocol.json':digest(p/'protocol.json'),'results.json':verify(p)}))
def lock9(p,tag,details,parents,src):
 p.mkdir(parents=True,exist_ok=True)
 freeze(p,dict(strategy_id='Z8.BZW'+tag,strategy_version='0.1.0',variants={'Z8.BZW'+k+'@0.1.0':v for k,v in families.items()},baseline='Z8.BZR03-F@0.1.0',controls=[CTRL,'Z8.JLR96@0.1.0','Z8.BZW08X-P5@0.1.0'],windows={'full':['2021-05-03','2026-12-10',1409],'fixedProxy':109,'original':1300,'HYPE':[1091,318],'BZ':175},capital=75000,costs=dict(main=.001,stress=.003),data_visibility=dict(files={Path(f).name:digest(Path(f))for f in [__file__,src,engine9.__file__]},sources={str(d.relative_to(R)):verify(d)for d in parents}),execution='2021-05-03首收盘归一。前109期代理既有目标全部不变。10月6日按原冻结交接后做政策对照。只用当日已完结共同收盘数据，次开订单，原双核与三仓审批、半仓旧义务处理和资金费不变。按BNO产生油信号及风险输入，BZ上市后原F的实际行情和资金费及分钟被动单模拟。',parameters=details,scoring='首要BZW12相对F的主压较低共同Calmar，年化、日历回撤、换手和固定账户归因并列。主压同向，增量年化20点或回撤降低5点作为重大改善筛选。Z2稳健性全门槛。历史研究，不晋级。'))
def ready9(d):
 if not (d/'results.json').exists():return False
 h=verify(d);assert read_json(bind9(d))['artifacts_sha256']==dict(zip(['protocol.json','results.json'],[digest(d/'protocol.json'),h]))
 for f,v in read_json(d/'protocol.json')['data_visibility']['files'].items():assert digest(Path(__file__).with_name(f))==v
 return True
@lru_cache(3)
def self_risk(window=20):
 early=np.load(panel0);source=np.load(feature)
 cl=np.r_[early['cl'][:-1]*source['px'][0,:4]/early['cl'][-1],source['px'][:,:4]]
 op=np.r_[early['op'][:-1]*source['px'][0,:4]/early['cl'][-1],source['op'][:,:4]]
 daily=np.diff(np.log(cl),axis=0);gap=np.minimum(0.,np.log(op[1:]/cl[:-1]))
 def measure(x,g,h):
  short=x[-h:];left=3*h if h!=252 else 252
  tail=-np.sort(x[-left:],axis=0)[:int(math.ceil(left*.1))].mean(0)
  return np.stack([short.std(0,ddof=1),np.mean(g[-h:]**2,0)**.5,tail],axis=1)
 result=[]
 for i in range(len(cl)-1301,len(cl)-1):
  # Index i-1 of log differences ends on signal day i.
  x=daily[i-252:i];g=gap[i-252:i];assert len(x)==252
  ref=measure(x,g,252);cur=measure(x,g,window)
  result.append(np.column_stack([cur,ref,np.minimum(1.,ref/np.maximum(cur,1.e-12))]))
 return np.stack(result)
def init9():
 if ready9(plan9):return
 verify_study()
 notes=dict(hypothesis='额度恢复与当月赢家机会可能错位；区分持有、批准新增和实际转为风险三件事。新增需以自己的已有浮盈吸收成本，从零一笔限制尾部风险。反例包括反弹损失、资金腾挪、固定缩仓及日期集中。',
 release='以budget作双核及上游许可后的可申请额度，不当成实际转账。区分0转正、原有正额扩大、持平、收缩。按同一资产连续赢家段、同月配对5期标签，0转正以完整独立事件与起始日计；报告额度与库存时差、后续实际账面、标签非重叠、剔除焦点段、事件贡献和同段循环置换。',
 formulas='09 有新增时限制到上一日额度，存量不削，若本日核心收回仍优先。10 以现有当腿收盘相对实际平均成本收益减双边费用，除以20日对应信号日对数收益标准差，裁剪0至1，乘原可增步长。已持部分不主动减。11 日波动标准差20、开盘相对前收负对数跳空均方根20、60日最差10%日跌幅对数均值，分别与252期历史对应量比值取倒数上限1，三者取严，限从零首单，下个申请依原规则。原目标步长首2.5点后5点。10门槛和11单项仅归因，12为预定主试，15与30日邻域。无调整入篮及核准额度。',
 tests='已见样本，无独立前瞻。BZW12验收，09-11作归因。原1300期额外单日延迟、第三仓半量、积压；12双成本同风险诊断及分仓静态配平。连续63期贡献、交叉去最大及前三、年度、双端126/252、同预留现金、主压全组合与分腿贡献、剔除SLV/BZ两段、逐资产、扩展504训练+一日隔离+126，累计BZR/BZW可复用本地族去重6/8块PBO及DSR。不改主试，不以资金转移冒充工具择时。原压力验收不足不晋级。')
 lock9(plan9,'09-12',notes,[trial,addon,embedded,extra0,decomp,validation,rank,opt,check],__file__)
 rows=[]
 for c in costs9:
  t=load_rows(c)[109:]
  for h in [15,20,30]:
   x=self_risk(h)
   for role in ['first','reentry','hold']:
    for col,q in enumerate(['vol','gap','tail','worst']):
     idx=[i for i,r in enumerate(t)if r['role']==role and r['goal']>r['held']+1.e-8]
     w=[x[i,assets.index(t[i]['asset']),6:]for i in idx];w=np.array(w)
     v=w[:,col] if col<3 else w.min(1)
     rows.append(dict(cost=c,window=h,role=role,feature=q,n=len(v),reduced=int(sum(v<1)),full=int(sum(v>=1)),months=len({t[i]['month']for i,f in zip(idx,v)if f<1}),mean=np.mean(v)))
 seal9(plan9,dict(support=rows))
class Permission:
 def __init__(self,k,c):
  self.k=k;self.c=c;self.r=self_risk({'12short':15,'12long':30}.get(k,20))
 def start(self,b):self.b=b;self.prev=0.;self.log=[];self.seen=set()
 def decide(self,i,raw,old,recipe,cap):
  j=recipe.slot;k=self.k
  previous=self.prev;self.prev=cap
  if j<0:return raw
  assert len(self.log)==i
  oldq=old[j];goal=raw[j];profit,pace=self.b.approved
  month=self.b.dates[i][:7],j
  if oldq>1.e-8:self.seen.add(month)
  orig=max(0.,min(goal-oldq,pace));state=('hold'if oldq>1.e-8 else 'reentry'if month in self.seen else 'first')if orig>1.e-8 else 'none'
  r=self.r[i,j];fraction=1.;fees=.002 if self.c=='main'else .006
  if orig>1.e-8:
   if k=='09':fraction=min(1.,max(0.,previous-oldq)/orig)
   if state=='hold' and (k.startswith('10')or k.startswith('12')):
    fraction=float(profit>fees)if k=='10gate'else float(np.clip((profit-fees)/max(r[0],1.e-8),0,1))
   if state!='hold' and (k.startswith('11')or k.startswith('12')):
    fraction=r[{'11vol':6,'11gap':7,'11tail':8}[k]] if k in ('11vol','11gap','11tail')else min(r[6:])
   if fraction<1.:raw[j]=oldq+orig*fraction
  assert raw[j]<=goal+1.e-10 and raw[j]+1.e-10>=min(oldq,goal)
  self.log.append(dict(date=self.b.dates[i],asset=assets[j],role=state,budget=cap,prev=previous,held=oldq,profit=profit,raw=goal,step=pace,request=orig,approved=orig*fraction,fraction=fraction,vol=r[0],gap=r[1],tail=r[2],volFactor=r[6],gapFactor=r[7],tailFactor=r[8]))
  return raw
def simulate9(path,c,key,case='normal',intraday=False):
 name=key if case=='normal'else key+'-'+case
 f=c+'-'+name
 if (path/(f+'.npz')).exists():return
 prior=engine9.hooked
 def hook(fn,original,b):
  s=prior(fn,original,b)
  token='        raw=bz.order(i,raw,old,recipe,cap)'
  if token in s:
   assert s.count(token)==1
   s=s.replace(token,"""        activeSym=symbols[recipe.slot] if recipe.slot>=0 else None
        markGain=cl[activeSym]/basis[activeSym]-1. if activeSym in basis and q.get(activeSym,0.)>0 else 0.
        bz.approved=(markGain,.025 if last<=1.e-10 else .05)
"""+token)
  return s
 policy=Permission(key,c);traces=[];flow=a.tape.flowdetail
 def observe(y):
  out0=flow(y)
  if intraday:traces.append(a.intra.capture(y))
  return out0
 with patch.object(engine9,'hooked',hook),patch.object(a.tape,'flowdetail',observe):
  z=run(c,name,'BNO','fund',policy,scene=case)
 combo,x,t,layer=z;assert len(policy.log)==1300
 if key=='F':
  x0=loadp(trial,c,'F')
  for col in ('nav','cal','turn','rows','book','goal','approval','core','third'):
   np.testing.assert_allclose(x0[col],combo.get(col,x.get(col,t.get(col))),atol=1.e-9,rtol=1.e-11)
  assert max(abs(min(v['held'],v['raw'])+v['approved']-r['goal'])for v,r in zip(policy.log,layer.journal))<1.e-9
 assert min(x['book'][:,4]/S-x['prior'])>=-1.e-9
 if intraday:
  assert len(traces)==1
  mm=a.intra.finish(c,x,traces[0])
  np.testing.assert_allclose(a.guard.pressures(x['core'],x['decision'][:,22],1.3,.45,.15),mm['end_stress'],atol=1.e-8)
  assert max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
  store(path/(f+'-minutes.npz'),**mm)
 write(path,f+'-permission',policy.log)
 if key=='F':store(path/(f+'.npz'),control=np.array([True]))
 else:persist(path,c,name,z)
def series9():
 init9()
 if not ready9(books):
  lock9(books,'10-12',dict(scope='Frozen main, diagnostics and neighbors. F rerun solely to recover historical cost basis, assert existing paths and requested grants exactly.'),[plan9,trial],__file__)
  for k in ['F','09','10','11','12','12short','12long','10gate','11vol','11gap','11tail']:
   for c in costs9:simulate9(books,c,k,intraday=k=='12')
  seal9(books,primary='12')
 if not ready9(scenes9):
  lock9(scenes9,'12-check',dict(scenarios=['single','stuck','half3'],focus='12',reference='F reuse original scene data'),[plan9,books,check],__file__)
  for s in ['single','half3','stuck']:
   for c in costs9:simulate9(scenes9,c,'12',s)
  seal9(scenes9,scope='execution stress')
if __name__=='__main__':series9()

