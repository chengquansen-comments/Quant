"""J44: compare daily/weekly restraint, monthly context, cycle-aware enhancement and their joint path."""
from .z8_j38_cycles import *
from . import z8_j38_cycles as src38
runpath=root.with_name('z8-j44-cycle_20261225')
checks=root.with_name('z8-j45-robust_20261225')
nativepath=root.with_name('z8-j45-native_20261225')
assessment=root.with_name('z8-j45-summary_20261225')
specs={};primary=[];neighbors={}
for name,mode in [('A','dw'),('B','dwm'),('C','renew'),('D','joint')]:
    keys=[]
    for n in [5,4,6]:
        k=f'Z8.J44{name}-{mode}{n}@0.1.0';keys.append(k)
        specs[k]=dict(mode=mode,n=n)
    primary.append(keys[0]);neighbors[keys[0]]=keys[1:]
new=list(specs);focus=primary[-1];allkeys=[j1,*new];probe=[j1,*primary]
spec={j1:parent.spec[j1],**{k:(k,15)for k in new}}
cfg={k:parent.cfg[j1]for k in spec}
cases34=['normal','delay','half','stuck','thin','cross5']
def policy(S,w,mode):
    day,week,month=S.transpose(2,0,1)
    grow=lambda x:np.isin(x,[1,2])
    weak=lambda x:np.isin(x,[0,4])
    brake=weak(day)&weak(week)
    if mode!='dw':brake&=~grow(month)
    if mode=='renew':brake[:]=False
    # Permit a small vote shift on a new growth run with higher-cycle support.
    up=grow(day)
    supported=(grow(week)|grow(month))&~weak(week)&~weak(month)
    heal=(supported&up)&(w>1.e-10)
    if mode not in ('renew','joint'):heal[:]=False
    cut=np.zeros(2);down=np.zeros(2,bool);was=np.zeros(2,bool);carry=np.zeros(2,bool)
    out=np.ones((len(S),6));out[:,5]=0.
    for i in range(len(S)):
        want=brake[i]&(w[i]>1.e-10)
        cut=np.where(want,np.minimum(.15,cut+np.where(down,.10,.05)),np.maximum(0.,cut-.05))
        cut[w[i]<=1.e-10]=0.
        start=heal[i]&~was
        good=heal[i]&(start|carry)
        if good.sum()==1:
            j=int(np.argmax(good))
            out[i,5]=(1 if j==0 else -1)*(.025 if start[j]else .05)
        out[i,:4]=1.-cut[0];out[i,4]=1.-cut[1]
        down=want;carry=good;was=up[i]
    return out
def signals(c):
    with np.load(cycle_dir/'states.npz')as data0:
        assert data0['dates'].tolist()==feeds29()
        w=data0[c+'_w']
        q=np.ones((len(w),6));q[:,5]=0.
        result={j1:q}
        for k,p in specs.items():
            S=data0['states'+str(p['n'])][:-1]
            a=policy(S,w,p['mode'])
            assert a[:,:5].min()>=.85 and a[:,:5].max()<=1
            for n in [982,1103]:
                np.testing.assert_array_equal(a[:n],policy(S[:n],w[:n],p['mode']))
            result[k]=a
        return result
def protocol(idx):
    p=read_json(root/'protocol.json')
    for f,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h
    for f,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/f)==h
    support=[]
    for c in cost:
        b=books(idx,size,c,j1)['book']
        for k,m in signals(c).items():
            for name,active in [('brake',m[:,:5].min(1)<1.-1.e-10),('tilt',m[:,5]!=0),('donor',((m[:,5]>0)&(b[:,23]>1))|((m[:,5]<0)&(b[:,24]>1)))]:
                for ph,l,h in spans:
                    for s in [True,False]:
                        i=np.flatnonzero(active[l:h]==s)+l
                        support.append(dict(key=k,cost=c,phase=ph,test=name,side=s,days=len(i),episodes=int(sum(np.diff(np.r_[-2,i])>1)),years=dict(Counter(feeds29_cache()[j][:4]for j in i))))
    p.update(strategy_id='Z8.J44-cycle',capital=size,controls=[j1],variants=specs,
     parameters=dict(primary=primary,neighbors=neighbors,support=support,events=groups(),conditions=cases34,limits=gate.LIMITS),
     execution='冻结J01共同收盘时钟、345报价、195及资金费与库存。加密UTC20日切、周日及自然月末，半导体纽约常规收盘和完整交易周月末。只取决策时可见的最后完整状态。执行规模75000，收盘只调现金，收益指数复合。10万起连续复利另报，分钟仅判成交，主压单边10/30bp。V7日净收益及额外缩放费用。预留和压力上限保持，减仓额不主动再用。',
     scoring='主验D。假设大周期木火允许小周期回调，周月支持的日线再生有助分配现有增强；若错失反弹和其他时段上涨或靠少数事件则否决。双成本共同Calmar较低者排名，原年化增20点且日历回撤不升或回撤减5点且年化不降门槛。z2-robustness@1.0.0全部门槛。邻档4/6期，13个原始区间逐一和前三交叉撤销、年度，5个第三仓替换、平均敞口、延迟、薄成交、穿价5bp、减半和轮换受阻、原生94期。扩展和滚动504自631每126隔一天重选。局部和可复现同窗累计6/8块PBO、DSR。历史研究，独立前瞻0，无保险豁免。',
     data_visibility=dict(source=verified(cycle_dir),parent=verified(root),audit=verified(study34.checks),code={**p['data_visibility']['code'],**{Path(n).name:digest(Path(n))for n in [__file__,src38.__file__,study34.__file__]}}))
    p['parameters']['logic']='A在日周同属金水且有目标时限制该仓，首次减原目标5点，连续确认后再减10点，上限15点，不再满足每日恢复5点，原目标消失即归零。B增加月线保护，月木火时不发新限制。C只在已有351可投票时调整，日线从非木火转成木火、周月至少一方木火且另一方不为金水、仅一侧符合时，从另一侧可用增强请求挪2.5点，连续满足时最多挪5点。上游不给预算时不新增。D合并B和C。另测无新增转配与真实分档限制的完整账本。'
    return p
feeds29_cache=lru_cache(None)(feeds29)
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
    m=masks(c);current=k;shifts=[]
    for i in range(len(du.dates)-1):
        current=(schedule or {}).get(i,current)
        shifts.append(m[current][i,5])
    raw=inspect.getsource(du.budget_bind)
    line="inc=p['cap']*np.array([frac,1.-frac])"
    assert raw.count(line)==1
    raw=raw.replace(line,line+"""
                h=shifts0[start+i-int(scenario=='delay')] if i>0 or scenario!='delay' else 0.
                move=min(inc[1],max(-inc[0],h))
                inc+=np.array([move,-move])
                assert abs(inc.sum()-p['cap'])<1.e-10 and min(inc)>=-1.e-10""")
    ns=dict(vars(du),shifts0=shifts);exec(raw,ns)
    proxy=SimpleNamespace(**(vars(du)|dict(budget_bind=ns['budget_bind'])))
    fn=simulator(amount,fixed)
    facade=SimpleNamespace(observed=lambda:locally(parent.engine,du=SimpleNamespace(settled=SimpleNamespace(replay=fn))))
    env=dict(vars(guard24),du=proxy,cfg=cfg,spec=spec,realized_schedule=budget,m20=facade)
    code=bind_engine().replace('if prior_v is not None:',"if prior_v is not None and (native is None or mult[at-1]<1.):")
    exec(compile(code,'<J44 new schedule>','exec'),env)
    return env['engine'](c,k,case,schedule,native,alt)
def job44(task):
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
        sig=signals(c)
        store(runpath/(c+'_signals.npz'),dates=ds,keys=list(sig),scales=np.stack(list(sig.values())))
    tasks=[(c,k,t)for t in [*cases34,'compound']for k in (allkeys if t=='normal' else probe)for c in cost]
    rr=[];curves=[];cal=[];gross=[];tr=[]
    print('frozen',len(tasks),flush=True)
    with ProcessPoolExecutor(6,initializer=boot,initargs=(state(),))as pool:
        for ix0,(task,(v,d,g,aux))in enumerate(zip(tasks,pool.map(job44,tasks))):
            c,k,t=task;meta=gate.engine.nav_stats(v,ds)
            rr.append(dict(cost=c,key=k,scenario=t,dd=max(1.-d/np.maximum.accumulate(d)),**meta))
            curves.append(v);cal.append(d)
            if aux is not None:tr.append(aux);gross.append(g)
            if ix0%12==0:print(ix0+1,len(tasks),flush=True)
    rowsave(runpath,'metrics.csv',rr)
    store(runpath/'paths.npz',dates=ds,nav=np.stack(curves),cal=np.stack(cal),gross=np.stack(gross),**{n:np.stack([v[j]for v in tr])for j,n in enumerate(['book','order','hold','coinp'])})
    finish(runpath,dict(count=len(rr),forward=0));print(verified(runpath))
if __name__=='__main__':run()
