"""J48-J54. Frozen daily crypto range, staged inventory and buy-gap limits; historical simulation only."""
from .z8_j38_cycles import *
from . import z8_j38_cycles as src38,z8_j44_run as prior44
from .z8_j47_visible import visiblepath,memory
runpath=root.with_name('z8-j48-54_20261225')
checks=root.with_name('z8-j54-robust_20261225')
nativepath=root.with_name('z8-j54-native_20261225')
assessment=root.with_name('z8-j54-summary_20261225')
specs={};primary=[];neighbors={}
for j,name in enumerate(['metal','sprout','soil','fire','failure','regime','joint'],48):
    keys=[]
    for n in [5,4,6]:
        k=f'Z8.J{j}-{name}{n}@0.1.0';keys.append(k)
        specs[k]=dict(mode=j,n=n)
    primary.append(keys[0]);neighbors[keys[0]]=keys[1:]
new=list(specs);focus=primary[-1];allkeys=[j1,*new];probe=[j1,*primary]
spec={j1:parent.spec[j1],**{k:(k,15)for k in new}}
cfg={k:parent.cfg[j1]for k in spec}
cases34=['normal','delay','half','stuck','thin','cross5']
@lru_cache(None)
def observed(n):
    history=[q for q in data(cycle_dir,'states')if q['market']=='crypto'and q['clock']=='D']
    days=[r['date']for r in history];z=np.cumsum(np.log1p([float(r['change'])for r in history]))
    def build(z):
        events=[];end=-1
        for i,x in enumerate(z):
            if i>end:
                if i<n or x>=min(z[i-n:i]):
                    events.append(('',-1,0,0,0,0.,0.));continue
                low=min(z[i-n:i]);high=max(z[i-n:i]);bottom=low;start=i;end=i+2*n;streak=0;recovered=False
            fail=recovered and x<low
            if x<low:
                state=4 if x<bottom else 0;streak=0
            else:
                state=2 if x>high else (1 if not streak else 3)
                streak+=1;recovered=True
            bottom=min(bottom,x)
            events.append((days[start],state,streak,int(fail),i-start,x-low,x-high))
        return events
    tape=build(z)
    for k in (240,1020,1578,len(z)-1):assert build(z[:k])==tape[:k]
    by={d:i for i,d in enumerate(days)}
    for r in data(memory,'episodes'):
        if r['market']=='crypto' and r['clock']=='D'and int(r['n'])==n:
            a,b=by[r['start']],by[r['end']]
            assert ''.join(phases[t[1]] for t in tape[a:b+1])==r['sequence']
    joint=[q for q in data(cycle_dir,'joint')if q['market']=='crypto'and q['cost']=='main']
    with np.load(cycle_dir/'states.npz')as f:
        assert f['dates'].tolist()==feeds29()
        s=f['states'+str(n)][:-1,0,1:]
    seq=[]
    for q,(w,m) in zip(joint,s):
        assert q['D']<=q['signal']and max(q['W'],q['M'])<=q['D']
        seq.append((*tape[by[q['D']]],int(w),int(m),q['D']))
    assert len(seq)==1300
    return seq
def policy(seq,mode):
    cuts=0;stop=0;prev=None;prior='';was=False
    out=np.ones((len(seq),6));out[:,5]=0.
    for i,(start,t,streak,fail,age,dl,dh,w,m,d)in enumerate(seq):
        # Physical daily clock for market state, at most one step per distinct visible decision.
        if d==prev:
            out[i]=out[i-1];continue
        same=start==prior;prev=d;prior=start
        power=(w in (1,2))+(m in (1,2))
        fast=mode in (51,54) and t==2 and streak>=2
        slow=mode in (50,51,52,53,54)
        relapse=mode in (52,54) and fail
        if t in (4,0):
            hit=t==4 or relapse
            maxcut=(1 if power==2 else 2 if power==1 else 3)if mode in (53,54)else 3
            if hit and mode!=49:
                caps=min(maxcut,1 if not(same and was)else 3)
                cuts=max(cuts,min(caps,cuts+(2 if was and same and cuts else 1)))
            if mode!=48:
                stop=min(3,stop+1) if same and was or relapse else max(stop,1)
            was=True
        else:
            release=2 if fast else 1
            if not slow or t==-1 or streak>=2:
                cuts=max(0,cuts-release)
            stop=max(0,stop-release)
            was=False
        out[i,:4]=1.-.05*cuts
        out[i,5]=.25*stop
    return out
@lru_cache(None)
def signals(c):
    q=np.ones((1300,6));q[:,5]=0.
    result={j1:q}
    for k,p in specs.items():
        seq=observed(p['n'])
        a=policy(seq,p['mode'])
        assert a[:,:5].min()>=.85 and a[:,:5].max()<=1 and max(a[:,5])<=.75
        for n in [982,1103]:
            np.testing.assert_array_equal(a[:n],policy(seq[:n],p['mode']))
        result[k]=a
    return result
def protocol(idx):
    p=read_json(root/'protocol.json')
    for f,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h
    for f,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/f)==h
    assert registration.configuration()['strategy']==j1
    support=[]
    for c in cost:
        s0=sample(c,idx);inc=(s0['target'][:,:4]>s0['previous'][:,:4]+1.e-9).any(1)
        for k,m in signals(c).items():
            for name,active in [('brake',m[:,:5].min(1)<1.-1.e-10),('buycap',m[:,5]!=0),('increase',(m[:,5]>0)&inc)]:
                for ph,l,h in spans:
                    for s in [True,False]:
                        i=np.flatnonzero(active[l:h]==s)+l
                        support.append(dict(key=k,cost=c,phase=ph,test=name,side=s,days=len(i),episodes=int(sum(np.diff(np.r_[-2,i])>1)),years=dict(Counter(feeds29_cache()[j][:4]for j in i))))
    p.update(strategy_id='Z8.J48-J54-fivestage',capital=size,controls=[j1],variants=specs,
     parameters=dict(primary=primary,neighbors=neighbors,support=support,events=groups(),conditions=cases34,limits=gate.LIMITS),
     execution='冻结J01共同收盘时钟、345报价、195及资金费与库存。加密UTC20日切、周日及自然月末，半导体纽约常规收盘和完整交易周月末。只取决策时可见的最后完整状态。执行规模75000，收盘只调现金，收益指数复合。10万起连续复利另报，分钟仅判成交，主压单边10/30bp。V7日净收益及额外缩放费用。预留和压力上限保持，减仓额不主动再用。',
     scoring='主验J54。收盘破位后的弱势延续或令过早回补受损，保留部分增量和分步恢复可能兼顾核心趋势。反证为降低敞口才能获益、回补延迟错失反弹、依赖极少数行情。双成本共同Calmar较低者排名，原年化增20点且日历回撤不升或回撤减5点且年化不降门槛。z2-robustness@1.0.0全部门槛。邻档4/6期，13个原始区间逐一和前三交叉撤销、年度，5个第三仓替换、平均敞口、延迟、薄成交、穿价5bp、减半和轮换受阻、原生94期。扩展和滚动504自631每126隔一天重选。局部和可复现同窗累计6/8块PBO、DSR。历史研究，独立前瞻0，无保险豁免。',
     data_visibility=dict(source=verified(cycle_dir),parent=verified(root),audit=verified(prior44.checks),previous=verified(visiblepath),episode=verified(memory),code={**p['data_visibility']['code'],**{Path(n).name:digest(Path(n))for n in [__file__,src38.__file__,study34.__file__]}}))
    p['parameters'].update(family=55,trial_sensitivity=2656,logic='J46固定前n日支撑和阻力。跌破起观察2n根后结束，低于支撑创新事件低点金、其余水，收复木、守稳土、过阻力火。金首次减当前各币目标5%，同轮连续弱势再次金减至最多15%，水维持，解除每次恢复5点。J48仅此。J49仅限制逐币净买入，每个弱势决策增加25点限制至75%，收复或到期每次释放25点。J50组合，减仓部分等连续两根收回再恢复，买入限制仍从首次收回即释放。J51在J50上连续收回且突破时两项双速释放。J52在J50上收复后再跌破水也触发金。J53在J50上周月木火每多一个，新减仓上限少5点，不强制回补旧限制。J54并入51、52、53。日线状态可跨休市推进，只有新可见共同决策执行一步。到期解除分步进行。限制新增按真实上期库存与原目标正差，和已有目标限制取严，绝不叠乘。无追加转投。起始无历史破位不改开账。')
    p['parameters']['preflight']={x.name:digest(x)for x in Path(__file__).parent.glob('z8_j54_*.py')}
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
            d[k]=base.copy()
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
            coeff=limits54[src]
            want=common[:4].copy()
            held=np.maximum(carry[:4],0.)/(total-reserve)
            gap=np.maximum(0.,want-held)
            ceiling=want-gap*coeff[5]
            target=np.minimum(want*coeff[0],ceiling)
            assert np.all(target>=-1.e-10) and np.all(target<=want+1.e-10)
            row['stage54']=[sum(want),sum(held),sum(gap),sum(want-target),sum(np.maximum(0.,np.minimum(held,want)-target)),sum(np.maximum(0.,target-held)),coeff[0],coeff[5],total-reserve]
            common[:4]=target
            if coeff[0]<1 or coeff[5]>0:
                prior_sol=np.where(want>target+1.e-12,want*(total-reserve),0.)
"""+src[end:]
    return src
def engine(c,k,case='normal',schedule=None,native=None,alt=None,amount=size,fixed=True):
    m=masks(c);current=k;limits=[]
    for i in range(len(du.dates)-1):
        current=(schedule or {}).get(i,current)
        limits.append(m[current][i])
    fn=simulator(amount,fixed)
    facade=SimpleNamespace(observed=lambda:locally(parent.engine,du=SimpleNamespace(settled=SimpleNamespace(replay=fn))))
    env=dict(vars(guard24),du=du,cfg=cfg,spec=spec,realized_schedule=budget,m20=facade,limits54=limits)
    code=bind_engine().replace('if prior_v is not None:',"if prior_v is not None and (native is None or mult[at-1]<1.):")
    exec(compile(code,'<J54 inventory>','exec'),env)
    return env['engine'](c,k,case,schedule,native,alt)
def job54(task):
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
    return y.nav,y.calendar,v['book'][:,8]/size,(v['book'],v['order'].sum((1,2)),v['hold'][:,:,0],v['hold'][:,:,11],np.array([h['stage54']for h in y.trace]))
def run():
    runpath.mkdir(exist_ok=True);idx=inputs()
    freeze(runpath,protocol(idx))
    rowsave(runpath,'states.csv',[dict(n=n,signal=feeds29_cache()[i],start=s[0],state=phases[s[1]]if s[1]>=0 else '',streak=s[2],fail=s[3],age=s[4],log_support=s[5],log_resistance=s[6],week=phases[s[7]],month=phases[s[8]],cut=s[9]) for n in [4,5,6] for i,s in enumerate(observed(n))])
    ds=panel0()[0]
    for c in cost:
        sig=signals(c)
        store(runpath/(c+'_signals.npz'),dates=ds,keys=list(sig),scales=np.stack(list(sig.values())))
    tasks=[(c,k,t)for t in [*cases34,'compound']for k in (allkeys if t=='normal' else probe)for c in cost]
    rr=[];curves=[];cal=[];gross=[];tr=[]
    print('frozen',len(tasks),flush=True)
    with ProcessPoolExecutor(6,initializer=boot,initargs=(state(),))as pool:
        for ix0,(task,(v,d,g,aux))in enumerate(zip(tasks,pool.map(job54,tasks))):
            c,k,t=task;meta=gate.engine.nav_stats(v,ds)
            rr.append(dict(cost=c,key=k,scenario=t,dd=max(1.-d/np.maximum.accumulate(d)),**meta))
            curves.append(v);cal.append(d)
            if aux is not None:tr.append(aux);gross.append(g)
            if ix0%12==0:print(ix0+1,len(tasks),flush=True)
    rowsave(runpath,'metrics.csv',rr)
    store(runpath/'paths.npz',dates=ds,nav=np.stack(curves),cal=np.stack(cal),gross=np.stack(gross),**{n:np.stack([v[j]for v in tr])for j,n in enumerate(['book','order','hold','coinp','stages'])})
    finish(runpath,dict(count=len(rr),forward=0));print(verified(runpath))
if __name__=='__main__':run()
