"""Resolve overlap with restore first, and isolate the largest February episode."""
from .z3_v18_follow import *
from . import z3_v18_follow as follow
from .z3_v18_events import EX
RECON=ROOT/'z3-v18-overlap_20261223'
def fnkey(mask):return f'Z3.V18-cash-first-{mask:02d}@0.1.0'
MASKS={fnkey(i):i for i in range(32)}
def select0(key,kind,signal,flat_now,idx,asset,labels0,skip):
    if key in MASKS:
        if kind=='raise':return V17
        if kind!='first':return A
        return V16 if MASKS[key]&(1<<classify(labels0[signal][asset],20,'restore')) else A
    if kind=='first' and (labels0[signal][asset]['birth'],asset) in skip:
        return V16 if key in NEW else A
    return follow.select(key,kind,signal,flat_now,idx,asset,labels0,set())
def init0():
    follow.init()
    for engine0 in follow.sims.values():engine0.__globals__['select']=select0
def job0(item):
    k,c,stamp,skip=item
    _,v=follow.job((k,c,stamp,[],skip))
    return item,v['path']['nav']
def run():
    import math
    RECON.mkdir(exist_ok=True)
    ds,plans=paths();idx=ds.index(HYPE)
    assert ds[599]=='2024-02-26'
    source=read_json(origin.ROOT18/'protocol.json')
    source.update(strategy_id='z3-v18-overlap',baseline=V17,variants=MASKS,controls=[A,V17,V18,vid(22)],scoring='归因顺序检验，不选优。清仓后恢复优先，再判BTC轮换，再判底部、突破与其他。五组Shapley分解固定主动加仓快价。单独撤销2024年2月26日 ETH 起因并比较V18与V17、V22与V18。')
    source['data_visibility'].update(check=digest(Path(__file__)),parents={p0.name:z.pool.shared.old.verified(p0) for p0 in [origin.ROOT18,ROOT18,EX]})
    jm.write_frozen(RECON/'protocol.json',source)
    todo=[(k,c,'split',[]) for k in MASKS for c in COST]+[(k,c,'eth',[(599,1)]) for k in [V18,vid(22)] for c in COST]
    ledger={};vals={};out={}
    def pnl(nav):
        d0=SIZE*np.diff(nav)/nav[:-1]
        return np.array([d0[:idx].sum(),d0[idx:].sum(),d0.sum()])
    with ProcessPoolExecutor(max_workers=5,initializer=init0) as pool:
        for (k,c,stamp,skip),nav in pool.map(job0,todo,chunksize=2):
            ledger.setdefault(k,{})[c]=nav
            vals[k,c]=pnl(nav)
    lines=['# 清仓优先与纯轮换 @0.1.0','','相对仅主动加仓提速的 V17，V18 全部首建等待拆解。先将上次全加密目标为零的恢复划出，再判新开 BTC 腿，再判底部、突破、其余。按目标而非推测实单分类。固定 75000 U。','','|成本|分组|无 HYPE|有 HYPE|全期|','|---|---|---|---|---|']
    for c in COST:
        for mask,key0 in [(0,V17),(31,V18)]:
            np.testing.assert_allclose(ledger[fnkey(mask)][c],origin.load0(key0,c)['path']['nav'],rtol=1e-11)
        def value(m):return vals[fnkey(m),c]
        results={}
        for bit,name in zip(SINGLES,NAMES0):
            v=sum((value(i+bit)-value(i))/(5*math.comb(4,i.bit_count())) for i in range(32) if not i&bit)
            results[name]=v.tolist()
            lines.append('|'+c+'|'+name+'|'+'|'.join(f'{x0:+.2f}' for x0 in v)+'|')
        np.testing.assert_allclose(np.sum(list(results.values()),axis=0),value(31)-value(0),atol=1e-6)
        out[c]=dict(attribution=results,break_without_eth=(vals[V18,c]-pnl(origin.load0(ident(61),c)['path']['nav'])).tolist(),v22_without_eth=(vals[vid(22),c]-value(31)).tolist())
        print(c,out[c])
    d.save(RECON,source,dict(results=out),dict(dates=ds,paths=ledger),lines)
if __name__=='__main__':run()
