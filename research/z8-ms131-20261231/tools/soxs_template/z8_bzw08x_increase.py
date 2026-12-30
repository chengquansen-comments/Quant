"""BZW08X: one post-hoc falsification of the bounce-increase interpretation."""
from .z8_bzw08_validation import *
addon=home/'05-falsify'
class Pause:
 def __init__(self,h):self.h=h
 def start(self,b):self.b=b;self.triggers=[]
 def decide(self,i,raw,old,recipe,cap):
  j=recipe.slot;px=self.b.px;t=i+self.b.off
  if j>=0 and old[j]>1.e-8 and raw[j]>old[j]+1.e-8 and px[t,j]>=px[t-self.h,j] and px[t,j]<px[t-20,j] and px[t,j]>px[t-105,j]:
   self.triggers.append(dict(date=self.b.dates[i],winner=assets[j],old=old[j],before=raw[j]))
   raw[j]=old[j]
  return raw
def replay_plus():
 if (addon/'results.json').exists():verify(addon);return
 spec(addon,'BZW08X',dict(role='事后证伪，禁止晋级。已持有赢家且105正，5期非负、20期负，仅不增加。原版首次、重入、核心回收、既有减仓不改。前109期代理不动。3及10邻域、原执行延迟，相同组合逐笔。冻结后不调参数。',cases={'Z8.BZW08X-'+u+'@0.1.0':v for u,v in [('P5','主'),('P3','邻域'),('P10','邻域'),('P5lag','延迟，原1300期')]},tests='双成本低Calmar与F比，等名义、去掉事件及两段资产、126/252、累计本地执行族PBO及DSR。不得以独立账户结果替代组合。'),[extra0,trial,check,embedded],__file__)
 for name,h in [('P5',5),('P3',3),('P10',10),('P5lag',5)]:
  for c in COST:
   if (addon/(c+'-'+name+'.npz')).exists():continue
   policy=Pause(h);result=run(c,name,'BNO','fund',policy,scene='single' if name=='P5lag'else 'normal')
   assert len(policy.triggers)>0
   write(addon,c+'-'+name+'-actions',policy.triggers)
   persist(addon,c,name,result)
 close2()
def close2():
 tables=defaultdict(list);data={};t=load_rows('main')
 for c in COST:
  for k in ('F','JLR96','E','H3','H5','H10','A5','P5','P3','P10','P5lag','F-single'):
   d=check if k=='F-single'else trial if k in ('F','E','JLR96')else addon if k.startswith('P')else embedded
   x=data[c,k]=loadp(d,c,k)
   np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],x['rows'][:,:3].sum(1),atol=1.e-9)
   if k.startswith('P'):assert np.min(x['book'][:,4]/S-x['prior'])>=-1.e-8
   if k in ('P5lag','F-single'):scopes={'lag':(109,1409)}
   else:scopes=dict(a.spans,listed=(1234,1409))
   for group,(l,h)in scopes.items():
    row=stats(x,l,h);b0=data[c,'F'] if group!='lag'else loadp(check,c,'F-single')
    tables['combo'].append(dict(cost=c,key=k,scope=group,**row,rel=row['multiple']/(b0['nav'][h]/b0['nav'][l])-1))
   if k not in ('P5','P3','P10'):continue
   y=data[c,'F'];v=x['nav'];dx=np.diff(np.log(v/y['nav']));dx[abs(dx)<1.e-11]=0.
   events={a.dates[i]:float(dx[i:i+63].sum())for i in range(0,1409,63)}
   e=rb.concentration(events)
   for tail in (False,True):
    for width in (126,252):
     w=rb.windows(a.dates,v,y['nav'],width,tail);e[str(width)+('T' if tail else 'H')]=w['wins']/w['count']
   keep=np.array([r['case']=='other' for r in t])
   tables['sensitivity'].append(dict(key=k,cost=c,exCases=np.expm1(sum(dx[keep])),ex1=np.expm1(dx.sum()-max(events.values())),ex3=np.expm1(dx.sum()-sum(sorted([val for val in events.values()if val>0],reverse=True)[:3])),**e,**match(x,y)))
   for year in sorted(set(d[:4]for d in a.dates[:-1])):
    mask=np.array([d[:4]==year for d in a.dates[:-1]])
    tables['year'].append(dict(key=k,cost=c,year=year,net=np.expm1(dx[mask].sum())))
 chosen=['F','H3','H5','H10','A5','P5','P3','P10']
 mat={c:np.stack([np.diff(data[c,k]['nav'])/data[c,k]['nav'][:-1] for k in chosen],1)for c in COST}
 for n in [6,8]:
  b=rb.audit.pbo(mat,n,chosen);tables['pbo'].append(dict(blocks=n,pbo=b['pbo'],count=len(chosen)))
 for c in COST:
  for j,k in enumerate(chosen):tables['dsr'].append(dict(key=k,cost=c,**rb.dsr(mat[c],j,len(chosen))))
 save(addon,tables)
if __name__=='__main__':replay_plus()

