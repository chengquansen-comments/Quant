"""BZW30. Minimize adverse scenario regret by design, separately lock a fallback."""
from .z8_bzw26_switch import *
from collections import defaultdict,Counter
def train30(d,c,k,case='normal'):
 stem=k if case=='normal'else k+'-'+case
 x=loadp(d,c,stem)
 b=loadp(trial,c,'F')if case=='normal'else loadp(check,c,'F-'+case)
 dx=np.diff(np.log(x['nav'][:split21+1]/b['nav'][:split21+1]))
 dx[abs(dx)<1.e-11]=0
 def speed(v):return np.expm1(v/(a.eng.days[split21]/365.25))
 vals={case:speed(sum(dx))}
 if case=='normal':
  best=max([0.]+[sum(dx[i:i+63])for i in range(0,split21,63)])
  vals['exBest']=speed(sum(dx)-best)
  vals['noSep']=speed(sum(v for i,v in enumerate(dx)if a.dates[i][:7]!='2024-09'))
 return vals
def robust30():
 assert good26(d29)
 if good26(d30):return
 freeze26(d30,'30',r30,[protocol26,d29,trial,d22,pair25,check],__file__,dict(role='Actively build fractional legacy exposure, horizon votes and hybrid. Rank using ONLY joint-close information through Dec 2024. Compare five equally binding stress conditions under both costs: annualized relative growth, delayed, half, omit best 63 and Sep 2024. Maximize minimum, F fallback at zero. No variant re-selection after late segment. Existing 22H included in reports only.',inventory='When a challenge displaces an eligible incumbent, 30S caps old stock at half current budget and its actual remaining size. 30V votes across three horizons and keeps the leader while positive on two. 30R retains the smaller of half and the challenger dissent share. If old quantity remains, unable to fund replacement from unfilled sale.'))
 for k,cfg in r30.items():
  for c in cost26:
   for case in ['normal','single','half3']:play26(d30,c,k,cfg,case)
 locked=[];floors={}
 for k in ['22H',*r30]:
  z=[]
  for c in cost26:
   for case in ('normal','single','half3'):
    d=(d22 if case=='normal'else pair25) if k=='22H'else d30
    vals=train30(d,c,k,case)
    for kind,v in vals.items():
     locked.append(dict(key=k,cost=c,condition=kind,annualRelative=v))
     z.append(v)
  floors[k]=min(z)
 lead=max(r30,key=lambda k:floors[k])
 print('minimax',floors,'probe',lead,flush=True)
 seal26(d30,dict(training=locked),robustScores=floors,probe=lead,selection=lead if floors[lead]>0. else 'F')
def proof30():
 assert good26(d30)
 if good26(gate30):return
 k=read_json(d30/'results.json')['results']['probe'];model=r30[k]
 arms0={k:model,'30low':replace(model,h=84),'30high':replace(model,h=126),'30noOil':model,'30withdraw':model}
 freeze26(gate30,'30-check',arms0,[d30,check,trial,d22,leave25],__file__,dict(focus=k,purpose='Locked confirmation. Actual replays of removal of BNO, Sep 2024 nomination, execution stuck and neighbors. No parameter changes based on results. Verify minute envelope.'))
 for c in cost26:
  for tag in ('30low','30high'):play26(gate30,c,tag,arms0[tag])
  play26(gate30,c,k,model,'stuck')
  play26(gate30,c,'30noOil',model,omit=3)
  play26(gate30,c,'30withdraw',model,withdraw=True)
  play26(gate30,c,k,model,minute=True)
  x=loadp(gate30,c,k);y=loadp(d30,c,k)
  for name in ['nav','rows','cal','book','turn','core','goal','third','prior']:np.testing.assert_array_equal(x[name],y[name])
 seal26(gate30,lead=k)
if __name__=='__main__':robust30();proof30()

