"""Z3.83 passive-only schedule experiment. No account or exchange I/O."""
from .z3_unfilled82 import *
from . import z3_unfilled82 as ref
from . import z2_joint_order_replay as price
from .z3_size80 import gate,HYPE
from concurrent.futures import ProcessPoolExecutor,as_completed
from types import FunctionType,SimpleNamespace
import inspect
OUT=ROOT/'z3-passive-83_20261220'
TMP=OUT/'paths'
REGIONS=('all','add','cut','first','open','anchor',*BUCKETS)
LEVELS=(25,50,75,100)
def key(r,v):return f'Z3.83-{r}-{v}@0.1.0'
CASES={key(r,v):(r,v) for r in REGIONS for v in LEVELS}
CENTERS=[key(r,50) for r in REGIONS]
CONTEXTS={'fixed':(SIZE,True),'compound':(SIZE,False),'small':(50000,True),'large':(100000,True),'delay':(SIZE,True)}
def freeze():
    OUT.mkdir(exist_ok=True);TMP.mkdir(exist_ok=True)
    info=read_json(R/'protocol.json')
    assert info['data_visibility']['source_code']==digest(Path(ref.__file__))
    proto=dict(strategy_id='z3-passive-83',strategy_version='0.1.0',baseline=OFFICIAL,execution_reference=LABEL,
        variants=CASES,capital=CONTEXTS,costs=x.Z1.FEES,windows=info['windows'],
        parameters=dict(centers=CENTERS,events=info['parameters']['events'],support=read_json(R/'support.json'),neighbors=[25,75],
         predeclared=('all','add','cut'),diagnostic=('first','open','anchor',*BUCKETS),standard=gate.ID),
        execution=info['execution']+' 仓位意图与分步预算不变，不用未来未成交标签下单。按方向、币种或阶段在原报价与该阶段开盘成交价外侧一跳之间移动25/50/75/100%，向被动侧取整；anchor仅缩小信号偏离。每阶段严格穿价、限量1%或0.5%，排除首尾分钟。无主动成交，不使用盘中信号。周末无开盘阶段则只首挂。',
        scoring='主账本7.5万固定执行，双成本较低共同Calmar，先验要求成交覆盖增加、现金净利及指数年化不降、逐日最大回撤降低。相邻为25/75，100仅边界。全部中心做延迟、5/10万固定、7.5万复利，均做等平均名义对照、13段撤销最大正贡献。首126收益后两端126/252，504训练每126重选，留1决策滞后。同窗试验族6/8块PBO、DSR、历史同窗合并。各币调整只作诊断，独立前瞻缺失。统一同请求分解50%档的新增成交与共同成交让价，另做100%边界。',
        data_visibility=dict(source=verify(),script=digest(Path(__file__)),price=digest(Path(price.__file__)),reference=digest(R/'requests.json'),inputs=digest(SOURCE/'sources.json')))
    path=OUT/'protocol.json'
    if not path.exists():jm.write_frozen(path,proto)
    else:assert read_json(path)==json.loads(json.dumps(proto))
def quote(rule,j,cut,first,anchor,opening,buy,depth,tick):
    raw=engine.long_price(anchor,opening,buy,depth,tick)
    if not rule:return raw
    group,rate=rule
    if group not in ('all','anchor','first' if first else 'open','cut' if cut else 'add',bucket(j,cut)):return raw
    if group=='anchor':return engine.long_price(anchor,opening,buy,depth*(1-rate/100),tick)
    touch=price.quantize(opening-tick if buy else opening+tick,tick,buy)
    limit=price.quantize(raw+(touch-raw)*rate/100,tick,buy) if rate!=100 else touch
    return max(raw,min(touch,limit)) if buy else min(raw,max(touch,limit))
def compile_replay():
    # Reuse the Z3.81 accounting engine, with only a stage-price callback.
    original=inspect.getsource(engine.replay)
    pivot='limit=long_price(anchor[j],a[begin,j,0],buy,dep,tick[j])'
    assert original.count(pivot)==1
    src=original.replace(pivot,'limit=quote(rules[i],j,bool(reduce[j]),begin==submit,anchor[j],a[begin,j,0],buy,dep,tick[j])')
    env=dict(vars(base),inspect=SimpleNamespace(getsource=lambda f:src))
    func=FunctionType(base.compile_engine.__code__,env)()
    env=dict(func.__globals__,quote=quote)
    return FunctionType(func.__code__,env,argdefs=func.__defaults__)
def init():
    global dates,plans,data,sim
    dates,plans,data=setup()
    sim=compile_replay()
def runpath(c,k,tag,skip=None,picks=None,detail=False):
    seed,fixed=CONTEXTS[tag]
    rules=[CASES.get(k)]*len(dates)
    if skip:
        i,j=skip;rules[i:j]=[None]*(j-i)
    if picks:
        for i,t in picks.items():rules[i+1:i+127]=[CASES.get(t)]*min(126,len(dates)-1-i)
    sim.__globals__['rules']=rules
    v,l=sim(data,dates,*plans[c],x.Z1.FEES[c],OFFICIAL,tag='delay' if tag=='delay' else 'normal',seed=seed,fixed=fixed,full=detail)
    if detail:
        v['counts']=totals(l['orders'])
        v['hype_counts']=totals([r for r in l['orders'] if r[0]>=HYPE])
    return v,l
def totals(orders):
    out={}
    for b in BUCKETS:
        rows=[r for r in orders if bucket(r[2],r[3])==b]
        total=sum(abs(r[4])*r[5] for r in rows)
        left=sum(r[8]*r[5] for r in rows)
        out[b]=dict(orders=len(rows),requested=total,left=left,coverage=1-left/total if total else None)
    return out
def task(item):
    c,k,tag,*opt=item
    skip=picks=None
    if opt:
        if isinstance(opt[0],dict):picks=opt[0]
        else:skip=tuple(opt)
    detailed=not opt and tag=='fixed'
    v,l=runpath(c,k,tag,skip,picks,detailed)
    if k==LABEL and not opt:
        size,fx=CONTEXTS[tag]
        r=read_json(SOURCE/'results.json')['results'][base.name('fixed' if fx else 'compound',size,20)][c]
        if tag=='delay':r=r['delay']
        for field in ('ending','calendar_dd','calmar','pnl'):np.testing.assert_allclose(v[field],r[field],rtol=1e-11)
    if not opt:
        out=dict(stats=v)
        if detailed:out['path']={n:l[n] for n in ('nav','calendar','gross')}
    else:out={'nav':l['nav']} if picks else {'calmar':v['calmar'],'pnl':v['pnl'],'dd':v['calendar_dd']}
    return item,out
def file(item):
    c,k,tag,*opt=item
    suffix='-wf' if opt and isinstance(opt[0],dict) else ''.join('-'+str(n) for n in opt)
    return TMP/f'{c}-{k}-{tag}{suffix}.json'
def execute(items):
    todo=[i for i in items if not file(i).exists()]
    print('replays',len(todo),flush=True)
    with ProcessPoolExecutor(max_workers=6,initializer=init) as pool:
        jobs=[pool.submit(task,i) for i in todo]
        for j,job in enumerate(as_completed(jobs),1):
            i,val=job.result()
            atomic_write(file(i),canonical(val))
            if not j%20 or j==len(todo):print(j,flush=True)
def launch():
    OUT.mkdir(exist_ok=True)
    with catalog_lock(OUT):
        freeze()
        execute([(c,k,tag) for tag in CONTEXTS for c in COST for k in ([LABEL,*CASES] if tag=='fixed' else [LABEL,*CENTERS])])
if __name__=='__main__':launch()
