"""V50–56: only adjust the 08:00 passive quote. No changes to orders or target schedule."""
from .z3_v41_inputs import *
from . import z3_v41_replay as first41
from . import z3_v41_inputs as inp41
ROOT18=ROOT/'z3-v50-sell_20261223'
CACHE=ROOT18/'runs'
def variant(n,u=50):return f'Z3.V{n}-s{u}@0.1.0'
NEW={variant(n,u):(n,u) for n in range(50,57) for u in (25,50,75)}
VAR={B:None,**NEW}
GROUPS=[variant(n) for n in range(50,57)]
NEIGH={variant(n):[variant(n,u) for u in (25,75)] for n in range(50,57)}
TYPES=[*prev35.TYPES,'hour','one','five','early']
def dynamic(raw,k,obs,buy,kind,anchor,op,depth,sigma,tick,flat,lower):
    if k==B or sigma<=0:return raw
    n,u=NEW[k]
    ret,up,dn,scale=obs
    trend=np.tanh(ret/scale)
    tilt=np.tanh((up-dn)/scale)
    combined=(trend+tilt)/2
    if buy:return raw
    if n==52 and not flat:return raw
    if n==53 and (flat or not lower):return raw
    if n==54 and (flat or lower):return raw
    score=min(0.,{50:trend,51:tilt,52:combined,53:combined,54:combined,55:-.25,56:-np.tanh(dn/scale)}[n])
    if score==0:return raw
    width=depth if kind!='first' else max(depth,np.clip(sigma*.30,.001,.02))
    price=raw+anchor*width*score*u/100
    passive=base.engine.long_price(op,op,buy,0.,tick)
    limit=shadow.price.quantize(price,tick,buy)
    if buy:return min(limit,passive)
    return max(limit,passive)
def compiler(mode):
    # Reuse the audited order model with a single injection at first-quote time.
    src=inspect.getsource(prev35.compiler)
    needle='                    assert limit>0'
    assert src.count(needle)==1
    src=src.replace(needle,"""                    if begin==submit:
                        limit=dynamic(limit,policies[i],signal[i,j],buy,category,qanchor,a[begin,j,0],dep,sigma,tick[j],flat[j],lower)
"""+needle)
    ctx=dict(vars(prev35));exec(src,ctx)
    sim=ctx['compiler'](mode)
    sim.__globals__.update(dynamic=dynamic,NEW={})
    return sim

def freeze():
    CACHE.mkdir(exist_ok=True,parents=True)
    ds,p0=paths()
    market=tape();marks=read_json(feed35.INPUT)['rows']
    proto=read_json(prev35.ROOT18/'protocol.json')
    assert digest(feed35.INPUT)==proto['data_visibility']['mark_hash']
    assert official18.verify()['strategy']==V18
    for file,h in read_json(RUN/'receipts.json').items():assert sha(RUN/file)==h
    for k,h in proto['data_visibility']['inputs'].items():assert digest(x.Z1.REPO/k)==h
    counts=read_json(first41.ROOT18/'protocol.json')['parameters']['support']
    proto.update(strategy_id='z3-v50-sell',variants=NEW,controls=[B],scenarios=TYPES,
      execution='正式V18同一UTC20合约标记价锚、三日振幅、日级目标和纽约共同收盘数量折算。北京时间08:00首挂，24h到期，开盘余量回到原V18。仅用上一纽约实际收盘到北京07:59已完成的5分钟收益及最后4分钟尾段做稍后08报价的辅助风险评估，不看08首分钟。另测1分钟，07:55截止，07:00截止的已收小时或5分钟。V7冻结日收益代理。所有持仓时点、净数量算法、保证金保护、日级买卖决定不改。前72小时回退原版。成交模拟使用开价外一跳及整分钟穿价，主压参与上限1%与0.5%。',
      scoring='针对V46收益集中开展事后反证，V50/51主拆分，V52-54按卖出理由单独启用，55固定靠近与56绝对下行波动为机制对照，固定50%，不按成交率择优。与原V18双成本年化及净利不降、日历最大回撤不升、共同Calmar提高。前126预热后126/252正倒排，原13段最大正贡献交叉撤销与前三，等敞口、延迟一轮，慢5分钟、半量、5万10万及复利、穿价、时间和采样敏感性。504期扩展每126期按双成本较低Calmar选邻档及对照，隔一轮应用。6及8块PBO和DSR，既有历史不可当独立前瞻。入篮前后分开，连续库存。')
    proto['parameters']=dict(events=proto['parameters']['events'],support=counts,primary=GROUPS,neighbors=NEIGH,
        rules='R为收盘后净对数涨幅，U和D为正负部分对数收益平方和各自开根，S为正式三日波动乘观察时长占全天比例开根。动量tanh(R/S)，波动差tanh((U-D)/S)，合成各半。首挂在V18卖价上加锚价乘原始计划偏离乘信号乘25/50/75%，仅向被动卖出边界靠近，开盘余量恢复原V18。V50净动量负部，V51上下行差负部，V52归零卖出、V53非零目标下调、V54目标未降再平衡各用合成负部。V55常数−0.25做固定贴近对照，V56只看−tanh(D/S)。新增退回2024-08-02单日及其他关键日期的事后反证，仅用收益归因。V18主成本前后段触发/未触发归零卖单35/48、19/26，调减225/231、113/134，漂移48/58、14/23。')
    proto['data_visibility'].update(script41=digest(Path(__file__)),features=digest(Path(inp41.__file__)),prior35=z.pool.shared.old.verified(prev35.ROOT18),prior41=z.pool.shared.old.verified(first41.ROOT18))
    if not (ROOT18/'protocol.json').exists():jm.write_frozen(ROOT18/'protocol.json',proto)
    else:assert read_json(ROOT18/'protocol.json')==json.loads(json.dumps(proto))
    arr={tag:signals(market,marks,step,guard) for tag,step,guard in [('fixed',5,1),('hour',60,60),('one',1,1),('five',5,5),('early',5,60)]}
    np.testing.assert_allclose(arr['fixed'][:,:,0],arr['one'][:,:,0],atol=1e-12)
    np.testing.assert_allclose(arr['hour'][:,:,0],arr['early'][:,:,0],atol=1e-12)
    # A changed 08:00 bar must not affect any fixed observation.
    for i in (100,664,1090,1307):
        t,m=market[2][i][:2];s0=np.array(marks[i]['sigma'])
        cut=market[0][t-1:m-1]
        np.testing.assert_array_equal(observe(cut,1,1+m-t,s0),arr['fixed'][i])
    frozen=dict(dates=ds,clock=[[t,m-1,m] for t,m,*_ in market[2]],origin=market[-1],signals={k:v.tolist() for k,v in arr.items()})
    fp=ROOT18/'signals.json'
    if not fp.exists():jm.write_frozen(fp,frozen)
    else:assert read_json(fp)==frozen
    return proto
def init():
    global ds,plans,market,vols,sims,marks,features
    ds,plans=paths();market=tape();vols=compute(market,ds)
    marks=read_json(feed35.INPUT)['rows']
    features={k:np.asarray(v) for k,v in read_json(ROOT18/'signals.json')['signals'].items()}
    sims={t:compiler(t) for t in ('normal','thin','slow','buffer','touch','immediate')}
def job(item):
    k,c,tag,*opt=item
    size={'small':50000,'large':100000}.get(tag,SIZE)
    w,v=plans[c];rules=[k]*len(ds)
    if opt:
        for l,r,h in opt[0]:rules[l:r]=[h]*(r-l)
    proxy=tag=='proxy'
    mt,deadline=prev35.clock(market,marks,[B]*len(ds),proxy)
    fn=sims.get(tag,sims['normal']);fn.__globals__.update(policies=rules,vols=vols,deadlines=deadline,marks=marks,proxy=proxy,signal=features.get(tag,features['fixed']))
    full=tag=='fixed'
    st,b=fn(mt,ds,w,v,x.Z1.FEES[c],REF,tag='delay' if tag=='delay' else 'normal',seed=size,fixed=tag!='compound',full=full)
    path0={n:b[n] for n in ('nav','calendar','gross')}
    if full:
        arr=np.zeros((len(ds)-1,8));filltable={}
        for oid,j,ts,px,amt in b['fills']:filltable.setdefault(oid,[]).append((ts,px,amt))
        for oid,(order,cl) in enumerate(zip(b['orders'],b['classes'],strict=True)):
            day,_,j,cut,r,anchor,filled,value,left,quotes=order
            cat,i,submit,stop=cl
            m=mt[2][i][1]
            fills=filltable.get(oid,[])
            assert all(submit<=stamp<stop for stamp,_,_ in fills) and abs(sum(abs(q) for _,_,q in fills)-filled)<1e-7
            arr[i,int(cut)]+=abs(r)*anchor
            arr[i,2+int(cut)]+=filled*anchor
            arr[i,4+int(cut)]+=sum(abs(q)*anchor for stamp,px,q in fills if stamp<m)
            arr[i,6+int(cut)]+=(filled*anchor-value)*np.sign(r)
        st['trace']=arr.tolist()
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
        for tag,folder,k in [('fixed',prev35.ROOT18,B),('proxy',core.OUT,V18)]:
            previous0=read_json(folder/'ledger.json')['paths']
            for c in COST:np.testing.assert_allclose(load0(B,c,tag)['path']['nav'],previous0[k][c]['nav'],rtol=1e-11)
        print('both controls checked',flush=True)
        record,jobs=FunctionType(diag.tasks0.__code__,dict(globals(),COMPARE=pairs))(ds)
        run_batch(jobs,pool)
    atomic_write(ROOT18/'ablation.json',canonical(dict(record=record,code=digest(Path(diag.__file__)))))
if __name__=='__main__':run()
