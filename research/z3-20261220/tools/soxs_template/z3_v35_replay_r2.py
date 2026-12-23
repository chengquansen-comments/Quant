"""V35-40 close versus Beijing 08:00. Same daily decisions, no real orders."""
from .z3_v29_replay import *
from . import z3_v29_replay as expiry,z3_v35_inputs as feed35,z3_execution_v18 as official18
ROOT18=ROOT/'z3-v35-close-r2_20261223'
CACHE=ROOT18/'runs'
B='Z3.V18-u50-mark08@0.1.0'
def variant(n,u=1):return f'Z3.V{n}-m{u}@0.1.0'
NEW={variant(n,u):(n,u) for n in range(35,41) for u in (1,5,15)}
VAR={B:None,**NEW}
GROUPS=[variant(n) for n in range(35,41)]
NEIGH={variant(n):[variant(n,u) for u in (5,15)] for n in range(35,41)}
TYPES=['fixed','delay','thin','slow','small','large','compound','touch','buffer','immediate','proxy']
def clock(mkt,marks,policies,proxy):
    terms=mkt[2]
    def start(i):
        t,m=terms[i][:2]
        typ,wait=NEW.get(policies[i],(0,0))
        if t<4320 or not typ:return m
        return (t if proxy else marks[i]['ready'])+wait
    sched=[];caps=[]
    for i,(t,m,o,e,depth) in enumerate(terms):
        typ,wait=NEW.get(policies[i],(0,0))
        first=start(i)
        if i==len(terms)-1:deadline=len(mkt[0])
        else:deadline=start(i+1)
        grp=mkt[7][i]
        day,at,submit,dep,kind=grp[0]
        assert kind=='common' and submit==m and t<first<=m and deadline>=e
        if typ==40:first=m
        firstrow=(day,at,first,dep,'common')
        extra=[grp[0]] if first<m and typ in (38,39) else []
        sched.append([firstrow,*extra,*grp[1:]])
        caps.append(deadline)
    return (*mkt[:7],sched,mkt[-1]),caps

def compiler(mode):
    src=inspect.getsource(base.engine.replay)
    def patch(a,b):
        nonlocal src
        assert src.count(a)==1,a
        src=src.replace(a,b)
    patch('    last=0','    last=0\n    classes=[]')
    patch('        queue={};outstanding=np.zeros(7)','        queue={};outstanding=np.zeros(7);handled=set()')
    patch('            advance(submit,True)','''            typ,wait=NEW.get(policies[i],(0,0))
            advance(submit,True)''')
    patch('                buy=r>0','''                buy=r>0
                if typ in (38,39) and t>=4320:
                    if j in handled or ((submit<m)!=(buy if typ==39 else not buy)):continue
                assert j not in handled
                handled.add(j)''')
    patch('                stop=min(len(a),submit+1440) if j<4 else e','''                stop=min(deadlines[i],(m if typ==36 else submit)+1440)
                assert submit<stop<=deadlines[i]
                qanchor=anchor[j] if proxy or t<4320 else marks[i]['mark'][j]
                assert qanchor and qanchor>0
                sigma=0. if t<4320 else (vols[i,1,j] if proxy else marks[i]['sigma'][j])
                dep0=offset[j] if proxy or t<4320 else np.clip(.18*sigma,.001,.006)''')
    patch('                remain=abs(r)',"""                stages=[(u,v,dep0 if u==submit else dep) for u,v,dep in stages]
                if typ==37 and submit<m:
                    assert m<stages[0][1]
                    stages=[(submit,m,dep0),(m,stages[0][1],dep0),*stages[1:]]
                prior=weights[max(0,i-lag),j]
                lower=common[j]<prior-1e-12
                category='sell' if not buy else ('first' if abs(qty[j])<lot[j]*.5 else ('raise' if common[j]>prior+1e-12 else 'drift'))
                remain=abs(r)""")
    patch('                    limit=long_price(anchor[j],a[begin,j,0],buy,dep,tick[j])',"""                    limit=core.choose(V18,j,reduce[j],begin!=o,flat[j],lower,qanchor,a[begin,j,0],buy,dep,tick[j],category,0.,sigma,0.)
                    assert limit>0 and (limit<a[begin,j,0] if buy else limit>a[begin,j,0])
                    if typ==37 and begin==m and submit<m and buy and remain*limit<minimum[j]:limit=quotes[-1][2]""")
    patch('                orders.append([day,kind,',"""                if full:classes.append([category,i,submit,stop])
                orders.append([day,kind,""")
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
    fn.__globals__.update(NEW=NEW,core=core,V18=V18)
    return fn
def freeze():
    CACHE.mkdir(exist_ok=True,parents=True)
    ds,plans=paths()
    proto=read_json(expiry.ROOT18/'protocol.json')
    sealed=read_json(feed35.INPUT)
    for k,h in (sealed['inputs']|proto['data_visibility']['inputs']).items():assert digest(x.Z1.REPO/k)==h
    for file,h in read_json(RUN/'receipts.json').items():assert sha(RUN/file)==h
    assert official18.verify()['strategy']==V18
    assert [v['day'] for v in sealed['rows']]==ds[:-1]
    support={}
    for c in COST:
        trace=expiry.load0(V18,c)['stats']['trace']
        for i,j,kind,*_ in trace:
            support.setdefault(c+('/pre/' if ds[i]<HYPE else '/post/')+kind,[]).append(i)
    support={k:dict(n=len(v),days=len(set(v)),groups=sum(not j or i-v[j-1]>5 for j,i in enumerate(v)),years=dict(Counter(ds[i][:4] for i in v))) for k,v in support.items()}
    proto.update(strategy_id='z3-v35-close',baseline=B,controls=[B],variants=NEW,scenarios=TYPES,
      execution='固定每日执行规模7.5万，保留 Z3.73-20 纽约收盘目标、原成交价折算目标数量、相同V7日收益。仅改变加密挂单时间。主表按正式 V18 的 UTC20 合约标记价和三个完整24小时交易振幅，分钟开价外一跳作盘口代理，前72小时两边沿用原报价。正常早挂等纽约及UTC20两者均收盘，再等1分钟；5、15分钟相邻。排除挂撤边缘分钟。08时对照原24小时，开盘只重报有效期内净余量。实际信号计算延迟未知，分钟成交和小时收盘标记不产生交易点。另按旧研究纽约共同收盘交易价及振幅做proxy对照，早收市时该对照沿用当时可用目标。',
      scoring='相对同锚08基线，按双成本较低共同Calmar、固定现金、年化、逐日回撤比较。13组最大事件交叉撤销、前三、平均敞口、延迟一轮、慢五分钟、半参与、5万10万及复利、分钟穿价及加严5bp。前126预热后126/252正倒排、504扩展每126期择低成本间较低Calmar领先者隔一轮实施，6及8块PBO、DSR，已见历史不晋级。分段以HYPE实际入篮共同收盘为界。按信号日统计08前成交，分开计价差、资金费与库存影响。')
    proto['parameters']=dict(events=proto['parameters']['events'],support=support,primary=GROUPS,neighbors=NEIGH,
      rules='V35早挂24h，V36早挂保留原次日08到期，V37早挂24h并在08仅对余量按当时盘口重挂，V38卖出早挂买入08，V39买入早挂卖出08。V40对照08首挂但下一轮早挂时点前统一截止。全部旧单在下一轮首次提交前终止，不能重复。若相邻日冲突，延长期限仅在没有新决策时有意义。混合方向按各自提交时可见库存与保证金保护，每币一轮一次请求。各版本均不追市价。')
    proto['data_visibility'].update(script35=digest(Path(__file__)),retry=digest(ROOT/'z3-v35-close_20261223/failed_run.json'),mark_hash=digest(feed35.INPUT),active=digest(official18.ACTIVE),parent=z.pool.shared.old.verified(expiry.ROOT18))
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
    mt,deadline=clock(market,marks,rules,proxy)
    fn=sims.get(tag,sims['normal']);fn.__globals__.update(policies=rules,vols=vols,deadlines=deadline,marks=marks,proxy=proxy)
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
        previous=read_json(core.OUT/'ledger.json')['paths']
        for c in COST:np.testing.assert_allclose(load0(B,c,'proxy')['path']['nav'],previous[V18][c]['nav'],rtol=1e-11)
        print('baseline checked',flush=True)
        record,jobs=FunctionType(diag.tasks0.__code__,dict(globals(),COMPARE=pairs))(ds)
        run_batch(jobs,pool)
    atomic_write(ROOT18/'ablation.json',canonical(dict(record=record,code=digest(Path(diag.__file__)))))
if __name__=='__main__':run()
