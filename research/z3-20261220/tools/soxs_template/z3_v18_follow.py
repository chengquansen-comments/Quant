"""Confirmatory challenges identified after V18 ablation. Still in-sample."""
from .z3_v18_replay import *
from . import z3_v18_replay as origin
ROOT18=ROOT/'z3-v18-retry_20261223'
CACHE=ROOT18/'runs'
def vid(n,u=50,h=20):return f'Z3.V{n}-u{u}-h{h}@0.1.0'
NEW={vid(n,u):(n,u,20) for n in (22,23,24) for u in (25,50,75)}
NEW.update({vid(n,50,h):(n,50,h) for n in (23,24) for h in (10,30)})
GROUPS=[vid(n) for n in (22,23,24)]
NEIGH={k:[x0 for x0,v in NEW.items() if v[0]==NEW[k][0] and x0!=k] for k in GROUPS}
def select(key,kind,signal,flat_now,idx,asset,labels0,skip):
    if key not in NEW:return origin.select(key,kind,signal,flat_now,idx,asset,labels0,skip)
    n,u,h=NEW[key]
    if kind=='raise':return V17
    if kind!='first':return A
    state=labels0[signal][asset]
    if n in (22,24) and signal!=state['birth']:return A
    if n in (23,24) and classify(state,h)==1:return A
    return uid(16,u)
def init():
    global ds,plans,tables,market,vols,sims,bydate
    origin.init()
    ds,plans,tables,market,vols,sims,bydate=origin.ds,origin.plans,origin.tables,origin.market,origin.vols,origin.sims,origin.bydate
    for fn in sims.values():fn.__globals__['select']=select
def job(item):
    return FunctionType(origin.job.__code__,globals())(item)
def cache(item):return CACHE/('-'.join(item[:3])+'.json')
def load0(k,c,tag='fixed'):return read_json(cache((k,c,tag)))
def run_batch(items,pool):
    return FunctionType(origin.run_batch.__code__,globals())(items,pool)
def run():
    CACHE.mkdir(exist_ok=True,parents=True)
    proto=read_json(origin.ROOT18/'protocol.json')
    proto.update(strategy_id='z3-v18-retry',variants=NEW,controls=[A,V18],
        scoring=proto['scoring']+' 本轮只复核首轮等待及突破豁免。主要相对84，另对18同成本比较。沿用首轮非重叠窗和稳健性，前三目标起因撤销只用于原版。')
    proto['parameters'].update(primary=GROUPS,neighbors=NEIGH,rules=proto['parameters']['rules']+' 新假设均保留已有仓主动加仓靠近50%。V22仅在该币目标0转正那轮等待，后续仍空仓时用84。V23仅对主分组的突破不等待。V24同时满足。20日突破扰动10/30日。快价固定，只扰动等待报价。')
    proto['data_visibility'].update(retry_code=digest(Path(__file__)),origin_protocol=digest(origin.ROOT18/'protocol.json'),origin_ablation=digest(origin.ROOT18/'ablation.json'))
    jm.write_frozen(ROOT18/'protocol.json',proto)
    items=[(k,c,t) for t in TYPES for k in ([A,V18,*NEW] if t=='fixed' else [A,V18,*GROUPS]) for c in COST]
    from . import z3_v18_ablate as diag
    dates=paths()[0]
    pairs={k:(k,A) for k in GROUPS}|{'alt'+k:(k,V18) for k in GROUPS}
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        run_batch(items,pool)
        for c in COST:
            for k in [A,V18]:
                np.testing.assert_allclose(load0(k,c)['path']['nav'],origin.load0(k,c)['path']['nav'],rtol=1e-11)
        record,jobs=FunctionType(diag.tasks0.__code__,dict(globals(),COMPARE=pairs))(dates)
        run_batch(jobs,pool)
    atomic_write(ROOT18/'ablation.json',canonical(dict(record=record,code=digest(Path(diag.__file__)))))
if __name__=='__main__':run()
