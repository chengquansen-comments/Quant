"""WX13 synchronous exit stress and WX14 time-varying dependence, isolated from live rules."""
from .z8_wx13_market import *
out=R/'z8-wx13-14_20261226'
test=R/'z8-wx14-check_20261226'
native=R/'z8-wx14-baskets_20261226'
final=R/'z8-wx14-eval_20261226'
labels={'U':'各腿尾损直接相加','J':'同日组合尾损','L':'63日相关','C':'21日相关','D':'21日下行同向','E':'联合尾损只限新增','F':'下行同向只限新增','V':'仅对近期下行同步增强作存量折减'}
variants={};center=[];neighbors={}
for n in labels:
    family=[]
    for q in ([7,5,9]if n=='E'else [21,10,42] if n in 'FV'else [4,3,5]):
        k=n+str(q).zfill(2)
        # Third field keeps the X hard pressure floor. No change to the native margin brackets.
        variants[k]=(n,q,True,n not in 'EF',q if n=='E'else 7)
        family.append(k)
    center.append(family[0]);neighbors[family[0]]=family[1:]
names=refs+list(variants);main=refs+center
ids={k:core.ids[k]if k in refs else ('Z8.WX13-'if k[0]in 'UJE' else 'Z8.WX14-')+k+'@0.1.0'for k in names}
params0={k:core.params0[k if k in refs else 'X50-110']for k in names}
def protocol():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    p=read_json(core.out/'protocol.json')
    for n,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/n)==h,n
    for n,h in read_json(prior.out/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(n))==h,n
    p.update(strategy_id='Z8.WX13-14',variants=ids,controls=[ids[k]for k in refs],data_visibility=dict(parents={v.name:verified(v)for v in (core.out,twelve.final,twelve.addendum,market,exits.strict,clocktest.challenge)},script=digest(Path(__file__)),engine=digest(Path(prior.__file__)),base_engine=digest(Path(core.__file__))))
    p['parameters'].update(primary=center,labels=labels,neighbors=neighbors,settings=variants,
        support='正式J01主成本同时发出多币清仓20/10个日级起点，普通多币减仓147/90日。事前按原获批目标、63日最差7日联合损失超过3/4/5%核心权益，前段357/212/136天和49/43/34段，后段40/19/3天和9/6/2段。稀疏不设硬清仓，保留所有邻档和反例。',
        question='同步损失和近期同跌增强是否提供独立于简单相加、慢相关、原压力底线和降仓的净增量。所有新变体在X50-110上单独运行。T95为WX12原路径，仅对照。若收益损失、危机前不可用或撤销事件后反转则不替换。',
        WX13='当时已完成的63根原生加密日线，各币负收益取绝对值，涨幅不抵同跌风险。U为各腿最坏7天平均损失与正名义加权和，J先同日求和后取最坏7日均值。E同J只限新增，邻域最差5、9天。基于核心权益，按实际库存和拟新增的风险占用，严重冲击要求满足扣除此占用后权益的85%，并保留X原1.10倍硬约束，两者取严。旧仓不因未平而释放。',
        WX14='L/C/D按各腿尾损与名义的乘积，用63日Pearson、21日Pearson或21日下行余弦构造二次型开根。负相关不抵扣，逐对截负使买入风险单调。F只限新增，V在F上按近期相对63日下行风险提高的比例分步折减目标，F、V邻域10、42日。U、J、L、C、D对当前目标的风险超过4%核心权益的部分同比分步减仓，以1减预算除以预测风险的正部为折减比例，邻域3、5点。存量每次日线最多增减原目标5个百分点，目标为零照常退。各币相同，HYPE不设例外，未平在途按原规则。相关矩阵仅为风险近似，真实交易所分档不变。',
        tests='三仓连续同窗双成本和分期，四个对照和八个主规格，常态及原延迟、薄量、半成交、穿价5基点、同步换仓受阻、两组同日受阻，虚拟无HYPE与第三仓单腿和全组替换、原生固定和复利。逐批和同日退出最大浮亏、原组合贡献与危机日分列，持仓同步与当日成交不混合。逐仓平均名义匹配、同预留现金、周期势能、反证与原稳健门槛保留。')
    p['scoring']='沿用z2-robustness@1.0.0。正式J01双成本共同Calmar提高，年化增20点且回撤不升或年化不降且回撤降5点。强压力预警与峰值不得上升且至少一项改善，极端不足不增。实际同步退出损失若恶化须单列。无保险豁免。已见历史，无独立前瞻，不自动变更正式版本。'
    return p
@lru_cache(None)
def bank13():
    with np.load(market/'matrix.npz')as z:
        L=z['loss'];out0={'loss':L}
        for n in [5,7,9]:out0['tail'+str(n)]=np.sort(L,axis=1)[:,-n:].mean(1)
        for field in ('rho','down'):
            for j,w in enumerate(widths):out0[field+str(w)]=z[field][:,j].clip(0,1)
        return out0
def estimate13(bank,j,par,w):
    n,width,_,_,tail=par
    x=w.clip(min=0.)
    if n in 'JE':
        a=bank['loss'][j]@x
        return float(np.partition(a,-tail)[-tail:].mean())
    v=x*bank['tail'+str(tail)][j]
    if n=='U':return float(v.sum())
    M='rho63' if n=='L'else 'rho21' if n=='C'else 'down'+str(21 if n=='D' and width<10 else width)
    return float(np.sqrt(v@bank[M][j]@v))
@lru_cache(None)
def replay():
    s=inspect.getsource(prior.execute)
    def change(a,b):
        nonlocal s
        assert s.count(a)==1,a
        s=s.replace(a,b)
    change('    active=k;plan=[]','''    active=k;plan=[];sequence=[]
    cache,hours=bank(c,not np.any(du.control[c]['dyn25'][:,3]))
    matrix=bank13();slots=[]
    forecast=np.zeros((count,len(reserve_fields)))
    for row in forecast:row[10]=1.''')
    change('plan.append(params0[active])','''plan.append(params0[active])
        par=variants.get(active)
        j=start+max(0,t-int(case=='delay'))
        sequence.append(par);slots.append(j)
        if par is not None and isinstance(par[0],str):
            forecast[t,6]=1.
            forecast[t,:4]=matrix['tail'+str(par[4])][j]
            forecast[t,4:6]=[par[1],par[4]]
        elif par is not None:
            forecast[t,:4]=cache[j,par[0],par[1]]
            forecast[t,4:6]=hours[j]
            forecast[t,6]=float(forecast[t,:4].sum()>1.e-9)''')
    change('        if scale and np.any(add):','''        row=forecast[i]
        active=bool(row[6])
        def reserve(test):
            if active and isinstance(sequence[i][0],str):return estimate13(matrix,slots[i],sequence[i],test[:4])
            return max(0.,test[:4]@row[:4])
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
        par=sequence[i]
        r[7]=estimate13(matrix,slots[i],par,w[:4]) if par is not None and isinstance(par[0],str)else max(0.,w[:4]@r[:4])
        if sequence[i] is None or not sequence[i][3]:level=0.;return
        if par[0]=='V':
            slow=estimate13(matrix,slots[i],('D',63,True,False,7),w[:4])
            target=max(0.,1.-slow/max(r[7],1.e-12)) if r[7]>1.e-12 else 0.
        else:target=max(0.,1.-par[1]/100./max(r[7],1.e-12))
        level+=max(-.05,min(.05,target-level));r[13]=level
        A[i,:5]=0.,0.,target,level,sum(abs(w[:4]))*level*initial
        w[:4]*=1-level
'''+s[j:]
    change('    y.stage=A;', '    y.risk_budget=forecast;y.stage=A;')
    env=dict(vars(prior),params0=params0,variants={**variants,'T95':core.variants['T95']},bank=core.bank,reserve_fields=core.reserve_fields,bank13=bank13,estimate13=estimate13)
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
        with np.load(twelve.late_path(k,c,s))as z:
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
