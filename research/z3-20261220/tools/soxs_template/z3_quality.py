"""Z3.H15-H20. Continuous daily trend quality and staged risk reduction."""
from .z3_downrisk import *
from . import z3_downrisk as first_round,z3_downrisk_check as last_round
OUT=ROOT/'z3-quality_20261223'
TMP=OUT/'runs'
GROUPS=['15','16','17','18','19','20']
def key(j,u=50,h=21):return f'Z3.H{j}-p{u}-d{h}@0.1.0'
CASES={key(j,u):(j,u/100,21) for j in GROUPS for u in (25,50,75)}
CASES.update({key(j,50,h):(j,.5,h) for j in GROUPS for h in [14,30]})
CENTERS=[key(j) for j in GROUPS]
NAMES=[REF,*CENTERS]
NEAR={k:[v for v in CASES if v!=k and CASES[v][0]==CASES[k][0]] for k in CENTERS}

def quality(dates):
    f=FunctionType(seg.features.__code__,dict(vars(seg),new=source))(dates)
    panel=read_json(DUAL/'prices.json')
    seq=sorted(panel[ALT[0]])
    lp=np.log([[panel[k][d][0] if d in panel[k] else np.nan for k in ALT] for d in seq])
    for row in f:
        t=seq.index(row['cut']);n=len(row[21])
        for h in (14,21,30):
            v=lp[t-h:t+1,:n];r=np.diff(v,axis=0)
            move=v[-1]-v[0];peak=v.max(axis=0)-v[0];dd=peak-move
            scale=np.maximum(np.linalg.norm(r,axis=0),1e-12)
            eff=move/np.maximum(abs(r).sum(0),1e-12)
            keep=np.maximum(move,0)/np.maximum(peak,1e-12)
            give=dd/np.maximum(dd+peak,1e-12)
            row['q',h]=dict(mom=np.tanh(move/scale),eff=eff,keep=keep,
                quality=np.tanh(np.maximum(eff,0)*np.sqrt(h))*keep,
                damage=give*np.tanh(dd/scale),vol=scale/np.sqrt(h)/row['current'])
    return f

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
                    for name,flag in [('up',q['mom'][j]>0),('volatile',q['vol'][j]>1),('hurt',q['damage'][j]>0)]:
                        key0=f'{h}/{n}/{ALT[j]}/{name}/{int(flag)}'
                        vals.setdefault(key0,[]).append(i)
        tables[c]={k:dict(days=len(v),years=dict(Counter(ds[i][:4] for i in v)),starts=[ds[t] for j,t in enumerate(v) if j==0 or t-v[j-1]>5]) for k,v in vals.items()}
    return tables

def allocate(ds,w,features,budget,case):
    kind,amount,h=case
    out=w.copy();shift=np.zeros(3);cut=np.zeros(3);prevdir=np.zeros(3)
    for i in range(1,len(ds)):
        f=features[i-1];n=len(f[h]);b=w[i,1:1+n]
        if (ds[i]>=HYPE)!=(n==3) or min(b)<1e-9:
            shift[:]=0.;cut[:]=0.;prevdir[:]=0.;continue
        q=f['q',h]
        if kind in ('17','18','19','20'):
            weak=q['damage'] if kind!='20' else np.maximum(-q['mom'],0)
            target=.5*amount*weak
            gap=target-cut[:n];direction=np.sign(gap)
            step=np.where(direction==prevdir[:n],np.where(direction>0,.05,.025),.0125)
            cut[:n]+=np.clip(gap,-step,step);prevdir[:n]=direction
        net=b*(1-cut[:n])
        if kind=='19':net=b*(net.sum()/b.sum())
        if kind in ('15','16','18'):
            scores=np.maximum(q['mom'],0) if kind=='15' else q['quality']
            u=net/net.sum()
            aim=.2*amount*u*(scores-u@scores)*2
            aim/=max(1.,abs(aim).max()/.05)
            gap=aim-shift[:n]
            step=.005 if max(abs(shift[:n]))<1e-10 else .01
            change=shift[:n]+gap/max(1.,max(abs(gap))/step)
            room=np.maximum((.38 if n==3 else .65)-u,0)
            factor=max(1.,np.max(np.where(change>0,change/np.maximum(room,1e-14),-change/(.25*u))))
            shift[:n]=change/factor if factor<1e9 else 0.
            net=net.sum()*(u+shift[:n])
        out[i,1:1+n]=net
    for size in [50000,75000,100000]:
        stop=g.stress(out,g.SEVERE,size,g.tiers())>.85
        out[stop]=w[stop]
    out[np.max(abs(out-w),axis=1)<1e-12]=w[np.max(abs(out-w),axis=1)<1e-12]
    assert not np.any(out[w==0]) and np.array_equal(out[:,0],w[:,0]) and np.array_equal(out[:,4:],w[:,4:])
    assert np.all(out[:,1:4]>=0) and np.all(out.sum(1)<=w.sum(1)+1e-10)
    if kind in ('15','16'):np.testing.assert_allclose(out.sum(1),w.sum(1),atol=1e-10)
    return out

def freeze():
    TMP.mkdir(exist_ok=True)
    dates,plan=paths();F=quality(dates)
    proto=prev.protocol(dates,plan,F)
    proto.update(strategy_id='z3-quality',variants=CASES)
    proto['parameters'].update(primary=CENTERS,neighbors=NEAR,support=support0(dates,plan,F),
        rules='沿用上次共同收盘前最后已完成UTC20日线，下一共同收盘生效。H15正对数动量除窗口收益平方和开根后取tanh。H16为正向净涨幅除路径总长，乘期限平方根取tanh，再乘保留的窗口峰值利润比例。H17从峰值回落D，峰值涨幅P，风险折扣为0.5乘参数乘D/(D+P)乘tanh(D/平方和根)。H18先H17再H16。H19与H17同总额按原权重摊分。H20按H15负方向幅度替代H17损伤。削减单腿原目标最多12.5/25/37.5%，首次改变方向1.25点，继续减5点，恢复2.5点。倾斜按原权重乘偏离加权均值分数乘0.4乘参数，单腿内部5点封顶，首步0.5点后1点，已有越界不增，三币38%两币65%，单腿最多转出25%。退出、篮子变化或任一币无仓时重置。分档压力85%优先。21日中心，14和30日相邻。只读，非独立前瞻。',
        paired=['16/15','17/19','18/17','17/20'],diagnosis='以固定账户双成本全期和入篮后现金差拆分比较。对照最强三段按冻结分组平均现金差切回对照重放。高波动定义为窗口日均方根大于过去60日标准差，仅用于事后分解。')
    proto['data_visibility'].update(code=digest(Path(__file__)),audit=digest(Path(__file__).with_name('z3_quality_audit.py')),
        previous={u.name:z.pool.shared.old.verified(u) for u in [first_round.OUT,last_round.OUT]},
        extension={q.relative_to(x.Z1.REPO).as_posix():digest(q) for q in [LAST,DUAL/'prices.json',DUAL/'main.json',RUN/'receipts.json',Path(source.__file__),Path(first_round.__file__)]})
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
            if kind in ['18','19']:
                np.testing.assert_allclose(np.array(targets[c][k]).sum(1),np.array(targets[c][key('17',round(100*u),h)]).sum(1),atol=1e-10,rtol=0)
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


