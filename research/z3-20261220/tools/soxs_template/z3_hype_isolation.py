"""Z3.H allocation overlays on frozen Z3.73-20 daily targets. No live trading."""
from .z3_strength_inputs import *
from . import z3_strength_inputs as inp,z3_retry85 as shadow,z3_stability99 as last
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime,timezone
from .z3_stability99 import A
from . import z3_strength as phase1
OUT=ROOT/'z3-hype-isolation_20261222'
TMP=OUT/'runs'
REF=OFFICIAL
def key(j,u=50,h=21):return f'Z3.H{j:02d}-isolated-p{u}-d{h}@0.1.0'
CASES={key(j,u):(j,u/100,21) for j in (1,2,3,4,5,6,7) for u in (25,50,75)}
CASES.update({key(j,50,h):(j,.5,h) for j in (3,5,7) for h in (14,30)})
CENTERS=[key(j) for j in range(1,8)]
NAMES=[REF,*CENTERS]
NEAR={k:[v for v in CASES if v!=k and CASES[v][0]==CASES[k][0]] for k in CENTERS}
TAGS=phase1.TAGS
def isolated(dates,w,F,case,hist):
    j,alpha,h=case
    result=w.copy()
    if j!=7:
        parent=np.array(hist[phase1.key(j,round(alpha*100),h)])
    delta=0.;age=0
    for i,day in enumerate(dates):
        if day<=HYPE or min(w[i,1:4])<1e-9:
            age=0;delta=0;continue
        total=w[i,1:4].sum()
        if j!=7:change=parent[i,3]-w[i,3]
        else:
            b=w[i,3]/total
            r=F[i-1][h]
            active=(r[2]>0 and r[2]>r[:2].mean() and b<1/3)
            age=age+1 if active else 0
            target=min(.05,alpha*(1/3-b)) if active else 0.
            step=.005 if age<=1 else .01
            delta=max(0,min(1/3-b,delta+np.clip(target-delta,-step,step)))
            change=total*delta
        if abs(change)<1e-12:continue
        result[i,1:3]*=1-change/w[i,1:3].sum()
        result[i,3]+=change
    for size in (50000,75000,100000):
        blocked=g.stress(result,g.SEVERE,size,g.tiers())>.85
        result[blocked]=w[blocked]
    np.testing.assert_allclose(w[:,1]*result[:,2],w[:,2]*result[:,1],atol=1e-12)
    np.testing.assert_allclose(w.sum(1),result.sum(1),atol=1e-12)
    assert result[:,1:4].min()>=0 and not np.any(result[w==0])
    return result
def freeze():
    TMP.mkdir(exist_ok=True,parents=True)
    dates,plan=paths();features0=features(dates)
    proto=phase1.protocol(dates,plan,features0)
    proto.update(strategy_id='z3-hype-isolation',variants=CASES)
    proto['parameters'].update(primary=CENTERS,neighbors=NEAR,intervention='事后独立拆解，只保留各组HYPE目标的变化，从ETH与SOL按原名义同比转入转出。不改BTC、V7、任何零仓。H07仅HYPE自身上涨且跑赢其他两币平均且低于等权，向三分之一回补25/50/75%的缺口。第一步最多0.5点，连续满足后每日1点，最多5点；撤销每日0.5点，退出和回到等权优先。所有路径从入篮前同一账户接续。')
    proto['data_visibility'].update(first=z.pool.shared.old.verified(phase1.OUT),code=digest(Path(__file__)))
    lock=OUT/'protocol.json'
    if not lock.exists():jm.write_frozen(lock,proto)
    else:assert read_json(lock)==json.loads(json.dumps(proto))
    before=read_json(phase1.OUT/'target.json')
    assert digest(phase1.OUT/'target.json')==read_json(phase1.OUT/'results.json')['targets']
    targets={};weights={}
    for c,(w,y) in plan.items():
        targets[c]={};weights[c]={}
        for k in [REF,*CASES]:
            z0=w if k==REF else isolated(dates,w,features0,CASES[k],before[c])
            targets[c][k]=z0.tolist()
            weights[c][k]=dict(target=z0[-1].tolist(),before=w[-1].tolist(),active=int((abs(z0-w).max(1)>1e-10).sum()))
    atomic_write(OUT/'weights.json',canonical(weights))
    atomic_write(OUT/'target.json',canonical(targets))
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
        np.testing.assert_allclose(b['nav'][:-1],read_json(SOURCE/'ledger.json')['paths'][base.name('fixed',SIZE,20)][c]['nav'],rtol=1e-10)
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
