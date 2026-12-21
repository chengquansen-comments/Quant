"""Z3.H allocation overlays on frozen Z3.73-20 daily targets. No live trading."""
from .z3_strength_inputs import *
from . import z3_strength_inputs as inp,z3_retry85 as shadow,z3_stability99 as last
from concurrent.futures import ProcessPoolExecutor,as_completed
from datetime import datetime,timezone
from .z3_stability99 import A
OUT=RP
TMP=RP/'runs'
REF=OFFICIAL
def key(j,u=50,h=21):return f'Z3.H{j:02d}-p{u}-d{h}@0.1.0'
CASES={key(j,u):(j,u/100,21) for j in range(1,7) for u in (25,50,75)}
CASES.update({key(j,50,h):(j,.5,h) for j in (3,5) for h in (14,30)})
CENTERS=[key(j) for j in range(1,7)]
NAMES=[REF,*CENTERS]
NEAR={k:[v for v in CASES if v!=k and CASES[v][0]==CASES[k][0]] for k in CENTERS}
TAGS=['fixed','delay','shadow','compound','small','large','postonly','joint']
def target(b,signals,j,alpha,h):
    m=risk_weights(signals['vol'])
    if j==1:return b*(1/len(b)/m)**alpha
    if j in (2,4,6):
        field={2:'down',4:'current_down',6:'current'}[j]
        return b*(risk_weights(signals[field])/m)**alpha
    r=signals[h]
    excess=(r-r.mean())*len(r)/(len(r)-1)
    strength=np.tanh(np.maximum(0,np.minimum(r,excess))/(np.sqrt(h)*signals['current']))
    if j==3:return b*(1/len(b)/m)**(alpha*strength*(m<1/len(b)))
    return b*(1+.4*alpha*strength)
def redistribute(dates,w,F,case,postonly=False):
    j,alpha,h=case
    y=w.copy();delta=np.zeros(3)
    table=g.tiers()
    for i,day in enumerate(dates):
        n=3 if day>=HYPE else 2
        b=w[i,1:n+1];total=b.sum()
        if not i or len(F[i-1][h])!=n or min(b)<1e-9 or (postonly and n<3):
            delta[:]=0.;continue
        b=b/total
        aim=target(b,F[i-1],j,alpha,h);aim=aim/aim.sum()-b
        # No change to gross, BTC or zero legs. Move at most 1 pp per decision, 5 pp in total.
        aim/=max(1.,abs(aim).max()/.05)
        old=delta[:n].copy()
        step=aim-old
        change=old+step/max(1.,abs(step).max()/.01)
        # Retain original exits and never raise an already large share further.
        room=np.maximum(0.,(.38 if n==3 else .65)-b)
        ratio=max(1.,np.max(np.where(change>0,change/np.maximum(room,1e-15),-change/np.maximum(b*.25,1e-15))))
        if ratio>1e8:change[:]=0.
        else:change/=ratio
        delta[:n]=change
        y[i,1:n+1]=total*(b+change)
    # Freeze official guard restrictions. If a proposed shift breaches the 85% stress bound, revert.
    for size in (50000,75000,100000):
        pressure=g.stress(y,g.SEVERE,size,table)
        out=pressure>.85
        y[out]=w[out]
    y[np.max(abs(y-w),axis=1)<1e-12]=w[np.max(abs(y-w),axis=1)<1e-12]
    np.testing.assert_allclose(y.sum(1),w.sum(1),atol=1e-11,rtol=0)
    assert (y[:,1:4]>=0).all() and not np.any(y[w==0]) and (y[:,0]==w[:,0]).all()
    return y
def protocol(dates,plan,F):
    proto=read_json(SOURCE/'protocol.json')
    events=proto['parameters']['events']
    events[-1][1]=len(dates)-1
    return dict(strategy_id='z3-strength-h',strategy_version='0.1.0',baseline=REF,variants=CASES,capital=[SIZE,50000,100000],
      parameters=dict(primary=CENTERS,neighbors=NEAR,events=events,support=support(dates,plan,F),step=.01,cap=.05,
       rules='在原版加密目标上只调整非BTC持币内部配比，至少所有当期山寨腿都有效。上次共同收盘前最后已完成UTC20日线，次一共同收盘生效。月初60日倒波动权重m，三币按原25%-38%截断，两币段用两币倒波动作泛化参考。H01朝等权修正，H02以月初下行均方根替代，H04用滚动下行风险，H06用滚动总波动，修正乘数为替代权重除m的参数次幂。H03只对月度低于等权且上涨并跑赢其他币均值者部分抵消惩罚，H05直接奖励强势。强度为自身与超额对数涨幅较小正部除近期60日波动和期限平方根后取tanh。H03指数为参数乘强度，H05乘数1+0.4乘参数乘强度。调整后归一，单腿额外占比每次向目标移动最多1点、合计最多5点，单次分布最大38%（前两币65%），已有越界不增加，减幅不超原目标25%。退出、风险限制和越界时优先收回修正。'),
      windows=[dates[0],HYPE,dates[-1]],costs=x.Z1.FEES,scenarios=TAGS,
      execution='Z3.81固定7.5万主账本，V7日收益代理。纽约共同收盘日级决策，北京08时模拟被动执行，分钟仅判成交。交易端85%分档保护，保留原资金份额与风险预算路径；未改底层JM8。另测延迟一轮、5万、10万、复利、84影子报价、仅入篮后开启、全期按共同收盘代理无模拟执行的诊断。',
      scoring='固定中心50%，不替换。与正式Z3.73-20同日同成本；主看有HYPE段及仅入篮后开启的收益和自然日回撤，要求双成本回撤不升、年化不降、共同Calmar提高。去前126，首尾126/252，扩展504步126按双成本较低共同Calmar选档并滞后一期。冻结事件撤销最佳及前三，等平均敞口、邻档、延迟、累计PBO/DSR。历史已见，不自动晋升。',
      data_visibility=dict(old=verify(),latest=dates[-1],active=digest(off.ACTIVE),prior=z.pool.shared.old.verified(last.OUT),
      inputs={v.relative_to(x.Z1.REPO).as_posix():digest(v) for v in (new.LAST,new.DUAL/'prices.json',new.DUAL/'main.json',new.R/'receipts.json',Path(new.__file__),Path(inp.__file__),Path(__file__),Path(shadow.__file__),g.TIERS)}))
def freeze():
    TMP.mkdir(exist_ok=True)
    dates,plan=paths();features0=features(dates)
    proto=protocol(dates,plan,features0)
    lock=OUT/'protocol.json'
    if not lock.exists():jm.write_frozen(lock,proto)
    else:assert read_json(lock)==json.loads(json.dumps(proto))
    targets={};weights={}
    for c,(w,y) in plan.items():
        targets[c]={};weights[c]={}
        for k in [REF,*CASES]:
            z0=w if k==REF else redistribute(dates,w,features0,CASES[k])
            targets[c][k]=z0.tolist()
            weights[c][k]=dict(target=z0[-1].tolist(),before=w[-1].tolist(),active=int((abs(z0-w).max(1)>1e-10).sum()))
        print(c,'plans ok',flush=True)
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
    with catalog_lock(OUT):
        freeze()
        execute([(k,c,t) for t in TAGS if t!='joint' for c in COST for k in ([REF,*CASES] if t=='fixed' else NAMES)])
if __name__=='__main__':run()
