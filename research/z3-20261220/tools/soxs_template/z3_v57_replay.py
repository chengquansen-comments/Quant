"""V57-59 emergency passive exits. Same frozen 08:00 signal and order constraints."""
from .z3_v57_support import *
from . import z3_v57_support as support57,z3_v50_replay as past50,z3_v41_replay as first41,z3_v35_replay_r2 as prev35
ROOT18=ROOT/'z3-v57-exit_20261223'
CACHE=ROOT18/'runs'
def variant(n,u=50):return f'Z3.V{n}-u{u}@0.1.0'
MODES=['57','58','59','59-loss','59-used','59-avg','59-all','59-leg']
NEW={variant(n,u):(n,u) for n in MODES for u in [25,50,75]}
VAR={B:None,**NEW}
GROUPS=[variant(n) for n in MODES]
NEIGH={variant(n):[variant(n,u) for u in (25,75)] for n in MODES}
TYPES=prev35.TYPES
def intensity(key,empty,measures):
    if key==B:return 0.
    n,u=NEW[key]
    use,loss,free,score=measures
    if (n=='59-all' and not empty) or (n=='59-leg' and empty):return 0.
    if n in ('57','58'):return u/100
    if n=='59-loss':score=loss/.85
    if n=='59-used':score=use/.85
    return min(1.,max(0.,score*u/50))

def compiler(mode):
    src=inspect.getsource(base.engine.replay)
    def patch(a,b):
        nonlocal src
        assert src.count(a)==1,a
        src=src.replace(a,b)
    patch('    last=0','    last=0\n    classes=[]')
    patch('            for j,r in enumerate(request):','''            measures=budget(held,request,px,eq,flat,TABLE)
            for j,r in enumerate(request):''')
    start=src.index('                for begin,end,dep in stages:')
    stop=src.index('                orders.append',start)
    src=src[:start]+"""                prior=weights[max(0,i-lag),j]
                lower=common[j]<prior-1e-12
                category='sell' if not buy else ('first' if abs(qty[j])<lot[j]*.5 else ('raise' if common[j]>prior+1e-12 else 'drift'))
                qanchor=anchor[j] if proxy or t<4320 else marks[i]['mark'][j]
                sigma=0. if t<4320 else (vols[i,1,j] if proxy else marks[i]['sigma'][j])
                depth0=offset[j] if proxy or t<4320 else np.clip(.18*sigma,.001,.006)
                isexit=bool(reduce[j] and flat[j] and not buy)
                empty=not any(common[:4])
                rule=policies[i]
                action=NEW[rule][0] if rule!=B else 'base'
                scale=intensity(rule,empty,measures) if isexit else 0.
                single=action in ('57','59-avg')
                near=0. if single else min(remain,np.floor(remain*scale/lot[j]+1e-8)*lot[j])
                if near*anchor[j]<minimum[j] or (remain-near)*anchor[j]<minimum[j]:
                    near=remain if near>remain/2 else 0.
                sizes=[near,remain-near]
                if full:classes.append((i,submit,stop,isexit,empty,scale,near,measures,float(eq)))
                for begin,end,dep in stages:
                    if remain<lot[j]*.5:break
                    opening=a[begin,j,0]
                    D0=depth0 if begin==submit else dep
                    normal=core.choose(V18,j,reduce[j],begin==submit,flat[j],lower,qanchor,opening,buy,D0,tick[j],category,0.,sigma,0.)
                    passive=base.engine.long_price(opening,opening,buy,0.,tick[j])
                    if scale and single:
                        normal=max(passive,shadow.price.quantize(normal+scale*(passive-normal),tick[j],False))
                    if scale and min(sizes)>lot[j]*.5 and min(sizes)*passive<minimum[j]:
                        sizes=[remain,0.] if sizes[0]>sizes[1] else [0.,remain]
                    bars=a[begin+1:end-1,j]
                    avail=np.maximum(0.,(bars[:,4]-bars[:,5] if buy else bars[:,5])*participation)
                    for child,limit in enumerate((passive,normal)):
                        if sizes[child]<lot[j]*.5:continue
                        assert (limit<opening if buy else limit>opening)
                        quotes.append([int(begin),int(end),limit])
                        hit=bars[:,1]<limit if buy else bars[:,2]>limit
                        for h in np.flatnonzero(hit & (avail>=lot[j])):
                            amount=min(sizes[child],np.floor(avail[h]/lot[j])*lot[j])
                            queue.setdefault(begin+2+int(h),[]).append((j,amount if buy else -amount,limit,oid))
                            avail[h]-=amount
                            sizes[child]-=amount;remain-=amount
                            filled+=amount;notional+=amount*limit
                            if sizes[child]<lot[j]*.5:break
                    assert abs(sum(sizes)-remain)<1e-6 and remain>=-1e-6
""" +src[stop:]
    patch('    return stats,result','    if full:result["classes"]=classes\n    return stats,result')
    if mode=='slow':
        patch('a[begin+1:end-1,j]','a[begin+6:end-1,j]')
        patch('begin+2+int(h)','begin+7+int(h)')
    if mode=='thin':patch('    journal=[]','    participation*=.5\n    journal=[]')
    if mode in ('touch','immediate'):
        patch('bars[:,1]<limit','bars[:,2]<limit')
        patch('bars[:,2]>limit','bars[:,1]>limit')
    if mode=='immediate':
        patch('a[begin+1:end-1,j]','a[begin:end-1,j]')
        patch('begin+2+int(h)','begin+1+int(h)')
    if mode=='buffer':
        patch('bars[:,1]<limit','bars[:,1]<limit*.9995')
        patch('bars[:,2]>limit','bars[:,2]>limit*1.0005')
    env=dict(vars(base),inspect=SimpleNamespace(getsource=lambda _:src))
    fn=FunctionType(base.compile_engine.__code__,env)()
    fn.__globals__.update(NEW=NEW,core=core,V18=V18,B=B,shadow=shadow,base=base,budget=budget,intensity=intensity)
    return fn
def freeze():
    CACHE.mkdir(exist_ok=True,parents=True)
    ds,plans=paths()
    proto=read_json(prev35.ROOT18/'protocol.json')
    sealed=read_json(feed35.INPUT)
    for k,h in (sealed['inputs']|proto['data_visibility']['inputs']).items():assert digest(x.Z1.REPO/k)==h
    for file,h in read_json(RUN/'receipts.json').items():assert sha(RUN/file)==h
    assert official18.verify()['strategy']==V18
    assert [v['day'] for v in sealed['rows']]==ds[:-1]
    count=support(collect())
    proto.update(strategy_id='z3-v57-exit',variants=NEW,controls=[B],baseline=B,scenarios=TYPES,
      execution='Z3.73-20 目标和 V18 正式标记价报价，纽约共同收盘定目标，北京08首挂，24小时期限，开盘分档剩余分别重报。严格整根分钟穿价，排除首尾，近档优先，共享对手量主1%压0.5%，不足最小名义合并。只处理实际有多仓且该币目标归零的卖单。V7 日收益代理。禁止委托。',
      scoring='以V18为对照，固定75000 U。普通验收，不用低频豁免。主看V59相对固定档与V18。双成本现金、年化不降，逐日最大回撤不升，共同Calmar提高。原13段交叉撤销最大正段及前三；去126预热首尾126/252、504扩展隔一期每126按低成本间较低Calmar选择。等敞口、延迟、半参与率、慢5分钟、5/10万、复利、触价、加严5bp、旧锚。累计PBO、DSR和独立前瞻分开。按V18退出日间隔21期合并，撤最大与前三，另撤2024-08-02。以标的从首挂至24h跌至少5%分组，3%、7%反证。全仓、单腿、危机期、非危机和有无HYPE独立列示。事后标签不参与报价。')
    proto['parameters']=dict(primary=GROUPS,neighbors=NEIGH,events=proto['parameters']['events'],support=count,
        rules='使用原分档及SEVERE冲击。08时按当前模拟权益，旧仓不预扣未成卖单，新增买单假定先全成，计组合压力占用P；若应清币腿全部平掉，释放L。安全预算余量F=max(0,0.85-P)。V57在V18卖价到被动卖价边界间靠近25/50/75%。V58同样的数量比例挂边界，其余V18。V59以L/(L+F)乘0.5/1/1.5、上限1确定近价数量比例。loss单看L/0.85，used看P/0.85，avg以同一比例插值为单价，all和leg仅全仓或仅单腿。08冻结，开盘保持子单各自余量。不得当作真实强平概率。')
    proto['data_visibility'].update(script57=digest(Path(__file__)),budget=digest(Path(support57.__file__)),tiers=digest(g.TIERS),history57={s.name:z.pool.shared.old.verified(s) for s in [prev35.ROOT18,first41.ROOT18,past50.ROOT18]})
    if not (ROOT18/'protocol.json').exists():jm.write_frozen(ROOT18/'protocol.json',proto)
    else:assert read_json(ROOT18/'protocol.json')==json.loads(json.dumps(proto))
    return proto
def init():
    global ds,plans,market,vols,sims,marks
    ds,plans=paths();market=tape();vols=compute(market,ds)
    marks=read_json(feed35.INPUT)['rows']
    sims={t:compiler(t) for t in ('normal','thin','slow','buffer','touch','immediate')}
def job(item):
    k,c,tag,*opt=item
    size={'small':50000,'large':100000}.get(tag,SIZE)
    w,v=plans[c];rules=[k]*len(ds)
    if opt:
        for l,r,h in opt[0]:rules[l:r]=[h]*(r-l)
    proxy=tag=='proxy'
    mt,deadline=prev35.clock(market,marks,[B]*len(ds),proxy)
    fn=sims.get(tag,sims['normal']);fn.__globals__.update(policies=rules,vols=vols,deadlines=deadline,marks=marks,proxy=proxy)
    full=tag=='fixed'
    st,b=fn(mt,ds,w,v,x.Z1.FEES[c],REF,tag='delay' if tag=='delay' else 'normal',seed=size,fixed=tag!='compound',full=full)
    path0={n:b[n] for n in ('nav','calendar','gross')}
    if full:
        a=mt[0];fills={};exits=[]
        for oid,j,ts,px,amt in b['fills']:fills.setdefault(oid,[]).append((ts,px,amt))
        for oid,(order,cl) in enumerate(zip(b['orders'],b['classes'],strict=True)):
            i,m,stop,isexit,empty,scale,near,measures,eq=cl
            if not isexit:continue
            day,_,j,_,r,_,filled,value,left,quotes=order
            entry=a[m,j,0];end=a[stop-1,j,3];fs=fills.get(oid,[])
            assert all(m<ts<stop for ts,_,_ in fs) and abs(sum(abs(q) for _,_,q in fs)-filled)<1e-6
            wait=(sum((ts-m)*abs(q) for ts,px,q in fs)+left*(stop-m))/abs(r)
            lag1=sum(abs(q) for ts,px,q in fs if ts<=m+60)
            residual=abs(r)-lag1
            proceeds=value+left*end
            exits.append(dict(i=i,j=j,day=day,allflat=empty,requested=abs(r)*entry,left=left*entry,first_hour_left=residual*entry,
                cost_vs_entry=abs(r)*entry-proceeds,wait=wait,score=measures[3],pressure=measures[0],released=measures[1],free=measures[2],eq=eq,
                fraction=scale,near=near*entry,decline=1-end/entry if stop-m==1440 else None,limit=quotes[0][2],
                miss_loss=left*(entry-end),sold=value))
        st['exits']=exits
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
    ds,p=paths()
    pairs={k:(k,B) for k in GROUPS}
    items=[(k,c,tag) for tag in TYPES for k in (list(VAR) if tag=='fixed' else [B,*GROUPS]) for c in COST]
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        run_batch(items,pool)
        previous=read_json(core.OUT/'ledger.json')['paths']
        for c in COST:np.testing.assert_allclose(load0(B,c,'proxy')['path']['nav'],previous[V18][c]['nav'],rtol=1e-11)
        print('baseline checked',flush=True)
        for c in COST:np.testing.assert_allclose(load0(B,c)['path']['nav'],read_json(prev35.ROOT18/'ledger.json')['paths'][B][c]['nav'],rtol=1e-11)
        record,jobs=FunctionType(diag.tasks0.__code__,dict(globals(),COMPARE=pairs))(ds)
        run_batch(jobs,pool)
    atomic_write(ROOT18/'ablation.json',canonical(dict(record=record,code=digest(Path(diag.__file__)))))
if __name__=='__main__':run()
