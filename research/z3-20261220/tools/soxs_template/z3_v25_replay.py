"""Z3.V25-28 recovery-only quotes on frozen exposure paths."""
from .z3_v18_replay import *
from . import z3_v18_replay as prior18,z3_v18_follow as prior22,z3_v18_ablate as diag,z3_v25_inputs as cause
ROOT18=ROOT/'z3-v25-restore_20261223'
CACHE=ROOT18/'runs'
EPI=cause.INPUTS/'episodes.json'
def variant(n,u=50):return f'Z3.V{n}-u{u}@0.1.0'
NEW={variant(n,u):(str(n),u) for n in (25,26,27,28) for u in (25,50,75)}
NEW.update({variant(n):(n,50) for n in ['27-native','27-margin','27-pressure','27-week','27-inverse','25-bare','26-bare','26-price']})
VAR={A:None,V17:None,V18:None,**NEW}
GROUPS=[variant(n) for n in range(25,29)]
NEIGH={variant(n):[variant(n,u) for u in (25,75)] for n in range(25,29)}

def split(name,kind,state,sigma,info):
    if name in (A,V17,V18):return (name,0.)
    typ,u=NEW[name]
    if kind=='raise':return (A if typ.endswith('bare') else V17,0.)
    if kind!='first' or not state['restore'] or not sigma:return (A,0.)
    row=info[state['birth']]
    reason=row['cause']
    if typ in ('25','25-bare'):return (uid(16,u),0.)
    if typ in ('26','26-bare','26-price'):return (V16,u/100)
    if typ=='28':return (V16,min(1.,row['repair']*u/50))
    if typ=='27':return (V16,0. if reason=='native' else u/100)
    if typ=='27-inverse':return (V16,.5 if reason=='native' else 0.)
    applicable=(typ=='27-week' and row['weekly_min']<1) or typ=='27-'+reason
    return (V16 if applicable else A,0.)

def compiler(mode):
    body=inspect.getsource(base.engine.replay)
    def patch(a,b):
        nonlocal body
        assert body.count(a)==1,a
        body=body.replace(a,b)
    patch('    last=0','    last=0\n    classes=[]')
    start=body.index('                for begin,end,dep in stages:')
    stop=body.index('                orders.append',start)
    body=body[:start]+"""                si=max(0,i-lag+1)
                before=weights[max(0,i-lag),j]
                lower=common[j]<before-1e-12
                empty=bool(np.all(abs(qty[:4])<lot[:4]*.5))
                kind0='sell' if not buy else ('first' if abs(qty[j])<lot[j]*.5 else ('raise' if common[j]>before+1e-12 else 'drift'))
                state=labels0[si][j]
                key0=policies[i]
                if kind0=='first' and state['restore'] and state['birth'] in overrides:key0=overrides[state['birth']]
                sigma=vols[i,1,j] if t>=4320 else 0.
                style,near=split(key0,kind0,state,sigma,info)
                near_qty=np.floor(remain*near/lot[j]+1e-8)*lot[j]
                if near and near_qty*anchor[j]<minimum[j]:near_qty=0.
                if near and (remain-near_qty)*anchor[j]<minimum[j]:near_qty=remain
                leaves=[near_qty,remain-near_qty]
                if full:classes.append([kind0,si,i,empty,key0,near])
                for begin,end,dep in stages:
                    if remain<lot[j]*.5:break
                    def price0(n):
                        return core.choose(n,j,reduce[j],begin==submit,flat[j],lower,anchor[j],a[begin,j,0],buy,dep,tick[j],kind0,0.,sigma,0.)
                    limits0=[price0(A),price0(style)]
                    if key0==variant('26-price') and near:
                        mix=shadow.price.quantize(sum(limits0)/2,tick[j],True)
                        limits0=[mix,mix]
                    if near and min(leaves)>lot[j]*.5 and min(leaves)*min(limits0)<minimum[j]:
                        # Consolidate untradeable dust into the larger child.
                        m0=int(leaves[1]>leaves[0])
                        leaves=[remain if v0==m0 else 0. for v0 in range(2)]
                    bars=a[begin+1:end-1,j]
                    avail=np.maximum(0.,(bars[:,4]-bars[:,5] if buy else bars[:,5])*participation)
                    for child,limit in enumerate(limits0):
                        if leaves[child]<lot[j]*.5:continue
                        assert (limit<a[begin,j,0] if buy else limit>a[begin,j,0])
                        quotes.append([int(begin),int(end),limit])
                        hit=bars[:,1]<limit if buy else bars[:,2]>limit
                        for h in np.flatnonzero(hit&(avail>=lot[j])):
                            amount=min(leaves[child],np.floor(avail[h]/lot[j])*lot[j])
                            queue.setdefault(begin+2+int(h),[]).append((j,amount if buy else -amount,limit,oid))
                            avail[h]-=amount
                            leaves[child]-=amount
                            remain-=amount
                            filled+=amount;notional+=amount*limit
                            if leaves[child]<lot[j]*.5:break
                    assert abs(sum(leaves)-remain)<1e-7 and remain>=-1e-7
"""+body[stop:]
    patch('    return stats,result','    if full:result["classes"]=classes\n    return stats,result')
    if mode=='thin':patch('    journal=[]','    participation*=.5\n    journal=[]')
    if mode=='slow':
        patch('a[begin+1:end-1,j]','a[begin+6:end-1,j]')
        patch('begin+2+int(h)','begin+7+int(h)')
    env=dict(vars(base),inspect=SimpleNamespace(getsource=lambda _:body))
    fn=FunctionType(base.compile_engine.__code__,env)()
    fn.__globals__.update(core=core,variant=variant,shadow=shadow,A=A,split=split)
    return fn

def freeze():
    CACHE.mkdir(exist_ok=True,parents=True)
    ds,p0=paths()
    inp=read_json(EPI)
    for k,h in inp['inputs'].items():assert digest(x.Z1.REPO/k)==h
    for file,h in read_json(RUN/'receipts.json').items():assert sha(RUN/file)==h
    proto=read_json(prior18.ROOT18/'protocol.json')
    for k,h in proto['data_visibility']['study'].items():assert digest(x.Z1.REPO/k)==h
    for c,(w,v) in p0.items():
        indices={i for i in range(1,len(ds)-1) if w[i-1,:4].sum()<=1e-12 and w[i,:4].sum()>1e-12}
        assert indices=={e['resume_index'] for e in inp['episodes'][c]}
    proto.update(strategy_id='z3-v25-restore',variants=NEW,controls=[A,V17,V18],scenarios=TYPES,
      scoring='按已见历史复核。原影子、V17、V18不变。首要看V26、V27对V18与84的双成本固定规模收益、逐日回撤及共同Calmar，另与V25比较。分2025年9月5日入篮前后。13段两成本最大正贡献交叉撤销、前三、等平均敞口、延迟一轮、半参与率、晚5分钟、5万10万及复利，去126预热后双向126/252、504扩展每126择双成本较低Calmar隔一轮，6/8块PBO、DSR。独立恢复按同组起始日间隔<=5个共同收盘合并，V26/V27/V28相对V25、V25相对V17，逐组恢复报价重算，双成本平均正现金贡献前三联合撤销。无独立前瞻。')
    proto['parameters']=dict(events=proto['parameters']['events'],primary=GROUPS,neighbors=NEIGH,support=inp['episodes'],
        rules='全部卖单和非恢复首次买入同84。目标已持且上调时同V17靠近50%，bare对照除外。只有上轮全加密目标零后恢复时开启的单币目标，提交前该币实际模拟库存仍零时才允许等待，延续至该目标结束。V25同V18慢价，波动系数20/30/40%。V26在84买价和V18慢价拆量，前者比例25/50/75%。V27原生清仓用慢价，压力与保证金归零因样本少仅拆量，比例同26。另有反向映射和分原因单独等待对照，周线仅按期间参与标注。V28近价占比为BTC自空仓期最低日收盘至恢复涨幅对数除同期日对数收益平方和根，取tanh后乘0.5/1/1.5截顶1。所有输入截至恢复日，开盘仅重挂各档余量，统一分钟容量，近价优先，首挂以手数下取整，极小单合并，保留净库存。26-price用两价均值单档。分档只改变执行，信号与原订单期限不动。')
    proto['data_visibility'].update(episode_hash=digest(EPI),script=digest(Path(__file__)),parents={s0.name:z.pool.shared.old.verified(s0) for s0 in [prior18.ROOT18,prior22.ROOT18,core.OUT]})
    if not (ROOT18/'protocol.json').exists():jm.write_frozen(ROOT18/'protocol.json',proto)
    else:assert read_json(ROOT18/'protocol.json')==json.loads(json.dumps(proto))
    return proto
def init():
    global ds,plans,tables,market,vols,sims,bydate,episodes
    episodes={c:{e["resume_index"]:e for e in rows} for c,rows in read_json(EPI)["episodes"].items()}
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
    skip={}
    if opt:
        for l,r,h in opt[0]:rules[l:r]=[h]*(r-l)
        if len(opt)>1:skip=dict(opt[1])
    fn=sims.get(tag,sims['normal']);fn.__globals__.update(policies=rules,vols=vols,labels0=tables[c],overrides=skip,info=episodes[c])
    full=tag=='fixed'
    st,b=fn(market,ds,w,v,x.Z1.FEES[c],REF,tag='delay' if tag=='delay' else 'normal',seed=size,fixed=tag!='compound',full=full)
    path0={n:b[n] for n in ('nav','calendar','gross')}
    if full:
        events=[]
        for order,cl in zip(b['orders'],b['classes'],strict=True):
            typ,si,i,empty,applied,near=cl
            if typ!='first':continue
            day,_,j,_,r,anchor,filled,notional,left,quotes=order
            assert si==i and ds[i]==day
            q=tables[c][si][j]
            events.append([i,j,q['birth'],classify(q),r*anchor,left*anchor,filled*anchor-notional,empty,applied,near])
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
    ds,p=paths()
    pairs={k:(k,A) for k in GROUPS}|{'v18'+k:(k,V18) for k in GROUPS}|{'v25'+k:(k,GROUPS[0]) for k in GROUPS[1:]}
    items=[(k,c,tag) for tag in TYPES for k in (list(VAR) if tag=='fixed' else [A,V17,V18,*GROUPS]) for c in COST]
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        run_batch(items,pool)
        previous=read_json(core.OUT/'ledger.json')['paths']
        for k in (A,V17,V18):
            for c in COST:np.testing.assert_allclose(load0(k,c)['path']['nav'],previous[k][c]['nav'],rtol=1e-11)
        print('baseline checks passed',flush=True)
        record,jobs=FunctionType(diag.tasks0.__code__,dict(globals(),COMPARE=pairs))(ds)
        run_batch(jobs,pool)
    atomic_write(ROOT18/'ablation.json',canonical(dict(record=record,code=digest(Path(diag.__file__)))))
if __name__=='__main__':run()
