"""Causal and economic identity checks. Re-read, do not regenerate, parent strategies."""
from .z8_bzw25_withdraw import *
def qa25():
 runs=(pr,d21,d22,d23,d24,d25,pair25,leave25,final25)
 for d in runs:
  check21(d);q=read_json(d/'protocol.json')
  for name,sha in q['data_visibility']['parents'].items():assert verify(R/name)==sha
 verify_parents();prices=market()
 assert a.dates[split21]=='2024-12-31'and a.dates[split21+1]=='2025-01-02'
 assert meta21(d24)['selection']=='24U' and meta21(d24)['winner']=='23M'
 labels=[];imp=[];history=[]
 for c in costs9:
  b=loadp(trial,c,'F');f=loadp(d24,c,'24U')
  for col in ('nav','rows','turn','cal','book','core','goal','third','prior'):np.testing.assert_array_equal(f[col],b[col])
  for stage,specs in [(d21,models21),(d22,models22),(d23,models23),(d24,simple24()[1])]:
   for k,rule in specs.items():
    v=loadp(stage,c,k);v0=meta21(stage)['screen'][k][c]
    proof=a.z.metric(v,0,split21)
    for col in ('calmar','dd','cagr','gross','multiple'):assert abs(proof[col]-float(v0[col]))<1.e-8
    if k in meta21(d24)['aliases']:continue
    rows=readtab(stage,c+'-'+k+'-gate')
    assert len(rows)==1300
    for i,r in enumerate(rows):
     ix=prices.lo+i+109;date=prices.days[ix]
     assert date==r['date']
     z=prices.cl[ix,:4]/prices.cl[ix-105,:4]-1
     lead=int(z.argmax())if z.max()>0 else -1
     assert r['lead']==(assets[lead]if lead>=0 else 'CASH')
     assert float(r['after'])<=float(r['before'])+1.e-10
     if r['flat']=='1'and r['positive']=='1'and rule.entry=='fresh':assert r['asset']==r['lead']
     if k=='22H'and r['old']!='CASH'and float(r['held'])>1.e-8 and z[assets.index(r['old'])]>0:assert r['old']==r['asset']
     if k in ('22H','24T','24F','23M') and r['asset']!=r['base'] and float(r['after'])>1.e-8:
      imp.append({'成本':'主'if c=='main'else'压','版本':k,'决策日':date,'次执行日':a.dates[i+110],'原月检赢家':r['base'],'本轮申请':r['asset'],'当日105期首名':r['lead'],'是否从零申请':r['flat'],'当日信号状态':r['mode'],'实际批准占比%':round(v['third'][i]*100,4),'第三仓当期贡献变化U':round((v['rows'][i+109,2]-b['rows'][i+109,2])*S,2)})
    diff=np.diff(np.log(v['nav']/b['nav']));delta=v['rows'][:,:3]-b['rows'][:,:3]
    for yr in range(2021,2027):
     mask=np.array([v0[:4]==str(yr)for v0 in a.dates[1:]])
     leg=delta[mask].sum(0)*S;history.append(dict(cost=c,key=k,year=yr,relative=np.expm1(diff[mask].sum()),crypto=leg[0],v7=leg[1],third=leg[2]))
    labels.append(dict(cost=c,key=k,n=1300,checked=True))
 for typ in ('pause','repair'):
  z=frozen17();states=states21(typ,5)
  # Compare to independent scalar 20G memory, including when there is no capital.
  for j in range(4):
   mode=0;barrier=0.;hit=-1
   for i in range(1,len(a.dates)):
    px=z['price'][:,j];alert=bool(z['E5'][i,j])
    if mode==2 and (px[i]>=barrier or (i-hit>=5 if typ=='pause'else px[i]>=np.mean(px[max(0,i-19):i+1]))):mode=0
    if mode==1:
     mode=2 if px[i]<px[i-1]and px[i]<barrier else 0
     if mode==2:hit=i
    if mode==0 and alert:mode=1;barrier=z['floor5'][i,j]
    assert mode==states[i,j]
 write(root21,'positions-CN',imp);write(root21,'check',labels);write(root21,'annual',history)
 print('Passed',len(labels),'series, 105 ranking, purchase ceilings, risk states, 24U equivalence, selection window and parents.')
 return runs
if __name__=='__main__':qa25()

