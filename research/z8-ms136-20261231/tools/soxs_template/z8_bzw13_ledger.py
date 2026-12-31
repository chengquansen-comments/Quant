"""Z8.BZW13. Forensic reconstruction of locked paths, no new strategy or orders."""
from .z8_bzw12_report import *
import json,math,hashlib,zipfile
root13=R/'z8-bzw13_20261230'
spec13=root13/'00-plan';ledger13=root13/'01-ledger';lots13=root13/'02-lots';oracle13=root13/'03-space'
methods=['proportional','FIFO','LIFO']
masks={'silver':('SLV','2025-08-01','2026-03-31'),'oil':('BNO','2026-04-01','2026-12-10')}
def catalog13(p):return root13.parent.parent/'backtest_catalog'/root13.name/p.name/'backtest_record.json'
def verify13(p):
 h=verify(p)
 assert read_json(catalog13(p))['artifacts_sha256']=={'protocol.json':digest(p/'protocol.json'),'results.json':h}
 for f,sha in read_json(p/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==sha
 return h
def lock13(p,k,src,parents,**params):
 p.mkdir(exist_ok=True,parents=True)
 freeze(p,dict(strategy_id='Z8.BZW13-'+k,strategy_version='0.1.0',baseline='Z8.BZR03-F@0.1.0',controls=[CTRL,'Z8.JLR96@0.1.0'],variants={'Z8.BZW13-'+q+'@0.1.0':q for q in ['fees','first','adds','campaign','cutAdds','exit','avoidFirst','allLots','dailyFloor']},capital=S,windows={'common':['2021-05-03','2026-12-10',1409],'proxy':109,'original':1300,'HYPE':318,'BZ':175},costs=dict(main=.001,stress=.003),execution='Historical ledger only; NY signal followed by next common open. Preserve original actual fund movements, approval, funding and confirmed fill residuals; hypothesized early exit marked at next open less cost. Fixed 75000 U path, re-compound only recorded incremental PnL. Not executable or forward.',data_visibility=dict(code={Path(n).name:digest(Path(n))for n in (__file__,src)},parents={str(q.relative_to(R)):verify(q)for q in parents}),parameters=params,scoring='Dual costs. Opportunity only. Use both full and focus-excluded results, daily calendar drawdown and common Calmar. No automatic promotion.'))
def seal13(p,tables,**notes):
 for k,rows in tables.items():
  if rows:write(p,k,rows)
 finish(p,dict(observations={k:len(v)for k,v in tables.items()},forward=0,orders=False,**notes))
 dest=catalog13(p);dest.parent.mkdir(parents=True,exist_ok=True)
 write_frozen(dest,dict(strategy_id=read_json(p/'protocol.json')['strategy_id'],artifacts_sha256={'protocol.json':digest(p/'protocol.json'),'results.json':verify(p)}))
def plan13():
 if (spec13/'results.json').exists():verify13(spec13);return
 assert ready9(review9)
 lock13(spec13,'plan',__file__,[review9,trial,rank,feed,decomp,dst,out,atime,books],questions='Are losses due to the first purchase, later additions, existing stock or the actual unwind? Can a post-entry risk budget plausibly add 20pp CAGR or 5pp calendar DD reduction out of sample?',
 accounting='An episode begins with an actual positive fill from zero, ends on complete flat, including rotations and forced bridge, open inventory remains marked at cutoff. No resetting at calendar boundaries. One lot per net filled buy decision. Pro rata sales primary; FIFO and LIFO sensitivity. Two independent additive views: entry cohorts through disposal, and daily trade components. Kept units close-to-close; sold units previous mark to sell with costs; first/add fills to close with entry fees. Funding belongs to each unit until disposed. Include early 109, pre/post, all episode details. Reconcile to all daily F third and total rows. No real account data.',
 cases=masks,robustness='Withdraw whole campaigns starting on focus dates, not just the worst day; repeat without each instrument, top positive episodes, top three, years. Mark open episode. Also separate frozen last 1300 days. Use a deliberately optimistic cash replacement at same core, no benefit from redeploying principal.',
 bounds='Skip every losing addition independently including its share of future inventory, costs and terminal sales. Alternative skip losing first lots or entire losing campaigns. Optimal halt of all further adds or a single irrevocable next-open exit per campaign, including newly avoided adds. No action before first purchase for the latter. Choose ex post max USD within each campaign; apply perfect decisions then rebuild full calendar. Also daily loss deletion as extreme upper envelope, not realizable. First deletion with retained later purchases is diagnostic only.',
 decision='Continue to BZW14–16 if the opportunity tied to additional purchases or one liquidation per campaign can reach +20 percentage points CAGR or 5 points less DD under both costs with gains still material outside focus episodes. If not, document which bound limits the case. Historical diagnostic, no parameter search.')
 seal13(spec13,{})
def stage13():
 plan13()
 if (ledger13/'results.json').exists():verify13(ledger13);return
 lock13(ledger13,'ledger',__file__,[spec13,trial],replay='Extract original positions, use pre proxy expressed in previous-close units and post original marked end exposure. No trade inference from changes in weights. Forced bridge at final settlement. BZ actual recorded inventory, execution and paid funding. Explicit split of sale and retained units.')
 p=market();ds=p.days[p.lo:];assert list(ds)==list(a.dates)
 tables=defaultdict(list);stock={}
 for c in costs9:
  x=loadp(trial,c,'F');meta=info(trial,c,'F');f=.001 if c=='main'else .003
  bz={r['date']:r for r in readtab(trial,c+'-F-fills')}
  q=np.zeros(4);active={};episode=0;daily=np.zeros((1409,8))
  for i in range(1409):
   b=p.lo+i;j,first=p.winners[b];assert j>=0
   now=ds[i];after=ds[i+1];old=q.copy();q=np.zeros(4)
   # The legacy proxy stores end shares valued at the PRIOR close.
   if i<109:q[j]=S*x['rows'][i,6]/p.cl[b,j]
   else:
    q[j]=S*x['rows'][i,6]/p.px[b+1,j]
    v=meta[i-109]
    assert v['winner']==assets[j] and v['date']==now
    np.testing.assert_allclose(old@p.px[b],S*float(v['prior']),atol=1.e-6)
    assert float(v['fin'])==0.
   if now in bz:
    z=bz[now];assert j==3
    np.testing.assert_allclose([old[3],q[3]],[float(z['old']),float(z['qty'])],atol=1.e-8)
    q[3]=float(z['qty'])
   for h in range(4):
    before=old[h];end=q[h]
    if abs(before-end)<1.e-10:end=q[h]=before
    if max(before,end)<1.e-10:continue
    sym=assets[h];isBZ=h==3 and b>=p.tr
    if isBZ:assert now in bz
    buy=max(0.,end-before);sold=max(0.,before-end);stay=min(before,end)
    if before==0.:
     episode+=1;active[h]=episode
    eid=active[h];m0=p.px[b,h];m1=p.px[b+1,h];op=p.op[b+1,h]
    fill=float(bz[now]['limit']) if isBZ else op
    cash=float(bz[now]['funding'])if isBZ else 0.
    fc=p.fcl[b+1]-p.fcl[b] if isBZ else 0.
    openfund=p.fop[b+1]-p.fcl[b] if isBZ else 0.
    rest=stay*fc;piece=cash-rest
    if buy==sold==0:assert abs(piece)<1.e-6;rest=cash
    kept=stay*(m1-m0)+rest
    bought=buy*(m1-fill-f*fill)+(piece if buy>0 else 0.)
    sale=sold*(fill-m0-f*fill)+(piece if sold>0 else 0.)
    bridge=end*m1*f if i==108 else 0.;sale-=bridge
    fee=(buy+sold)*fill*f+bridge
    net=before*(m1-m0)+(end-before)*(m1-fill)-fee+cash
    assert abs(net-kept-bought-sale)<1.e-6
    if isBZ:assert abs(net-float(bz[now]['pnl']))<1.e-6
    firstbuy=bought if before==0 else 0.;increase=bought-firstbuy
    daily[i]+=[firstbuy,increase,kept,sale,fee,cash,net,end*m1]
    goal=float(meta[i-109]['goal'])if i>=109 and h==j else (end*m0/S if i<109 else 0.)
    move='first'if not before else 'add'if buy>0 else 'exit'if not end else 'trim'if sold else 'hold'
    if i==108:move='bridge'
    ct=before*(op-m0+openfund)
    tables['daily'].append(dict(cost=c,id=eid,i=i,date=now,end=after,asset=sym,instrument='BZUSDT'if isBZ else sym,stage=move,forced=int(i==108),winner=assets[j],goal=goal,old=before,post=end,buy=buy,sold=sold,held=stay,close0=m0,close1=m1,opening=op,fill=fill,fee=fee,fund=cash,keepFunding=rest,newFunding=piece if buy else 0.,saleFunding=piece if sold else 0.,first=firstbuy,add=increase,carry=kept,exit=sale,net=net,beforeOpen=ct,afterOpen=net-ct,openExitNet=ct-before*op*f,bridge=bridge,postNominal=end*m1,priorNominal=before*m0,closed=int(end==0 or i==108)))
    if i==108 or not end:del active[h];q[h]=0.
   if i==108:assert not q.any()
  y=x['rows'][:,2]*S
  err=daily[:,6]-y
  assert max(abs(err))<1.e-5,(c,np.argmax(abs(err)),err[np.argmax(abs(err))],np.flatnonzero(abs(err)>1.e-5)[:8])
  np.testing.assert_allclose(daily[:,:4].sum(1),y,atol=1.e-5)
  np.testing.assert_allclose(daily[109:,4],x['book'][:,17],atol=1.e-5)
  np.testing.assert_allclose(daily[109:,7],x['book'][:,5],atol=1.e-5)
  np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],(x['rows'][:,:2].sum(1)+daily[:,6]/S),atol=1.e-10)
  print(c,episode,max(abs(err)),daily.sum(0)[:7],flush=True)
  stock[c]=daily
  tables['qa'].append(dict(cost=c,days=len(y),episodes=episode,open=len(active),maxDailyError=max(abs(err)),third=sum(y),bridge=S*x['bridge'][2],fund=daily[:,5].sum(),fee=daily[:,4].sum()))
 store(ledger13/'components.npz',**stock);seal13(ledger13,tables)
if __name__=='__main__':stage13()

