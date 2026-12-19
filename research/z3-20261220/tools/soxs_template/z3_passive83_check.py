"""Retrospective falsification. No selection or changes to the frozen family."""
from . import z3_passive83 as sim
from .z3_passive83 import *
from .z3_factorial77 import d
SENS=ROOT/'z3-passive-83-check_20261220'
CASES2=[LABEL]+[key(k,50) for k in ('all','add','cut','SOL-cut','ETH-cut')]
def cold_start():
    sim.init()
def replay(item):
    c,k,tag,omit=item
    if tag=='skip5':
        # Exclude minutes 1..5 at each stage without changing the intended quote.
        body=inspect.getsource(sim.compile_replay)
        pivot="src=original.replace(pivot,"
        assert body.count(pivot)==1
        body=body.replace(pivot,"src=original.replace('a[begin+1:end-1,j]','a[begin+6:end-1,j]').replace('begin+2+int(h)','begin+7+int(h)').replace(pivot,")
        scope=dict(vars(sim))
        exec(body,scope);fn=scope['compile_replay']()
    else:fn=sim.compile_replay()
    orders=[CASES.get(k)]*len(sim.dates)
    for i,j in omit:orders[i:j]=[None]*(j-i)
    fn.__globals__['rules']=orders
    v,l=fn(sim.data,sim.dates,*sim.plans[c],x.Z1.FEES[c],OFFICIAL,seed=SIZE,fixed=True,full=True)
    trace=[]
    for oid,r in enumerate(l['orders']):
        if r[0] in ['2022-11-07','2022-11-08','2022-11-09'] and r[2]==2:
            trace.append(dict(order=r,fills=[row for row in l['fills'] if row[0]==oid]))
    return c,k,tag,dict(stats=v,nav=l['nav'],trace=trace,skipped=omit)
def run():
    SENS.mkdir(exist_ok=True)
    pre=read_json(OUT/'protocol.json')
    r=read_json(OUT/'results.json')
    l=read_json(OUT/'ledger.json')
    dates=l['dates']
    tests=('top3','skip5','single')
    proto=dict(strategy_id='z3-passive-83-check',strategy_version='0.1.0',variants=CASES2,baseline=LABEL,capital=SIZE,costs=x.Z1.FEES,
        parameters=dict(events=pre['parameters']['events'],tests=tests),windows=pre['windows'],execution=pre['execution'],
        scoring='事后反证，不参加选优。按每个策略两成本平均对数贡献最大的三个事件组撤销改价；仅撤销2022-11-07单日改价；每次固定报价后前五分钟不成交。独立补充日度超额DSR与每年收益贡献，分析选择偏差。',
        data_visibility=dict(hash=z.pool.shared.old.verified(OUT),script=digest(Path(__file__))))
    jm.write_frozen(SENS/'protocol.json',proto)
    work=[]
    for k in CASES2:
        def score(pair):return sum(r['audits'][k][c]['events'][dates[pair[0]]] for c in COST)
        for tag in tests:
            omit=[]
            if tag=='top3' and k!=LABEL:omit=sorted(proto['parameters']['events'],key=score,reverse=True)[:3]
            if tag=='single' and k!=LABEL:omit=[[dates.index('2022-11-07'),dates.index('2022-11-07')+1]]
            work.extend((c,k,tag,omit) for c in COST)
    results={k:{c:{} for c in COST} for k in CASES2}
    paths={k:{c:{} for c in COST} for k in CASES2}
    with ProcessPoolExecutor(max_workers=5,initializer=cold_start) as pool:
        for c,k,t,b in pool.map(replay,work):
            paths[k][c][t]=b.pop('nav')
            results[k][c][t]=b
    annual={};extra={}
    for c in COST:
        def move(k):
            y=np.array(l['paths'][k][c]['nav'])
            return np.diff(y)/y[:-1]
        delta=np.column_stack([move(k)-move(LABEL) for k in CASES])
        extra[c]={k:gate.dsr(delta[126:],list(CASES).index(k),len(r['family'])) for k in CENTERS}
        annual[c]={}
        for k in CASES2:
            if k==LABEL:
                np.testing.assert_array_equal(paths[k][c]['single'],l['paths'][k][c]['nav'])
                continue
            annual[c][k]={yr:float(sum(a for a,day in zip((move(k)-move(LABEL))*SIZE,dates[1:]) if day.startswith(yr))) for yr in sorted({d[:4] for d in dates})}
    lines=['# Z3.83 事后反证','','对照 '+LABEL+'。top3 撤销各自前三个正贡献段，skip5 排除每次首挂和改挂后前五分钟成交，single 撤销 2022-11-07 决策的改价。','','|版本|成本|试验|净盈亏差U|年化|逐日回撤|共同Calmar|覆盖率|','|---|---|---|---|---|---|---|---|']
    for k,t in results.items():
        for c,items in t.items():
            for tag,b in items.items():
                v=b['stats'];ref0=results[LABEL][c][tag]['stats']
                lines.append(f"|{k}|{c}|{tag}|{v['pnl']-ref0['pnl']:+.2f}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|{v['all']['coverage']:.2%}|")
    d.save(SENS,proto,dict(results=results,annual=annual,excess_dsr=extra),dict(dates=dates,paths=paths),lines)
if __name__=='__main__':run()
