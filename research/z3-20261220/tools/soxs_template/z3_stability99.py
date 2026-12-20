"""Z3.95-98 precommitted quote robustness study. No live I/O."""
from .z3_causes87 import *
from . import z3_causes87 as before,z3_market94 as market94,z3_shadow84 as active
from . import z3_stability95 as first
OUT=ROOT/'z3-shadow-stability-99_20261220'
TMP=OUT/'runs'
RULES=['99-half','99-touch','99-split']
CASES={key(r,u):(r,u) for r in RULES for u in (25,50,75)}
CENTERS=[key(r) for r in RULES]
CONTROLS=[LABEL,A]
NAMES=CONTROLS+CENTERS
TAGS=[*CONTEXTS,'slow','thin','buffer2','buffer5']
def coverage():
    from collections import Counter
    items={}
    for c,orders in read_json(R/'requests.json').items():
        items[c]={}
        for side in (1,-1):
            for k in (25,50,75):
                for far in (False,True):
                    rows=[o for o in orders if o['qty']*side>0 and (side*(o['entry']-o['quotes'][0][2])/o['entry']>k/100*.005)==far]
                    ids=sorted(set(u['i'] for u in rows))
                    items[c][f'{side}-{k}-{far}']=dict(n=len(rows),years=dict(Counter(o['day'][:4] for o in rows)),
                        starts=[i for j,i in enumerate(ids) if j==0 or i-ids[j-1]>5])
    return items
def freeze():
    assert active.verify()['strategy']==A
    pr=read_json(before.OUT/'protocol.json')
    return dict(strategy_id='z3-shadow-stability-99',strategy_version='0.1.0',baseline=OFFICIAL,execution_reference=LABEL,capital=CONTEXTS,windows=pr['windows'],costs=x.Z1.FEES,
      controls=CONTROLS,variants=CASES,scenarios=TAGS,parameters=dict(centers=CENTERS,neighbors=[25,75],events=pr['parameters']['events'],
      support=coverage(),risk_support=pr['parameters']['support'],common=pr['parameters']['common'],standard=gate.ID,
      rules='99将全加密清仓与单腿退出拆开。局部归零沿用原报价，其余非零目标下调靠近参数的一半。整仓退出分别靠近50%、靠近100%或按0/50/100%三档等量，共享成交上限，子单不足最小名义回退为50%。另测仅穿过限价2/5基点才成交。三档控制变量为部分减仓，不把清仓幅度视为通过扰动。'),
      execution='Z3.73-20仓位不变，固定7.5万，纽约共同日收盘决策，北京08首挂、开盘仅余量重挂，分钟严格穿价，无主动成交，V7冻结日收益。1%/0.5%参与率。另测半量、前五分钟不成交、额外延迟一日、5万与10万固定和7.5万复利。政策不随事后标签变化。',
      scoring='对原价和84双对照。中心双成本均须Calmar提高、年化和现金不降、自然日回撤不加深。相邻两档、等平均敞口、延迟，原13段双成本最大段交叉撤销及各自前三正段、共同84前三段恢复对照；提取前三后净差。剔除126后双端126/252，扩展504每126重选一次双成本较低Calmar，隔一轮。6/8块PBO及DSR，累计同窗族，独立前瞻不足。保留普通集中度门槛，不追认保险例外。',
      data_visibility=dict(inputs=verify(),code=digest(Path(__file__)),history={r.name:z.pool.shared.old.verified(r) for r in [r85.OUT,old.OUT,before.OUT,market94.RUN,first.OUT]},shadow=digest(active.ACTIVE)))
def levels(k,j,cut,flat,lower,anchor,op,buy,dep,tick,rem,lot,empty,minimum):
    kind,u=CASES.get(k,('',50))
    def standard(rate):
        return old.quote(('all',rate) if rate else None,j,cut,True,anchor,op,buy,dep,tick)
    rate=(50 if flat else 25 if lower else 0) if cut and k!=LABEL else 0
    if kind and cut:
        rate=(100 if kind=='99-touch' else 50) if flat and empty else u/2 if lower and not flat else 0
        if kind=='99-split' and empty and flat:
            qty=np.floor(rem/lot/3+1e-8)*lot
            if qty>=lot and qty*standard(100)>=minimum:
                return [(standard(100),qty),(standard(50),rem-2*qty),(standard(0),qty)]
    return [(standard(rate),rem)]
def compiler(tag):
    src=inspect.getsource(engine.replay)
    a=src.index('                    limit=long_price')
    b=src.index('                orders.append',a)
    src=src[:a]+"""                    quoteset=levels(rules[i],j,reduce[j],flat[j],common[j]<weights[max(0,i-lag),j]-1e-12,anchor[j],a[begin,j,0],buy,dep,tick[j],remain,lot[j],not np.any(common[:4]),minimum[j])
                    bars=a[begin+1:end-1,j]
                    volume=bars[:,4]-bars[:,5] if buy else bars[:,5]
                    avail=np.floor(volume*participation/lot[j])*lot[j]
                    for limit,size in quoteset:
                        assert (limit<a[begin,j,0] if buy else limit>a[begin,j,0])
                        quotes.append([int(begin),int(end),limit])
                        hit=bars[:,1]<limit if buy else bars[:,2]>limit
                        for h in np.flatnonzero(hit&(avail>=lot[j]*.5)):
                            amount=min(size,avail[h])
                            queue.setdefault(begin+2+int(h),[]).append((j,amount if buy else -amount,limit,oid))
                            avail[h]-=amount
                            remain-=amount
                            size-=amount
                            filled+=amount;notional+=amount*limit
                            if size<lot[j]*.5:break
                    assert remain>=-1e-7
""" +src[b:]
    if tag=='slow':src=src.replace('a[begin+1:end-1,j]','a[begin+6:end-1,j]').replace('begin+2+int(h)','begin+7+int(h)')
    if tag.startswith('buffer'):
        buffer=int(tag[-1])/10000
        src=src.replace('bars[:,1]<limit if buy else bars[:,2]>limit',f'bars[:,1]<limit*{1-buffer} if buy else bars[:,2]>limit*{1+buffer}')
    if tag=='thin':src=src.replace('    journal=[]','    participation*=.5\n    journal=[]')
    env=dict(vars(base),inspect=SimpleNamespace(getsource=lambda f:src))
    fn=FunctionType(base.compile_engine.__code__,env)()
    return FunctionType(fn.__code__,dict(fn.__globals__,levels=levels),argdefs=fn.__defaults__)
def init():
    global dates,plans,data,engines
    dates,plans,data=setup()
    engines={t:compiler(t) for t in ('fixed','thin','slow','buffer2','buffer5')}
def path(item):
    return TMP/('-'.join(item[:3])+'.json')
def task(item):
    k,c,tag,*opt=item
    schedule=[k]*len(dates)
    if opt:
        for i,j,other in opt[0]:schedule[i:j]=[other]*(j-i)
    fn=engines.get(tag,engines['fixed'])
    fn.__globals__['rules']=schedule
    size,fixed=CONTEXTS.get(tag,(SIZE,True))
    a,b=fn(data,dates,*plans[c],x.Z1.FEES[c],OFFICIAL,tag='delay' if tag=='delay' else 'normal',seed=size,fixed=fixed,full=tag=='fixed')
    if tag=='fixed':a['counts']=old.totals(b['orders'])
    if k in CONTROLS and tag in [*CONTEXTS,'slow']:
        ref=read_json(r85.OUT/'results.json')['results'][k][c][tag]
        for field in ('pnl','calmar','calendar_dd','ending'):np.testing.assert_allclose(a[field],ref[field],rtol=1e-10)
    val=dict(stats=a)
    if tag=='fixed':val['path']={n:b[n] for n in ('nav','calendar','gross')}
    if tag=='walk':val['nav']=b['nav']
    return item,val
def execute(items):
    todo=[i for i in items if not path(i).exists()]
    print('replays',len(todo),flush=True)
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        for j,job in enumerate(as_completed([pool.submit(task,i) for i in todo]),1):
            i,val=job.result()
            atomic_write(path(i),canonical(val))
            if not j%20 or j==len(todo):print(j,flush=True)
def run():
    TMP.mkdir(exist_ok=True,parents=True)
    with catalog_lock(OUT):
        pr=freeze()
        lock=OUT/'protocol.json'
        if not lock.exists():jm.write_frozen(lock,pr)
        else:assert read_json(lock)==json.loads(json.dumps(pr))
        execute([(k,c,t) for t in TAGS for c in COST for k in (CONTROLS+list(CASES) if t=='fixed' else NAMES)])
if __name__=='__main__':run()
