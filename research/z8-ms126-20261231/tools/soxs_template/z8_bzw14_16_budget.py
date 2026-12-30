"""BZW14–16: bounded causal conversion test, independently numbered."""
from .z8_bzw13_space import *
from . import z8_bzw09_book as driver9
base16=R/'z8-bzw14-16_20261230';run16=base16/'01-embedded';rob16=base16/'02-audit'
rates={'14':1.,'15':1.,'15tight':.75,'15loose':1.25}
def q16(d):return base16.parent.parent/'backtest_catalog'/base16.name/d.name/'backtest_record.json'
def config(d,k,src,parents,notes):
 d.mkdir(parents=True,exist_ok=True)
 freeze(d,dict(strategy_id='Z8.BZW'+k,strategy_version='0.1.0',variants={'Z8.BZW'+name+'@0.1.0':h for name,h in rates.items()},baseline='Z8.BZR03-F@0.1.0',controls=[CTRL,'Z8.JLR96@0.1.0','Z8.BZW11@0.1.0'],capital=S,costs={'main':.001,'stress':.003},windows={'common':['2021-05-03','2026-12-10',1409],'unchanged':109,'replay':1300,'BZ':175},execution='Original MS109b common close, next NY open, original funding, lots, delays, partial fills, returns and locked inventories. ETF signal BNO, mapped BZ performance. No intraday trading decisions.',parameters=notes,data_visibility={'sources':{str(q.relative_to(R)):verify(q)for q in parents},'code':{Path(n).name:digest(Path(n))for n in [__file__,src,engine9.__file__]}},scoring='15 primary vs F. Dual common-close lower Calmar, 20pp CAGR or 5pp DD, sensitivity to costs, calendar DD, gross match, 63-return concentration, ex episodes, 6/8-block PBO, DSR, rolling and expanding walk-forward, 126/252 both ends and delayed execution. No promotion.'))
def done16(d,tables=None):
 if tables:
  for k,v in tables.items():write(d,k,v)
 finish(d,dict(forward=0,orders=False))
 q=q16(d);q.parent.mkdir(parents=True,exist_ok=True)
 write_frozen(q,dict(strategy_id=read_json(d/'protocol.json')['strategy_id'],artifacts_sha256={'protocol.json':digest(d/'protocol.json'),'results.json':verify(d)}))
class Campaign:
 def __init__(self,k):
  self.k=k;self.m=rates[k];self.sigma=self_risk(20)[:,:,0]
 def start(self,b):
  self.b=b;self.state={};self.audit=[]
 def record(self,i,q,units,pl,closes):
  # Only at settlement. No return from this period can affect the decision at i.
  for j,s in enumerate(assets):
   end=units[s]
   if end<=1.e-10:
    self.state.pop(s,None);continue
   price=self.b.px[self.b.off+i+1,j]
   if q.get(s,0.)<=1.e-10:
    self.state[s]=NS(profit=0.,peak=0.,size=0.,risk=self.sigma[i,j]*np.sqrt(5)*self.m,upper=price,low=price,floor=1.,last=i-1)
   st=self.state[s];assert st.last==i-1
   st.profit+=pl[s];st.peak=max(st.peak,st.profit);st.size=max(st.size,end*closes[s][i+1]);st.last=i
   st.upper=max(st.upper,price)
 def decide(self,i,raw,old,recipe,cap):
  j=recipe.slot;note=dict(i=i,date=self.b.dates[i],asset=assets[j]if j>=0 else 'CASH',old=old[j]if j>=0 else 0.,raw=raw[j]if j>=0 else 0.,profit=0.,peak=0.,peakNom=0.,risk=0.,draw=0.,stress=0.,floor=1.,repair=0.,allowed=1.,goal=0.,cut=0.,blocked=0.)
  if j>=0 and old[j]>1.e-10:
   st=self.state[assets[j]];assert st.last==i-1
   now=self.b.px[i+self.b.off,j]
   draw=max(0.,st.peak-st.profit);risk=max(1.e-12,st.size*st.risk);ratio=draw/risk
   scale=1.-.75*np.clip(ratio-1.,0.,1.)
   if scale<1 and st.floor==1:st.low=now
   st.floor=min(st.floor,scale)
   repair=0.;level=st.floor
   if st.floor<1. and self.k!='14':
    st.low=min(st.low,now)
    repair=np.clip((now-st.low)/max(1.e-12,st.upper-st.low),0.,1.)
    if now>=st.upper and ratio<=1.:repair=1.
    level=min(scale,st.floor+(1.-st.floor)*repair)
    if level>=1.-1.e-10:st.floor=level=1.
   past=raw[j]
   if level<1.:
    raw[j]=min(past,max(old[j]-.05,st.size/S*level))
   assert 0.<=raw[j]<=past+1.e-10 and raw[j]+1.e-10>=min(past,old[j]-.05)
   note.update(profit=st.profit,peak=st.peak,peakNom=st.size,risk=risk,draw=draw,stress=ratio,floor=st.floor,repair=repair,allowed=level,cut=max(0.,min(old[j],past)-raw[j]),blocked=max(0.,past-max(raw[j],old[j])))
  note['goal']=raw[j]if j>=0 else 0.
  self.audit.append(note);return raw
def launch16(c,k,case):
 stem=k if case=='normal'else k+'-'+case
 tag=c+'-'+stem
 if (run16/(tag+'.npz')).exists():return
 prior=engine9.hooked
 def hook(fn,orig,b):
  s=prior(fn,orig,b);tok='        bz.row(i,recipe,old,row,target,units,cl,op,d)'
  if tok in s:
   assert s.count(tok)==1
   s=s.replace(tok,tok+'\n        assert abs(carry_cost)<1.e-9\n        bz.policy.record(i,q,units,pl,d.cl)')
  return s
 pol=Campaign(k);traces=[];pay=a.tape.flowdetail
 def observe(y):
  v=pay(y)
  if case=='normal' and k=='15':traces.append(a.intra.capture(y))
  return v
 with patch.object(engine9,'hooked',hook),patch.object(a.tape,'flowdetail',observe):
  z=run(c,stem,'BNO','fund',pol,scene=case)
 combo,x,t,l=z;assert len(pol.audit)==1300
 np.testing.assert_allclose(x['book'][:,3]+x['book'][:,16],combo['rows'][109:,2]*S,atol=1.e-8)
 assert min(x['book'][:,4]/S-x['prior'])>-1.e-8
 if k=='15'and case=='normal':
  assert len(traces)==1
  mm=a.intra.finish(c,x,traces[0])
  np.testing.assert_allclose(a.guard.pressures(x['core'],x['decision'][:,22],1.3,.45,.15),mm['end_stress'],atol=1.e-8)
  assert max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
  store(run16/(tag+'-minutes.npz'),**mm)
 write(run16,tag+'-risk',pol.audit)
 persist(run16,c,stem,z)
def execute16():
 if (run16/'results.json').exists():verify(run16);return
 verify13(oracle13)
 config(run16,'14-16',__file__,[oracle13,trial,check,review9],dict(precheck='Post-entry exit oracle outside focal spells exceeds 20pp under both costs. 17/18 baseline episodes exceed 1 risk unit, 7/8 reach 2. BZW13 outcomes are visible; no independent validation claim.',
 hypothesis='Price trends with a large cumulative loss or giveback need a cap on all inventory even when new funds become available. Protect unreleased cash and respect prior inventory until filled.',
 trigger='Per-instrument funded lifecycle. Peak realized plus unrealized net third PnL from first fill (including commissions, signed funding, excluding V7 transfer) minus current cumulative PnL. Divide by high water marked notional times 20-close signal volatility frozen at entry times sqrt(5). Reset on confirmed flat only. First risk check after one settled position. Target budget fraction fades from 1 at one risk unit to .25 at two. At most five additional percentage points cut per day subject to faster core recalls. Original entry steps.',
 variants='14 keeps worst fraction until flat. 15 repairs proportional to price recovery off the post-breach low to campaign high, capped by remaining dollar pressure. Subject to normal approvals. 15tight and 15loose multiply frozen risk units by .75 or 1.25. 16 is portfolio comparison and execution stress. First 109 proxy unchanged; normal through full original 1300 and single, half3, stuck in original 1300. All interventions in research only.'))
 for k in rates:
  for c in costs9:launch16(c,k,'normal')
 for scene in ('single','half3','stuck'):
  for c in costs9:launch16(c,'15',scene)
 done16(run16)
if __name__=='__main__':execute16()

