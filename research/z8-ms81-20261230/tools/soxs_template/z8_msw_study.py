"""Isolated MS63–68, daily claims, a single immutable admission and a verified settlement adapter."""
from .z8_msv_ledger_r1 import *
from . import z8_msv_recheck as prior,z8_msv_adapter as adapter,z8_msv_rounds as seed,z8_msr_logic as legacy,z8_msv_policy as oldrisk
from . import z8_msw_core as core
from .z8_msr_base import book,shock
from .z8_msv_post_r2 import V as post
H=ROOT/'z8-ms63-68_20261230'
CAT=ROOT.parent/'backtest_catalog'/H.name
D=H/'00-design';P=H/'01-exact';E=H/'02-delete';U=H/'03-check';A=H/'04-audit'
refs=['61','62b','D','29','51','R','JLR96']
ver={k:seed.labels[k] for k in refs}
def lock(p,label,parents,notes,ids=None):
    p.mkdir(exist_ok=True,parents=True)
    src={q.name:digest(q)for q in sorted(Path(__file__).parent.glob('z8_msw_*.py'))}
    src.update({Path(t.__file__).name:digest(Path(t.__file__))for t in [adapter,seed,base,run0,prior,legacy,oldrisk,rt.motor,rt.motor.base7,guard,rb,proxy,eng,old]})
    freeze(p,dict(strategy_id='Z8.'+label,strategy_version='1.0.0',baseline=ver['D'],controls=ver,variants=ids or ver,capital=S,costs=dict(main=.001,stress=.003),
        windows={q:[dates[l],dates[r],r-l]for q,(l,r)in spans.items()},
        parameters=notes,data_visibility=dict(code=src,parent={q.relative_to(ROOT).as_posix():verify(q) for q in parents},clock='z8-window@1.0.0 纽约日线与UTC20按原短市截止。只用已完成收盘和实持、未平义务。下一时段收益只用于结算。'),
        execution='固定75000 U，复合收益指数。109期代理，2021-10-06按库存差成本衔接原1300期。加密345、V7按冻结的内层成交和独立外部缩放、第三仓次开。独立原生94期按合约订单成交。',scoring='双成本较低共同收盘Calmar排序，日历回撤与深度时间分列，z2-robustness@1.0.0。全部已见历史，不晋升。'))

@dataclass(frozen=True)
class Trial:
    parent:str
    memory:str='three'
    own:bool=False
    tilt:bool=True
    release:bool=True
    @property
    def joint(self):return self.parent=='62b'
    @property
    def ceiling(self):return .95 if self.joint else .90
spec={};names=ver.copy()
roles={'63':'等价简化','64':'只认当期新增','65':'仅看现有缺口','66':'取消双币参照账本','67':'取消多币上行倾斜','68':'当期新增＋单账本＋去上行倾斜'}
for side,p in [('L','61'),('J','62b')]:
    for num,kw in [('63',{}),('64',dict(memory='today')),('65',dict(memory='gap')),('66',dict(own=True)),('67',dict(tilt=False)),('68',dict(memory='today',own=True,tilt=False))]:
        spec[num+side]=Trial(p,**kw)
        names[num+side]='Z8.MS'+num+side+'@0.1.0'
def gold(c,p,s):
    if p=='62b':return eng.load(prior.H/'16-neighbor-r1'/f'{c}-{s}.npz')
    return seed.sub(c,p,s)
def origin(c,p):return seed.get(c,p)
def claims(cfg):
    class Cash:
        sale=0.
        def __init__(self,shocks):
            self.state=None
        def observe(self,plan,held,pending,rule):
            assert rule.exit=='free' and rule.horizon==3 and rule.budget=='original'
            gap=np.maximum(0.,abs(plan)-core.same(plan,held)-pending)
            if cfg.memory=='three':self.state,demand=core.advance(self.state,plan,held,pending)
            elif cfg.memory=='today':
                demand=legacy.fresh(plan,self.state,held,pending)
                self.state=plan.copy()
            else:demand=gap
            self.need=demand
            # These arrays are original trace columns, not persistent decision state.
            self.growth=self.open=legacy.totals(demand);self.gap=legacy.totals(gap)
            self.urgent=legacy.totals(demand*shock);self.risk=legacy.totals(abs(plan)*shock)
            return demand
        def release(self,goal,held,cap):
            out,self.cash,self.stop=core.release(self.need,goal,held)
            return out
        def split(self,desired):
            self.before=self.after=desired-1
            return desired
    return Cash
def admit(cfg,held,pending,carry,goal,owed,boost,unused,stress):
    record=[]
    def capture(q0,risk,committed,add,allowed=None):
        if allowed is None:allowed=add
        reject=add-allowed
        before=risk(np.r_[np.zeros(4),add[4:]])
        record[:]=[q0,before,risk(allowed),cfg.ceiling,float(max(reject)>1.e-9),sum(np.maximum(0.,committed-abs(goal))),sum(reject[:4]),sum(reject[4:]),0.,0.,0.,*boost,owed]
    out,ratio=core.approve(cfg.joint,cfg.ceiling,held,pending,carry,goal,owed,stress,audit=capture)
    return out,ratio,np.array(record)
@lru_cache(None)
def endpoints(cfg):
    # Keep all code changes inside this research module. No override persists into the parent.
    d=claims(cfg)
    caps=lambda c,scale:book.vectors(c,'02' if cfg.tilt else '12B')[:2]
    inner=m.d.locally(base.engine,Demand=d,caps=caps)
    link=base.late
    if cfg.own:
        def build(fn,token,replace):
            body=inspect.getsource(fn);assert body.count(token)==1,token
            scope=dict(fn.__globals__)
            exec(compile(body.replace(token,replace),'<single book>','exec'),scope)
            return scope[fn.__name__]
        inner=build(inner,"'clip'if with_tilt","'own'if with_tilt")
        link=build(link,"    else:\n        reference=engine","    elif False:\n        reference=engine")
    bm=NS(late=link,engine=inner)
    r0=NS(**(vars(run0)|dict(Demand=d)))
    late=m.d.locally(adapter.late,permission=admit,base=bm)
    early=m.d.locally(adapter.early,permission=admit,run0=r0)
    return late,early
def detailed(c,k,s='normal',scale=None):
    cfg=spec[k]
    return endpoints(cfg)[0](c,cfg,s,scale)
def full(c,k,scale=None):
    cfg=spec[k];x,t=detailed(c,k,scale=scale)
    y,t['early']=endpoints(cfg)[1](c,cfg,scale)
    return eng.join(x,y),x,t
def design():
    prev=prior.CAT/'MSV.binding.json'
    assert digest(prev)=='70e3605707b73dc51914389675a7baf2e3c3788809658d56ca15bd621bb337ca'
    for f,tag in read_json(prev)['seals'].items():assert valid(prior.H/f)==tag
    manifest=read_json(post/'protocol.json')['parameters']['snapshot']
    assert len(manifest)==14
    for name,tag in manifest.items():assert digest(prior.H/'16-neighbor-r1'/name)==tag
    lock(D,'MS63-design',[prior.Y,prior.Q,prior.T,post,prior.B,prior.C,prior.Z],dict(config={k:asdict(v)for k,v in spec.items()},purpose=roles,events=blocks,
       method='先等价重写，再删经济规则。L为预设最佳MS61，V7新增90%，J为事后MS62b，两核新增95%。保留MS02、MS29、MS51、正式R及JLR96。只做研究，双核参照和组合各自重新结算，固定原V7内层模拟，按工具动态调拨，行情与策略日时钟不动。',
       gate='63必须通过双成本七种情景每个存档字段、109期代理加1300期全窗、合成反向、超额、取消、在途、恢复、成分置换。无损路径只计一次，继承原验收结论。对两母版各自比较64至68，不因母版排名互换。全窗、入篮前后双成本年化不降、日历回撤不深、Calmar不降，压力不新增超限，延迟及原生不退步。不能同时满足保留等价版。不得将历史相同视作一般等价。',
       deletions='64只保留上一份申请，65按同向库存缺口扣在途且不保留历史。66两币改自身许可，取消参照账本，67原12B移除多币上行倾斜，68联用64、66和67。64至68先实跑常规及阻塞；所有常规双成本三段保全者再做延迟、半量、第三仓半量、无布油、原生及同名义，若均失败两条母版各复核较低Calmar最高项。匹配和事件归因仅作诊断，不放松滚动与独立前瞻要求。按原族累计PBO、DSR，126/252首尾，14段贡献，保留失败。'),names)
    done(D,parents=['61','62b'])
if __name__=='__main__':
    try:design()
    except Exception as e:fail(D,e);raise
