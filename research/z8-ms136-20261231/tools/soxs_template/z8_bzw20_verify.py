"""Independently check the final stripped rule and translate per-trade diagnostics."""
from .z8_bzw20_audit import *
def independent():
 globaldata=frozen17()
 for p in (p0,p1,p2,p3,p4,p5,pa,p6):
  valid17(p)
  spec=read_json(p/'protocol.json')
  for src,sha in spec['data_visibility']['sources'].items():assert verify(R/src)==sha
  for asset,hsh in spec['data_visibility']['volumes'].items():assert digest(sources17[asset])==hsh
 labels=[];rows=[];episodes=[];credits=[]
 for c in costs9:
  t=readtab(p4,c+'-20G-gate');b=loadp(trial,c,'F');x=loadp(p4,c,'20G')
  y=globaldata['price'];pricerec=market()
  np.testing.assert_allclose(y,pricerec.cl[pricerec.lo:],rtol=1.e-12)
  lastName='';watch=None;protect=None;seq=0
  for r in t:
   i=int(r['i']);dt=r['date'];j=assets.index(r['asset']);pos=float(r['held']);flag=0;cutoff=i+109
   if pos<=1.e-10 or r['asset']!=lastName:
    watch=protect=None
   lastName=r['asset']
   if pos>1.e-10:
    px=y[cutoff-20:cutoff+1,j];daily=np.log(px[1:]/px[:-1])
    def e(z):return float(z.sum())/max(abs(z).sum(),1.e-12)
    alert=px[-1]<px[-2] and np.std(daily[-5:],ddof=1)>np.std(daily,ddof=1) and e(daily[-5:])<e(daily)
    assert int(alert)==globaldata['E5'][cutoff,j]
    if protect is not None:
     barrier,until=protect
     if i>=until or px[-1]>=barrier:protect=None
     else:flag=2
    if not flag and watch is not None:
     barrier=watch;watch=None
     if px[-1]<px[-2] and px[-1]<barrier:
      flag=2;protect=(barrier,i+5);seq+=1
    if not flag and alert:watch=float(min(px[:-1][-5:]));flag=1
   assert int(r['mode'])==flag,(c,dt,r['mode'],flag)
   before=float(r['before']);after=float(r['after'])
   expected=min(before,max(pos*.75,pos-.025))if flag==2 else before
   assert abs(expected-after)<1.e-10
   if flag==2:
    rows.append({'成本':'主'if c=='main'else'压','序号':seq,'信号资产':r['asset'],'收盘决定日':dt,'执行日':a.dates[cutoff+1],'支撑线':round(protect[0],5),'决策收盘价':round(y[cutoff,j],5),'原有实持占比%':round(pos*100,4),'风险限制前申请%':round(before*100,4),'限制后申请%':round(after*100,4),'实际已批准目标%':round(x['third'][i]*100,4),'已盈利过':int(float(r['peak'])>0)})
  for rule in ['18S','19P','19A','19R','20G','20A']:
   v=loadp(paths20[rule],c,rule)
   dx=np.diff(np.log(v['nav']/b['nav']));t0=readtab(paths20[rule],c+'-'+rule+'-gate')
   for eid,camp in extract(c).items():
    # Decision-date window; on a rotation row the whole-book interval may contain both assets.
    ix=[r['i']for r in camp if r['i']>=109]
    if not ix:continue
    changes=[t0[i-109]for i in ix if float(t0[i-109]['blocked'])>1.e-9]
    delta=(v['rows'][ix,:3]-b['rows'][ix,:3]).sum(0)*S
    episodes.append(dict(cost=c,key=rule,id=eid,asset=camp[0]['asset'],first=camp[0]['date'],end=camp[-1]['end'],restrictions=len(changes),firstRestrict=changes[0]['date']if changes else '',relative=np.expm1(sum(dx[ix])),crypto=delta[0],semi=delta[1],third=delta[2]))
   for year in sorted(set(z[:4]for z in a.dates[1:])):
    mask=np.array([z[:4]==year for z in a.dates[1:]])
    diff=(v['rows'][mask,:3]-b['rows'][mask,:3]).sum(0)*S
    credits.append(dict(cost=c,key=rule,year=year,crypto=diff[0],semi=diff[1],third=diff[2],relative=np.expm1(sum(dx[mask]))))
  labels.append(dict(cost=c,periods=1300,verified=1300,alerts=seq,volumeEqual=True))
 tables={'checks':labels,'20G-decisions-CN':rows,'episodes':episodes,'annual-delta':credits}
 for key,v in tables.items():write(root17,key,v)
 print(labels)
if __name__=='__main__':independent()

