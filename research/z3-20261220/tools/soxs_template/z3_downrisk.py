"""Z3.H08-H11: downside contributions and gated spare exposure. Offline only."""
from .z3_downrisk_inputs import *
from . import z3_downrisk_inputs as source
from itertools import product
OUT=ROOT/'z3-downrisk_20261223'
TMP=OUT/'runs'
GROUPS=['08','08diag','09','10','10pro','10wide','10widepro','11']
def key(j,u=50,h=21):return f'Z3.H{j}-p{u}-d{h}@0.1.0'
CASES={key(j,u):(j,u/100,21) for j in GROUPS for u in (25,50,75)}
CASES.update({key(j,50,h):(j,.5,h) for j in ['09','10','10wide','11'] for h in [14,30]})
CENTERS=[key(j) for j in GROUPS]
NAMES=[REF,*CENTERS]
NEAR={k:[v for v in CASES if v!=k and CASES[v][0]==CASES[k][0]] for k in CENTERS}
TAGS=prev.TAGS
def erc(S,b):
    # Solve Sx=b/x by positive coordinate roots, then remove arbitrary scale.
    x0=np.sqrt(b/np.diag(S))
    for loop in range(100):
        for i in range(len(b)):
            z0=S[i]@x0-S[i,i]*x0[i]
            x0[i]=2*b[i]/(np.sqrt(z0*z0+4*b[i]*S[i,i])+z0)
        if max(abs(x0*(S@x0)-b))<1e-11:break
    assert max(abs(x0*(S@x0)-b))<1e-9
    return x0/sum(x0)
def signal(dates):
    f0=FunctionType(seg.features.__code__,dict(vars(seg),new=source))(dates)
    panel=read_json(DUAL/'prices.json')
    ds=sorted(panel[ALT[0]])
    values=np.log([[panel[s][d][0] if d in panel[s] else np.nan for s in ALT] for d in ds])
    for row in f0:
        j=ds.index(row['cut']);n=len(row[21])
        r=np.diff(values[j-60:j+1,:n],axis=0)
        assert np.isfinite(r).all()
        q=np.minimum(r,0)
        S=q.T@q/len(q)
        row['S']=S
        row['erc']=erc(S,np.ones(n)/n)
        row['diag']=erc(np.diag(np.diag(S)),np.ones(n)/n)
        for h in [14,21,30]:
            v=row[h]
            strength=np.tanh(np.maximum(0,np.minimum(v,(v-v.mean())*n/(n-1)))/(np.sqrt(h)*row['current']))
            row['power',h]=strength
            b=1+strength
            row['strength',h]=erc(S,b/b.sum())
    return f0
def budgets(c,ds):
    b=read_json(ROOT/'z3-causes-87_20261220/factors.json')[c]['budget']
    b.extend([read_json(file)['outputs'][c]['budget'] for file in (prior.LAST,LAST)])
    assert len(b)==len(ds)
    return np.asarray(b)
def support0(ds,plans,f0):
    result={}
    for c,(w,_) in plans.items():
        bud=budgets(c,ds)
        masks={}
        for h in (14,21,30):
            for i in range(1,len(ds)-1):
                f=f0[i-1];n=len(f[h]);t=w[i,1:1+n]
                if (ds[i]>=HYPE)!=(n==3) or t.min()<1e-9:continue
                cash=abs(w[i]).sum()<1
                for sym,hit in [('basket',max(f['power',h])>0),('HYPE',n==3 and f['power',h][-1]>0)]:
                    if sym=='HYPE' and n<3:continue
                    for label,flag in [('strong',hit),('idle',hit and cash and bud[i]>=1),('strict',hit and cash and 1<=bud[i]<1.2),('split',sum(f[h]>0)==1)]:
                        masks.setdefault(f'{h}/{sym}/{label}/{int(flag)}',[]).append(i)
        result[c]={k:dict(n=len(t),years=dict(Counter(ds[i][:4] for i in t)),starts=[ds[j] for i,j in enumerate(t) if not i or j-t[i-1]>5]) for k,t in masks.items()}
    return result

def allocate(ds,w,features,budget,case):
    kind,amount,h=case
    out=w.copy();delta=np.zeros(3);streak=np.zeros(3)
    for i in range(1,len(ds)):
        info=features[i-1];n=len(info[h]);b=w[i,1:1+n]
        if (ds[i]>=HYPE)!=(n==3) or min(b)<1e-9:
            delta[:]=0.;streak[:]=0.;continue
        u=b/b.sum()
        room=np.maximum((.38 if n==3 else .65)-u,0)
        power=info['power',h]
        if kind.startswith('10'):
            # Never use capital withdrawn by the defensive 0.4-1.0 budget.
            free=max(0.,1-abs(w[i]).sum())
            if budget[i]<1-1e-10:free=0.
            if 'wide' not in kind:free=min(free,b.sum()*max(0.,1.2/budget[i]-1.))
            if free<1e-10:
                delta[:]=0.;streak[:]=0.;continue
            streak[:n]=(streak[:n]+1)*(power>0)
            aim=min(.1*amount,free)*power/max(1.,sum(power))
            # Soft ramp and confirmation; exits, stress and hard headroom take precedence.
            add=np.clip(aim-delta[:n],-.01,np.where(streak[:n]>=2,.01,.005))+delta[:n]
            add=np.minimum(add,.25*b)
            add*=min(1,free/max(1.e-12,add.sum()))
            delta[:n]=add
            out[i,1:1+n]=b+(u*sum(add) if kind.endswith('pro') else add)
        else:
            if kind=='11':
                aim=np.zeros(n)
                if (info[h]>0).sum()==1:
                    j=np.argmax(info[h])
                    inc=.1*amount*power[j]
                    aim=-inc*u/(1-u[j]);aim[j]=inc
            else:
                target=info[{'08':'erc','08diag':'diag','09':('strength',h)}[kind]]
                aim=amount*(target-u)
            aim/=max(1.,abs(aim).max()/.05)
            step=aim-delta[:n]
            limit=.005 if kind=='11' and abs(delta[:n]).sum()<1e-9 else .01
            shift=delta[:n]+step/max(1.,abs(step).max()/limit)
            factor=max(1.,np.max(np.where(shift>0,shift/np.maximum(room,1e-14),-shift/(.25*u))))
            shift=shift/factor if factor<1e9 else np.zeros(n)
            delta[:n]=shift
            out[i,1:1+n]=b.sum()*(u+shift)
    table=g.tiers()
    for size in [50000,75000,100000]:
        stop=g.stress(out,g.SEVERE,size,table)>.85
        out[stop]=w[stop]
    out[np.max(abs(out-w),axis=1)<1e-12]=w[np.max(abs(out-w),axis=1)<1e-12]
    assert not np.any(out[w==0]) and np.array_equal(out[:,0],w[:,0]) and np.array_equal(out[:,4:],w[:,4:])
    if kind.startswith('10'):
        assert np.all(out[:,1:4]>=w[:,1:4]-1e-11) and not np.any(abs(out-w)[budget<1-1e-10]>1e-10)
        assert np.all(abs(out).sum(1)<=np.maximum(abs(w).sum(1),1)+1e-10)
    else:np.testing.assert_allclose(out.sum(1),w.sum(1),atol=1e-10)
    return out
def tape():return tapes()
def freeze():
    TMP.mkdir(exist_ok=True)
    dates,plan=paths();F=signal(dates)
    proto=prev.protocol(dates,plan,F)
    proto.update(strategy_id='z3-downrisk',variants=CASES)
    proto['parameters'].update(primary=CENTERS,neighbors=NEAR,support=support0(dates,plan,F),
      rules='H08近60个已收日线的负对数收益二阶矩等风险贡献，diag仅对角。H09用绝对与相对强度提高风险份额。向目标靠近25/50/75%，每轮最多1点、单腿额外5点、有限制时立即收回。H11唯一正收益币按强度从其余持币转配，首步0.5点。原有腿全为正时才允许。H10不减其他腿，账户总名义低于100%、加密预算不低于1时，最多用加密乘数至1.2的名义余量。wide放宽至只看组合名义余量。上限2.5/5/7.5账户点，按强度缩放，单腿初步0.5点，持续两次后步进1点，单腿不超原目标25%增量；退出及风险优先。pro将相同额度按原有持仓比例分配。使用上一个纽约共同收盘前已完成的日线。等名义是目标对照，成交后另做实际均值匹配。')
    proto['data_visibility'].update(code=digest(Path(__file__)),previous={u.name:z.pool.shared.old.verified(u) for u in [prev.OUT,second.OUT]},
        extension={q.relative_to(x.Z1.REPO).as_posix():digest(q) for q in [LAST,DUAL/'prices.json',DUAL/'main.json',RUN/'receipts.json',Path(source.__file__)]})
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
        for u in (25,50,75):
            for kind in ['10','10wide']:
                a,b=[np.array(targets[c][key(k,u)]) for k in (kind,kind+'pro')]
                np.testing.assert_allclose(a.sum(1),b.sum(1),atol=1e-10,rtol=0)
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


