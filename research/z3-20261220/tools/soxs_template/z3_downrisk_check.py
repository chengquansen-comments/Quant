"""Z3.H08-H11: downside contributions and gated spare exposure. Offline only."""
from .z3_downrisk_inputs import *
from . import z3_downrisk_inputs as source
from itertools import product
from . import z3_downrisk as first_round
OUT=ROOT/'z3-downrisk-check_20261223'
TMP=OUT/'runs'
GROUPS=['12','13','14','14peer','14wide','14widepeer']
def key(j,u=50,h=21):return f'Z3.H{j}-p{u}-d{h}@0.1.0'
CASES={key(j,u):(j,u/100,21) for j in GROUPS for u in (25,50,75)}
CENTERS=[key(j) for j in GROUPS]
NAMES=[REF,*CENTERS]
NEAR={k:[v for v in CASES if v!=k and CASES[v][0]==CASES[k][0]] for k in CENTERS}
TAGS=prev.TAGS
def allocate(ds,w,F,budget,case):
    j,amount,h=case
    if j.startswith('14'):
        policy='10wide' if 'wide' in j else '10'
        high=first_round.allocate(ds,w,F,budget,(policy,amount,h))
        extra=high[:,3]-w[:,3]
        neww=w.copy()
        if 'peer' in j:
            pair=w[:,1:3]
            neww[:,1:3]+=pair*extra[:,None]/np.maximum(pair.sum(1)[:,None],1e-12)
        else:neww[:,3]+=extra
        assert np.all(neww>=w-1e-12) and np.all(abs(neww-w)[budget<1-1e-10]<1e-10)
    else:
        # Substitute a risk coefficient instead of allocating toward unconditional parity.
        def adjust(b,info,j,amount,h):
            inv=prev.risk_weights(info['vol']) if j=='12' else info['diag']
            ratio=info['erc']/inv
            return b*ratio**amount
        fn=FunctionType(prev.redistribute.__code__,dict(vars(prev),target=adjust))
        neww=fn(ds,w,F,case,False)
    for size in (50000,75000,100000):
        blocked=g.stress(neww,g.SEVERE,size,g.tiers())>.85
        neww[blocked]=w[blocked]
    assert not np.any(neww[w==0]) and np.array_equal(w[:,0],neww[:,0]) and np.array_equal(w[:,4:],neww[:,4:])
    return neww
def tape():return tapes()
def freeze():
    TMP.mkdir(exist_ok=True)
    dates,plan=paths();F=first_round.signal(dates)
    proto=prev.protocol(dates,plan,F)
    proto.update(strategy_id='z3-downrisk-check',variants=CASES)
    proto['parameters'].update(primary=CENTERS,neighbors=NEAR,support=first_round.support0(dates,plan,F),
      rules='二轮机制核对，仅作探索。H12按下行等风险权重除以月度倒波动参考系数，H13只加下行相关性调整（下行等风险除以下行倒波动）。乘在原目标上不抹除原始强弱。沿用上一轮H01的步进、比例限制、归一和风险门控。H14只取H10原轨迹中分给HYPE的新增额度，peer同日按原比例转给ETH和SOL，wide仅保留组合名义余量上限和防守限制。沿用H10双重分步限制。HYPE入篮前H14与正式完全相同，窗口不足，不视为独立。')
    proto['data_visibility'].update(code=digest(Path(__file__)),previous={u.name:z.pool.shared.old.verified(u) for u in [prev.OUT,second.OUT,first_round.OUT]},
        extension={q.relative_to(x.Z1.REPO).as_posix():digest(q) for q in [LAST,DUAL/'prices.json',DUAL/'main.json',RUN/'receipts.json',Path(source.__file__)]})
    for file,h in read_json(RUN/'receipts.json').items():assert sha(RUN/file)==h
    lock=OUT/'protocol.json'
    if not lock.exists():jm.write_frozen(lock,proto)
    else:assert read_json(lock)==json.loads(json.dumps(proto))
    targets={};summary={}
    for c,(w,y) in plan.items():
        targets[c]={REF:w.tolist()};summary[c]={}
        for k,case in CASES.items():
            z0=allocate(dates,w,F,first_round.budgets(c,dates),case)
            targets[c][k]=z0.tolist()
            impact=np.max(abs(z0-w),axis=1)>1e-10
            summary[c][k]=dict(latest=z0[-1].tolist(),days=int(impact[:-1].sum()),hype_days=int((abs(z0[:-1,3]-w[:-1,3])>1e-10).sum()))
        for u in (25,50,75):
            for kind in ['14','14wide']:
                a,b=[np.array(targets[c][key(k,u)]) for k in (kind,kind+'peer')]
                np.testing.assert_allclose(a.sum(1),b.sum(1),atol=1e-10,rtol=0)
        for cut in [500,1024]:
            for k in CENTERS:
                test=allocate(dates[:cut],w[:cut],F[:cut],first_round.budgets(c,dates)[:cut],CASES[k])
                np.testing.assert_allclose(test,targets[c][k][:cut],atol=1e-10)
    atomic_write(OUT/'weights.json',canonical(summary))
    atomic_write(OUT/'target.json',canonical(targets))
    print('targets verified',flush=True)
def init():
    global days,plan,market,targets,sim,shade
    days,plan=paths();market=tape()
    targets=read_json(OUT/'target.json')
    sim=base.compile_engine()
    shade=shadow.compiler();shade.__globals__['rules']=[A]*len(days)
def job(item):
    k,c,tag,*opt=item
    size={'small':50000,'large':100000}.get(tag,SIZE)
    w=np.array(targets[c][k]);v=plan[c][1]
    if tag=='postonly':w[:days.index(HYPE)]=plan[c][0][:days.index(HYPE)]
    if opt:
        for i,j,t in opt[0]:w[i:j]=targets[c][t][i:j]
    fn=shade if tag=='shadow' else sim
    stats,b=fn(market,days,w,v,x.Z1.FEES[c],REF,tag='delay' if tag=='delay' else 'normal',seed=size,fixed=tag!='compound',full=tag in ('fixed','postonly'))
    if k==REF and tag=='fixed':
        np.testing.assert_allclose(b['nav'][:-1],read_json(prev.OUT/'ledger.json')['paths'][REF][c]['nav'],rtol=1e-10)
    if tag in ('fixed','postonly'):
        orders=b['orders'];counts={}
        for j in range(4):
            r=[u for u in orders if u[2]==j]
            req=sum(abs(u[4])*u[5] for u in r)
            counts[SYMS[j]]=dict(orders=len(r),coverage=sum(u[6]*u[5] for u in r)/req if req else None)
        stats['by_asset']=counts
        offsets=[0]+[i+1 for i,q in enumerate(b['ledger']) if q[0] in days]
        amounts=np.array([[*q[7][:4],q[8],q[9],q[10]] for q in b['ledger']])
        moves=np.diff(np.vstack([np.zeros(7),amounts.cumsum(0)[np.array(offsets[1:])-1]]),axis=0)
        np.testing.assert_allclose(moves.sum(1),SIZE*np.diff(b['nav'])/b['nav'][:-1],atol=1e-6)
        stats['post_amounts']=moves[days.index(HYPE):].sum(0).tolist()
        stats['post_turn']=sum(u[11] for u in b['ledger'][offsets[days.index(HYPE)]:])/SIZE
    return item,dict(stats=stats,path={q:b[q] for q in ('nav','calendar','gross')})
def path(item):return TMP/('-'.join(item[:3])+'.json')
def execute(items):
    todo=[i for i in items if not path(i).exists()]
    print('replays',len(todo),flush=True)
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        for j,task in enumerate(as_completed([pool.submit(job,i) for i in todo]),1):
            i,v=task.result()
            atomic_write(path(i),canonical(v))
            if not j%20 or j==len(todo):print(j,flush=True)
def run():
    OUT.mkdir(exist_ok=True)
    with catalog_lock(OUT):
        freeze()
        execute([(k,c,t) for t in TAGS if t!='joint' for c in COST for k in ([REF,*CASES] if t=='fixed' else NAMES)])
if __name__=='__main__':run()


