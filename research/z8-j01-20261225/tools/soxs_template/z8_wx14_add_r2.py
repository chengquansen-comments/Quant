"""WX13/14 follow-up. Apply the same daily risk allowance to new orders, on actual inventory."""
from .z8_wx13_budget import *
from . import z8_wx13_budget as first
from .z8_wx14_overlap import observe_joint,extra as overlap13
initial_run=R/'z8-wx14-add_20261226'
out=R/'z8-wx14-add-r2_20261226'
test=R/'z8-wx14-add-check_20261226'
native=R/'z8-wx14-add-baskets_20261226'
final=R/'z8-wx14-add-eval_20261226'
variants={u+str(q).zfill(2):(kind,q,True,False,7)for u,kind in [('G','J'),('N','D')]for q in [4,3,5]}
center=['G04','N04'];neighbors={k:[k[0]+'03',k[0]+'05']for k in center}
names=refs+list(variants);main=refs+center
ids={k:core.ids[k]if k in refs else ('Z8.WX13-'if k[0]=='G' else 'Z8.WX14-')+k+'@0.1.0'for k in names}
params0={k:core.params0[k if k in refs else 'X50-110'] for k in names}
def protocol():
    failure=initial_run/'failed_run.json'
    if not failure.exists():base.write_frozen(failure,dict(protocol_sha256=digest(initial_run/'protocol.json'),error='初版限速条件也会误作用于T95对照，违反对照原样复现要求。废弃整批，仅对新增G与N版本启用限速。'))
    p=read_json(first.out/'protocol.json')
    p.update(strategy_id='Z8.WX14-add-r2',variants=ids,data_visibility=dict(previous=digest(failure),parent=verified(first.out),market=verified(market),exits=verified(overlap13),script=digest(Path(__file__)),engine=digest(Path(first.__file__))))
    p['parameters'].update(primary=center,labels=dict(G='每日新增同日联合尾损',N='每日新增下行相关风险'),neighbors=neighbors,settings=variants,
        support='已见首轮后追加反证。按X原获批目标、日初库存之较大者对日初库存的预计增量，3/4/5点以上前段33/17/13天（27/17/13段），后段4/0/0天。后段没有足够强危机，不放宽验收。',
        reason='首轮2025年7月23日目标折减但放行比例增大，支出仍接近原X。现对每个共同日新增限速，采用原3/4/5点，不改信号。G在E07基础、N在F21基础，保留X硬保护。上限作用于试算实际持有加新增的风险减实际持有风险，不对已申请卖单提前释放额度。每天只许向目标走最多约定风险增量，下次按尚存实仓重算。存量不主动削减。无需静态减仓恢复条件。沿用全部同窗验收和失败记录，无独立样本。')
    return p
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
    change('                    return scale==100 or pressure(test,shocks[scale],eq)<=.85','''                    if active:
                        loss=reserve(test)
                        if pressure(test,G.SEVERE,eq)>.85*(1.-loss):return False
                        if isinstance(sequence[i][0],str) and loss>row[8]+sequence[i][1]/100.+1.e-12:return False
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
    if k in variants:
        mask=y.roll[:,8]*y.roll[:,9]>1.e-6
        assert np.all(y.risk_budget[mask,9]-y.risk_budget[mask,8]<=variants[k][1]*.01+1.e-8)
    if s=='normal'and k in center:
        _,sales,shock,equity=observe_joint(y,c,k)
        rowsave(out/'parts',c+'-'+k+'-exit.csv',sales)
        rowsave(out/'parts',c+'-'+k+'-market.csv',shock)
    dest=path(k,c,s);store(dest,**d)
    return dict(cost=c,key=k,scenario=s,file=dest.name,sha256=digest(dest),error=y.source['error'])
def run():
    (out/'parts').mkdir(exist_ok=True,parents=True)
    p=protocol();freeze(out,p);print('frozen',digest(out/'protocol.json'),flush=True)
    jobs=[(c,k,s)for k in names for c in cost for s in (cases if k in main else ['normal'])]
    results=[]
    with ProcessPoolExecutor(3,initializer=base.boot,initargs=(base.prepare(),))as pool:
        for i,r in enumerate(pool.map(full,jobs)):
            results.append(r)
            if i%16==0:print(i,len(jobs),r['key'],flush=True)
    rowsave(out,'index.csv',results)
    for name in ['exit','market']:
        rowsave(out,name+'.csv',[q for c,k in product(cost,center)for q in data(out/'parts',c+'-'+k+'-'+name)])
    finish(out,dict(paths=len(results),max_error=max(t['error']for t in results),forward=0))
    print(verified(out))
if __name__=='__main__':run()
