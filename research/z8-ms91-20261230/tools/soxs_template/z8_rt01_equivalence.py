"""RT01 – pure monthly rotation and a historical R adapter. No production writes."""
from pathlib import Path
import inspect, json, csv, sys
from functools import lru_cache
from types import SimpleNamespace
import numpy as np
from . import z8_jlc60r_official as reg,z8_jlc60r_replay as frozen,z8_jla_audit as orig
from .z8_jyp06_replay import compare
from .z6_k84_r3 import verify,freeze,finish,store,read_json,digest
from tools.market.jm8_v11 import write_frozen
from .backtest_catalog import catalog_lock
m=frozen.sim;motor=frozen.motor
base=reg.KEY;size=75000.;cost=m.cost;ds=m.d34;assets=frozen.THIRD
cases=list(frozen.CASES)
root=m.R/'z8-rt01-06_20261229'
out=root/'screen';target=root/'equivalent'
def cat(d):return root.parent.parent/'backtest_catalog'/root.name/d.name/'backtest_record.json'
def seal(d,**details):
    finish(d,dict(forward=0,orders=False,**details))
    a=read_json(d/'protocol.json')
    path=cat(d);path.parent.mkdir(parents=True,exist_ok=True)
    write_frozen(path,dict(strategy_id=a['strategy_id'],artifacts_sha256={'protocol.json':digest(d/'protocol.json'),'results.json':verify(d)}))
    return checked(d)
def checked(d):
    h=verify(d)
    assert read_json(cat(d))['artifacts_sha256']==dict(zip(['protocol.json','results.json'],[digest(d/'protocol.json'),h]))
    return h
def archive(c,s='normal'):
    item=next(t for t in read_json(reg.BUNDLE/f'{c}-proof.json')['paths']if t['case']==s)
    p=m.R/item['archive'];assert digest(p)==item['sha256']
    with np.load(p)as z:return dict(z)
def proto(name,arms,what,scoring,files,**options):
    return dict(strategy_id='Z8.'+name,strategy_version='0.1.0',variants={'Z8.'+k+'@0.1.0':v for k,v in arms.items()},baseline=reg.ID,controls=[reg.ID],
        parameters=dict(spec=list(frozen.SPEC),third=assets,split=982,events=m.old.blocks,rule=what,**options),windows=[ds[0],ds[982],ds[-1]],costs=dict(main=.001,stress=.003),
        capital=size,execution='R原共同收盘、UTC20同时完成后日线决策，第三仓次开。固定75000 U，还原执行规模，净收益复合。双核原版冻结回放不改成分，不移植实盘。旧仓和在途取严，80%及95%审批、成交和资金费保持原口径。',
        scoring=scoring,data_visibility=dict(code={Path(n).name:digest(Path(n))for n in files},registered=digest(reg.RECORD),proofs=reg.HISTORY))
def write(d,n,t):
    if t:m.rowsave(d,n+'.csv',t)
def read(d,n='metrics'):
    with open(d/(n+'.csv'),encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def start(d,p):
    d.mkdir(exist_ok=True,parents=True);freeze(d,p)
def rank_history(history,stride=1,h=126,raw=False):
    """Only the last h+1 completed closes; exact original summation order."""
    x=history[-h-1::stride,:4]
    if raw:return x[-1]/x[0]-1.
    z=np.log(x)
    return (z[-1]-z[0])/np.sqrt(np.sum(np.diff(z,axis=0)**2,axis=0)).clip(1.e-12)
def best(q,omit=None):
    return max((i for i,x in enumerate(q)if x>0 and i!=omit),key=lambda j:q[j],default=-1)
@lru_cache(None)
def panel():
    x=m.j.inputs()
    days,v,_=m.j.panel.panel()
    assert days==list(ds)and list(x.assets)[:4]==assets
    np.testing.assert_allclose(x.px[:,:4],v[-len(ds):,:4],rtol=0,atol=0)
    return v[:,:4],len(v)-len(ds)
def screen():
    out.mkdir(exist_ok=True,parents=True)
    with catalog_lock(out):
        reg.identity()
        p=proto('RT01-screen',{'RT01':['coverage']},'第三仓月度正分排序，区分公式有效性和实际持仓覆盖。先统计126期正负、换标与持有样本。','仅复核原记录。核验双成本分仓现金、净值、已核准仓位，标记月选和切换次数。',[__file__,motor.__file__,motor.base7.__file__])
        p['data_visibility'].update(archive=m.verified(orig.auditdir),panel=m.verified(m.j.panel.out))
        freeze(out,p)
        px,off=panel();score=m.j.inputs().score
        monthly=[];roles=[]
        for i in range(len(ds)-1):
            q=rank_history(px[:off+i+1])
            np.testing.assert_allclose(q,score[i,:4],atol=1.e-10)
            if not i or ds[i][:7]!=ds[i-1][:7]:
                j=best(q)
                monthly.append(dict(i=i,date=ds[i],winner=assets[j]if j>=0 else 'CASH',positive=sum(q>0),**dict(zip(assets,q))))
        write(out,'monthly',monthly)
        for c in cost:
            x=archive(c);t=read(reg.BUNDLE,c+'-third');pl=m.money(x)
            assert len(t)==1300
            for n,a in [('net_usdt',pl[:,2]),('target',x['third']),('old',x['prior']),('reserve',x['book'][:,4]/size)]:
                np.testing.assert_allclose([float(q[n])for q in t],a,atol=1.e-8)
            assert [q['decision']for q in t]==list(ds[:-1])
            for s in assets:
                v=np.array([q['winner']==s for q in t]);u=np.array([float(q[s+'_target'])for q in t])
                roles.append(dict(cost=c,symbol=s,months=sum(q['winner']==s for q in monthly),positive_months=sum(q[s]>0 for q in monthly),days=sum(v),funded=sum(u>1.e-10),entries=sum(np.diff(np.r_[0,(u>1.e-10).astype(int)])>0),mean=u.mean()))
        write(out,'roles',roles);print(seal(out,months=len(monthly),changes=sum(q['winner']!=r['winner']for q,r in zip(monthly,monthly[1:]))))
# Replace the third-sleeve callback only in an isolated research function.
def make_engine():
    old=motor.base7.play7
    src=inspect.getsource(old)
    src=src[:src.index('    class Month:')]+'    Month=make_policy(c,s)\n'+src[src.index('    def source():'):]
    ns=dict(vars(motor.base7));exec(compile(src,'<RT03 replay>','exec'),ns);return ns['play7']
isolated=make_engine()
def play(c,s='normal',rule='RT01',scale=None,overrides=(),factory=None):
    if factory is None:factory=policy
    make=lambda cost0,sc:factory(rule,sc,overrides)
    base7=SimpleNamespace(play7=m.d.locally(isolated,make_policy=make))
    sim=m.d.locally(motor.allocate,base7=base7)
    return sim(c,frozen.SPEC[:3],s,scale)
@lru_cache(None)
def slots(method,exclude=-1):
    px,off=panel();out=[];j=-1
    for i,day in enumerate(ds):
        if not i or day[:7]!=ds[i-1][:7]:
            j=best(rank_history(px[:off+i+1]),exclude)
        out.append(j)
    return tuple(out)
def proposal(j,n,cap):
    a=np.zeros(n)
    if j>=0:a[j]=cap
    return a
def policy(rule,sc,overrides):
    order=slots('exact',3 if sc=='exOil' else -1)
    class Simple:
        leverage=1.5 if (rule=='RT01' or (rule=='RT01-delay'and sc=='single')) else 1.
        def __init__(self,*args):pass
        def decide(self,i,old,cap,ceiling,bank,pnl,need,gross,profits):
            j=order[i]
            assert ceiling>=cap-1.e-12
            self.info=dict(winner=assets[j]if j>=0 else 'CASH',hot=False,cut=0.,pause=False,returning=0,refund=0.,growth=0.,rotation=0.,filled=0.,short=0.,bank=bank,profit=pnl)
            return proposal(j,len(old),cap)
    return Simple
def equivalent():
    target.mkdir(exist_ok=True,parents=True)
    with catalog_lock(target):
        a={'RT01':'仅月初评分，移除强度、候选分支和多余最小值，保留历史时钟上限','RT01-flat':'再把旧1.5倍配置改为1','RT01-delay':'除历史延迟模式外把上限配置改为1'}
        p=proto('RT01-equivalence',a,'试验等价精简。一次无未来月度评分取代日评分和状态，正常先测子仓，再核全账。通过前提是全部数值一致，保留故障。','14条冻结路径逐字段、逐日检查，子仓目标、现金、库存优先，再查双核及净值。不一致即不得视为等价。',[__file__,motor.__file__,motor.base7.__file__])
        p['data_visibility']['screen']=checked(out);freeze(target,p)
        m.boot();summary=[]
        for s in ['normal','single','stuck','half','half3','exOil','native']:
            if s=='native':m.nt.prepare_native()
            for c in cost:
                b=archive(c,s)
                for k in a:
                    src='RT01'if k=='RT01-delay' and s=='single' else 'RT01-flat' if k=='RT01-delay'else k
                    if src==k:obj=play(c,s,k)
                    diffs=[v for v in b if not np.array_equal(obj[v],b[v])]
                    passed=True
                    try:compare(obj,b)
                    except (AssertionError,ValueError,RuntimeError):passed=False
                    n=len(b['nav'])-1
                    summary.append(dict(cost=c,case=s,key=k,used=src,n=n,fields=len(b),diff=' '.join(diffs),exact=int(not diffs),passed=int(passed),navmax=np.max(abs(obj['nav']-b['nav'])),equal_cash=int(np.array_equal(obj['raw'] if s=='native'else m.money(obj),b['raw']if s=='native'else m.money(b)))))
                    print(k,s,c,diffs[:4],flush=True)
        write(target,'parity',summary);print(seal(target,checks=len(summary)))
if __name__=='__main__':
    screen();equivalent()

