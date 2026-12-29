"""SV47. Frozen equality and adverse-state tests of two short modules plus the R direction kernel."""
from run43b import *
import run43b as lib
import lean43,lean47
from types import SimpleNamespace as Box
from datetime import date,timedelta
from random import Random
OUT=root/'same47'
name='Z8.SV47-lean@0.1.0'
cases=['normal','delay','half','partial','stale','feedLag','early']
def proto():
    q=read(inside/'protocol.json')
    q.update(strategy_id='Z8.SV47',variants={'R':version(REF),'SV47-lean':name},parameters=dict(cases=cases,seeds=[43,47],n=5000,
        purpose='R主窗5项短侧保留，活跃期不维护专用恢复周、清除计数和专用额度。保留弱势前数量、已成交库存抵扣、模型减仓、20期保护、尾损、再武装。使用SV43方向纯函数。'),
        scoring='只验实现同轨。双成本各七情景，逐日资金、三账现金和单位、成交费用、换手、请求档位、有效订单与转账指纹逐值一致。模拟弱势缺值、跨期切换、风险上限与回补。相同输入继承组合，不另计收益试验。')
    q['data_visibility'].update(parent=s.verify(inside),combo=s.verify(combo),equality={p.name:sha(p)for p in [Path(__file__),D/'lean43.py',D/'lean47.py',Path(sv.core33.__file__)]})
    return q
def initial(old):
    # Copy only the four required fields at the transition out of the original warm-up.
    q=inspect.getclosurevars(old).nonlocals
    return tuple(q[k]for k in ['goal','restore','active','was_risk'])
def bridge(base,prices,ends,first):
    live=None
    def call(day,*args):
        nonlocal live
        if day<first:return base(day,*args)
        if live is None:live=lean47.relative(prices,ends,initial(base))
        return live(day,*args)
    return call
def synthetic(seed):
    gen=Random(seed);dates=[str(date(2000,1,3)+timedelta(days=i))for i in range(5000)]
    prices={d:dict(relative_weak=gen.choice([True,False,False,False,None]))for d in dates}
    ends=set(dates[4::5]);cfg=dict(foundation='relative70');first=dates[77]
    def original():return sv.core33.relative_gate(cfg,prices,ends,lambda d:()if d<first else ('noRegimeRestore',))
    a=original();b=bridge(original(),prices,ends,first)
    used=restore=missing=0
    for d in dates:
        shares=gen.randint(0,10);state=dict(risk=gen.random()<.28,entry_shares=gen.randint(0,12))
        typ=gen.choice(['RESTORE','REFILL','COVER','NONE'])
        req=None if typ=='NONE' else dict(quantity=-.5*shares if typ=='COVER'else 1.25,reason=typ)
        args=(d,1.,shares,10.,req,state)
        q=a(*args);z=b(*args);assert q==z,(d,q,z)
        if d>=first:used+=1;restore+=int(typ=='RESTORE');missing+=int(prices[d]['relative_weak']is None)
    return dict(seed=seed,dates=len(dates),active=used,restores=restore,missing=missing,errors=0)
def replay(c,case,lean):
    start='2017-01-03' if case=='early'else ds[0]
    original,warm=lib.paths[start]
    desired=original.copy()
    if lean:
        memory=(None,0,False,None)
        for d,bar in lib.signal.items():
            memo,q=lean43.day(memory,d,bar['SMH'])
            if d<start:
                tag,asset,_,_=warm[d]
                memo=(*carry(tag,asset,memory[1],bar['SMH']['flip']),*memo[2:])
            else:
                assert q==original[d],d
                desired[d]=q
            memory=memo
    if case=='delay':
        order=list(desired);desired={d:(desired[order[i-1]] if i and d>=start else desired[d])for i,d in enumerate(order)}
    def gate0(cfg,signals,ends,policy):
        return bridge(sv.core33.relative_gate(cfg,signals,ends,policy),signals,ends,start)
    def risk0(inv,action,forecasts,prices,ends,days,policy,trace):
        return lean47.model(inv,action,forecasts,prices,ends,days,start,trace)
    def extract(sample,layout):
        z=sv.old.extract(sample,layout)
        balances,orders,transfers,count=sv.old.aggregate(sample,layout,layout)
        z.update(balances=balances,order_hash=orders,transfer_hash=transfers,transfers=count)
        return z
    kwargs=dict(stock={},vector=lambda policy:lambda *a:desired,old=Box(policy=sv.old.policy,extract=extract))
    if lean:
        # Pass raw price flags to the lean adapter. Avoid constructing a duplicate flags table.
        text=inspect.getsource(sv.runone)
        source=next(x for x in text.splitlines()if x.strip().startswith('signals={day:'))
        text=text.replace(source,'            signals=gated')
        env=dict(lib.oldfn.__globals__,**kwargs,core33=Box(relative_gate=gate0,risk_adapter=risk0))
        exec(compile(text,'<SV47 short adapter>','exec'),env)
        run=env['runone']
    else:run=sv.bind(lib.oldfn,**kwargs)
    return run((c,'cool',case,None))
def main():
    OUT.mkdir(exist_ok=True);s.freeze(OUT,proto())
    print('frozen',sha(OUT/'protocol.json'),flush=True)
    synthetic_rows=[synthetic(i) for i in [43,47]]
    setup();rows=[]
    for c in s.cost:
        for t in cases:
            a,b=[replay(c,t,j)for j in (False,True)]
            assert set(a)==set(b)
            for f in a:np.testing.assert_array_equal(a[f],b[f],err_msg=f)
            if t in ('normal','delay','early'):
                source=load(vfile(c,REF)if t=='normal'else check/f'{c}-R_{t}.npz')
                for f,n in [('x','x'),('exp','e'),('levels','gear'),('flow','flow'),('turn','turn')]:
                    np.testing.assert_array_equal(source[n],a[f][-len(source[n]):])
            put(OUT/f'{c}-{t}.npz',a)
            rows.append(dict(cost=c,case=t,n=len(a['x']),fields=len(a),orders=a['orders'],transfers=a['transfers'],order_hash=a['order_hash'],transfer_hash=a['transfer_hash'],errors=0))
            print(c,t,flush=True)
    s.rowsave(OUT,'same.csv',rows);s.rowsave(OUT,'synthetic.csv',synthetic_rows)
    finish(OUT,comparisons=len(rows),synthetic=synthetic_rows)
if __name__=='__main__':
    try:main()
    except Exception as ex:fail(OUT,ex);raise
