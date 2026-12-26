"""WX11 speed and WX12 time-conditioned, cause-safe reserve schedules. Research-only J01 replay."""
from .z8_wx11_speed_r2 import *
from . import z8_wx11_speed_r2 as fc
out=R/'z8-wx11-12_20261226'
test=R/'z8-wx12-check_20261226'
native=R/'z8-wx12-baskets_20261226'
final=R/'z8-wx12-eval_20261226'
refs=observed
labels=dict(K='历史分位',S='下行恶化速度',T='等待时间',D='速度乘时间',R='联合估计与X原缓冲取严',Y='联合估计与Y原缓冲取严',P='R另按预计损失分步降低存量目标')
variants={};center=[];neighbors={}
for n,m0 in zip(labels,[0,1,2,3,3,3,3]):
    for i,q in enumerate((90,85,95)):
        variants[n+str(q)]=(m0,i,n in 'RYP',n=='P','Y50-110'if n=='Y'else'X50-110')
    center.append(n+'90');neighbors[n+'90']=[n+'85',n+'95']
names=refs+list(variants);main=refs+center
ids={k:prior.ids[k]if k in refs else ('Z8.WX11-'if k[0]=='S' else 'Z8.WX12-')+k+'@0.1.0'for k in names}
params0={k:prior.params0[k if k in refs else variants[k][-1]] for k in names}
reserve_fields='BTC ETH SOL HYPE cut_h clear_h measured planned_r before_r approved_r counterfactual released withdrawn P_level'.split()
def protocol():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    p=read_json(prior.out/'protocol.json')
    for n,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(n))==h,n
    for n,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/n)==h,n
    p.update(strategy_id='Z8.WX11-12',variants=ids,controls=[ids[k]for k in refs],data_visibility=dict(parents={v.name:verified(v)for v in (prior.out,ten.final,ten.addendum,exitroot,estimate,clocktest.challenge)},script=digest(Path(__file__)),engine=digest(Path(prior.__file__))))
    p['parameters'].update(primary=center,labels=labels,neighbors=neighbors,settings=variants,fields_extra=reserve_fields,
        support='J01主成本普通减仓863批，前579后284，撤回29。完整清仓110次，前71后39。额外校验前版主成本强压力首挂前预警10/0天，另一档成本10/0天。高门槛触发稀疏，连续限新增，存量路径每天最多变更5个目标百分点。高压缺口日不当作独立危机。',
        question='退出完成前，单位价格损失与下行恶化速度及等待时间是否相关。统一发行量价与成交框架，比较仅速度、仅时间、历史分位与两者联合。检验保留原压力下限及主动预留是否值得。旧WX范围和初始候选表由本节覆盖。',
        WX11='实证数据由冻结的WX11-exits按批次与清仓轮次计算。速度为5与21个可见原生完整日线的下行均方平均开根号。目标为减仓开始至任务终止的最大不利变动，校准一律用J01影子样本，常态主压分开，压力情景不偷看其未来成交。仅训当前决策前结果已结束且起点超过7自然日的任务。另做实际到达损失门槛时间、同日组合风险与净值比较。模型和误差沿用WX11-speed-r2。',
        WX12='按当前可见数据分别预测普通减仓和全平的85/90/95分位最大损失。可用类取大，不重复计费。两者均未预热时复用X50-110。近252期同类有无原开盘段历史耗时按72小时截尾并加入十个24小时先验。模型K用扩展历史损失分位，S按速度缩放，T按预计时间平方根，D按两者乘积。给定含未平旧仓和假设先成交新增的试探权重，预计占用为四币正名义乘各币不利率之和。原冲击损失与维持保证金之和不超扣掉该占用后核心权益的85%，用连续最大许可值替换订单层1.10倍缓冲。R与原X、Y与原Y的1.10倍压力硬约束取严。P沿用R并且仅在共同日评估原获批加密目标的预计退出损失/核心权益作为目标折减比例，上限100%，每日增减5点，退至0目标不留仓。全部为预留风险空间，不向其他仓重复调拨。不得突破原交易所分档、原日线与345价格。',
        tests='所有常态主压，三个对照与七个中心在延迟、薄量、半成交、穿价5bp、换仓未成、WX08两组固定受阻日，虚拟无HYPE、五种替换及原生短窗两个账本，重新测算退出风险、同预留与各仓等名义、压力与回撤。时序预测与策略走步均为历史外推，无独立前瞻。')
    p['scoring']='正式J01强基线双成本Calmar提高且年化增20点并回撤不升或年化不降且日历回撤降5点。沿用z2-robustness@1.0.0及完整旧标准，无保险豁免。另列与X50-110、Y50-110的收益和安全。预警日和峰值至少一项改善且另一项不升，极端不足不增。所有模型阶段误差、失败及样本不足公开。'
    return p
@lru_cache(None)
def bank(c,two):
    with np.load(estimate/(c+('-two'if two else '')+'.npz'))as z:
        q=z['q']
        return np.nan_to_num(q,nan=0.).max(1),z['hours']
@lru_cache(None)
def replay():
    s=inspect.getsource(prior.execute)
    def change(a,b):
        nonlocal s
        assert s.count(a)==1,a
        s=s.replace(a,b)
    change('    active=k;plan=[]','''    active=k;plan=[];sequence=[]
    cache,hours=bank(c,not np.any(du.control[c]['dyn25'][:,3]))
    forecast=np.zeros((count,len(reserve_fields)))
    for row in forecast:row[10]=1.''')
    change('plan.append(params0[active])','''plan.append(params0[active])
        par=variants.get(active)
        j=start+max(0,t-int(case=='delay'))
        sequence.append(par)
        if par is not None:
            forecast[t,:4]=cache[j,par[0],par[1]]
            forecast[t,4:6]=hours[j]
            forecast[t,6]=float(forecast[t,:4].sum()>1.e-9)''')
    change('        if scale and np.any(add):','''        row=forecast[i]
        active=bool(row[6])
        def reserve(test):return max(0.,test[:4]@row[:4])
        row[8]=reserve(held)
        if scale and np.any(add):''')
    change('                    return scale==100 or pressure(test,shocks[scale],eq)<=.85','''                    if active and pressure(test,G.SEVERE,eq)>.85*(1.-reserve(test)):return False
                    return (active and not sequence[i][2]) or scale==100 or pressure(test,shocks[scale],eq)<=.85''')
    change('            v=frontier(good)\n            assert 0<=v<=1','''            if active:
                def original_limit(f):
                    x=held+f*add
                    if np.any(abs(x)*eq*np.maximum(1.,1.+shocks[scale])>limits):return False
                    try:return max(pressure(x,G.SEVERE,eq),pressure(x,shocks[scale],eq))<=.85
                    except ValueError:return False
                row[10]=frontier(original_limit)
            v=frontier(good)
            if not active:row[10]=v
            if active and sequence[i][2]:assert v<=row[10]+1.e-8
            if v>0 and active:assert pressure(held+v*add,G.SEVERE,eq)<=.85*(1-reserve(held+v*add))+1.e-8
            assert 0<=v<=1''')
    change('        P[i,7:12]=original','''        row[9]=reserve(held+v*add)
        if not scale:row[10]=v
        row[11]=max(0.,v-row[10])*abs(add).sum()*eq
        row[12]=max(0.,row[10]-v)*abs(add).sum()*eq
        P[i,7:12]=original''')
    i=s.index('        u=\'J\';a=plan[i][3]');j=s.index('    def charge(',i)
    s=s[:i]+'''        r=forecast[i]
        r[7]=max(0.,w[:4]@r[:4])
        if sequence[i] is None or not sequence[i][3]:level=0.;return
        target=min(1.,r[7])
        level+=max(-.05,min(.05,target-level));r[13]=level
        A[i,:5]=0.,0.,target,level,sum(abs(w[:4]))*level*initial
        w[:4]*=1-level
'''+s[j:]
    change('    y.stage=A;', '    y.risk_budget=forecast;y.stage=A;')
    env=dict(vars(prior),params0=params0,variants=variants,bank=bank,reserve_fields=reserve_fields)
    exec(s,env)
    return env['execute']
def execute(*a,**kw):return replay()(*a,**kw)
def path(k,c,s='normal'):return out/'parts'/f'{c}-{k}-{s}.npz'
def full(task):
    c,k,s=task;y=execute(c,k,s)
    d=observe(y,c);o,p,b=flowdetail(y);hi=heavy(y)[1][:,:2];first=peaks(y)
    d.update(sales=o,peaks=p,bought=b,stage=y.stage,chosen=y.source['chosen'],roll=y.roll,oldlots=y.lots,first=first,severe=hi,budget=y.risk_budget)
    assert np.all(first[:,1]<=p[:,2]+1.e-9)and np.all(p[:,2]<=p[:,3]+1.e-9)
    if k in refs:
        with np.load(ex.source(k,c,s))as z:
            for name in ['nav','cal','book','sales','bought','peaks','chosen','stage','roll']:np.testing.assert_allclose(d[name],z[name],atol=1.e-7,rtol=1.e-11)
    dest=path(k,c,s);store(dest,**d)
    return dict(cost=c,key=k,scenario=s,file=dest.name,sha256=digest(dest),error=y.source['error'])
def run():
    (out/'parts').mkdir(exist_ok=True,parents=True)
    p=protocol();freeze(out,p);print('frozen',digest(out/'protocol.json'),flush=True)
    jobs=[(c,k,s)for k in names for c in cost for s in (cases if k in main else ['normal'])]
    results=[]
    with ProcessPoolExecutor(5,initializer=base.boot,initargs=(base.prepare(),))as pool:
        for i,r in enumerate(pool.map(full,jobs)):
            results.append(r)
            if i%16==0:print(i,len(jobs),r['key'],flush=True)
    rowsave(out,'index.csv',results)
    finish(out,dict(paths=len(results),max_error=max(t['error']for t in results),forward=0))
    print(verified(out))
if __name__=='__main__':run()
