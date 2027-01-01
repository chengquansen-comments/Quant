from pathlib import Path
import csv,statistics,math,json,hashlib,datetime
p=Path(__file__).resolve().parent
def read(q):return json.loads(q.read_bytes())
def sha(q):return hashlib.sha256(q.read_bytes()).hexdigest()
for folder in ('a','j','pressureA','pressureJ'):
 q=p/folder
 paths=read(q/'backtest_record.json')['artifacts_sha256']
 for k,v in paths.items():assert sha(q/(k+'.json'))==v
 result=read(q/'results.json')
 assert result['protocol_sha256']==paths['protocol']
 for row in q.glob('*.csv'):assert sha(row)==result['artifacts_sha256'][row.name]
def get(folder,f,**kw):
 with (p/folder/(f+'.csv')).open(encoding='utf-8-sig') as file:
  return [v for v in csv.DictReader(file)if all(v[k]==str(x) for k,x in kw.items())]
b='185EM';a='213A';j='231J'
def vol(y):return statistics.stdev(v/u-1 for u,v in zip(y,y[1:]))*math.sqrt(252)
def drawdown(x):
 hi=x[0];dd=0
 for y in x:
  hi=max(hi,y);dd=max(dd,1-y/hi)
 return dd
def same(u,v):assert math.isclose(u,float(v),abs_tol=1.e-9,rel_tol=1.e-9),(u,v)
metrics={};nav={};out=[];risk=[]
for family in ('a','j'):
 proto=read(p/family/'protocol.json')
 assert proto['capital']==75000 and proto['costs']=={'main':.001,'stress':.003}
 for q in get(family,'metrics',ref=b):
  metrics[family,q['key'],q['cost'],q['mode'],q['phase']]=q
 for q in get(family,'nav'):
  if q['key']in (b,a,j):
   nav.setdefault((family,q['key'],q['cost'],q['mode']),[]).append((q['day'],float(q['nav'])))
for c in ('main','stress'):
 base=nav['j',b,c,'raw']
 assert base==nav['a',b,c,'raw']==nav['j',b,c,'risk']
 dates=[t for t,v in base]
 assert [dates[i]for i in (0,109,922,1091,1409)]==['2021-05-03','2021-10-06','2024-12-31','2025-09-05','2026-12-10']
 target=vol([v for t,v in base[109:923]])
 for k,folder in [(b,'j'),(a,'a'),(j,'j')]:
  for method in ('raw','matched'):
   m='risk'if k==j and method=='matched' else 'raw'
   x=nav[folder,k,c,m]
   assert [t for t,v in x]==dates
   data=[v for t,v in x];gap=vol(data[109:923])/target-1
   if method=='matched':assert abs(gap)<=.005
   if k==a:assert abs(gap)<=.0024
   for ph in ('actual','dual','post','late','native94','full'):
    q=metrics[folder,k,c,m,ph];s=dates.index(q['first']);e=dates.index(q['end'])
    pref=data[s:e+1]
    length=(datetime.date.fromisoformat(dates[e])-datetime.date.fromisoformat(dates[s])).days
    annual=(pref[-1]/pref[0])**(365.25/length)-1
    same(annual,q['cagr']);same(annual/drawdown(pref),q['calmar'])
    same(pref[-1]/pref[0]*base[s][1]/base[e][1]-1,q['relative'])
    out.append(dict(method=method,trainingVolGap=gap,**{field:q[field]for field in ('key','cost','phase','first','end','cagr','dd','calmar','relative','multiple','n15','n20','d20','turn','sortino','cashC','cashV','cashT')}))
 for k in (a,j):
  for level in ('peak','heavy'):
   if k==a:q,=get('pressureA','union',key=k,cost=c,mode='raw',n=8,phase='actual')
   else:q,=get('pressureJ','union',key=k,cost=c,mode='raw',n=8,phase='actual',type='pressure' if level=='peak'else level)
   risk.append(dict(key=k,cost=c,type=level,maximum=q[level if k==a else 'peak'],warnings=q[('alert'if level=='peak'else 'heavyAlert')if k==a else 'alerts']))
for file,data in [('comparison',out),('stress',risk)]:
 with (p/(file+'.csv')).open('w',encoding='utf-8-sig',newline='')as g:
  w=csv.DictWriter(g,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
print('OK',len(out),len(risk))
