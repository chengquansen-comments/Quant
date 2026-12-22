"""Z3.V29-34 expiry study. Daily decision and initial requests stay unchanged."""
from .z3_v18_replay import *
from . import z3_v18_replay as prior18,z3_v18_follow as prior22,z3_v18_ablate as diag,z3_v25_replay as prior25
ROOT18=ROOT/'z3-v29-expiry_20261223'
CACHE=ROOT18/'runs'
def variant(n,u=100):return f'Z3.V{n}-q{u}@0.1.0'
NEW={variant(n,u):(n,u) for n in range(29,35) for u in (50,75,100)}
VAR={A:None,V18:None,**NEW}
GROUPS=[variant(n) for n in range(29,35)]
NEIGH={variant(n):[variant(n,u) for u in (50,75)] for n in range(29,35)}
TYPES=['fixed','delay','thin','slow','small','large','compound','touch','buffer','immediate']
def compiler(mode):
    src=inspect.getsource(base.engine.replay)
    def patch(a,b):
        nonlocal src
        assert src.count(a)==1,a
        src=src.replace(a,b)
    patch('    last=0','    last=0\n    classes=[]')
    patch('                remain=abs(r)',"""                key0=policies[i]
                name=A if key0==A else V18
                prior=weights[max(0,i-lag),j]
                lower=common[j]<prior-1e-12
                category='sell' if not buy else ('first' if abs(qty[j])<lot[j]*.5 else ('raise' if common[j]>prior+1e-12 else 'drift'))
                sigma=vols[i,1,j] if t>=4320 else 0.
                typ,u=NEW.get(key0,(0,0))
                deadline=terms[i+1][1] if i+1<len(terms) else len(a)
                gap=bool(j<4 and submit+1440<o<deadline)
                active=gap and typ and not ((typ==32 and not buy) or (typ==33 and buy))
                if active:
                    if typ in (29,32,33):stages=[(submit,stop,offset[j]),(stop,deadline,offset[j])]
                    if typ in (30,34):stages=[(submit,stop,offset[j]),(o,deadline,.005)]
                    if typ==31:stages=[(submit,stop,offset[j]),(stop,o,offset[j]),(o,deadline,.005)]
                remain=abs(r)
                left24=None""")
    patch('                    limit=long_price(anchor[j],a[begin,j,0],buy,dep,tick[j])',"""                    same=active and begin==stop
                    if active and begin>=stop and left24 is None:
                        left24=remain
                        remain=min(remain,np.floor(remain*u/100/lot[j]+1e-8)*lot[j])
                        if remain<lot[j]*.5:break
                    if same:
                        limit=quotes[0][2]
                    else:
                        refpx=a[begin,j,0] if active and typ==34 and begin==o else anchor[j]
                        limit=core.choose(name,j,reduce[j],begin==submit,flat[j],lower,refpx,a[begin,j,0],buy,dep,tick[j],category,0.,sigma,0.)
                        assert limit>0 and (limit<a[begin,j,0] if buy else limit>a[begin,j,0])
                        if active and begin==o and buy and remain*limit<minimum[j]:break""")
    patch('                    bars=a[begin+1:end-1,j]',"""                    firstbar=begin-1 if same else begin+1
                    bars=a[firstbar:end-1,j]""")
    patch('begin+2+int(h)','firstbar+1+int(h)')
    patch('                orders.append([day,kind,',"""                if full:classes.append([category,i,gap,float(abs(r)-filled if left24 is None else left24)])
                assert filled<=abs(r)+1e-7
                orders.append([day,kind,""")
    patch('    return stats,result','    if full:result["classes"]=classes\n    return stats,result')
    if mode=='slow':patch('else begin+1','else begin+6')
    if mode=='thin':patch('    journal=[]','    participation*=.5\n    journal=[]')
    if mode in ('touch','immediate'):
        patch('bars[:,1]<limit','bars[:,2]<limit')
        patch('bars[:,2]>limit','bars[:,1]>limit')
    if mode=='immediate':patch('else begin+1','else begin')
    if mode=='buffer':
        patch('bars[:,1]<limit','bars[:,1]<limit*.9995')
        patch('bars[:,2]>limit','bars[:,2]>limit*1.0005')
    env=dict(vars(base),inspect=SimpleNamespace(getsource=lambda _:src))
    fn=FunctionType(base.compile_engine.__code__,env)()
    fn.__globals__.update(A=A,NEW=NEW,core=core,V18=V18)
    return fn

def freeze():
    CACHE.mkdir(exist_ok=True,parents=True)
    ds,plans=paths()
    t=tape();vols=compute(t,ds)
    proto=read_json(core.OUT/'protocol.json')
    for k,h in proto['data_visibility']['inputs'].items():assert digest(x.Z1.REPO/k)==h
    for file,h in read_json(RUN/'receipts.json').items():assert sha(RUN/file)==h
    support={}
    for c,(w,y) in plans.items():
        fn=core.compile_quotes('normal')
        fn.__globals__.update(vols=vols,policies=[V18]*len(ds))
        st,b=fn(t,ds,w,y,x.Z1.FEES[c],REF,seed=SIZE,fixed=True,full=True)
        np.testing.assert_allclose(b['nav'],read_json(core.OUT/'ledger.json')['paths'][V18][c]['nav'],rtol=1e-11)
        for row,(cat,miss,i) in zip(b['orders'],b['classes'],strict=True):
            a,m,o,e,_=t[2][i]
            if o<=m+1440:continue
            lab=c+('/pre/' if ds[i]<HYPE else '/post/')+cat+('/left' if row[8]>0 else '/done')
            support.setdefault(lab,[]).append(i)
    support={k:dict(count=len(v),unique=len(set(v)),years=dict(Counter(ds[i][:4] for i in v)),groups=sum(j==0 or i-v[j-1]>5 for j,i in enumerate(v))) for k,v in support.items()}
    proto.update(strategy_id='z3-v29-expiry',baseline=V18,variants=NEW,controls=[A,V18],scenarios=TYPES,
      execution='纽约共同收盘冻结目标，北京08模拟被动执行。分钟仅判成交与事后风险，无新决策。非长间隔同V18。长间隔指下次美股开盘晚于首挂24小时。续挂直到下一北京08新决策提交前或样本末，全部成交入库存。V7日收益代理不动。',
      scoring='目标对V18及影子双成本现金、年化不降，逐日回撤不升且共同Calmar提高，不按成交率选。全期、无HYPE及有HYPE分段。原13段双成本最大正段交叉撤销和前三、等平均名义、延迟一轮、慢5分钟、半参与率、5万10万、复利、触穿、含首分钟触穿、加严5bp。前126预热后正倒126/252，504扩展每126选双成本较低Calmar隔一轮。6/8分块PBO与DSR。无独立前瞻。新增成交以次轮08前估值计，另列跨日组合净差。按V18首挂到下次共同收盘、除3日波动率并按时长开根调整的买入涨跌，固定上下各5%事后尾部，按标的统计未成踏空、成交后亏损和连续未成交，不参与信号。')
    proto['parameters']=dict(events=proto['parameters']['events'],support=support,primary=GROUPS,neighbors=NEIGH,
      rules='中心保留100%到期剩余，50/75%为扰动。V29原价续挂。V30到期撤，下一美股开盘按旧收盘锚和原V18余量规则重报。V31先续后开盘重报。V32只续买单，V33只续卖单。V34同V30但开盘价为新锚，属敏感性。临近新提交严格到期，不重复挂。整根分钟穿价，首尾不计，续单跨24h边界不断档，重报为新单。重报买单不足最小名义不提交。')
    proto['data_visibility'].update(code=digest(Path(__file__)),history={s.name:z.pool.shared.old.verified(s) for s in [core.OUT,prior18.ROOT18,prior22.ROOT18,prior25.ROOT18]})
    if not (ROOT18/'protocol.json').exists():jm.write_frozen(ROOT18/'protocol.json',proto)
    else:assert read_json(ROOT18/'protocol.json')==json.loads(json.dumps(proto))
    return proto
def init():
    global ds,plans,market,vols,sims
    ds,plans=paths();market=tape();vols=compute(market,ds)
    sims={t:compiler(t) for t in ('normal','thin','slow','buffer','touch','immediate')}
def job(item):
    k,c,tag,*opt=item
    size={'small':50000,'large':100000}.get(tag,SIZE)
    w,v=plans[c];rules=[k]*len(ds)
    if opt:
        for l,r,h in opt[0]:rules[l:r]=[h]*(r-l)
    fn=sims.get(tag,sims['normal']);fn.__globals__.update(policies=rules,vols=vols)
    full=tag=='fixed'
    st,b=fn(market,ds,w,v,x.Z1.FEES[c],REF,tag='delay' if tag=='delay' else 'normal',seed=size,fixed=tag!='compound',full=full)
    path0={n:b[n] for n in ('nav','calendar','gross')}
    if full:
        orders=[];a=market[0];terms=market[2];fills={}
        for oid,j,at,px,q in b['fills']:fills.setdefault(oid,[]).append((at,px,q))
        for oid,(order,cl) in enumerate(zip(b['orders'],b['classes'],strict=True)):
            day,_,j,cut,r,anchor,filled,value,left,quotes=order
            cat,i,gap,left24=cl
            t,m,o,e,_=terms[i]
            end=terms[i+1][1] if i+1<len(terms) else len(a)
            held=a[e-1,j,3];nextmark=a[end-1,j,3]
            settled=fills.get(oid,[])
            assert all(at<end for at,_,_ in settled) and abs(sum(abs(q) for _,_,q in settled)-filled)<1e-7
            late=[(at,px,q) for at,px,q in settled if at>=m+1440]
            after=sum(abs(q) for _,_,q in late)
            if gap:assert abs(after-(left24-left))<1e-7
            edge=sum(q*(nextmark-px)-abs(q*px)*x.Z1.FEES[c] for _,px,q in late)
            before=[(px,q) for at,px,q in settled if at<e]
            gain=sum(q*(held-px) for px,q in before)
            paid=sum(q for px,q in before)
            miss=(r-paid)*(held-a[m,j,0]) if r>0 else 0.
            move=float(np.log(held/a[m,j,0])/max(vols[i,1,j]*np.sqrt((e-m)/1440),1e-10))
            orders.append([i,j,cat,gap,r*anchor,left24*anchor,left*anchor,after*anchor,edge,move,gain,miss])
        st['trace']=orders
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
    pairs={k:(k,V18) for k in GROUPS}|{'shadow'+k:(k,A) for k in GROUPS}
    items=[(k,c,tag) for tag in TYPES for k in (list(VAR) if tag=='fixed' else [A,V18,*GROUPS]) for c in COST]
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        run_batch(items,pool)
        previous=read_json(core.OUT/'ledger.json')['paths']
        for k in (A,V18):
            for c in COST:np.testing.assert_allclose(load0(k,c)['path']['nav'],previous[k][c]['nav'],rtol=1e-11)
        print('baseline checks passed',flush=True)
        record,jobs=FunctionType(diag.tasks0.__code__,dict(globals(),COMPARE=pairs))(ds)
        run_batch(jobs,pool)
    atomic_write(ROOT18/'ablation.json',canonical(dict(record=record,code=digest(Path(diag.__file__)))))
if __name__=='__main__':run()
