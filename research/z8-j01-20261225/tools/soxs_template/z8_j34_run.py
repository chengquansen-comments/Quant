"""J34-J36, research overlays on J01. No change to the official review."""
from .z8_j32_scan_r2 import *
from . import z8_j32_scan_r2 as scan
from functools import lru_cache
runpath=root.with_name('z8-j34-36_20261225')
checks=root.with_name('z8-j34-36-checks_20261225')
nativepath=root.with_name('z8-j34-36-native_20261225')
assessment=root.with_name('z8-j34-36-audit_20261225')
specs={};primary=[];neighbors={}
for name,mode in [('J34','increase'),('J35','trim'),('J36','switch'),('J34-36','joint')]:
    keys=[]
    for lab,soft,buffer in [('base',.425,.05),('lo',.35,.025),('hi',.50,.10)]:
        k=f'Z8.{name}-{lab}@0.1.0'
        keys.append(k)
        specs[k]=dict(mode=mode,soft=soft if mode!='switch' else None,buffer=buffer if mode in ('joint','switch') else None)
    primary.append(keys[0]);neighbors[keys[0]]=keys[1:]
new=list(specs);focus=primary[-1];allkeys=[j1,*new];probe=[j1,*primary]
spec={j1:parent.spec[j1],**{k:(k,15)for k in new}}
cfg={k:parent.cfg[j1]for k in spec}
cases34=['normal','delay','half','stuck','thin','cross5']
def policy(A,B,risk,trend,last_loss,mode,soft,buffer):
    # Five channels = four coins plus the common V7 multiplier.
    gross=A.sum(1);inc=(A-B).clip(0);buy=inc.sum(1);release=(B-A).clip(0).sum(1)
    sectors=np.column_stack([A[:,:4],A[:,4:].sum(1)])
    # Use only net increases for V7: a scalar cannot isolate SOXL from an existing SOXS short.
    plus=np.column_stack([inc[:,:4],(sectors[:,4]-B[:,4:].sum(1)).clip(0)])
    amount=np.zeros_like(sectors)
    if mode in ('increase','trim','joint'):
        warm=np.clip((risk-soft)/(.85-soft),0,1)
        if mode!='trim':amount=warm[:,None]*plus
        if mode!='increase':
            weakening=(trend>0)&last_loss
            amount=np.maximum(amount,(.25*warm*weakening)[:,None]*sectors)
    if mode in ('switch','joint'):
        lock=np.maximum(0,np.minimum(buy,release)-buffer)
        amount=np.maximum(amount,plus*(lock/np.maximum(buy,1.e-12))[:,None])
    wanted=np.divide(amount,sectors,out=np.zeros_like(amount),where=sectors>1.e-10).clip(0,.25)
    cut=np.zeros_like(wanted);prev=np.zeros(5);streak=np.zeros(5,bool)
    for i,dose in enumerate(wanted):
        moving=dose>prev+1.e-12
        nxt=prev+np.clip(dose-prev,-.05,np.where(streak,.10,.05))
        nxt[sectors[i]<=1.e-10]=0.
        # A veto on new risk never creates a sale. Release the veto if the original target is unchanged or smaller.
        if mode in ('increase','switch'):
            nxt=np.minimum(nxt,plus[i]/np.maximum(sectors[i],1.e-12))
        cut[i]=nxt
        streak=moving&(nxt>0);prev=nxt
    return 1.-cut
def signals(panel):
    A=abs(panel['target']);B=abs(panel['previous'])
    tr=panel['trend'];loss=np.r_[False,panel['ret'][:-1]<0]
    args=A,B,panel['risk'],tr,loss
    vals={j1:np.ones((len(A),5))}
    for k,p in specs.items():
        m=policy(*args,**p)
        for n in [982,1175]:
            np.testing.assert_array_equal(m[:n],policy(*[v[:n]for v in args],**p))
        assert np.all(m>=.75-1.e-10)and np.all(m<=1.)
        vals[k]=m
    return vals
def protocol(idx):
    p=read_json(root/'protocol.json')
    for f,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    for n,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/n)==h
    support=[]
    for c in cost:
        v=sample(c,idx)
        d=abs(v['target'])-abs(v['previous'])
        scale=np.minimum(d.clip(0).sum(1),(-d).clip(0).sum(1))
        for t in [.025,.05,.1]:
            for positive in [True,False]:
                for ph,l,r in spans:
                    ids=np.flatnonzero((scale[l:r]>t)==positive)+l
                    support.append(dict(cost=c,phase=ph,buffer=t,above=positive,days=len(ids),runs=int(sum(np.diff(np.r_[-2,ids])>1)),annual=dict(Counter(panel0()[0][i][:4]for i in ids))))
        for k,m in signals(v).items():
            if k==j1:continue
            for ph,l,r in spans:
                ids=np.flatnonzero(m[l:r].min(1)<1.-1.e-10)+l
                support.append(dict(cost=c,phase=ph,key=k,days=len(ids),runs=int(sum(np.diff(np.r_[-2,ids])>1)),annual=dict(Counter(panel0()[0][i][:4]for i in ids))))
    p.update(strategy_id='Z8.J34-J36',capital=size,controls=[j1],variants=specs,parameters=dict(primary=primary,neighbors=neighbors,events=groups(),pressure_support=data(out,'support'),support=support,scenarios=cases34,limits=gate.LIMITS),
       execution='冻结J01上游、日级时钟、三仓及345，固定75000共同收盘调现金不清库存。另列原10万连续复利、94期原生合约。V7日净缩放及调拨费，第三仓开盘代理，加密分钟估成交与资金费，主压单边10/30bp。J01同钟未干预路径作为并行风险参考，决策使用已见库存和目标，不读未来成交。高风险限制后留现金，不主动分配给第三仓。正式策略与JF01不动。',
       scoring='假设只限制新增与换仓临时占款能减少重叠尾损，并避免无条件减仓错过复苏。J35单测在中期趋势仍正且组合上期亏损时预防性减仓。四组单测和联合，若机会成本大于避损、同敞口不优，或增益仅来自单一事件则否决。要求净年化不降且回撤减5点或净年化增20点且回撤不升，回撤次数、恢复、现金、收益捕获、费用与库存单列。沿用z2-robustness@1.0.0，双成本较低共同Calmar，13段逐段与前三交叉重放、年度、首尾126/252、延迟一个决策、半成交、换仓受阻、薄量、穿价、同总敞口与五个替换篮子，扩展与滚动504每126期重选。PBO和DSR全新族、J30同钟累计及历史次数敏感性；全历史固定规模搜索不完整，不晋级。独立前瞻0。',
       data_visibility=dict(parent={q.name:verified(q)for q in [root,review,report,out,prev29.root]},code={**p['data_visibility']['code'],**{Path(f).name:digest(Path(f))for f in [__file__,scan.__file__]}}))
    p['parameters']['methods']='以当前J01许可名义和前收实际持仓逐腿取大。P为双核心冻结联合下跌损失加1.05倍分档维持保证金，占账户权益。J34限制新增部分，比例随P从42.5%至85%线性上行；J35在21期风险调整趋势加权为正且上期组合净亏损时，按同压力斜坡收紧存量，最多原目标25%；J36以买卖交叠部分减去5%权益缓冲，再除总买入额，限制净新增。联合取逐腿较严上限。统一最多减原目标25%，首步5点，继续确认后每次10点，恢复每次5点。J34与J36单项不因额度本身卖旧仓，不再新增时撤销限制。以J01库存为参照，不承诺真实库存完全相同。V7仅按净新增等比缩放。J35和联合的恢复可延续到下一决策。42.5%与5%为事先选定的非拟合中档。'
    return p
@lru_cache(None)
def masks(c):
    with np.load(runpath/(c+'_signals.npz'))as z:
        assert z['dates'].tolist()==du.dates
        return dict(zip(z['keys'].tolist(),z['scales']))
def state():
    snap=prepare()
    for c in cost:
        base=du.control[c]['dyn25'];d={'dyn25':base}
        for k,m in masks(c).items():
            if k==j1:continue
            v=base.copy();v[:-1,:4]*=m[:,:4];d[k]=v
        du.control[c]=d
    snap['control']=du.control
    return snap
def budget(c,k,case,schedule):
    m=masks(c);a=k;out=[]
    for i in range(len(du.dates)-1):
        if schedule:a=schedule.get(i,a)
        out.append(m[a][i,4])
    if case=='delay':out=[out[0]]+out[:-1]
    return np.r_[out,1.]
@lru_cache(None)
def bind_engine():
    # Reuse the J30 fixed ledger, conservative unscaled budget and actual old venue quantities.
    src=inspect.getsource(guard24.engine)
    start=src.index('            if prior_v is not None:')
    end=src.index('            prior_v=common[4:]',start)
    src=src[:start]+"""            if prior_v is not None:
                shadow[4:]=prior_v if native is None else np.where(abs(prior_v)>abs(shadow[4:]),prior_v,shadow[4:])
            if i:
                shadow[:4]=np.maximum(shadow[:4],prior_sol)
            old=common.copy()
            src=start+max(0,i-1) if scenario=='delay' else at
            full=raw[src,:4]
            common[:4]=np.maximum(full,old[:4])
            reserve,net,marked=original(i,total,shadow,prior_core,common)
            row=alloc.last=original.last
            prior_sol=np.where(full>old[:4]+1.e-12,full*row['cratio']*(total-reserve),0.)
            common[:4]=old[:4]*row['cratio']
"""+src[end:]
    return src
def engine(c,k,case='normal',schedule=None,native=None,alt=None,amount=size,fixed=True):
    fn=simulator(amount,fixed)
    facade=SimpleNamespace(observed=lambda:locally(parent.engine,du=SimpleNamespace(settled=SimpleNamespace(replay=fn))))
    env=dict(vars(guard24),cfg=cfg,spec=spec,realized_schedule=budget,m20=facade)
    exec(compile(bind_engine(),'<J34-J36>','exec'),env)
    return env['engine'](c,k,case,schedule,native,alt)
def job34(task):
    c,k,t=task
    compound=t=='compound'
    n=100000 if compound else size
    y=engine(c,k,'normal' if compound else t,amount=n,fixed=not compound)
    if k==j1:
        if compound:
            ix=next(i for i,r in enumerate(data(prev29.root,'metrics'))if(r['key'],r['cost'],r['scenario'])==(k,c,'normal'))
            with np.load(prev29.root/'paths.npz')as z:expect=(z['nav'][ix],z['cal'][ix])
        else:
            idx=next(int(q['i'])for q in data(root,'paths')if(int(q['size']),q['cost'],q['key'],q['scenario'])==(size,c,k,t))
            with np.load(path_no(idx))as z:expect=z['nav'],z['cal']
        for a,b in zip((y.nav,y.calendar),expect):np.testing.assert_array_equal(a,b)
    if compound:return y.nav,y.calendar,y.gross,None
    v=diagnostics(y,c,n)
    return y.nav,y.calendar,v['book'][:,8]/size,(v['book'],v['order'].sum((1,2)),v['hold'][:,:,0],v['hold'][:,:,11])
def run():
    runpath.mkdir(exist_ok=True);idx=inputs()
    freeze(runpath,protocol(idx))
    ds=panel0()[0]
    for c in cost:
        sig=signals(sample(c,idx))
        store(runpath/(c+'_signals.npz'),dates=ds,keys=list(sig),scales=np.stack(list(sig.values())))
    tasks=[(c,k,t)for t in [*cases34,'compound']for k in (allkeys if t=='normal' else probe)for c in cost]
    rr=[];curves=[];cal=[];gross=[];tr=[]
    print('frozen',len(tasks),flush=True)
    with ProcessPoolExecutor(6,initializer=boot,initargs=(state(),))as pool:
        for ix0,(task,(v,d,g,aux))in enumerate(zip(tasks,pool.map(job34,tasks))):
            c,k,t=task;meta=gate.engine.nav_stats(v,ds)
            rr.append(dict(cost=c,key=k,scenario=t,dd=max(1.-d/np.maximum.accumulate(d)),**meta))
            curves.append(v);cal.append(d)
            if aux is not None:tr.append(aux);gross.append(g)
            if ix0%12==0:print(ix0+1,len(tasks),flush=True)
    rowsave(runpath,'metrics.csv',rr)
    store(runpath/'paths.npz',dates=ds,nav=np.stack(curves),cal=np.stack(cal),gross=np.stack(gross),**{n:np.stack([v[j]for v in tr])for j,n in enumerate(['book','order','hold','coinp'])})
    finish(runpath,dict(count=len(rr),forward=0));print(verified(runpath))
if __name__=='__main__':run()
