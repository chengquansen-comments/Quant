"""BZW17-20. Incremental tests from the frozen third sleeve; no production state."""
from .z8_bzw16_validate import *
from . import z8_bzw14_16_budget as old16
root17=R/'z8-bzw17-20_20261230'
p0=root17/'00-signals';p1=root17/'01-peak';p2=root17/'02-confirm';p3=root17/'03-tranches';p4=root17/'04-lean';p5=root17/'05-check';p6=root17/'06-audit'
sources17={s:R/('z8-bullion-raw_20261223/BNO.json'if s=='BNO'else 'z8-bn-screen-raw_20261223/'+s+'-proxy.json')for s in assets}
def binding17(p):return root17.parent.parent/'backtest_catalog'/root17.name/p.name/'backtest_record.json'
def valid17(p):
 h=verify(p);r=read_json(p/'protocol.json')
 assert read_json(binding17(p))['artifacts_sha256']=={'protocol.json':digest(p/'protocol.json'),'results.json':h}
 for f,z in r['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==z
 return h
def ready17(p):
 if not (p/'results.json').exists():return False
 valid17(p);return True
def seal17(d,k,arms,parents,src,**note):
 d.mkdir(parents=True,exist_ok=True)
 freeze(d,dict(strategy_id='Z8.BZW'+k,strategy_version='0.1.0',variants={'Z8.BZW'+name+'@0.1.0':v for name,v in arms.items()},baseline='Z8.BZR03-F@0.1.0',controls=[CTRL,'Z8.JLR96@0.1.0','Z8.BZW11@0.1.0','Z8.BZW15@0.1.0'],capital=S,costs=dict(main=.001,stress=.003),windows={'common':['2021-05-03','2026-12-10',1409],'fixedProxy':109,'replay':1300,'prePostHYPE':[1091,318],'bz':175},execution='MS109b, BNO daily signal, BZ minutes and funding per F. Actions only after joint daily cutoff and executed next regular session. Original late/half3/stuck, pledges and unfilled inventory. Pre-May warmup only. First 109 fixed. No production writes.',parameters=note,data_visibility={'code':{Path(n).name:digest(Path(n))for n in [__file__,src,engine9.__file__]},'sources':{str(z.relative_to(R)):verify(z)for z in parents},'volumes':{s:digest(f)for s,f in sources17.items()}},scoring='Predeclare each round before scoring. Screen by lower of dual common-close Calmar vs F; exploratory leader can fail gates. Material objective +20pp CAGR or -5pp calendar DD, dual-cost improvement, 63-session blocks, 126/252 both ends, same exposure, holdouts, delay, local cumulative CSCV PBO and DSR; no automatic promotion.'))
def finish17(d,tabs=None,**kw):
 if tabs:
  for key,t in tabs.items():
   if t:write(d,key,t)
 finish(d,dict(orders=False,forward=0,**kw))
 b=binding17(d);b.parent.mkdir(parents=True,exist_ok=True)
 write_frozen(b,dict(strategy_id=read_json(d/'protocol.json')['strategy_id'],artifacts_sha256={'protocol.json':digest(d/'protocol.json'),'results.json':verify(d)}))
def read17(d):return read_json(d/'results.json')['results']
def prepare17():
 if ready17(p0):return
 check16(rob16);verify13(lots13)
 seal17(p0,'17-event',{'17peak':'盈利高点前后与同持仓非峰日比较'},[lots13,ledger13,trial,rank,decomp,rob16],__file__,question='A final distribution day may show weaker closes, more volume, poor trend efficiency and volatility expansion, but must lead the decline. Event peaks are hindsight only. Real triggers use settled data and actual positive running high-water PnL, never future peak. Freeze four one-day warnings: D down, V down on volume above prior 20 median, E 5-day signed efficiency below 20-day while down and 5d vol above 20d, B below prior five closes. Before peak at -5/-1 and after 1/5 marked only while held. Cluster by campaign. F original 785 or fewer exposure observations, before round 1 supports down/high-volume down/break5 in 51/38/32 main campaigns. Adjacent periods 3/10. R2 requires follow-through vs reclaim. R3 split lots and quantify passive principal recall. Last pass remove state/features or revert. No winner shopping outside frozen arms.')
 p=market();cl=p.cl;dates=p.days;vol=np.zeros_like(cl);worst={};st=p.lo-80
 for j,s in enumerate(assets):
  v=read_json(sources17[s])['chart']['result'][0];u=v['indicators'];data=u['quote'][0]
  offset={datetime.datetime.fromtimestamp(t,datetime.timezone.utc).date().isoformat():k for k,t in enumerate(v['timestamp'])}
  ids=[offset[d]for d in dates[st:]]
  vol[st:,j]=[data['volume'][ix]for ix in ids]
  diff=np.array([u['adjclose'][0]['adjclose'][ix]for ix in ids])/cl[st:,j]-1
  worst[s]=float(max(abs(diff)))
  assert worst[s]<.002 and min(vol[st:,j])>0
 ds=dates[p.lo:];x=cl[p.lo:];N=len(ds)
 signals={};log=np.log(cl);g=np.diff(log,axis=0)
 for h in [3,5,10,20]:
  rr=np.lib.stride_tricks.sliding_window_view(g,h,axis=0)[p.lo-h:]
  signals['r'+str(h)]=rr.sum(2)
  signals['eff'+str(h)]=rr.sum(2)/np.maximum(1e-12,abs(rr).sum(2))
  signals['sd'+str(h)]=rr.std(2,ddof=1)
  signals['floor'+str(h)]=np.lib.stride_tricks.sliding_window_view(cl,h,axis=0)[p.lo-h:-1].min(2)
 signals['relVol']=vol[p.lo:]/np.median(np.lib.stride_tricks.sliding_window_view(vol,20,axis=0)[p.lo-20:-1],2)
 signals['daily']=g[p.lo-1:]
 signals['D']=signals['daily']<0
 signals['V']=signals['D']&(signals['relVol']>1.)
 for h in (3,5,10):
  signals['B'+str(h)]=x<signals['floor'+str(h)]
  signals['E'+str(h)]=signals['D']&(signals['sd'+str(h)]>signals['sd20'])&(signals['eff'+str(h)]<signals['eff20'])
  signals['up'+str(h)]=np.lib.stride_tricks.sliding_window_view(cl,h,axis=0)[p.lo-h:-1].max(2)
 assert all(v.shape==(1410,4)for v in signals.values())
 store(p0/'signals.npz',**signals,price=x,dates=ds,volume=vol[p.lo:])
 tab=defaultdict(list)
 for c in costs9:
  spells=extract(c);samples=load_rows(c)
  for eid,group in spells.items():
   if not int(group[-1]['closed']):continue
   curve=np.cumsum([v['net']for v in group]);pk=int(np.argmax(curve))
   if curve[pk]<=0:continue
   j=assets.index(group[0]['asset']);case=part(group[0])
   tab['peaks'].append(dict(cost=c,id=eid,asset=assets[j],case=case,date=group[pk]['end'],profit=curve[pk],giveback=curve[pk]-curve[-1],remaining=len(group)-pk-1,actionable=int(pk<len(group)-1)))
   for idx,row in enumerate(group[:-1]):
    i=row['i']+1
    if i>=1409:continue
    if samples[i]['asset']!=assets[j]:continue
    tab['timeline'].append(dict(cost=c,id=eid,case=case,date=ds[i],asset=assets[j],offset=idx-pk,knownProfit=curve[idx],peakSoFar=max(curve[:idx+1]),f5=samples[i]['f5'],**{f:float(v[i,j]) for f,v in signals.items()}))
  for kind in ['all','other']:
   active=[z for z in tab['timeline']if z['cost']==c and z['peakSoFar']>0 and (kind=='all'or z['case']=='other')]
   for shift in (-5,-1,0,1,5):
    subset=[r for r in active if r['offset']==shift]
    if subset:tab['profile'].append(dict(cost=c,scope=kind,offset=shift,n=len(subset),**{key:np.median([q[key]for q in subset])for key in ['r5','r20','sd5','sd20','relVol','eff5','eff20']}))
   for name in ('D','V','E5','B5'):
    # First alerts: do not count several consecutive days as separate warnings.
    seen={};alerts=[]
    for r in active:
     if r[name] and np.isfinite(r['f5']) and seen.get(r['id'],-100)+5<=r['offset']:alerts.append(r);seen[r['id']]=r['offset']
    peaks=[z for z in tab['peaks']if z['cost']==c and z['actionable']and z['giveback']>0 and (kind=='all'or z['case']=='other')]
    early=[z for z in peaks if any(y['id']==z['id']and -4<=y['offset']<=0 and y[name] for y in active)]
    tab['signals'].append(dict(cost=c,scope=kind,key=name,peaks=len(peaks),early=len(early),days=sum(r[name]for r in active),eligible=len(active),clusters=len(set(y['id']for y in alerts)),**empirical([y['f5'] for y in alerts])))
 finish17(p0,tab,quotesMaxGap=worst)
@lru_cache(None)
def frozen17():
 valid17(p0);return dict(np.load(p0/'signals.npz'))
def dual17(d,k):
 return min(a.z.metric(loadp(d,c,k),0,1409)['calmar'] for c in costs9)
def decision17(d,keys):
 scores={k:dual17(d,k)for k in keys}
 top=max(scores,key=scores.get)
 finish17(d,winner=top,lower=scores,reference=dual17(trial,'F'))
class Gate17:
 def __init__(self,rule):self.rule=rule;self.z=frozen17()
 def start(self,b):self.b=b;self.active={};self.log=[];self.rel=0.;self.cashBack=0.
 def record(self,i,q,units,pl,closes):
  for j,s in enumerate(assets):
   end=units[s]
   if end<=1.e-10:self.active.pop(j,None);continue
   old=q.get(s,0.)
   if old<=1.e-10:self.active[j]=NS(pnl=0.,peak=0.,seed=end,last=i-1,high=0.,mode=0,level=0.,age=0,reclaim=0,head=0.)
   st=self.active[j];assert st.last==i-1
   if old>1.e-10:st.seed*=min(1.,end/old)
   st.last=i;st.pnl+=pl[s];st.peak=max(st.peak,st.pnl);st.high=max(st.high,self.z['price'][109+i+1,j])
   st.head=st.seed*closes[s][i+1]/S
 def signal(self,st,j,idx):
  return int(self.z[self.rule][idx,j]) if st.peak>0 else 0
 def protect(self,st,mode,held,goal):
  return min(goal,max(.75*held,held-.025)) if mode else goal
 def adjust(self,i,prior,deploy,eq,cap,reserve,passive):
  self.cashBack=0.
  self.log[-1]['released']=self.cashBack
  return passive
 def decide(self,i,raw,old,recipe,cap):
  j=recipe.slot;self.rel=0.;signal=0;gross=pnl=peak=head=0.
  if j>=0:
   gross=raw[j]
   if old[j]>1.e-10:
    st=self.active[j];assert st.last==i-1
    pnl=st.pnl;peak=st.peak;head=st.head
    assert head<=old[j]+1.e-9
    signal=self.signal(st,j,i+109)
    raw[j]=self.protect(st,signal,old[j],gross)
    self.rel=max(0.,gross-raw[j])
    assert -1.e-10<=raw[j]<=gross+1.e-10
  self.log.append(dict(i=i,date=self.b.dates[i],asset=assets[j]if j>=0 else 'CASH',held=old[j]if j>=0 else 0.,seed=head,pnl=pnl,peak=peak,mode=signal,before=gross,after=gross-self.rel,blocked=self.rel,released=0.))
  return raw
def play17(d,c,k,policy,scene='normal',minute=False):
 stem=k if scene=='normal'else k+'-'+scene
 key=c+'-'+stem
 if (d/(key+'.npz')).exists():return
 parent=engine9.hooked
 def hook(fn,original,b):
  s=parent(fn,original,b);tok='        bz.row(i,recipe,old,row,target,units,cl,op,d)'
  if tok in s:
   assert s.count(tok)==1
   s=s.replace(tok,tok+'\n        assert abs(carry_cost)<1.e-9\n        bz.policy.record(i,q,units,pl,d.cl)')
   token='        reserve+=passive'
   assert s.count(token)==1
   s=s.replace(token,"        passive=bz.policy.adjust(i,prior,deploy,eq,cap,reserve,passive)\n"+token)
  return s
 events=[];original=a.tape.flowdetail
 def observe(y):
  v=original(y)
  if minute:events.append(a.intra.capture(y))
  return v
 with patch.object(engine9,'hooked',hook),patch.object(a.tape,'flowdetail',observe):
  v=run(c,stem,'BNO','fund',policy,scene=scene)
 combo,x,_,layer=v
 assert len(policy.log)==1300
 np.testing.assert_allclose(combo['rows'][109:,2]*S,x['book'][:,3]+x['book'][:,16],atol=1.e-8)
 assert min(x['book'][:,4]/S-x['prior'])>-1.e-8
 assert min(x['book'][:,4]/S-x['third'])>-1.e-8
 if minute:
  assert len(events)==1;mm=a.intra.finish(c,x,events[0])
  np.testing.assert_allclose(a.guard.pressures(x['core'],x['decision'][:,22],1.3,.45,.15),mm['end_stress'],atol=1.e-8)
  assert max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
  store(d/(key+'-minutes.npz'),**mm)
 write(d,key+'-gate',policy.log)
 persist(d,c,stem,v)
def first17():
 prepare17()
 if ready17(p1):return
 variants={'17D':'收跌','17V':'收跌且量高于此前20日中位数','17E':'收跌且5期波动高于20期、5期有向效率低于20期','17B':'跌破此前5个收盘低点'}
 seal17(p1,'17',variants,[p0,trial],__file__,hypothesis='After positive episode PnL high water, warnings limit new exposure and trim up to 25% of inventory or 2.5pp daily, tighter limit wins. Restore along the original path on no warning. Retain all negative results. Highest lower Calmar among alarms goes to confirmation tests; F remains binding benchmark.')
 for k,rule in zip(variants,['D','V','E5','B5']):
  for c in costs9:play17(p1,c,k,Gate17(rule))
 decision17(p1,variants)
if __name__=='__main__':first17()

