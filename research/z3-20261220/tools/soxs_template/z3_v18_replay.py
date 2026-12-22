"""V18 attribution only. Replay identical daily decisions while masking quote components."""
from .z3_v18_labels import *
from . import z3_v18_labels as inputs
from .z3_priorityflip_audit import part,d
ROOT18=ROOT/'z3-v18-origins_20261223'
CACHE=ROOT18/'runs'
V16,V17,V18=uid(16),uid(17),uid(18)
def ident(mask,u=50,h=20,mode='main'):
    if mode=='main' and h==20 and mask in (0,31,32,63):
        return A if not mask else uid({31:16,32:17,63:18}[mask],u)
    return f'Z3.V18-{mode}-m{mask:02d}-u{u}-h{h}@0.1.0'
def spec(mask,u=50,h=20,mode='main'):return (mask,u,h,mode)
SINGLES=[1,2,4,8,16]
CENTRAL=[*SINGLES,31,32,63]
GROUPS=[ident(k) for k in CENTRAL]
OPTIONS=[spec(m) for m in range(64)]+[spec(m,u) for m in CENTRAL for u in (25,75)]
OPTIONS+=[spec(m,50,h) for m in (2,4,16) for h in (10,30)]
OPTIONS+=[spec(m,50,20,'restore') for m in SINGLES]
OPTIONS+=[spec(1,50,20,k) for k in ('btcStrict','flatHeld','highAny','dipCash','dipLeg','retry','firstOnly')]
VAR={ident(*v):v for v in OPTIONS}
NEIGH={ident(m):[ident(m,u) for u in (25,75)] for m in CENTRAL}
TYPES=['fixed','delay','slow','thin','small','large','compound']
def select(key,kind,signal,flat_now,idx,asset,labels0,skip):
    if key==A or kind not in ('first','raise'):return A
    mask,u,h,mode=VAR[key]
    if kind=='raise':return uid(17,u) if mask&32 else A
    state=labels0[signal][asset]
    assert state is not None
    if (state['birth'],asset) in skip:return A
    group=classify(state,h,mode)
    hit=bool(mask&(1<<group))
    if mode=='btcStrict':hit=state['btc'] and not state['restore']
    if mode=='flatHeld':hit=state['restore'] and flat_now
    if mode=='highAny':hit=state['high'].get('20',0)>0
    if mode=='dipCash':hit=group==0 and state['restore']
    if mode=='dipLeg':hit=group==0 and not state['restore']
    if mode=='retry':hit=signal>state['birth']
    if mode=='firstOnly':hit=signal==state['birth']
    return uid(16,u) if hit else A

def compiler(mode):
    body=inspect.getsource(core.compile_quotes)
    needle='                if full:classes.append([category,missing,i])'
    assert body.count(needle)==1
    body=body.replace(needle,"""                si=max(0,i-lag+1)
                empty=bool(np.all(abs(qty[:4])<lot[:4]*.5))
                name=select(name,category,si,empty,i,j,labels0,skip)
                if full:classes.append([category,si,i,empty,name])""")
    ns=dict(vars(core));exec(body,ns)
    engine0=ns['compile_quotes'](mode)
    engine0.__globals__['select']=select
    return engine0
def freeze():
    ROOT18.mkdir(exist_ok=True);CACHE.mkdir(exist_ok=True)
    ds,p0=paths()
    proto=read_json(core.OUT/'protocol.json')
    for file,h in read_json(SNAPSHOT)['hashes'].items():assert digest(x.Z1.REPO/file)==h
    assert read_json(core.OUT/'results.json')['targets']==digest(core.OUT/'target.json')
    for file,h in proto['data_visibility']['inputs'].items():assert digest(x.Z1.REPO/file)==h
    for file,h in read_json(RUN/'receipts.json').items():assert sha(RUN/file)==h
    params=dict(events=proto['parameters']['events'],support=cover(ds,p0),primary=GROUPS,neighbors=NEIGH,
      rules='按币日级目标从0转正的首个共同收盘定类，保留至目标归零。用该决策时已完成的UTC20日线。实际提交前库存为零的买单才有等待资格，未成交重试沿用起因。互斥顺序为BTC建仓、山寨在JM8熊市保底或深坑反弹档、其余山寨自身收盘超过前20个日收盘最高、其余从全加密目标归零后恢复、其他。前高不含本日，邻域10/30。补充恢复优先、全仓目标清零且本轮提交时仍无库存、全部突破、BTC从其他持币切入、底部从空仓和单腿分别启动、首轮及重试对照。全天同一决策，无新调仓点。',
      bits=dict(dip=1,high=2,restore=4,btc=8,other=16,fast=32),
      quotes='仅对掩码选中的首次买入启用V16慢价，三日振幅均方根除sqrt(4log2)乘20/30/40%，偏离0.1%至2%，与影子取低。32表示已有仓位且日目标上调时向被动边界靠近25/50/75%。未选中和所有卖单用Z3.84。权益、库存、资金费与后续订单重放。')
    proto.update(strategy_id='z3-v18-origins',baseline=A,controls=[A,V16,V17,V18],variants=VAR,parameters=params,scenarios=TYPES,
      scoring='只归因，不按成绩挑选分支。全64组合，分别在主动加仓提速开与关时对五类首建做精确Shapley分解，主看V18减V17，另报每类单独对84、从V18去掉一类。分界2025-09-05，跨界持仓不断，高水位重置。固定75000U，现金盈亏/年化/日历回撤/共同Calmar，50千100千及复利对照。对84的五类及16、17、18，并对V18减V17计算事件、双成本最大段交叉撤销、前三、平均敞口匹配、慢5分钟、半参与量、延迟一天、首尾126/252、504扩展每126选双成本较低Calmar且隔一轮。V18减V17另外用目标起因日间隔不超过五个共同收盘合并，按单段撤销现金影响排名，联合撤前三并重算，跨界分开。按可还原历史合并PBO/DSR，历史不足及无独立前瞻不晋级。')
    proto['data_visibility'].update(parents={p0.name:z.pool.shared.old.verified(p0) for p0 in [core.OUT,ROOT/'z3-buypriority-r2_20261223',ROOT/'z3-priority-check_20261223']},
      study={p0.relative_to(x.Z1.REPO).as_posix():digest(p0) for p0 in [Path(__file__),Path(inputs.__file__),SNAPSHOT,Path(core.__file__),core.OUT/'target.json']})
    if not (ROOT18/'protocol.json').exists():jm.write_frozen(ROOT18/'protocol.json',proto)
    else:assert read_json(ROOT18/'protocol.json')==json.loads(json.dumps(proto))
    return proto

def init():
    global ds,plans,tables,market,vols,sims,bydate
    ds,plans=paths();market=tape();vols=compute(market,ds)
    tables={c:labels(ds,w) for c,(w,v) in plans.items()}
    for c,(w,v) in plans.items():
        target=read_json(core.OUT/'target.json')['plans'][c]
        np.testing.assert_array_equal(w,target[0]);np.testing.assert_array_equal(v,target[1])
    sims={m:compiler(m) for m in ('normal','slow','thin')}
    bydate=ds.index(HYPE)
def job(item):
    k,c,tag,*opt=item
    size={'small':50000,'large':100000}.get(tag,SIZE)
    w,v=plans[c];rules=[k]*len(ds)
    skip=set()
    if opt:
        for l,r,h in opt[0]:rules[l:r]=[h]*(r-l)
        if len(opt)>1:skip=set(tuple(t) for t in opt[1])
    fn=sims.get(tag,sims['normal']);fn.__globals__.update(policies=rules,vols=vols,labels0=tables[c],skip=skip)
    full=tag=='fixed'
    st,b=fn(market,ds,w,v,x.Z1.FEES[c],REF,tag='delay' if tag=='delay' else 'normal',seed=size,fixed=tag!='compound',full=full)
    path0={n:b[n] for n in ('nav','calendar','gross')}
    if full:
        events=[]
        for order,cl in zip(b['orders'],b['classes'],strict=True):
            typ,si,i,empty,applied=cl
            if typ!='first':continue
            day,_,j,_,r,anchor,filled,notional,left,quotes=order
            assert si==i and ds[i]==day
            q=tables[c][si][j]
            events.append([i,j,q['birth'],classify(q),r*anchor,left*anchor,filled*anchor-notional,empty,applied])
        st['entries']=events
    return item,dict(stats=st,path=path0)
def cache(item):return CACHE/('-'.join(item[:3])+'.json')
def load0(k,c,tag='fixed'):return read_json(cache((k,c,tag)))
def run_batch(items,pool):
    todo=[q for q in items if not cache(q).exists()]
    assert len({cache(q) for q in todo})==len(todo)
    print(len(todo),'paths',flush=True)
    for j,(item,v) in enumerate(pool.map(job,todo,chunksize=2)):
        atomic_write(cache(item),canonical(v))
        if j%50==49:print(j+1,flush=True)
def run():
    freeze()
    items=[(k,c,tag) for tag in TYPES for k in (list(VAR) if tag=='fixed' else [A,*GROUPS]) for c in COST]
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        run_batch(items,pool)
    for c in COST:
        previous0=read_json(core.OUT/'ledger.json')['paths']
        for k in (A,V16,V17,V18):
            np.testing.assert_allclose(load0(k,c)['path']['nav'],previous0[k][c]['nav'],rtol=1e-11)
    print('All original paths matched.')
if __name__=='__main__':run()
