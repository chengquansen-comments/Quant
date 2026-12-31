"""BZR09. Post-hoc withdrawal diagnostic only, including the 109-day proxy."""
from .z8_bzr06_audit import *
from . import z8_bzr03_book_r2 as book
extra=rt/'withdraw'
class Cash:
 def start(self,b):pass
 def decide(self,i,raw,old,recipe,cap):
  raw[3]=0.
  return raw
def counter(c,repl):
 key='replace' if repl else 'blank'
 pol=Test('F',drop=3) if repl else Cash()
 book.active=layer=Layer(c,key,'BNO','fund',pol)
 original=inspect.getsource
 def hook(f):
  src=book.hooked(f,original,layer)
  if f is a.proxy.simulate:
   s='        if winner>=0:'
   assert src.count(s)==1
   cmd="""        chosen0=winner
        if i>=first and winner==3:
            winner=-1
            if substitute:
                q0=(p.ds[i][:7])
                t0=i
                while t0>0 and p.ds[t0-1][:7]==q0:t0-=1
                score0=p.score[t0,:3]
                if score0.max()>0.:winner=int(score0.argmax())
        if winner>=0:""".replace('if substitute:',f'if {repl}:')
   src=src.replace(s,cmd).replace('        last=third.sum()','        winner=chosen0\n        last=third.sum()')
  return src
 with patch.object(inspect,'getsource',hook),patch.object(a.engine0,'roster',lambda ex:layer.slot):
  full,_=a.entry(a.settings());combo,x,t=full(c,'109b')
 if repl:np.testing.assert_allclose(x['book'],loadp(check,c,'F-noOil')['book'],rtol=1.e-10,atol=1.e-8)
 assert max(r['oil'] for r in layer.journal)<1.e-8
 persist(extra,c,key,(combo,x,t,layer));return combo
def withdrawal():
 freeze_run(extra,'BZR09',dict(blank='BNO月度胜出时留现金，保留原被动额度',replace='剔除BNO递补正分最高，仅用于区分机会成本'),dict(after=verify(audit),core='原版双核与费用；从第一个计分收盘开始，代理期同样处理，初始旧仓仍按实际退回',role='post-hoc diagnostic, no selection or promotion'),[__file__,Path(__file__).with_name('z8_bzr05_check.py')])
 report=[]
 for c in COST:
  for name in ['blank','replace','F','C']:
   path=extra/(c+'-'+name+'.npz')
   x=loadp(trial,c,name) if name in ['F','C'] else a.eng.load(path) if path.exists() else counter(c,name=='replace')
   for group,(l,r)in dict(full=(0,1409),proxy=(0,109),original=(109,1409),before=(0,1234),listed=(1234,1409)).items():
    report.append(dict(key=name,cost=c,phase=group,**stats(x,l,r)))
   print(name,c,stats(x)['cagr'],flush=True)
 write(extra,'summary',report)
 seal(extra,comparison='Withdrawal, no post-hoc strategy selected')
if __name__=='__main__':withdrawal()

