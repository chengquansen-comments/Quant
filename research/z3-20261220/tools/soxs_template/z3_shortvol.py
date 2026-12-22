"""Z3.V01-07, frozen execution-only study on the registered daily targets."""
from .z3_expansion import *
from . import z3_expansion as expstudy
import inspect
OUT=ROOT/'z3-shortvol_20261223'
TMP=OUT/'runs'
def vid(n,u=30):return f'Z3.V{n:02d}-p{u}@0.1.0'
CASES={vid(n,u):(n,u) for n in range(1,8) for u in (20,30,40)}
CENTERS=[vid(n) for n in range(1,8)]
NEAR={vid(n):[vid(n,u) for u in (20,40)] for n in range(1,8)}
NAMES=[REF,A,*CENTERS]
TAGS=['fixed','delay','small','large','thin','slow','compound','postonly','joint']
def compute(mkt,ds):
    a,_,terms=mkt[:3];vals=[]
    for t,m,o,e,dep in terms:
        if t<4320:
            vals.append([dep[:4]/.18,dep[:4]/.18]);continue
        bars=a[t-4320:t,:4].reshape(3,1440,4,6)
        ranges=np.log(bars[:,:,:,1].max(1)/bars[:,:,:,2].min(1))/np.sqrt(4*np.log(2))
        vol=np.sqrt(np.mean(ranges**2,axis=0))
        np.testing.assert_allclose(dep[:4],np.clip(.18*vol,.001,.006),atol=1e-10)
        vals.append([ranges[-1],vol])
    assert len(vals)==len(ds)-1
    return np.asarray(vals)
def compile_quotes(mode):
    src=inspect.getsource(base.engine.replay)
    def replace(needle,value):
        nonlocal src
        assert src.count(needle)==1,needle
        src=src.replace(needle,value)
    replace('    last=0','    last=0\n    previous_bid={}')
    replace('                remain=abs(r)',"""                name=policies[i]
                typ,u=CASES.get(name,(0,0))
                lower=common[j]<weights[max(0,i-lag),j]-1e-12
                custom=typ and t>=4320 and (buy or (typ==7 and not lower and not flat[j]))
                if custom and typ in (4,5):stages=[(submit,stop,offset[j])]
                prior_bid=previous_bid.get(j)
                remain=abs(r)""")
    replace('                    limit=long_price(anchor[j],a[begin,j,0],buy,dep,tick[j])',"""                    if custom and (begin==submit or typ!=3):
                        factor=vols[i,1 if typ==1 else 0,j]
                        spread=.01*u/30 if typ==6 else np.clip(factor*u/100,.001,.02)
                        limit=long_price(anchor[j],a[begin,j,0],buy,spread,tick[j])
                        fresh=limit
                        if typ==5 and prior_bid and prior_bid[0]==i-1:
                            assert prior_bid[1]<=submit
                            limit=min(limit,prior_bid[2])
                        if typ==5:previous_bid[j]=(i,stop,fresh)
                    else:
                        limit=shadow.quote(shadow.LABEL if name==REF else A,j,reduce[j],0,begin==submit,flat[j],lower,anchor[j],a[begin,j,0],buy,dep,tick[j])
                    assert limit>0 and (limit<a[begin,j,0] if buy else limit>a[begin,j,0])""")
    replace('                orders.append([day,kind,',"""                if not (custom and typ==5 and abs(r)-filled>=lot[j]*.5):previous_bid.pop(j,None)
                orders.append([day,kind,""")
    if mode=='thin':replace('    journal=[]','    participation*=.5\n    journal=[]')
    if mode=='slow':
        replace('a[begin+1:end-1,j]','a[begin+6:end-1,j]')
        replace('begin+2+int(h)','begin+7+int(h)')
    env=dict(vars(base),inspect=SimpleNamespace(getsource=lambda _:src))
    fn=FunctionType(base.compile_engine.__code__,env)()
    fn.__globals__.update(A=A,REF=REF,CASES=CASES,shadow=shadow)
    return fn
def freeze():
    TMP.mkdir(exist_ok=True)
    ds,p0=paths();market=tape();vols=compute(market,ds)
    support={}
    for c,(w,y) in p0.items():
        st,b=base.compile_engine()(market,ds,w,y,x.Z1.FEES[c],REF,seed=SIZE,fixed=True,full=True)
        np.testing.assert_allclose(b['nav'],read_json(round1.OUT/'ledger.json')['paths'][REF][c]['nav'],rtol=1e-11)
        buckets={}
        for day,_,j,reduce,r,px,*_ in b['orders']:
            i=ds.index(day)
            if market[2][i][0]<4320:continue
            for h in [0,1]:
                for u in (20,30,40):
                    v=vols[i,h,j]*u/100
                    for marker in (.001,.006,.02):
                        label=f'{int(reduce)}/{h}/{u}/{marker}/{int(v>=marker)}'
                        buckets.setdefault(label,[]).append(i)
        support[c]={k:dict(n=len(v),years=dict(Counter(ds[i][:4] for i in v)),episodes=sum(j==0 or i-v[j-1]>5 for j,i in enumerate(v))) for k,v in buckets.items()}
    proto=read_json(round1.OUT/'protocol.json')
    proto.update(strategy_id='z3-shortvol',variants=CASES,controls=[REF,A],scenarios=TAGS[:-1],
      execution='正式Z3.73-20日级目标，纽约共同收盘，首挂北京08，开盘仅余量重报，原止期08起24小时。分钟严格整根穿价，首末分钟排除，主动对手量1%或0.5%，价格锚纽约收盘，越价退至时点开价外至少一跳。余量到期撤销，次轮库存按实成交重新净额，无周末新增指令。V7日收益代理。无实单。',
      scoring='执行效果以双成本较低共同Calmar及固定规模现金、年化和回撤考核，不按成单率选型。比较正式及84。中心须双成本不减年化和现金、回撤不升且Calmar提高。原13段交叉撤销最大及前三，延迟、平均敞口、半参与量、慢5分钟、复利、5/10万、预热126后首尾126/252、扩展504每126锁定下一块，6/8块PBO与DSR，分有无HYPE，历史已见，累计搜索族截尾，无独立前瞻。')
    proto['parameters']=dict(primary=CENTERS,neighbors=NEAR,events=proto['parameters']['events'],support=support,
      rules='非风险买入用收盘前1或3个完整24h高低对数振幅，均方根除sqrt(4log2)，乘20/30/40%，限0.1%至2%，前72小时沿用84。V01三日，V02一日，均在开盘按同锚同偏离重报余量。V03一日首挂开盘回到0.5%。V04一日整24h不改。V05同V04，若上轮同币买入有未成交且本轮仍买，本轮报价不高于上一轮未叠加跨日约束的首挂价。V06固定偏离1%乘参数/30。V07同V02并覆盖目标未下降的普通卖出。其他全部沿用84，目标降至零靠近50%，下调非零靠近25%。全部库存贯穿。',support_note='按原请求统计方向/窗口索引0一日1三日/系数/标尺/是否在其上，五个共同收盘为合并宽度。标尺仅为边界诊断。')
    proto['data_visibility']=dict(previous={u.name:z.pool.shared.old.verified(u) for u in [round1.OUT,expstudy.OUT,last.OUT]},code=digest(Path(__file__)),audit=digest(Path(__file__).with_name('z3_shortvol_audit.py')),
        inputs={v.relative_to(x.Z1.REPO).as_posix():digest(v) for v in (Path(base.engine.__file__),Path(base.__file__),Path(shadow.__file__),Path(shadow.old.__file__),RUN/'receipts.json',LAST)})
    for file,h in read_json(RUN/'receipts.json').items():assert sha(RUN/file)==h
    if not (OUT/'protocol.json').exists():jm.write_frozen(OUT/'protocol.json',proto)
    else:assert read_json(OUT/'protocol.json')==json.loads(json.dumps(proto))
    atomic_write(OUT/'target.json',canonical(dict(dates=ds,vols=vols.tolist(),plans={c:[w.tolist(),y.tolist()] for c,(w,y) in p0.items()})))
def init():
    global days,plan,market,vols,sims
    days,plan=paths();market=tape()
    v=read_json(OUT/'target.json');vols=np.array(v['vols'])
    for c,(w,y) in plan.items():
        np.testing.assert_array_equal(w,v['plans'][c][0]);np.testing.assert_array_equal(y,v['plans'][c][1])
    sims={m:compile_quotes(m) for m in ('normal','thin','slow')}
def job(item):
    k,c,tag,*opt=item
    size={'small':50000,'large':100000}.get(tag,SIZE)
    w,v=plan[c]
    rules=[k]*len(days)
    if tag=='postonly':rules[:days.index(HYPE)]=[REF]*days.index(HYPE)
    if opt:
        for i,j,t in opt[0]:rules[i:j]=[t]*(j-i)
    fn=sims.get(tag,sims['normal']);fn.__globals__.update(policies=rules,vols=vols)
    stats,b=fn(market,days,w,v,x.Z1.FEES[c],REF,tag='delay' if tag=='delay' else 'normal',seed=size,fixed=tag!='compound',full=tag in ('fixed','postonly'))
    if k in (REF,A) and tag=='fixed':
        root=read_json(round1.OUT/'results.json')['results'][REF][c]['fixed' if k==REF else 'shadow']
        for a0 in ('pnl','calendar_dd','cagr','turn'):np.testing.assert_allclose(stats[a0],root[a0],rtol=1e-10)
    if tag in ('fixed','postonly'):
        orders=b['orders']
        delta=np.zeros((len(days)-1,4))
        for day,_,j,cut,r,anchor,filled,notional,left,qs in orders:
            i=days.index(day)
            delta[i,0 if r>0 else 1]+=(filled*anchor-notional)*np.sign(r)
            delta[i,2]+=left*anchor
            delta[i,3]+=abs(r)*anchor
        stats['exec']=delta.tolist()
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
        execute([(k,c,t) for t in TAGS if t!='joint' for c in COST for k in ([REF,A,*CASES] if t=='fixed' else NAMES)])
if __name__=='__main__':run()


