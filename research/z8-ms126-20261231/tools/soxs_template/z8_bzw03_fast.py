"""BZW01–04. Independent monthly winner and embedded short-horizon challenge."""
from .z8_bzr04_loop import *
from . import z8_bzr03_book_r2 as base
root=R/'z8-bzw01-04_20261230'
panel0=R/'z8-r10-panel_20261229/market.npz'
cases={'A5':'5期负收益只冻结新增，按原授权恢复','H5':'5期负收益批准目标减半，主动每日最多收5点，上游回收优先','H3':'H5 的3期邻域','H10':'H5 的10期邻域','H5lag':'H5 在原单日延迟场景','H5BZ':'仅BZ上市后布油应用H5，事后归因'}
def index(d):return root.parent.parent/'backtest_catalog'/root.name/d.name/'backtest_record.json'
def close(d,**details):
 finish(d,dict(forward=0,orders=False,**details))
 path=index(d);path.parent.mkdir(parents=True,exist_ok=True)
 write_frozen(path,dict(strategy_id=read_json(d/'protocol.json')['strategy_id'],artifacts_sha256={'protocol.json':digest(d/'protocol.json'),'results.json':verify(d)}))
def proto(d,key,variants,what,code):
 d.mkdir(parents=True,exist_ok=True)
 freeze(d,dict(strategy_id='Z8.'+key,strategy_version='0.1.0',variants={'Z8.'+key+'-'+k+'@0.1.0':v for k,v in variants.items()},capital=S,baseline='Z8.BZR03-F@0.1.0',controls=[CTRL,'Z8.JLR96@0.1.0'],windows=['2021-05-03','2026-12-10',1409,109,1300,175],costs=dict(main=.001,stress=.003),execution='MS109b原日级决策，次纽约开盘，原始被动单及余量承接，只有收盘后才能决定。沿用已冻结F的BZ实际行情和资金费，其他资产代理。无新委托。',parameters=what,scoring='独立赢家先检验未来5期的样本外信息，组合检验双成本低Calmar、等敞口、延迟、分期与贡献集中。5期为主，3/10相邻不可择优。非独立样本不得推广。',data_visibility=dict(BZ=verify(trial),previous=verify(opt),challenge=verify(check),signal=verify(rank),history=digest(panel0),code={Path(q).name:digest(Path(q))for q in [__file__,code,base.__file__]})))
embedded=root/'book'
class Fast:
 def __init__(self,k):self.k=k
 def start(self,b):self.b=b
 def decide(self,i,raw,old,recipe,cap):
  j=recipe.slot
  if j<0 or self.k=='H5BZ' and (i<self.b.start or j!=3):return raw
  h={'H3':3,'H10':10}.get(self.k,5)
  p=self.b.px;end=self.b.off+i
  if p[end,j]<p[end-h,j]:
   raw[j]=min(raw[j],old[j] if self.k=='A5'else max(.5*raw[j],old[j]-.05))
  return raw
def run_all():
 proto(embedded,'BZW03',cases,dict(scope='前109期不改，改动自原1300期开账。阶段批准由MS109b决定。仅对当期选中标的自身复权价格看短期收盘方向。月检105期原样。H5BZ只判别历史损益来源。延迟只比原1300期。',notice='BZR原冻结证据和失效路径均保留。'),__file__)
 for k in ('H5BZ','H5','A5','H3','H10','H5lag'):
  for c in COST:runner(embedded,c,k,Fast(k),scene='single'if k=='H5lag'else'normal')
 close(embedded,primary='H5')
if __name__=='__main__':run_all()

