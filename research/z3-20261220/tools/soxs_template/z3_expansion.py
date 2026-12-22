"""Z3.H21-H24. Exploratory volatility expansion test following H15-H20."""
from .z3_quality import *
from . import z3_quality as round1
OUT=ROOT/'z3-expansion_20261223'
TMP=OUT/'runs'
GROUPS=['21','22','23','24']
def key(j,u=50,h=21):return f'Z3.H{j}-p{u}-d{h}@0.1.0'
CASES={key(j,u):(j,u/100,21) for j in GROUPS for u in (25,50,75)}
CASES.update({key(j,50,h):(j,.5,h) for j in GROUPS for h in [14,30]})
CENTERS=[key(j) for j in GROUPS]
NAMES=[REF,*CENTERS]
NEAR={k:[v for v in CASES if v!=k and CASES[v][0]==CASES[k][0]] for k in CENTERS}

def support0(ds,plans,F):
    tables={}
    for c,(w,_) in plans.items():
        vals={}
        for i in range(1,len(ds)-1):
            f=F[i-1];n=len(f[21])
            if (ds[i]>=HYPE)!=(n==3) or min(w[i,1:1+n])<1e-9:continue
            for h in (14,21,30):
                q=f['q',h]
                for j in range(n):
                    for name,flag in [('up',q['mom'][j]>0),('volatile',q['vol'][j]>1),('highDown',q['mom'][j]<0 and q['vol'][j]>1),('lowDown',q['mom'][j]<0 and q['vol'][j]<=1)]:
                        key0=f'{h}/{n}/{ALT[j]}/{name}/{int(flag)}'
                        vals.setdefault(key0,[]).append(i)
        tables[c]={k:dict(days=len(v),years=dict(Counter(ds[i][:4] for i in v)),starts=[ds[t] for j,t in enumerate(v) if j==0 or t-v[j-1]>5]) for k,v in vals.items()}
    return tables

def allocate(ds,w,features,budget,case):
    kind,amount,h=case
    out=w.copy();shift=np.zeros(3);cut=np.zeros(3);prevdir=np.zeros(3);streak=np.zeros(3)
    for i in range(1,len(ds)):
        f=features[i-1];n=len(f[h]);b=w[i,1:1+n]
        if (ds[i]>=HYPE)!=(n==3) or min(b)<1e-9:
            shift[:]=0.;cut[:]=0.;prevdir[:]=0.;streak[:]=0;continue
        q=f['q',h]
        v=q['vol']
        gate0=np.maximum(0.,1-1/np.maximum(v*v,1e-10)) if kind!='24' else np.maximum(0.,1-v*v)
        weak=q['damage'] if kind=='21' else np.maximum(-q['mom'],0)
        target=.5*amount*weak*gate0
        gap=target-cut[:n];direction=np.sign(gap)
        streak[:n]=np.where(direction==prevdir[:n],streak[:n]+1,1)
        step=np.where(streak[:n]==1,.005,np.where(streak[:n]==2,.0125,np.where(direction>0,.025,.0125)))
        cut[:n]+=np.clip(gap,-step,step);prevdir[:n]=direction
        net=b*(1-cut[:n])
        if kind=='23':net=b*(net.sum()/b.sum())
        out[i,1:1+n]=net
    for size in [50000,75000,100000]:
        stop=g.stress(out,g.SEVERE,size,g.tiers())>.85
        out[stop]=w[stop]
    out[np.max(abs(out-w),axis=1)<1e-12]=w[np.max(abs(out-w),axis=1)<1e-12]
    assert not np.any(out[w==0]) and np.array_equal(out[:,0],w[:,0]) and np.array_equal(out[:,4:],w[:,4:])
    assert np.all(out[:,1:4]>=0) and np.all(out.sum(1)<=w.sum(1)+1e-10)
    assert np.all(out[:,1:4]<=w[:,1:4]+1e-10)
    return out

def freeze():
    TMP.mkdir(exist_ok=True)
    dates,plan=paths();F=quality(dates)
    proto=prev.protocol(dates,plan,F)
    proto.update(strategy_id='z3-expansion',variants=CASES)
    proto['parameters'].update(primary=CENTERS,neighbors=NEAR,support=support0(dates,plan,F),
        rules='事后新假设。沿用H15—20时钟与目标约束，窗口收益均方根除60日标准差为v。H21以H17峰值损伤、H22以H20负动量各自乘max(0,1-1/v²)抑制平静期误减。H23与H22总目标相同按原比例分摊。H24负动量乘max(0,1-v²)镜像对照。中心最多减原币目标25%，相邻12.5%和37.5%。同方向首步0.5点、二次1.25点、三次后减2.5点或恢复1.25点。原策略离场或篮子变动重置。期限21日，邻档14和30。无新样本。',step=.005,cap=.25,
        paired=['22/23'],diagnosis='检验波动扩张防守是否在全期及不同币篮均改善，并用同日同额削减分离识别弱币的效果。')
    proto['data_visibility'].update(code=digest(Path(__file__)),audit=digest(Path(__file__).with_name('z3_expansion_audit.py')),
        previous={u.name:z.pool.shared.old.verified(u) for u in [first_round.OUT,last_round.OUT,round1.OUT,ROOT/'z3-quality-pairs-r2_20261223']},
        extension={q.relative_to(x.Z1.REPO).as_posix():digest(q) for q in [LAST,DUAL/'prices.json',DUAL/'main.json',RUN/'receipts.json',Path(source.__file__),Path(first_round.__file__),Path(round1.__file__)]})
    for file,h in read_json(RUN/'receipts.json').items():assert sha(RUN/file)==h
    lock=OUT/'protocol.json'
    if not lock.exists():jm.write_frozen(lock,proto)
    else:assert read_json(lock)==json.loads(json.dumps(proto))
    targets={};summary={}
    for c,(w,y) in plan.items():
        targets[c]={REF:w.tolist()};summary[c]={}
        for k,case in CASES.items():
            z0=allocate(dates,w,F,budgets(c,dates),case)
            targets[c][k]=z0.tolist()
            impact=np.max(abs(z0-w),axis=1)>1e-10
            summary[c][k]=dict(latest=z0[-1].tolist(),days=int(impact[:-1].sum()),hype_days=int((abs(z0[:-1,3]-w[:-1,3])>1e-10).sum()))
        for k,(kind,u,h) in CASES.items():
            if kind=='23':
                np.testing.assert_allclose(np.array(targets[c][k]).sum(1),np.array(targets[c][key('22',round(100*u),h)]).sum(1),atol=1e-10,rtol=0)
        for cut in [500,1024]:
            for k in CENTERS:
                test=allocate(dates[:cut],w[:cut],F[:cut],budgets(c,dates)[:cut],CASES[k])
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
        np.testing.assert_allclose(b['nav'][:-1],read_json(first_round.OUT/'ledger.json')['paths'][REF][c]['nav'][:-1],rtol=1e-10)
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


