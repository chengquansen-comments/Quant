"""Z3.80/81 fixed execution scale and continuous compounding on the same causal tape."""
import os,json,inspect,pickle,time
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
from .z3_80_prepare import *
from .z3_factorial77 import gate,BASE,HYPE,catalog_lock
from tools.market import jm8_v11 as jm
from datetime import date
COST=['main','stress']
MODES=['compound','fixed']
LEVEL=[0,10,20,30,40,50,60]
NEAR={0:[5,10],10:[5,15],20:[15,30],30:[20,40],40:[30,50],50:[40,60],60:[40,50]}
def name(mode,size,v):return f'Z3.{80 if mode=="compound" else 81}-{size}-'+('Z2' if v==-1 else f'b{v}')+'@0.1.0'
def protocol():
    inputs=read_json(RUN/'sources.json')
    for file,h in inputs['inputs'].items():assert digest(x.Z1.REPO/file)==h
    for file,h in inputs['cache'].items():assert digest(CACHE/file)==h
    path=read_json(RUN/'plans.json')
    dates=path['dates']
    events=read_json(f.RUN/'protocol.json')['parameters']['events']
    events[-1][1]=len(dates)-1
    inputs['code']=digest(Path(__file__))
    inputs['support']={c:{str(i):int((np.array(read_json(prev.OUT/'plans.json')['info'][c]['1']['mult'][:-1])>1+i/100+1e-9).sum()) for i in (0,10,20,30,40,50)} for c in COST}
    return dict(strategy_id='z3-size-80-81',strategy_version='0.1.0',baseline=f.FULL,
        controls=[BASE,f.FULL,f.TEN,f.OFF],variants={name(m,b,v):[m,b,v] for m in MODES for b in SIZES for v in CAPS},
        capital=SIZES,costs=x.Z1.FEES,windows=[dates[0],HYPE,'2026-12-10',dates[-1]],
        parameters=dict(events=events,neighbors=NEAR,main=LEVEL,primary_size=75000,regime=HYPE,standard=gate.ID),
        execution='Z3.62.2 日级纽约共同收盘，预算上限为原递推后截顶，预授权10万参考不变，提交时按各账本权益和分档限制。北京08模拟挂单，延迟一决策另测。固定账本仅在共同收盘后现金转入转出至固定本金，不清库存，不重置策略；期间收益复合为指数，另列现金总盈亏。V7冻结日收益代理；加密按分钟模拟，主压参与率1%与0.5%，请求按信号锚价加权。无实盘。',
        scoring='同一规模同一模式对20%及0%；Z2作参考。按双成本较低共同Calmar择优，前126期排除后首尾126/252；504扩展每126重选，隔一决策。分篮子、延迟一日、平均敞口、相邻参数、13个事件集中度。重点7.5万全档交叉撤销最佳段，5万及10万的20与60撤销，其他规模只作敏感性；PBO 6/8块和DSR分规模、跨模式及可还原历史族同窗。历史搜索不完整，无独立前瞻。晋升需相对正式20双成本年化不降且逐日回撤降低及全标准。',data_visibility=inputs)

def compile_engine():
    body=inspect.getsource(engine.replay)
    def change(a,b):
        nonlocal body
        assert body.count(a)==1,a
        body=body.replace(a,b)
    change('seed=SEED):','seed=SEED,fixed=False):')
    change('        initial=nav[-1]','''        initial=nav[-1]
        if fixed:
            cash+=SEED-initial
            initial=SEED''')
    change('    ledger=[];daily=[SEED]','''    ledger=[];daily=[SEED]
    common_ends={v[3] for v in terms}
    index_nav=[SEED]
    pnl_total=charges=flow=traded=0.''')
    change('        daily.append(float(closing))','''        daily.append(float(index_nav[-1]*(closing/SEED) if fixed else closing))
        charges+=charge
        traded+=turn/(SEED if fixed else index_nav[-1])
        flow+=paid
        if at in common_ends:
            index_nav.append(daily[-1])
            pnl_total+=closing-SEED''')
    change('        start=closing','        start=SEED if fixed and at in common_ends else closing')
    change('    nav=np.array(nav);daily=np.array(daily)','''    if fixed:
        np.testing.assert_allclose(np.diff(index_nav)/index_nav[:-1],np.array(nav[1:])/SEED-1,atol=1e-12)
        nav=index_nav
    nav=np.array(nav);daily=np.array(daily)''')
    change('    if risk:\n        stamps,positions', '''    stats.update(pnl=float(pnl_total if fixed else nav[-1]-SEED),fees=float(charges),funding=float(-flow),turn=float(traded),
        complete=sum(v[8]<=lot[v[2]]*.01 for v in orders)/len(orders),
        pending=sum(v[8]*v[5] for v in orders))
    if risk:
        stamps,positions''')
    scope=dict(vars(engine));exec(body,scope)
    return scope['replay']

def init():
    global simulate,dates,plans,market,proto
    proto=read_json(RUN/'protocol.json')
    assert proto['data_visibility']['code']==digest(Path(__file__))
    inputs=read_json(RUN/'plans.json');dates=inputs['dates']
    plans={c:{int(k):tuple(map(np.array,b)) for k,b in q.items()} for c,q in inputs['plans'].items()}
    a=np.load(CACHE/'price.npy',mmap_mode='r');fund=np.load(CACHE/'fund.npy',mmap_mode='r')
    with open(CACHE/'params.pkl','rb') as fp:market=(a,fund,*pickle.load(fp))
    simulate=compile_engine()
def job(item):
    mode,size,c,v,tag,param=item
    w,semi=plans[c][v]
    if tag=='omit':
        ctrl,i,j=param
        w=w.copy();w[i:j]=plans[c][ctrl][0][i:j]
    if tag=='walk':
        w=w.copy()
        for i,k in param.items():w[i+1:i+127]=plans[c][k][0][i+1:i+127]
    vstat,t=simulate(market,dates,w,semi,x.Z1.FEES[c],BASE if v<0 else f.FULL,tag='delay' if tag=='delay' else 'normal',seed=size,fixed=mode=='fixed')
    if tag=='normal' and mode=='compound' and size==100000:
        ref=read_json(prev.OUT/'ledger.json')['paths'][c][prev.idof(True,v)]['nav']
        np.testing.assert_allclose(t['nav'][:len(ref)],ref,rtol=1e-10)
    return (item,vstat,t if tag=='normal' else t['nav'] if tag=='walk' else None)
def run():
    proto=protocol();lock=RUN/'protocol.json'
    if lock.exists():assert read_json(lock)==json.loads(json.dumps(proto))
    else:jm.write_frozen(lock,proto)
    items=[(m,b,c,v,t,None) for b in [75000,50000,100000,200000,500000,1000000] for m in MODES for c in COST for v in CAPS for t in (['normal','delay'] if v in LEVEL else ['normal'])]
    poolrun(items)
def pathname(item):
    mode,size,c,v,t,_=item
    return CACHE/(f'{mode}-{size}-{c}-{v}-{t}.json')
def poolrun(items):
    todo=[i for i in items if not pathname(i).exists()]
    print('scheduled',len(todo),flush=True)
    with ProcessPoolExecutor(max_workers=6,initializer=init) as pool:
        jobs=[pool.submit(job,i) for i in todo]
        for j,o in enumerate(as_completed(jobs),1):
            item,a,b=o.result()
            atomic_write(pathname(item),canonical(dict(stats=a,path=b)))
            if j%20==0 or j==len(todo):print(j,len(todo),item[:5],flush=True)
if __name__=='__main__':run()
